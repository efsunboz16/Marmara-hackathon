"""Her açıda kamera pozu, yalnız siluetten (görev 3, jüri güncellemesi). Sahip: Efsun.

Yüz bulunmayan fotoğraf (arka, arka çapraz, üst, ±90° profil) için kamera pozunu kişi maskesinden bulur: model
(fit edilmiş FLAME, isteğe bağlı saç kabuğuyla) bir küre üzerindeki her bakış açısı hipotezinde izdüşürülür; modelin
dış kenarındaki köşeler (rim) maske kenarına, maskenin baş bölgesindeki kenarı da modele çekilir (iki yönlü chamfer,
yalnız poz). Hipotezler toplu (torch batch) iyileştirilir; en yüksek baş bandı IoU'su kazanır, sonra tek başına
inceltilir.

    pose = find_pose(V_m, faces, conf, f_px, depth_m)     # V_m: FLAME çerçevesi (m), conf: kişi olasılığı (H, W)
    pose.rvec, pose.tvec                                   # res.rvecs / res.tvecs ile aynı sözleşme (x = R X + t)

Kamera çerçevesi OpenCV (u = f x/z + cx, +y aşağı). Model çerçevesi: +X kişinin solu, +Y yukarı, +Z ileri.
Açılar raporlama için: yaw > 0 → kişinin SAĞ yanı görünür (MediaPipe ve `right45` ile aynı işaret);
elev > 0 → kamera yukarıdan bakar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

FLAME_MASKS = Path(__file__).resolve().parents[1] / "models" / "flame" / "FLAME_masks.pkl"
HEAD_EXCLUDE = ("neck", "boundary", "left_eyeball", "right_eyeball")
YAWS = tuple(range(0, 360, 20))           # 18 azimut
ELEVS = (-40, -15, 0, 15, 40)             # 5 yükseklik → 90 hipotez
NO_FACE_MIN_YAW = 60.0                    # yüz bulunmadıysa kamera önde değil (MediaPipe ±60°'ye kadar yüz bulur)
RIM_COS = 0.3                             # |n · bakış| bundan küçük → kenar adayı
EDGE_PX = 1.5                             # düşük çözünürlükte model kenarına uzaklık (px) → gerçek dış kenar
LOW = 2                                   # IoU ve kenar için görüntü küçültme
MASK_T = 0.5
ITERS_BATCH = 60                          # kaba ızgarada öteleme iterasyonu
ITERS_STEP = 30                           # desen aramasında (iyi bir ötelemeden başlar)
REFINE_STEPS = (8.0, 4.0, 2.0, 1.0)
N_START = 3                               # desen araması bu kadar ayrık başlangıçtan
ROLL_SIGMA = 8.0                          # baş eğikliği önseli (dik duruş, telefon düz)
PRIOR_MAX = 2.5                           # önselden en çok bu kadar σ uzaklaşılır (ayna belirsizliği)
PRIOR_SEL = 2e-3                          # seçimde IoU'dan düşülen (θ/σ)² katsayısı
NECK_MM = 10.0                            # baş: kulak memesinin bu kadar altına kadar (saç kabuğuyla aynı)


@dataclass
class SilPose:
    rvec: np.ndarray
    tvec: np.ndarray
    focal_px: float
    iou: float                            # baş bandında model ↔ maske IoU
    err_px: float                         # model kenarı → maske kenarı ortalama (px, tam çözünürlük)
    yaw_deg: float
    elev_deg: float
    ambiguous: bool                       # 30°'den uzak ikinci hipotez neredeyse aynı IoU
    alternatives: list = field(default_factory=list)   # [(yaw, elev, iou)] en iyi 5


# ---------------------------------------------------------------- yardımcılar
def _masks() -> dict:
    import pickle

    with open(FLAME_MASKS, "rb") as fh:
        return pickle.load(fh, encoding="latin1")


def head_vertices(V: np.ndarray, masks: dict | None = None) -> np.ndarray:
    """Baş köşeleri (bool): boyun, kesik kenar ve göz küreleri hariç; kulak memesinin NECK_MM altına kadar."""
    m = masks or _masks()
    sel = np.ones(len(V), bool)
    for k in HEAD_EXCLUDE:
        sel[np.asarray(m[k])] = False
    ears = np.r_[np.asarray(m["left_ear"]), np.asarray(m["right_ear"])]
    unit = 1000.0 if np.ptp(V[:, 1]) < 5 else 1.0                  # m ya da mm
    sel &= V[:, 1] * unit > V[ears, 1].min() * unit - NECK_MM
    return sel


def silhouette_vertices(V: np.ndarray, masks: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Siluet köşeleri (boyun DAHİL; kişi maskesinde de boyun var) ve boyun kesiği halkası. Bant: halkanın üstü
    (omuzlar modelde yok)."""
    m = masks or _masks()
    sel = np.ones(len(V), bool)
    for k in ("boundary", "left_eyeball", "right_eyeball"):
        sel[np.asarray(m[k])] = False
    return sel, np.asarray(m["boundary"], np.int64)


def _normals(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    n = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    if np.sum((n * (V - V.mean(0))).sum(1)) < 0:
        n = -n
    return n


def _rot_y(deg):
    a = np.radians(deg)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def _rot_x(deg):
    a = np.radians(deg)
    return np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])


R_FRONT = np.diag([1.0, -1.0, -1.0])      # model → kamera, tam önden


def hypothesis_rotation(yaw: float, elev: float) -> np.ndarray:
    """yaw > 0: kişinin sağ yanı kameraya döner; elev > 0: tepe kameraya döner (kamera yukarıda)."""
    return R_FRONT @ _rot_x(elev) @ _rot_y(yaw)


def view_angles(R: np.ndarray, t: np.ndarray, center: np.ndarray) -> tuple[float, float]:
    """Kamera konumunun modele göre azimut/yüksekliği (derece)."""
    C = -R.T @ np.asarray(t, np.float64) - center
    C /= np.linalg.norm(C) + 1e-12
    return float(np.degrees(np.arctan2(-C[0], C[2]))), float(np.degrees(np.arcsin(np.clip(C[1], -1, 1))))


def rotation_angle_deg(Ra: np.ndarray, Rb: np.ndarray) -> float:
    c = (np.trace(Ra.T @ Rb) - 1) / 2
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def _project_np(V, R, t, f, cx, cy):
    X = V @ R.T + t
    z = np.maximum(X[:, 2], 1e-6)
    return np.stack([f * X[:, 0] / z + cx, f * X[:, 1] / z + cy], -1)


MAX_CANVAS = 9   # _raster tuvali görüntünün en çok bu katı; ağ daha uzağa taşarsa üçgen başına çizim


def _raster(tri_uv: np.ndarray, H: int, W: int) -> np.ndarray:
    """Üçgenlerin birleşimi (uint8 maske). Kenarlar tek polylines çağrısıyla, iç kısım dışarıdan taşma dolgusunun
    tümleyeni: üçgen başına fillConvexPoly döngüsü (9 fotoğrafta ~1500 çağrı × 7600 üçgen) 11,3 → 4,6 sn.
    Fark: dış kenarda ±1 px yuvarlama ve ağın kapattığı küçük boşluklar dolu; pikselin %0,26'sı
    (en kötü %0,37), poz/fit sonuçları aynı."""
    import cv2

    if len(tri_uv) == 0:
        return np.zeros((H, W), np.uint8)
    # Tuval ağın tamamını içine alır (+1 px çerçeve): dışarısı tek parça, tek noktadan dolgu yeter. Görüntü
    # boyutunda tuvalde ağ iki komşu kenardan taşınca (ör. sol + alt: yakın çekim, kesik profil) kenarı kesen
    # çizgiler çerçeveyi bölüyor, o köşe içeri sayılıyordu.
    finite = bool(np.isfinite(tri_uv).all())
    lo = np.floor(tri_uv.reshape(-1, 2).min(0)).astype(int) if finite else np.zeros(2, int)
    hi = np.ceil(tri_uv.reshape(-1, 2).max(0)).astype(int) if finite else np.zeros(2, int)
    x0, y0 = min(0, int(lo[0])) - 1, min(0, int(lo[1])) - 1
    x1, y1 = max(W, int(hi[0]) + 1) + 1, max(H, int(hi[1]) + 1) + 1
    if not finite or (x1 - x0) * (y1 - y0) > MAX_CANVAS * H * W:   # ağ çok uzağa taşıyor: kesin (yavaş) yol
        m = np.zeros((H, W), np.uint8)
        for t in np.round(tri_uv * 8).astype(np.int32):
            cv2.fillConvexPoly(m, t, 1, lineType=cv2.LINE_8, shift=3)
        return m
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    pts = np.round((tri_uv - np.array([x0, y0], float)) * 8).astype(np.int32)
    cv2.polylines(m, list(pts), True, 1, lineType=cv2.LINE_8, shift=3)
    cv2.floodFill(m, None, (0, 0), 2)
    return (m[-y0:-y0 + H, -x0:-x0 + W] != 2).astype(np.uint8)


class _Target:
    """Maske tarafı: kenar, uzaklık dönüşümü (tam çözünürlük) ve düşük çözünürlüklü maske."""

    def __init__(self, conf: np.ndarray, device):
        import cv2
        import torch

        from .profile import largest_component

        H, W = conf.shape
        m = largest_component(conf > MASK_T)
        self.H, self.W = H, W
        cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cs, key=len)[:, 0, :].astype(np.float32)
        self.contour = c
        img = np.full((H, W), 255, np.uint8)
        cv2.polylines(img, [c.astype(np.int32).reshape(-1, 1, 2)], True, 0, 1)
        dt = cv2.distanceTransform(img, cv2.DIST_L2, 5).astype(np.float32)
        self.dt = torch.tensor(dt, device=device)[None, None]
        self.contour_t = torch.tensor(c[::4], device=device)
        rows = np.flatnonzero(m.any(1))
        self.top = float(rows[0]) if len(rows) else 0.0
        self.low = cv2.resize(m.astype(np.float32), (W // LOW, H // LOW), interpolation=cv2.INTER_AREA) > 0.5
        self.mask = m


# ---------------------------------------------------------------- ana fonksiyon
def find_pose(V: np.ndarray, faces: np.ndarray, conf: np.ndarray, f_px: float, depth_m: float | None,
              yaws=YAWS, elevs=ELEVS, device: str = "cpu",
              min_abs_yaw: float = NO_FACE_MIN_YAW, prior: tuple | None = None) -> SilPose:
    """V (m, FLAME çerçevesi), conf (H, W) kişi olasılığı.

    Siluet önden/arkadan simetriktir: (yaw, elev) ile (180° − yaw, −elev) neredeyse aynı dış çizgiyi verir. Bu
    belirsizliği yüz bilgisi çözer: yüz bulunmayan fotoğrafta kamera önde değildir → |yaw| ≥ min_abs_yaw.
    prior = (yaw°, elev°, σ_yaw°, σ_elev°): öğrenilmiş baş pozu (pipeline.headpose, WHENet). Verilirse hipotezler
    onun çevresinde kurulur, seçim önsele uzaklığı cezalandırır (gerçek fotoğrafta saç/omuz yüzünden siluet ±10-20°
    içinde düzleşir).
    Arama: kaba ızgara (her hipotezde yalnız öteleme, chamfer) → en iyi baş bandı IoU'su → (yaw, yükseklik,
    düzlem içi dönüş) desen araması, adım 8° → 1°."""
    import torch

    from .fit import _rodrigues

    V = np.asarray(V, np.float64)
    F = np.asarray(faces, np.int64)
    if depth_m is None:
        depth_m = depth_from_mask(conf, f_px)
    masks = _masks()
    center = V[head_vertices(V, masks)].mean(0)
    sel, ring = silhouette_vertices(V, masks)
    Fh = F[sel[F].all(1)]
    N = _normals(V, F)
    ring_t = torch.tensor(ring, device=device)
    tg = _Target(conf, device)
    H, W = tg.H, tg.W
    cx, cy = W / 2, H / 2

    Rp = None
    if prior is not None:
        py, pe, sy, se = prior
        Rp = hypothesis_rotation(py, pe)
        yaws = [py + d for d in (-2 * sy, -sy, 0, sy, 2 * sy)]
        elevs = [float(np.clip(pe + d, -80, 80)) for d in (-2 * se, -se, 0, se, 2 * se)]
        min_abs_yaw = 0.0
    yaws = [y for y in yaws if abs((y + 180) % 360 - 180) >= min_abs_yaw]
    Vc = V[head_vertices(V, masks)]

    def rim(R, t):
        """Gerçek dış kenardaki köşeler: kenar adayı (normal bakışa dik) ve düşük çözünürlüklü model kenarında."""
        import cv2

        uv = _project_np(V, R, t, f_px, cx, cy)
        low = _raster(uv[Fh] / LOW, H // LOW, W // LOW)
        cs, _ = cv2.findContours(low, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cs:
            return np.zeros(0, np.int64)
        img = np.full(low.shape, 255, np.uint8)
        cv2.polylines(img, [max(cs, key=len)], True, 0, 1)
        dt = cv2.distanceTransform(img, cv2.DIST_L2, 3)
        q = np.clip(np.round(uv / LOW).astype(np.int64), 0, [low.shape[1] - 1, low.shape[0] - 1])
        Xc = V @ R.T + t
        d = Xc / np.linalg.norm(Xc, axis=1, keepdims=True)
        cosv = np.abs((N @ R.T * d).sum(1))
        return np.flatnonzero(sel & (cosv < RIM_COS) & (dt[q[:, 1], q[:, 0]] <= EDGE_PX))

    def pack(idx_list):
        K = max(max((len(i) for i in idx_list), default=1), 1)
        I = np.zeros((len(idx_list), K), np.int64)
        M = np.zeros((len(idx_list), K), np.float32)
        for k, i in enumerate(idx_list):
            I[k, :len(i)] = i
            M[k, :len(i)] = 1.0
        return torch.tensor(I, device=device), torch.tensor(M, device=device)

    Vt = torch.tensor(V, dtype=torch.float32, device=device)
    h_px = f_px * 0.22 / depth_m                                      # ölçek: baş boyu (px)

    def optimize_t(R_list, T_list, iters):
        """Dönüş SABİT, yalnız öteleme (iki yönlü chamfer). Dönüş IoU üzerinden aranır: chamfer kaybının en iyisi
        IoU'nunkinden kayıyordu (sentetik testte 10-50°)."""
        Rm = torch.tensor(np.array(R_list), dtype=torch.float32, device=device)
        tvec = torch.tensor(np.array(T_list), dtype=torch.float32, device=device, requires_grad=True)
        opt = torch.optim.Adam([tvec], lr=3e-3)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=iters, eta_min=1e-4)
        I = Mk = None
        for it in range(iters):
            if it % 20 == 0:                                            # kenar köşeleri ötelemeyle değişir
                Tn = tvec.detach().cpu().numpy().astype(np.float64)
                I, Mk = pack([rim(R_list[k], Tn[k]) for k in range(len(R_list))])
            opt.zero_grad()
            _batch_loss(Vt, I, Mk, Rm, tvec, f_px, cx, cy, tg, h_px, ring_t).sum().backward()
            opt.step()
            sched.step()
        return tvec.detach().cpu().numpy().astype(np.float64)

    def rot(y, e, r):
        return _rot_z(r) @ hypothesis_rotation(y, e)

    def score(R, iou, roll=0.0):
        if Rp is None:
            return iou
        y, e = view_angles(R, np.zeros(3) - R @ center + np.array([0, 0, 1.0]), center)
        dy = (y - prior[0] + 180) % 360 - 180
        return iou - PRIOR_SEL * ((dy / prior[2]) ** 2 + ((e - prior[1]) / prior[3]) ** 2 + (roll / ROLL_SIGMA) ** 2)

    def near_prior(p):
        """Önsel çevresi (parametre uzayında): yaw ± PRIOR_MAX σ_yaw, yükseklik ± PRIOR_MAX σ_elev, eğiklik ± 25°."""
        if Rp is None:
            return True
        dy = abs((p[0] - prior[0] + 180) % 360 - 180)
        return dy <= PRIOR_MAX * prior[2] and abs(p[1] - prior[1]) <= PRIOR_MAX * prior[3] and abs(p[2]) <= 25

    def evaluate(params, T_list, iters):
        Rl = [rot(*p) for p in params]
        Tl = optimize_t(Rl, T_list, iters)
        ious = [_band_iou(V, Fh, Rl[k], Tl[k], f_px, tg, ring) for k in range(len(Rl))]
        return Rl, Tl, ious

    # A) kaba ızgara
    params = [(y, e, 0.0) for e in elevs for y in yaws]
    Rl, Tl, ious = evaluate(params, [_init_t(Vc, rot(*p), center, tg, f_px, depth_m) for p in params], ITERS_BATCH)
    sc = [score(Rl[k], ious[k], params[k][2]) for k in range(len(Rl))]
    order = np.argsort(sc)[::-1]
    k0 = int(order[0])
    alts = [(round(params[k][0], 1), round(params[k][1], 1), round(float(ious[k]), 3)) for k in order[:5]]
    amb = any(rotation_angle_deg(Rl[k], Rl[k0]) > 30 and sc[k] > sc[k0] - 0.01 for k in order[1:10])
    def climb(cur, cur_t, cur_iou, cur_s):
        """(yaw, yükseklik, düzlem içi dönüş) desen araması, adım 8° → 1°."""
        for step in REFINE_STEPS:
            for _ in range(4):
                nb = [(cur[0] + dy * step, float(np.clip(cur[1] + de * step, -85, 85)), cur[2] + dr * step)
                      for dy, de, dr in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
                if Rp is None:
                    nb = [p for p in nb if abs((p[0] + 180) % 360 - 180) >= min_abs_yaw]
                else:                                                   # önden-arkadan ayna pozuna kaymasın
                    nb = [p for p in nb if near_prior(p)]
                if not nb:
                    break
                Rn, Tn, iou_n = evaluate(nb, [cur_t] * len(nb), ITERS_STEP)
                sn = [score(Rn[k], iou_n[k], nb[k][2]) for k in range(len(nb))]
                j = int(np.argmax(sn))
                if sn[j] <= cur_s + 1e-4:
                    break
                cur, cur_t, cur_iou, cur_s = nb[j], Tn[j], iou_n[j], sn[j]
        return cur, cur_t, cur_iou, cur_s

    # B) en iyi N_START ayrık adaydan (birbirinden > 15°) desen araması; en yüksek skor kazanır
    starts = []
    for k in order:
        if all(rotation_angle_deg(Rl[k], Rl[j]) > 15 for j in starts):
            starts.append(int(k))
        if len(starts) == N_START:
            break
    cur, cur_t, cur_iou, cur_s = max((climb(params[k], Tl[k], ious[k], sc[k]) for k in starts), key=lambda r: r[3])
    R, t, iou = rot(*cur), cur_t, cur_iou
    idx = rim(R, t)
    uv = _project_np(V[idx], R, t, f_px, cx, cy)
    q = np.clip(np.round(uv).astype(np.int64), 0, [W - 1, H - 1])
    err = float(tg.dt[0, 0].cpu().numpy()[q[:, 1], q[:, 0]].mean()) if len(idx) else float("inf")
    yaw, elev = view_angles(R, t, center)
    return SilPose(np.asarray(_rvec(R)), np.asarray(t), float(f_px), round(float(iou), 3), round(err, 2),
                   round(yaw, 1), round(elev, 1), bool(amb), alts)


def depth_from_mask(conf: np.ndarray, f_px: float, head_width_m: float = 0.17) -> float:
    """Kişi maskesindeki baş genişliğinden kamera uzaklığı (m). Fotoğraflar farklı odakla (geniş açı / zum)
    çekilebildiği için görünüm başına; poz araması ötelemeyi zaten iyileştirir, bu yalnız başlangıç ve ölçek."""
    from .profile import largest_component

    m = largest_component(conf > MASK_T)
    rows = np.flatnonzero(m.any(1))
    if len(rows) == 0:
        return 1.0
    top = int(rows[0])
    wid = m.sum(1).astype(np.float64)
    hw = max(float(wid[top: top + int(wid[top: top + 400].max())].max()), 10.0)
    return float(np.clip(f_px * head_width_m / hw, 0.2, 5.0))


def _rot_z(deg):
    """Kamera çerçevesinde görüntü düzlemi dönüşü (baş eğikliği)."""
    a = np.radians(deg)
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])


def _rvec(R: np.ndarray) -> np.ndarray:
    import cv2

    return cv2.Rodrigues(np.asarray(R, np.float64))[0].ravel()


def _init_t(Vh: np.ndarray, R: np.ndarray, center: np.ndarray, tg: _Target, f: float, depth: float) -> np.ndarray:
    """Başlangıç ötelemesi: model başının tepesi maskenin tepesine, yatay merkezi maskenin baş bölgesine."""
    cx, cy = tg.W / 2, tg.H / 2
    h_px = f * 0.22 / depth
    rows = slice(int(tg.top), int(min(tg.top + 0.8 * h_px, tg.H)))
    xs = np.flatnonzero(tg.mask[rows].any(0))
    u_c = float(np.mean(tg.mask[rows].nonzero()[1])) if len(xs) else cx
    t = np.array([0.0, 0.0, depth]) - R @ center
    t[0] = (u_c - cx) / f * depth - (R @ center)[0]
    uv = _project_np(Vh, R, t, f, cx, cy)
    t[1] += (tg.top - uv[:, 1].min()) / f * depth
    return t


def _batch_loss(Vt, I, Mk, Rm, tvec, f, cx, cy, tg: _Target, h_px, ring):
    """İki yönlü chamfer (Huber): model kenarı → maske kenarı (DT) + maskenin baş bandındaki kenarı → model kenarı."""
    import torch

    from .fit import _rodrigues

    P = Vt[I]                                                         # (N, K, 3)
    with torch.no_grad():                                             # bant: boyun kesiği halkasının üstü
        Xr = torch.einsum("kc,nrc->nkr", Vt[ring], Rm) + tvec[:, None]
        ymax = (f * Xr[..., 1] / Xr[..., 2].clamp(min=1e-6) + cy).min(1).values
    X = torch.einsum("nkc,nrc->nkr", P, Rm) + tvec[:, None]
    z = X[..., 2].clamp(min=1e-6)
    uv = torch.stack([f * X[..., 0] / z + cx, f * X[..., 1] / z + cy], -1)
    g = torch.stack([2 * uv[..., 0] / (tg.W - 1) - 1, 2 * uv[..., 1] / (tg.H - 1) - 1], -1)[None]
    a = torch.nn.functional.grid_sample(tg.dt, g, mode="bilinear", padding_mode="border",
                                        align_corners=True)[0, 0] / h_px
    hub = lambda r: torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.02, reduction="none")  # noqa: E731
    Mk = Mk * (uv[..., 1] <= ymax[:, None]).float().detach()
    la = (hub(a) * Mk).sum(1) / Mk.sum(1).clamp(min=1)
    C = tg.contour_t                                                  # (M, 2)
    d = torch.cdist(C[None].expand(len(uv), -1, -1), uv)              # (N, M, K)
    d = d + (1 - Mk[:, None, :]) * 1e6
    dmin = d.min(-1).values / h_px                                    # (N, M)
    inband = (C[None, :, 1] <= ymax[:, None]).float()
    lb = (hub(dmin) * inband).sum(1) / inband.sum(1).clamp(min=1)
    return 0.5 * (la + lb)


def _band_iou(V, Fh, R, t, f, tg: _Target, ring) -> float:
    """Düşük çözünürlükte model (boyun dahil) ↔ kişi maskesi IoU, boyun kesiği halkasının üstündeki satırlarda
    (omuzlar modelde yok)."""
    uv = _project_np(V, R, t, f, tg.W / 2, tg.H / 2) / LOW
    m = _raster(uv[Fh], tg.H // LOW, tg.W // LOW).astype(bool)
    y1 = int(np.clip(uv[ring, 1].min(), 1, m.shape[0]))
    a, b = m[:y1], tg.low[:y1]
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0

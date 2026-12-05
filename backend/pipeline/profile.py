"""Aşama 4: profil (±90°) siluet hizalama (ARCHITECTURE §5.3, GOREVLER §4 K3). Sahip: Efsun.

MediaPipe ±90°'de yüz bulmaz; profil fotoğrafı siluetiyle kullanılır:
  1. Kişi maskesi (MediaPipe selfie segmenter; DAViD gelince onun maskesi) → her satırda yüzün EN ÖNDEKİ
     kenarı (piksel altı) = görüntü profili.
  2. Modelin yandan silueti = orta hattın dış profili (assets/profile_chain.json: alın → burun → dudak → çene).
  3. Profil kamerası: bilinen yandan bakış + baş eğikliği taraması (9 açı), yalnız poz.
  4. Birlikte: şekil + ifade + çene + tüm kameralar; kayıp = fit.py nokta kaybı + iki yönlü siluet uzaklığı
     (model → kontur: uzaklık dönüşümü; kontur → model: çoklu doğruya uzaklık).
  5. Kabul: 45°/ön nokta hatası belirgin kötüleşirse ya da siluet hatası büyükse sonuç atılır (eski fit kalır).

Kamera kuralı fit.py ile aynı (OpenCV). right90: kişinin SAĞ yanı görünür, burun görüntünün SAĞINA bakar.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .fit import F35_DEFAULT_MM, FitResult, View, _project, _rodrigues, focal_px_from_35mm

ASSETS = Path(__file__).resolve().parent / "assets"
SEGMENTER = Path(__file__).resolve().parents[1] / "models" / "mediapipe" / "selfie_segmenter.tflite"
HEAD_HEIGHT_M = 0.23            # tepe → çene; profil fotoğrafında başlangıç ölçeği için kaba önsel


def load_chain(n_vertices: int) -> np.ndarray | None:
    f = ASSETS / "profile_chain.json"
    if not f.exists():
        return None
    c = np.array(json.loads(f.read_text(encoding="utf-8")), np.int64)
    return c if c.max() < n_vertices else None


# ---------------------------------------------------------------- maske + kontur
class Segmenter:
    """Kişi maskesi (0..1). DAViD hazır olunca aynı arayüzle değiştirilebilir: person_mask(rgb) → (H, W) float."""

    def __init__(self, model_path: Path = SEGMENTER):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        if not Path(model_path).exists():
            raise FileNotFoundError(f"{model_path} yok: scripts/download_models.ps1")
        self._mp = mp
        self._seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)), running_mode=vision.RunningMode.IMAGE,
            output_confidence_masks=True, output_category_mask=False))

    def person_mask(self, rgb: np.ndarray) -> np.ndarray:
        mp = self._mp
        r = self._seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        # numpy_view MediaPipe belleğine bakar; sonuç nesnesi silinince geçersizleşir → mutlaka kopya.
        return np.array(r.confidence_masks[-1].numpy_view(), np.float32, copy=True).squeeze()


@dataclass
class ProfileView:
    name: str                  # right90 | left90
    conf: np.ndarray           # (H, W) kişi olasılığı
    f35_mm: float | None
    width: int
    height: int
    side: int = field(init=False)   # +1: burun görüntünün sağına bakar

    def __post_init__(self):
        self.side = 1 if self.name == "right90" else -1


def largest_component(mask: np.ndarray) -> np.ndarray:
    import cv2

    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n <= 1:
        return mask.astype(bool)
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return lab == k


def front_edge(conf: np.ndarray, side: int, rows: np.ndarray | None = None) -> np.ndarray:
    """Her satırda kişinin en öndeki kenarı, piksel altı (0,5 eşiğinde doğrusal ara değer). → (M, 2) (x, y)."""
    m = largest_component(conf > 0.5)
    H, W = m.shape
    rows = np.arange(H) if rows is None else rows
    pts = []
    for y in rows:
        xs = np.flatnonzero(m[y])
        if len(xs) == 0:
            continue
        x = int(xs.max() if side > 0 else xs.min())
        nx = x + side
        if 0 <= nx < W and conf[y, x] != conf[y, nx]:
            x = x + side * float(np.clip((conf[y, x] - 0.5) / (conf[y, x] - conf[y, nx]), 0, 1))
        pts.append((x, float(y)))
    return np.array(pts, np.float64).reshape(-1, 2)


def head_box(conf: np.ndarray):
    """Kişi maskesinin en üst satırı (başın tepesi; saç dahil)."""
    m = largest_component(conf > 0.5)
    rows = np.flatnonzero(m.any(1))
    return int(rows[0]) if len(rows) else 0


# ---------------------------------------------------------------- kayıplar
def _dt_image(contour: np.ndarray, H: int, W: int) -> np.ndarray:
    """Kontur çizgisine uzaklık (px)."""
    import cv2

    img = np.full((H, W), 255, np.uint8)
    pts = np.round(contour).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(img, [pts], False, 0, 1)
    return cv2.distanceTransform(img, cv2.DIST_L2, 5).astype(np.float32)


def _sample_dt(dt_t, uv, W, H):
    import torch

    g = torch.stack([2 * uv[:, 0] / (W - 1) - 1, 2 * uv[:, 1] / (H - 1) - 1], -1)[None, None]
    return torch.nn.functional.grid_sample(dt_t, g, mode="bilinear", padding_mode="border", align_corners=True)[0, 0, 0]


def _point_polyline(C, Q, seg_w=None):
    """C (M, 2) noktalarının Q (K, 2) kırık çizgisine en kısa uzaklığı (seg_w verilirse en yakın parçanın
    ağırlığıyla birlikte: (uzaklık, ağırlık))."""
    import torch

    A, B = Q[:-1], Q[1:]
    AB = B - A
    t = (((C[:, None] - A[None]) * AB[None]).sum(-1) / (AB ** 2).sum(-1).clamp(min=1e-9)[None]).clamp(0, 1)
    D = C[:, None] - (A[None] + t[..., None] * AB[None])
    d, k = torch.linalg.norm(D, dim=-1).min(1)
    return d if seg_w is None else (d, seg_w[k])


class _Sil:
    """Bir profil görünümünün siluet kaybı (görüntü tarafı sabit)."""

    def __init__(self, pv: ProfileView, device, chain_w=None):
        import torch

        self.pv = pv
        self.w = None if chain_w is None else torch.tensor(chain_w, dtype=torch.float32, device=device)
        self.seg_w = None if chain_w is None else (self.w[:-1] + self.w[1:]) / 2
        top = head_box(pv.conf)
        self.top = top
        self.contour_all = front_edge(pv.conf, pv.side)
        self.dt = None
        self.device = device
        self.torch = torch

    def set_band(self, y0: float, y1: float):
        """Model zincirinin görüntüdeki satır aralığı (+%5 pay): kontur ve uzaklık dönüşümü bu banda kısıtlanır."""
        pad = 0.05 * (y1 - y0)
        c = self.contour_all
        c = c[(c[:, 1] >= y0 - pad) & (c[:, 1] <= y1 + pad)]
        self.contour = c
        self.contour_t = self.torch.tensor(c[::2], dtype=self.torch.float32, device=self.device)
        self.dt = self.torch.tensor(_dt_image(c, self.pv.height, self.pv.width), device=self.device)[None, None]
        self.scale = max(y1 - y0, 1.0)

    def loss(self, uv):
        torch = self.torch
        hub = lambda r: torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")  # noqa: E731
        wavg = lambda x, w: (x * w).sum() / w.sum().clamp(min=1e-6)  # noqa: E731
        a = hub(_sample_dt(self.dt, uv, self.pv.width, self.pv.height) / self.scale)
        wa = self.w if self.w is not None else torch.ones_like(a)
        y0, y1 = uv[:, 1].min().detach(), uv[:, 1].max().detach()
        c = self.contour_t[(self.contour_t[:, 1] >= y0) & (self.contour_t[:, 1] <= y1)]
        if len(c) == 0:
            return wavg(a, wa)
        if self.seg_w is None:
            b, wb = _point_polyline(c, uv), torch.ones(len(c), device=uv.device)
        else:
            b, wb = _point_polyline(c, uv, self.seg_w)
        return 0.5 * (wavg(a, wa) + wavg(hub(b / self.scale), wb))

    def err_px(self, uv: np.ndarray) -> float:
        """Kontur → model ortalama uzaklık (px), zincirin satır aralığında."""
        import torch

        c = self.contour[(self.contour[:, 1] >= uv[:, 1].min()) & (self.contour[:, 1] <= uv[:, 1].max())]
        if len(c) == 0:
            return float("inf")
        return float(_point_polyline(torch.tensor(c), torch.tensor(uv)).mean())


# ---------------------------------------------------------------- başlangıç pozu
def nose_tip_candidates(contour: np.ndarray, side: int, top: float, h_px: float, k: int = 3) -> list[np.ndarray]:
    """Profilde burun ucu adayları: başın üst-orta bandında ±25 mm komşularına göre EN SİVRİ çıkıntılar
    (birbirinden ≥ 20 mm uzak en iyi k). Saç tutamı da sivri olabilir: hangisinin burun olduğuna hizalama karar verir."""
    d = max(int(round(25 / 230 * h_px)), 3)                         # 25 mm, piksel
    y = contour[:, 1].astype(int)
    x = np.full(int(y.max()) + d + 2, np.nan)
    x[y] = side * contour[:, 0]
    rows = y[(y > top + 0.2 * h_px) & (y < top + 0.85 * h_px) & (y - d >= 0)]
    if len(rows) == 0:
        raise ValueError("burun ucu adayı yok (maske boş?)")
    score = x[rows] - 0.5 * (np.nan_to_num(x[rows - d], nan=-1e9) + np.nan_to_num(x[rows + d], nan=-1e9))
    out, sep = [], 20 / 230 * h_px
    for i in np.argsort(-score):
        r = rows[i]
        if all(abs(r - o[1]) >= sep for o in out):
            out.append(np.array([side * x[r], float(r)]))
        if len(out) == k:
            break
    return out


def chain_weights(Vc: np.ndarray, prn: np.ndarray) -> np.ndarray:
    """Siluet ağırlığı (model çerçevesi, m): burun 1, dudak 0,6, alın/çene 0,25 (saç ve sakal yanıltabilir)."""
    dy = (Vc[:, 1] - prn[1]) * 1000.0
    w = np.full(len(Vc), 0.25)
    w[(dy > -45) & (dy <= -15)] = 0.6
    w[(dy > -15) & (dy < 35)] = 1.0
    return w



def _base_rotation(side: int) -> np.ndarray:
    """Model çerçevesi (+X kişinin solu, +Y yukarı, +Z ileri) → OpenCV kamera, kişinin yanından bakış.
    right90: kamera kişinin sağında (−X), +X'e bakar; görüntü sağı = +Z (burun sağa)."""
    if side > 0:
        return np.array([[0, 0, 1], [0, -1, 0], [1, 0, 0]], float)
    return np.array([[0, 0, -1], [0, -1, 0], [-1, 0, 0]], float)


def _rot_z(deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])


def init_profile_pose(chain_m: np.ndarray, prn_m: np.ndarray, sil: _Sil, f_px: float, depth_m: float,
                      iters: int = 100, device="cpu", tilts=range(-20, 21, 5), stride: int = 2):
    """Burun ucu adayı × baş eğikliği (görüntü düzleminde) hipotezlerini TOPLU olarak yalnız pozla hizalar,
    en düşük kayıplıyı seçer. → (rvec, tvec, kayıp, eğiklik°).
    Hız: kontur seyreltilir (contour_t zaten her 2. piksel; stride=2 → her 4. piksel). Hipotez budama denendi ve
    bırakıldı: doğru hipotez ilk 30-50 iterasyonda yavaş yakınsıyor, erken elenirse poz kayıyor (sentetik test)."""
    import cv2
    import torch

    pv = sil.pv
    cx, cy = pv.width / 2, pv.height / 2
    h_px = f_px * HEAD_HEIGHT_M / depth_m
    tips = nose_tip_candidates(sil.contour_all, pv.side, sil.top, h_px)
    hyp = [(tilt, tip) for tip in tips for tilt in tilts]
    R0, T0 = [], []
    for tilt, tip in hyp:
        R = _rot_z(tilt) @ _base_rotation(pv.side)
        ray = np.array([(tip[0] - cx) / f_px, (tip[1] - cy) / f_px, 1.0])
        R0.append(cv2.Rodrigues(R)[0].ravel())
        T0.append(depth_m * ray - R @ prn_m)
    rvec = torch.tensor(np.array(R0), dtype=torch.float32, device=device, requires_grad=True)
    tvec = torch.tensor(np.array(T0), dtype=torch.float32, device=device, requires_grad=True)
    P = torch.tensor(chain_m, dtype=torch.float32, device=device)
    # Geniş bant (başın tepesinden ~1,3 baş boyu): tüm hipotezler aynı kontur ve uzaklık dönüşümünü kullanır.
    sil.set_band(sil.top, sil.top + 1.3 * h_px)
    scale = 0.7 * h_px                                              # sabit ölçek: hipotez kayıpları kıyaslanabilir
    W, H = pv.width, pv.height
    C = sil.contour_t[::stride]                                     # başlangıç için seyrek kontur yeterli
    w = sil.w if sil.w is not None else torch.ones(len(P), device=device)
    seg_w = (w[:-1] + w[1:]) / 2

    def batch_loss():
        Rm = _rodrigues(rvec)                                       # (N, 3, 3)
        X = torch.einsum("kc,nrc->nkr", P, Rm) + tvec[:, None]      # (N, K, 3)
        z = X[..., 2].clamp(min=1e-6)
        uv = torch.stack([f_px * X[..., 0] / z + cx, f_px * X[..., 1] / z + cy], -1)   # (N, K, 2)
        g = torch.stack([2 * uv[..., 0] / (W - 1) - 1, 2 * uv[..., 1] / (H - 1) - 1], -1)[None]
        a = torch.nn.functional.grid_sample(sil.dt, g, mode="bilinear", padding_mode="border",
                                            align_corners=True)[0, 0] / scale                    # (N, K)
        hub = lambda r: torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")  # noqa: E731
        la = (hub(a) * w).sum(1) / w.sum()
        A, B = uv[:, :-1], uv[:, 1:]                                # (N, K-1, 2)
        AB = B - A
        t = (((C[None, :, None] - A[:, None]) * AB[:, None]).sum(-1)
             / (AB ** 2).sum(-1).clamp(min=1e-9)[:, None]).clamp(0, 1)                          # (N, M, K-1)
        d = torch.linalg.norm(C[None, :, None] - (A[:, None] + t[..., None] * AB[:, None]), dim=-1)
        dmin, kmin = d.min(-1)                                      # (N, M)
        y0, y1 = uv[..., 1].min(1).values.detach(), uv[..., 1].max(1).values.detach()
        inside = ((C[None, :, 1] >= y0[:, None]) & (C[None, :, 1] <= y1[:, None])).float()
        wb = seg_w[kmin] * inside
        lb = (hub(dmin / scale) * wb).sum(1) / wb.sum(1).clamp(min=1e-6)
        return 0.5 * (la + lb)                                      # (N,)

    opt = torch.optim.Adam([{"params": [rvec], "lr": 5e-3}, {"params": [tvec], "lr": 2e-3}])
    for _ in range(iters):
        opt.zero_grad()
        L = batch_loss()
        L.sum().backward()
        opt.step()
    with torch.no_grad():
        L = batch_loss()
    i = int(torch.argmin(L))
    return rvec[i].detach().clone(), tvec[i].detach().clone(), float(L[i]), hyp[i][0]


# ---------------------------------------------------------------- birlikte iyileştirme
@dataclass
class ProfileResult:
    fit: FitResult                              # güncellenmiş fit (aynı görünüm sırası)
    cams: list[dict]                            # profil kameraları: name, rvec, tvec, focal_px, width, height
    err_px: dict                                # profil → kontur hatası (px)
    err_mm: dict                                # profil → kontur hatası (mm, burun derinliğinde)
    iou: dict                                   # profil → bantta siluet IoU
    accepted: bool
    reason: str
    tilt_deg: dict


def fit_profiles(model_fn, faces, emb, views: list[View], nose_mask: np.ndarray, res: FitResult,
                 profiles: list[ProfileView], chain: np.ndarray, n_shape: int, n_expr: int = 0,
                 use_jaw: bool = False, iters: int = 150, w_sil: float = 1.0, nose_weight: float = 3.0,
                 reg_beta: float = 1e-5, reg_psi: float = 1e-5, device: str = "cpu",
                 max_lmk_worsen: float = 1.25, max_err_mm: float = 3.0,
                 contour=None, contour_cand: np.ndarray | None = None, w_contour: float = 0.5) -> ProfileResult:
    import torch

    tt = lambda x: torch.tensor(np.asarray(x), dtype=torch.float32, device=device)  # noqa: E731
    beta = tt(res.beta[None, :n_shape]).requires_grad_(True)
    psi = tt(res.psi[None, :max(n_expr, 0)]).requires_grad_(True)
    jaw = tt(res.jaw[None]).requires_grad_(True)
    rvec, tvec = tt(res.rvecs).requires_grad_(True), tt(res.tvecs).requires_grad_(True)
    focal = tt(res.focal_px)

    def verts():
        return model_fn(beta, psi if n_expr else None, jaw if use_jaw else None)

    with torch.no_grad():
        V0 = verts()[0].cpu().numpy()
    prn_m = V0[chain[np.argmax(V0[chain, 2])]]                       # zincirin en öndeki köşesi ≈ burun ucu
    depth = float(np.mean(res.tvecs[:, 2]))

    sils, pr, pt, pf, tilts = [], [], [], [], {}
    for pv in profiles:
        f = focal_px_from_35mm(pv.f35_mm or F35_DEFAULT_MM, pv.width, pv.height)
        s = _Sil(pv, device, chain_weights(V0[chain], prn_m))
        r0, t0, _, tilt = init_profile_pose(V0[chain], prn_m, s, f, depth, device=device)
        sils.append(s)
        pr.append(r0)
        pt.append(t0)
        pf.append(f)
        tilts[pv.name] = tilt
    prvec = torch.stack(pr).requires_grad_(True)
    ptvec = torch.stack(pt).requires_grad_(True)

    obs = [tt(v.pts2d) for v in views]
    wb = [tt(v.weights) for v in views]
    nose_t = torch.tensor(nose_mask, device=device)
    scl = [float(np.linalg.norm(np.ptp(v.pts2d[v.weights > 0], axis=0))) or 1.0 for v in views]
    chain_t = torch.as_tensor(chain, device=device)
    use_c = contour is not None and contour_cand is not None and len(contour_cand) > 0
    cand_t = torch.as_tensor(contour_cand, device=device) if use_c else None

    def lmk_loss(P):
        tot = 0.0
        for i, v in enumerate(views):
            uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
            w = wb[i] * torch.where(nose_t, torch.as_tensor(nose_weight, device=device), torch.ones((), device=device))
            r = torch.linalg.norm(uv - obs[i], dim=-1) / scl[i]
            hub = torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")
            tot = tot + (w * hub).sum() / w.sum().clamp(min=1e-6)
        return tot / len(views)

    def sil_uv(V, k):
        pv = profiles[k]
        return _project(V[chain_t], prvec[k], ptvec[k], pf[k], pv.width / 2, pv.height / 2)

    def errors(V):
        with torch.no_grad():
            P = emb.points(V, faces)[0]
            lm = {}
            for i, v in enumerate(views):
                uv = _project(P, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
                d = torch.linalg.norm(uv - obs[i], dim=-1).cpu().numpy()
                lm[v.name] = float(d[v.weights > 0].mean())
            return lm

    lm_before = errors(verts())
    opt = torch.optim.Adam([
        {"params": [beta], "lr": 2e-2}, {"params": [psi], "lr": 2e-2}, {"params": [jaw], "lr": 1e-3},
        {"params": [rvec, prvec], "lr": 1e-3}, {"params": [tvec, ptvec], "lr": 5e-4}])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=iters, eta_min=0.0)
    for it in range(iters):
        if it % 50 == 0:                                            # bant: zincirin güncel izdüşümü
            with torch.no_grad():
                V = verts()[0]
                for k, s in enumerate(sils):
                    uv = sil_uv(V, k).cpu().numpy()
                    s.set_band(uv[:, 1].min(), uv[:, 1].max())
        opt.zero_grad()
        V = verts()[0]
        loss = lmk_loss(emb.points(V[None], faces)[0])
        loss = loss + w_sil * sum(s.loss(sil_uv(V, k)) for k, s in enumerate(sils)) / len(sils)
        loss = loss + reg_beta * (beta ** 2).mean() + (reg_psi * (psi ** 2).mean() if n_expr else 0.0)
        if use_c:                                                   # çene/yanak çizgisi (pipeline.contour)
            i, v = contour.view, views[contour.view]
            loss = loss + w_contour * contour.loss(V, cand_t, rvec[i], tvec[i], focal[i], v.width / 2, v.height / 2)
        loss.backward()
        opt.step()
        sched.step()

    with torch.no_grad():
        V = verts()[0]
        lm_after = errors(V[None])
        err_px, err_mm, iou, cams = {}, {}, {}, []
        Vn = V.cpu().numpy()
        for k, (pv, s) in enumerate(zip(profiles, sils)):
            uv = sil_uv(V, k).cpu().numpy()
            e = s.err_px(uv)
            Rk = _rodrigues(prvec[k]).cpu().numpy()
            zc = float((Vn[chain] @ Rk.T + ptvec[k].cpu().numpy())[:, 2].mean())
            err_px[pv.name] = round(e, 2)
            err_mm[pv.name] = round(e * zc / pf[k] * 1000.0, 2)
            iou[pv.name] = round(_band_iou(Vn, faces.cpu().numpy(), Rk, ptvec[k].cpu().numpy(), pf[k], pv, uv), 3)
            cams.append({"name": pv.name, "rvec": prvec[k].cpu().numpy(), "tvec": ptvec[k].cpu().numpy(),
                         "focal_px": pf[k], "width": pv.width, "height": pv.height})

    worse = max(lm_after[n] / max(lm_before[n], 1e-6) for n in lm_before)
    accepted, reason = True, "ok"
    if worse > max_lmk_worsen:
        accepted, reason = False, f"nokta hatası ×{worse:.2f} kötüleşti"
    elif max(err_mm.values()) > max_err_mm:
        accepted, reason = False, f"siluet hatası {max(err_mm.values()):.1f} mm"
    fit = FitResult(
        beta=beta.detach().cpu().numpy()[0], psi=psi.detach().cpu().numpy()[0], jaw=jaw.detach().cpu().numpy()[0],
        rvecs=rvec.detach().cpu().numpy(), tvecs=tvec.detach().cpu().numpy(), focal_px=res.focal_px,
        vertices=Vn, err_px=lm_after, err_px_nose=res.err_px_nose, history=res.history,
    )
    return ProfileResult(fit if accepted else res, cams, err_px, err_mm, iou, accepted, reason, tilts)


def rasterize(tri_uv: np.ndarray, H: int, W: int) -> np.ndarray:
    """Üçgenleri (T, 3, 2 piksel) tek tek doldurur. cv2.fillPoly üst üste binen çokgenleri çift-tek kuralıyla
    deler (yalnız tel kafes kalır); bu yüzden üçgen başına fillConvexPoly. Alt piksel: shift=3."""
    import cv2

    m = np.zeros((H, W), np.uint8)
    for t in np.round(tri_uv * 8).astype(np.int32):
        cv2.fillConvexPoly(m, t, 1, lineType=cv2.LINE_8, shift=3)
    return m


def _band_iou(V, faces, R, t, f, pv: ProfileView, chain_uv) -> float:
    """Model silueti ile kişi maskesinin IoU'su: zincirin satır bandında ve kulak önünde (saç/boyun hariç)."""
    import cv2

    X = V @ R.T + t
    uv = np.stack([f * X[:, 0] / X[:, 2] + pv.width / 2, f * X[:, 1] / X[:, 2] + pv.height / 2], -1)
    tri = uv[faces]
    n = np.cross(X[faces[:, 1]] - X[faces[:, 0]], X[faces[:, 2]] - X[faces[:, 0]])
    vis = (n * X[faces].mean(1)).sum(1) < 0
    model = rasterize(tri[vis], pv.height, pv.width)
    y0, y1 = int(max(chain_uv[:, 1].min(), 0)), int(min(chain_uv[:, 1].max(), pv.height - 1))
    xc = chain_uv[:, 0]
    reach = 0.6 * (y1 - y0)                                          # zincirden geriye ~yüz derinliği
    x0, x1 = (xc.min() - reach, xc.max() + 0.2 * reach) if pv.side > 0 else (xc.min() - 0.2 * reach, xc.max() + reach)
    x0, x1 = int(max(x0, 0)), int(min(x1, pv.width - 1))
    a = model[y0:y1, x0:x1].astype(bool)
    b = (pv.conf[y0:y1, x0:x1] > 0.5)
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def heldout_error_mm(V_m: np.ndarray, chain: np.ndarray, pv: ProfileView, depth_m: float, iters: int = 100,
                     win: np.ndarray | None = None):
    """Şekli SABİT modelin, fit'te kullanılmamış bir profil fotoğrafındaki siluet hatası (mm). Yalnız poz
    aranır (init_profile_pose); şekil bu fotoğraftan hiç öğrenmediği için genelleme ölçüsüdür.
    win verilirse (zincir içi sıra, ör. nose_refine.nose_window) → (tüm zincir mm, yalnız o pencere mm)."""
    import torch

    from .fit import _project

    f = focal_px_from_35mm(pv.f35_mm or F35_DEFAULT_MM, pv.width, pv.height)
    prn = V_m[chain[np.argmax(V_m[chain, 2])]]
    sil = _Sil(pv, "cpu", chain_weights(V_m[chain], prn))
    rvec, tvec, _, _ = init_profile_pose(V_m[chain], prn, sil, f, depth_m, iters=iters)
    uv = _project(torch.tensor(V_m[chain], dtype=torch.float32), rvec, tvec, f, pv.width / 2, pv.height / 2).numpy()
    sil.set_band(uv[:, 1].min(), uv[:, 1].max())
    z = float((V_m[chain] @ _rodrigues(rvec).numpy().T + tvec.numpy())[:, 2].mean())
    mm = sil.err_px(uv) * z / f * 1000.0
    if win is None:
        return mm
    return mm, sil.err_px(uv[win]) * z / f * 1000.0

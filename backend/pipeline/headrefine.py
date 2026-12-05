"""Görev 5: bütün kafa inceltme (burun inceltmenin bütün kafaya genişletilmesi). Sahip: Efsun.

FLAME + saç kabuğundan sonra kafanın dış çizgisi hâlâ fotoğraflardan sapıyor. Talha'da, kafa o fotoğraf olmadan
kurulduğunda, sağ 20°/45° fotoğraflarında maskenin modelin dışında kalan kısmının çoğu yüz kenarı (yanak/çene) ve
saçta. Burada her köşeye normal yönünde düzgün bir kaydırma d (mm) verilir:

    V = V0 + d ⊙ N         d = 0: burun, göz çevresi, dudak, göz küreleri, boyun kesiği (araçlar ve doku bunlara bağlı)

Kameralar sabittir. Her kamera için (kafa bandı: çene ucu, boyun kesiği ve omuz/yaka çizgisinin üstü):
  (1) İÇERİDE: modelin dış kenarı maskenin dışına taşmaz (maske dışı uzaklık dönüşümü).
  (2) KAPSAMA: maske kenarının her noktasına en yakın model kenar köşesi gelir (maske tarafından chamfer). Kenar
      noktasına en yakın köşe TRUST'tan uzaksa o nokta yok sayılır (el, kıyafet, segmenter hatası).
Düzenleme: Laplacian (d düzgün), büyüklük, |d| ≤ MAX_MM. Kabul: ters üçgen yok ve eğitim görünümlerinde ortalama
kafa IoU'su artıyor; değilse kaydırma yok. Saklı görünümde genelleme `python -m pipeline.heldout_views` ile ölçülür.
"""

from __future__ import annotations

import numpy as np

MAX_MM = 8.0
LAM_LAP = float(__import__("os").getenv("HR_LAM", "20"))
DEBUG = __import__("os").getenv("HR_DEBUG") == "1"
RIM_EVERY = 20
LOW = 2
MASK_T = 0.5
TRUST = 0.06            # kapsama: kenar noktası ↔ model kenarı en çok bu × baş boyu (px)
SHOULDER_K = 1.15
FROZEN = ("nose", "eye_region", "lips", "left_eyeball", "right_eyeball", "boundary", "left_ear", "right_ear")
RAMP_RINGS = 4          # sabit bölgeden bu kadar halka boyunca ağırlık 0 → 1 (keskin geçiş ters üçgen açıyordu)


def _cut_row(uv_low: np.ndarray, ring: np.ndarray, face: np.ndarray, raster: np.ndarray, mlow: np.ndarray) -> int:
    """Kafa bandının alt satırı (düşük çözünürlük): çene ucu, boyun kesiği, omuz çizgisi (heldout_views.head_iou)."""
    y1 = int(np.clip(min(uv_low[ring, 1].min(), uv_low[face, 1].max()), 1, mlow.shape[0]))
    rows = np.flatnonzero(raster.any(1))
    if len(rows):
        top = rows[0]
        mid = int(top + 0.6 * (y1 - top))
        wb = mlow.sum(1).astype(np.float64)
        head_w = wb[top:max(mid, top + 1)].max()
        over = np.flatnonzero(wb[mid:y1] > SHOULDER_K * head_w)
        if len(over):
            y1 = mid + int(over[0])
    return y1


class _View:
    def __init__(self, name, conf, R, t, f, cx, cy, device):
        import cv2
        import torch

        from .profile import largest_component

        m = largest_component(conf > MASK_T).astype(np.uint8)
        self.name, self.H, self.W = name, *m.shape
        self.R = np.asarray(R, np.float64)
        self.t = np.asarray(t, np.float64).ravel()
        self.f, self.cx, self.cy = float(f), float(cx), float(cy)
        self.Rt = torch.tensor(self.R, dtype=torch.float32, device=device)
        self.tt = torch.tensor(self.t, dtype=torch.float32, device=device)
        out = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5).astype(np.float32)
        self.out = torch.tensor(out, device=device)[None, None]
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        self.contour = max(cs, key=len)[:, 0, :].astype(np.float32)[::3]
        self.mask = m
        self.low = cv2.resize(m.astype(np.float32), (self.W // LOW, self.H // LOW), interpolation=cv2.INTER_AREA) > 0.5

    def project_np(self, V):
        X = V @ self.R.T + self.t
        z = np.maximum(X[:, 2], 1e-6)
        return np.stack([self.f * X[:, 0] / z + self.cx, self.f * X[:, 1] / z + self.cy], -1)

    def project(self, V):
        import torch

        X = V @ self.Rt.T + self.tt
        z = X[:, 2].clamp(min=1e-3)
        return torch.stack([self.f * X[:, 0] / z + self.cx, self.f * X[:, 1] / z + self.cy], -1)


def _sample(img_t, uv, W, H):
    import torch

    g = torch.stack([2 * uv[:, 0] / (W - 1) - 1, 2 * uv[:, 1] / (H - 1) - 1], -1)[None, None]
    return torch.nn.functional.grid_sample(img_t, g, mode="bilinear", padding_mode="border", align_corners=True)[0, 0, 0]


def _laplacian(F: np.ndarray, n: int):
    from scipy.sparse import coo_matrix, diags

    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.unique(np.sort(e, 1), axis=0)
    A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    return (diags(1.0 / np.maximum(deg, 1)) @ A - diags(np.ones(n))).tocoo()


def refine_head(V_mm: np.ndarray, faces: np.ndarray, cams: list[dict], masks: dict, iters: int = 200,
                lam_lap: float = LAM_LAP, lam_mag: float = 0.01, w_cover: float = 1.0, device: str = "cpu"):
    """cams: _head_cams çıktısı (kafa çerçevesi mm). masks: görünüm adı → kişi olasılığı.
    → (D: köşe başına kaydırma mm ya da None, bilgi)."""
    import torch
    from scipy.spatial import cKDTree

    from .hair import vertex_normals
    from .silpose import _masks, _raster, silhouette_vertices

    V0 = np.asarray(V_mm, np.float64)
    F = np.asarray(faces, np.int64)
    n = len(V0)
    fm = _masks()
    free = np.ones(n, bool)
    for k in FROZEN:
        free[np.asarray(fm[k])] = False
    sel, ring = silhouette_vertices(V0 / 1000.0, fm)
    face_idx = np.asarray(fm["face"])
    Fh = F[sel[F].all(1)]
    N0 = vertex_normals(V0, F)
    views = [_View(c["slot"], masks[c["slot"]], c["R"], c["t"], c["fx"], c["cx"], c["cy"], device)
             for c in cams if c["slot"] in masks]
    if not views:
        return None, {"applied": False, "reason": "maske yok"}

    def head_iou_all(V):
        out = {}
        for v in views:
            uv = v.project_np(V) / LOW
            a = _raster(uv[Fh], v.H // LOW, v.W // LOW).astype(bool)
            y1 = _cut_row(uv, ring, face_idx, a, v.low)
            u = (a[:y1] | v.low[:y1]).sum()
            out[v.name] = float((a[:y1] & v.low[:y1]).sum() / u) if u else 0.0
        return out

    Vt0 = torch.tensor(V0, dtype=torch.float32, device=device)
    Nt = torch.tensor(N0, dtype=torch.float32, device=device)
    # sabit bölgeye halka uzaklığı → yumuşak ağırlık
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    ring_d = np.where(free, RAMP_RINGS, 0)
    front_set = ~free
    for r in range(1, RAMP_RINGS):
        nb = np.zeros(n, bool)
        nb[e[front_set[e[:, 0]], 1]] = True
        nb[e[front_set[e[:, 1]], 0]] = True
        new = nb & free & (ring_d == RAMP_RINGS)
        ring_d[new] = r
        front_set = front_set | new
    wgt = np.sin(0.5 * np.pi * ring_d / RAMP_RINGS) ** 2
    free_t = torch.tensor(free, device=device)
    w_t = torch.tensor(wgt, dtype=torch.float32, device=device)
    L = _laplacian(F, n)
    Lt = torch.sparse_coo_tensor(np.vstack([L.row, L.col]), L.data.astype(np.float32), (n, n), device=device)
    d = torch.zeros(n, device=device, requires_grad=True)

    def verts():
        dd = w_t * torch.where(free_t, d.clamp(-MAX_MM, MAX_MM), torch.zeros_like(d))
        return Vt0 + dd[:, None] * Nt, dd

    state = [None] * len(views)

    def update():
        """Her görünüm: kenar köşeleri, kafa bandındaki maske kenarı noktaları ve onlara en yakın kenar köşesi."""
        import cv2

        with torch.no_grad():
            Vn = verts()[0].cpu().numpy().astype(np.float64)
        for k, v in enumerate(views):
            uv = v.project_np(Vn)
            low = _raster(uv[Fh] / LOW, v.H // LOW, v.W // LOW)
            y1 = _cut_row(uv / LOW, ring, face_idx, low.astype(bool), v.low) * LOW
            cs, _ = cv2.findContours(low, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            if not cs:
                state[k] = None
                continue
            img = np.full(low.shape, 255, np.uint8)
            cv2.polylines(img, [max(cs, key=len)], True, 0, 1)
            dt = cv2.distanceTransform(img, cv2.DIST_L2, 3)
            q = np.clip(np.round(uv / LOW).astype(np.int64), 0, [low.shape[1] - 1, low.shape[0] - 1])
            rim = np.flatnonzero(sel & (dt[q[:, 1], q[:, 0]] <= 1.0) & (uv[:, 1] < y1))
            if len(rim) < 10:
                state[k] = None
                continue
            h_px = float(np.ptp(uv[sel, 1]))
            c = v.contour[v.contour[:, 1] < y1]
            dist, j = cKDTree(uv[rim]).query(c)
            keep = dist < TRUST * h_px
            mm_px = float(np.mean((Vn[rim] @ v.R.T + v.t)[:, 2])) / v.f      # px → mm (kenar derinliğinde)
            state[k] = (torch.as_tensor(rim, device=device), torch.as_tensor(c[keep], device=device),
                        torch.as_tensor(rim[j[keep]], device=device), mm_px)

    # mm cinsinden toplam (nokta sayısıyla büyür; Laplacian da toplam: ölçekler karşılaştırılabilir)
    hub = lambda r: torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=1.0, reduction="sum")  # noqa: E731
    iou_before = head_iou_all(V0)
    opt = torch.optim.Adam([d], lr=0.05)
    for it in range(iters):
        if it % RIM_EVERY == 0:
            update()
        opt.zero_grad()
        V, dd = verts()
        loss = 0.0
        nv = 0
        for k, v in enumerate(views):
            if state[k] is None:
                continue
            rim, c, near, mm_px = state[k]
            li = hub(_sample(v.out, v.project(V[rim]), v.W, v.H) * mm_px)
            lc = hub(torch.linalg.norm(v.project(V[near]) - c, dim=-1) * mm_px) if len(c) else 0.0
            loss = loss + li + w_cover * lc
            nv += 1
        if nv == 0:
            break
        loss = loss / nv + lam_lap * (torch.sparse.mm(Lt, dd[:, None]) ** 2).sum() + lam_mag * (dd ** 2).sum()
        loss.backward()
        if DEBUG and it % 50 == 0:
            print(f"[hr] it {it} kayıp {float(loss):.5f} |grad| {float(d.grad.abs().max()):.2e} d maks "
                  f"{float(d.abs().max()):.2f} görünüm {nv} kapsama noktası "
                  f"{[len(st[1]) for st in state if st is not None]}", flush=True)
        opt.step()

    from .tools import count_flipped

    with torch.no_grad():
        V, dd = verts()
    V1 = V.cpu().numpy().astype(np.float64)
    D = V1 - V0
    D[~free] = 0.0                                   # float32 yuvarlaması: sabit köşeler tam sabit
    V1 = V0 + D
    iou_after = head_iou_all(V1)
    flips = int(count_flipped(F, V0, V1))
    if DEBUG and flips:
        a0, a1, a2 = (V0[F[:, i]] for i in range(3))
        b0, b1, b2 = (V1[F[:, i]] for i in range(3))
        bad = np.flatnonzero((np.cross(a1 - a0, a2 - a0) * np.cross(b1 - b0, b2 - b0)).sum(1) <= 0)
        vb = np.unique(F[bad])
        print("[hr] ters üçgen bölgeleri", {k: int(np.isin(vb, np.asarray(fm[k])).sum()) for k in fm
                                          if np.isin(vb, np.asarray(fm[k])).any()}, "ağırlık", np.round(wgt[vb], 2)[:20])

    mb, ma = float(np.mean(list(iou_before.values()))), float(np.mean(list(iou_after.values())))
    info = {"iou_before": round(mb, 4), "iou_after": round(ma, 4), "flipped": flips,
            "max_mm": round(float(np.abs(dd.cpu().numpy()).max()), 2),
            "mean_mm": round(float(np.abs(dd.cpu().numpy()[free]).mean()), 2),
            "views": {k: [round(iou_before[k], 3), round(iou_after[k], 3)] for k in iou_before}}
    if flips or ma <= mb:
        info.update(applied=False, reason="ters üçgen" if flips else "IoU artmadı")
        return None, info
    info["applied"] = True
    return D, info

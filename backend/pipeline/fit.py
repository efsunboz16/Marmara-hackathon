"""Çok görünümlü FLAME fit, tam perspektif (ARCHITECTURE §5.3 aşama 3). Sahip: Efsun.

Modelden bağımsız yazıldı: `model_fn(beta, psi, jaw) -> (1, V, 3)` alan her şekil modeliyle çalışır
(FLAME, test için sentetik doğrusal model).

Sıra:
  A) Poz başlangıcı: ortalama şekil + cv2.solvePnPRansac, YALNIZ burundan bağımsız çıpalarla.
  B) 100 iterasyon: yalnız poz + odak, burun noktaları ağırlık 0.
  C) 200 iterasyon: poz + odak + şekil + ifade + çene, burun noktaları ×3.
Kayıp: Huber (piksel, yüz boyuna göre ölçekli) + β/ψ düzenlileştirme + odak önseli.

Kamera kuralı (OpenCV): x_cam = R·X + t; u = f·x/z + cx, v = f·y/z + cy (+y aşağı, +z ileri).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

F35_DEFAULT_MM = 26.0          # EXIF yoksa telefon ana kamerası önseli
DIAG_35MM = 43.2666            # 36×24 mm köşegeni


def focal_px_from_35mm(f35_mm: float, width: int, height: int) -> float:
    return f35_mm * float(np.hypot(width, height)) / DIAG_35MM


@dataclass
class Embedding:
    """Gözlenen 2B noktaların modeldeki karşılığı: yüz indeksi + barisentrik koordinat."""
    lmk_idx: np.ndarray      # (N,) kaynak nokta indeksi (ör. MediaPipe 0..477)
    face_idx: np.ndarray     # (N,) model üçgeni
    bary: np.ndarray         # (N, 3)

    def points(self, verts, faces):
        """verts (B, V, 3) torch, faces (F, 3) torch → (B, N, 3)."""
        import torch

        tri = faces[torch.as_tensor(self.face_idx, device=verts.device)]          # (N, 3)
        b = torch.as_tensor(self.bary, dtype=verts.dtype, device=verts.device)    # (N, 3)
        return (verts[:, tri] * b[None, :, :, None]).sum(2)


@dataclass
class View:
    name: str
    pts2d: np.ndarray        # (N, 2) piksel, Embedding sırasıyla
    weights: np.ndarray      # (N,) 0 = görünmez / kullanma
    width: int
    height: int
    f35_mm: float | None = None   # EXIF 35 mm eşdeğeri odak


@dataclass
class FitResult:
    beta: np.ndarray
    psi: np.ndarray
    jaw: np.ndarray
    rvecs: np.ndarray        # (n_views, 3)
    tvecs: np.ndarray        # (n_views, 3)
    focal_px: np.ndarray     # (n_views,)
    vertices: np.ndarray     # (V, 3) model birimi
    err_px: dict             # görünüm → ortalama izdüşüm hatası (px)
    err_px_nose: dict
    history: list = field(default_factory=list)


def _rodrigues(r):
    import torch

    theta = torch.linalg.norm(r + 1e-12, dim=-1, keepdim=True)
    k = r / theta
    K = torch.zeros(*r.shape[:-1], 3, 3, dtype=r.dtype, device=r.device)
    K[..., 0, 1], K[..., 0, 2] = -k[..., 2], k[..., 1]
    K[..., 1, 0], K[..., 1, 2] = k[..., 2], -k[..., 0]
    K[..., 2, 0], K[..., 2, 1] = -k[..., 1], k[..., 0]
    s, c = torch.sin(theta)[..., None], torch.cos(theta)[..., None]
    return torch.eye(3, dtype=r.dtype, device=r.device) + s * K + (1 - c) * (K @ K)


def _project(P, rvec, tvec, f, cx, cy):
    """P (N, 3) → (N, 2)."""
    X = P @ _rodrigues(rvec).T + tvec
    z = X[:, 2].clamp(min=1e-6)
    import torch

    return torch.stack([f * X[:, 0] / z + cx, f * X[:, 1] / z + cy], -1)


def init_pose_pnp(P3: np.ndarray, view: View, anchor_mask: np.ndarray, f_px: float):
    """Burundan bağımsız çıpalarla RANSAC PnP. → (rvec, tvec) veya hata."""
    import cv2

    m = anchor_mask & (view.weights > 0)
    if m.sum() < 6:
        raise ValueError(f"{view.name}: PnP için yeterli çıpa yok ({int(m.sum())})")
    K = np.array([[f_px, 0, view.width / 2], [0, f_px, view.height / 2], [0, 0, 1]], np.float64)
    ok, rvec, tvec, inl = cv2.solvePnPRansac(
        P3[m].astype(np.float64), view.pts2d[m].astype(np.float64), K, None,
        reprojectionError=max(4.0, 0.01 * max(view.width, view.height)), iterationsCount=200,
        flags=cv2.SOLVEPNP_EPNP,
    )
    if not ok:
        raise ValueError(f"{view.name}: PnP başarısız")
    idx = inl[:, 0] if inl is not None and len(inl) >= 6 else np.where(m)[0]
    _, rvec, tvec = cv2.solvePnP(P3[m][idx].astype(np.float64), view.pts2d[m][idx].astype(np.float64), K, None,
                                 rvec, tvec, useExtrinsicGuess=True, flags=cv2.SOLVEPNP_ITERATIVE)
    return rvec.ravel(), tvec.ravel()


def fit_multiview(
    model_fn: Callable,
    faces,                    # torch (F, 3)
    emb: Embedding,
    views: list[View],
    nose_mask: np.ndarray,    # (N,) bool: burun noktaları
    n_shape: int,
    n_expr: int = 0,
    use_jaw: bool = False,
    iters_pose: int = 100,
    iters_full: int = 200,
    nose_weight: float = 3.0,
    reg_beta: float = 1e-5,
    reg_psi: float = 1e-5,
    reg_focal: float = 1e-2,
    lr: float = 0.02,
    device: str = "cpu",
    on_iter: Callable[[str, int], None] | None = None,
    contour=None,             # pipeline.contour.Contour2D (ön görünüm çene/yanak çizgisi) veya None
    contour_cand: np.ndarray | None = None,   # kontur adayı köşeler
    w_contour: float = 0.5,
) -> FitResult:
    import torch

    nv = len(views)
    use_c = contour is not None and contour_cand is not None and len(contour_cand) > 0
    cand_t = torch.as_tensor(contour_cand, device=device) if use_c else None
    beta = torch.zeros(1, n_shape, device=device, requires_grad=True)
    psi = torch.zeros(1, max(n_expr, 0), device=device, requires_grad=True)
    jaw = torch.zeros(1, 3, device=device, requires_grad=True)

    def verts():
        return model_fn(beta, psi if n_expr else None, jaw if use_jaw else None)

    with torch.no_grad():
        P0 = emb.points(verts(), faces)[0].cpu().numpy()

    # --- A) PnP başlangıcı
    f0 = np.array([focal_px_from_35mm(v.f35_mm or F35_DEFAULT_MM, v.width, v.height) for v in views])
    anchors = ~nose_mask
    r0, t0 = zip(*(init_pose_pnp(P0, v, anchors, f) for v, f in zip(views, f0)))
    rvec = torch.tensor(np.array(r0), dtype=torch.float32, device=device, requires_grad=True)
    tvec = torch.tensor(np.array(t0), dtype=torch.float32, device=device, requires_grad=True)
    logf = torch.zeros(nv, device=device, requires_grad=True)     # f = f0 · exp(logf)
    f0_t = torch.tensor(f0, dtype=torch.float32, device=device)

    obs = [torch.tensor(v.pts2d, dtype=torch.float32, device=device) for v in views]
    w_base = [torch.tensor(v.weights, dtype=torch.float32, device=device) for v in views]
    nose_t = torch.tensor(nose_mask, device=device)
    # Ölçek: yüz kutusu köşegeni → Huber eşiği ve kayıp normalizasyonu
    scale = [float(np.linalg.norm(np.ptp(v.pts2d[v.weights > 0], axis=0))) or 1.0 for v in views]
    history = []

    def loss_fn(nose_w: float, with_contour: bool = False):
        V = verts()
        P = emb.points(V, faces)[0]
        total = 0.0
        for i, v in enumerate(views):
            uv = _project(P, rvec[i], tvec[i], f0_t[i] * torch.exp(logf[i]), v.width / 2, v.height / 2)
            w = w_base[i] * torch.where(nose_t, torch.as_tensor(nose_w, device=device), torch.ones((), device=device))
            r = torch.linalg.norm(uv - obs[i], dim=-1) / scale[i]
            hub = torch.nn.functional.huber_loss(r, torch.zeros_like(r), delta=0.01, reduction="none")
            total = total + (w * hub).sum() / w.sum().clamp(min=1e-6)
        total = total / nv
        total = total + reg_focal * (logf ** 2).mean()
        if with_contour and use_c:
            i, v = contour.view, views[contour.view]
            total = total + w_contour * contour.loss(V[0], cand_t, rvec[i], tvec[i], f0_t[i] * torch.exp(logf[i]),
                                                     v.width / 2, v.height / 2)
        return total

    # Parametre başına öğrenme hızı: birimler farklı (rad, m, log-odak, PCA katsayısı).
    LR = {"rvec": 3e-3, "tvec": 1.5e-3, "logf": 3e-3, "beta": 5e-2, "psi": 5e-2, "jaw": 3e-3}
    named = {"rvec": rvec, "tvec": tvec, "logf": logf, "beta": beta, "psi": psi, "jaw": jaw}

    def run(names, iters, nose_w, tag, reg=False):
        opt = torch.optim.Adam([{"params": [named[n]], "lr": LR[n] * lr / 0.02} for n in names])
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(iters, 1), eta_min=0.0)
        for it in range(iters):
            opt.zero_grad()
            loss = loss_fn(nose_w, with_contour=reg)             # kontur yalnız şekil aşamasında
            if reg:
                loss = loss + reg_beta * (beta ** 2).mean()
                if n_expr:
                    loss = loss + reg_psi * (psi ** 2).mean()
            loss.backward()
            opt.step()
            sched.step()
            if it % 20 == 0 or it == iters - 1:
                history.append((tag, it, float(loss.detach())))
                if on_iter:
                    on_iter(tag, it)

    # --- B) yalnız poz, burun 0
    run(["rvec", "tvec", "logf"], iters_pose, 0.0, "pose")
    # --- C) poz + şekil, burun ×3
    names = ["rvec", "tvec", "logf", "beta"] + (["psi"] if n_expr else []) + (["jaw"] if use_jaw else [])
    run(names, iters_full, nose_weight, "full", reg=True)

    with torch.no_grad():
        V = verts()
        P = emb.points(V, faces)[0]
        err, err_nose = {}, {}
        for i, v in enumerate(views):
            uv = _project(P, rvec[i], tvec[i], f0_t[i] * torch.exp(logf[i]), v.width / 2, v.height / 2)
            d = torch.linalg.norm(uv - obs[i], dim=-1).cpu().numpy()
            vis = v.weights > 0
            err[v.name] = float(d[vis].mean())
            nm = vis & nose_mask
            err_nose[v.name] = float(d[nm].mean()) if nm.any() else None
        return FitResult(
            beta=beta.detach().cpu().numpy()[0], psi=psi.detach().cpu().numpy()[0],
            jaw=jaw.detach().cpu().numpy()[0], rvecs=rvec.detach().cpu().numpy(),
            tvecs=tvec.detach().cpu().numpy(),
            focal_px=(f0_t * torch.exp(logf)).detach().cpu().numpy(),
            vertices=V[0].cpu().numpy(), err_px=err, err_px_nose=err_nose, history=history,
        )

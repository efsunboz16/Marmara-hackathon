"""fit.py sentetik testi: bilinen şekil + bilinen kameralar → izdüşüm → fit şekli geri bulmalı.
FLAME gerektirmez (mock elipsoid kafa + düzgün sentetik şekil tabanı)."""

import sys
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("cv2")

from pipeline.fit import Embedding, View, fit_multiview, focal_px_from_35mm  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "mock"))
import make_mock  # noqa: E402

W, H = 1536, 2048


def _rot_y(deg):
    a = np.radians(deg)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


FLIP = np.diag([1.0, -1.0, -1.0])  # model (+Y yukarı, +Z kameraya) → OpenCV (+Y aşağı, +Z ileri)


def synthetic_model(K=12, seed=0):
    rng = np.random.default_rng(seed)
    P = make_mock.build_topo() / 1000.0                      # m
    g2t, _, faces = make_mock.build_glb_grid()
    faces = g2t[faces]
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    c = P - np.array([0, 0.01, 0])
    n = c / np.linalg.norm(c, axis=1, keepdims=True)
    q = c / 0.1
    basis = []
    for _ in range(K):
        # Yalnız 2. ve 3. derece terimler: sabit/doğrusal terimler ölçek ve rijit poza eşdeğer olurdu.
        coef = rng.normal(size=9)
        x, y, z = q.T
        phi = coef @ np.stack([x * y, y * z, x * z, x * x - y * y, z * z - x * x, x * y * z, x ** 3, y ** 3, y * x * x])
        basis.append(n * (phi / np.abs(phi).max() * 0.004)[:, None])   # ±4 mm
    return P.astype(np.float32), faces, np.stack(basis, -1).astype(np.float32), n


def test_fit_recovers_synthetic_shape():
    P, faces, basis, normals = synthetic_model()
    tmpl = torch.tensor(P)
    B = torch.tensor(basis)
    faces_t = torch.tensor(faces)

    def model_fn(beta, psi=None, jaw=None):
        return (tmpl + torch.einsum("vck,bk->bvc", B, beta))

    rng = np.random.default_rng(1)
    front_faces = np.where(P[faces].mean(1)[:, 2] > 0.04)[0]
    fidx = rng.choice(front_faces, 160, replace=False)
    bary = rng.dirichlet([2, 2, 2], 160).astype(np.float32)
    emb = Embedding(lmk_idx=np.arange(160), face_idx=fidx, bary=bary)
    cent = P[faces[fidx]].mean(1)
    tip = P[np.argmax(P[:, 2])]
    nose = np.linalg.norm(cent - tip, axis=1) < 0.03

    beta_true = rng.normal(size=basis.shape[2]).astype(np.float32)
    with torch.no_grad():
        V_true = model_fn(torch.tensor(beta_true)[None])[0].numpy()
    X = (V_true[faces[fidx]] * bary[:, :, None]).sum(1)
    Nrm = (normals[faces[fidx]] * bary[:, :, None]).sum(1)

    f = focal_px_from_35mm(26, W, H)
    views = []
    for name, yaw in (("front", 0), ("right45", 45), ("left45", -45)):
        R = FLIP @ _rot_y(-yaw)
        t = np.array([0.0, 0.0, 0.42])
        Xc = X @ R.T + t
        uv = np.stack([f * Xc[:, 0] / Xc[:, 2] + W / 2, f * Xc[:, 1] / Xc[:, 2] + H / 2], -1)
        uv += rng.normal(scale=0.5, size=uv.shape)
        vis = (Nrm @ R.T)[:, 2] < -0.2           # kameraya bakan yüzey
        views.append(View(name, uv.astype(np.float32), vis.astype(np.float32), W, H, 26.0))

    res = fit_multiview(model_fn, faces_t, emb, views, nose, n_shape=basis.shape[2],
                        iters_pose=100, iters_full=300, lr=0.02)

    for name, e in res.err_px.items():
        assert e < 2.0, (name, e)
    front = P[:, 2] > 0.04                                     # görülen yüz bölgesi
    rmse_fit = _aligned_rmse_mm(res.vertices[front], V_true[front])
    rmse_mean = _aligned_rmse_mm(P[front], V_true[front])
    assert rmse_fit < 0.4 * rmse_mean, (rmse_fit, rmse_mean)


def _aligned_rmse_mm(A, B):
    """Rijit (dönme + öteleme) hizalamadan sonra RMSE; mutlak poz fit'in değil kameranın işi."""
    a, b = A - A.mean(0), B - B.mean(0)
    U, _, Vt = np.linalg.svd(a.T @ b)
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    return float(np.sqrt((((a @ U @ D @ Vt) - b) ** 2).sum(1).mean()) * 1000)

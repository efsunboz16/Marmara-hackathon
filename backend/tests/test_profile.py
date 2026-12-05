"""pipeline.profile: kontur çıkarımı ve profil kamerası başlangıcı (sentetik siluet)."""

import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("cv2")

from pipeline.profile import (  # noqa: E402
    ProfileView, _Sil, _base_rotation, _rot_z, chain_weights, front_edge, init_profile_pose, load_chain, rasterize,
)


def test_front_edge_subpixel():
    """Doğrusal yumuşak kenar: 0,5 geçişi piksel altı doğrulukla bulunur (iki yön)."""
    H, W, edge = 20, 60, 30.3
    x = np.arange(W)[None, :].repeat(H, 0).astype(np.float32)
    conf = np.clip(0.5 + 0.25 * (edge - x), 0, 1)                   # sol tarafı kişi, burun sağa
    pts = front_edge(conf, +1)
    assert np.allclose(pts[:, 0], edge, atol=1e-4)
    pts = front_edge(conf[:, ::-1].copy(), -1)                        # aynası: burun sola
    assert np.allclose(pts[:, 0], W - 1 - edge, atol=1e-4)


def test_init_profile_pose_recovers_camera():
    """FLAME ortalama kafasının bilinen kameradan siluetini çiz; başlangıç (derinlik %15 yanlış) zinciri
    gerçek izdüşüme ~1 px içinde oturtmalı."""
    import cv2
    import torch

    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict

    if not DEFAULT_PKL.exists():
        pytest.skip("FLAME yok")
    a = FlameArrays.from_dict(load_flame_dict())
    V, F = a.v_template.astype(np.float64), a.faces
    chain = load_chain(len(V))
    if chain is None:
        pytest.skip("profile_chain.json yok")
    W, H, f = 1152, 1536, 1300.0
    R = _rot_z(8) @ _base_rotation(+1)
    t = np.array([0.01, 0.03, 0.55])
    X = V @ R.T + t
    uv = np.stack([f * X[:, 0] / X[:, 2] + W / 2, f * X[:, 1] / X[:, 2] + H / 2], -1)
    mask = rasterize(uv[F], H, W)
    conf = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 1.0)
    pv = ProfileView("right90", conf, None, W, H)
    prn = V[chain[np.argmax(V[chain, 2])]]
    sil = _Sil(pv, "cpu", chain_weights(V[chain], prn))
    rvec, tvec, _, _ = init_profile_pose(V[chain], prn, sil, f, depth_m=0.55 * 1.15)
    from pipeline.fit import _project

    got = _project(torch.tensor(V[chain], dtype=torch.float32), rvec, tvec, f, W / 2, H / 2).numpy()
    err = np.linalg.norm(got - uv[chain], axis=1)
    assert err.mean() < 1.5, err.mean()


def test_rasterize_fills_overlapping_triangles():
    """Üst üste binen üçgenler delik açmaz (cv2.fillPoly çift-tek kuralı hatası)."""
    t = np.array([[[10, 10], [50, 10], [10, 50]], [[12, 12], [48, 12], [12, 48]]], float)
    m = rasterize(t, 64, 64)
    assert m[20, 20] == 1 and m[14, 14] == 1

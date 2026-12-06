"""texture.bake: gerçek yüz yok. Küre + sahte kamera + renk gradyanı görüntüsü."""

from types import SimpleNamespace

import numpy as np
import pytest

xatlas = pytest.importorskip("xatlas")
trimesh = pytest.importorskip("trimesh")

from texture.bake import bake_texture  # noqa: E402


def scene():
    sph = trimesh.creation.icosphere(subdivisions=4, radius=0.1)       # m, dışa bakan normaller
    V, F = np.asarray(sph.vertices), np.asarray(sph.faces)
    H, W = 600, 800
    yy, xx = np.mgrid[0:H, 0:W]
    img = np.stack([xx * 255 // W, yy * 255 // H, np.full_like(xx, 80)], -1).astype(np.uint8)
    # kamera kürenin önünde (+Z), OpenCV kuralı: kamera −Z'ye bakar → R = diag(1, −1, −1)
    rvec = np.array([np.pi, 0.0, 0.0])
    res = SimpleNamespace(vertices=V, rvecs=np.array([rvec]), tvecs=np.array([[0.0, 0.0, 0.5]]),
                          focal_px=np.array([1000.0]))
    return V, F, {"front": (img, None)}, res, img


def test_bake_outputs_consistent():
    V, F, images, res, img = scene()
    out = bake_texture(V * 1000, F, images, res, size=512)
    g2t, gf, uv = out["glb_to_topo"], out["glb_faces"], out["uv"]
    assert (g2t[gf] == F).all()                                  # üçgen sırası ve topo eşlemesi korunuyor
    assert uv.shape == (len(g2t), 2) and uv.min() >= 0 and uv.max() <= 1
    assert out["image"].size == (512, 512) and out["image"].format == "JPEG"


def test_bake_colors_match_projection():
    V, F, images, res, img = scene()
    out = bake_texture(V * 1000, F, images, res, size=512)
    tex = np.asarray(out["image"].convert("RGB"), np.float32)
    g2t, uv = out["glb_to_topo"], out["uv"]
    P = V[g2t]
    front = P[:, 2] > 0.07                                        # kameraya dönük kapak
    # beklenen renk: köşenin görüntüdeki izdüşümü (R = diag(1, −1, −1), t = (0, 0, 0.5))
    x, y, z = P[:, 0], -P[:, 1], -P[:, 2] + 0.5
    u = 1000 * x / z + 400
    v = 1000 * y / z + 300
    exp = img[v[front].astype(int), u[front].astype(int)].astype(np.float32)
    got = tex[((1 - uv[front, 1]) * 512).astype(int).clip(0, 511), (uv[front, 0] * 512).astype(int).clip(0, 511)]
    assert np.abs(got - exp).mean() < 12                         # JPEG + texel yuvarlaması payı


def test_vertex_fill_harmonic_and_blind_parts():
    from texture.bake import _vertex_fill

    sph = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    V, F = np.asarray(sph.vertices), np.asarray(sph.faces)
    other = F + len(V)                                            # görülmeyen ayrık ikinci küre
    F2, n = np.vstack([F, other]), 2 * len(V)
    # her üçgenin ağırlık merkezinde bir "texel"; üst yarı kırmızı görülmüş, alt yarı hiç görülmemiş
    t = np.arange(len(F))
    bary = np.full((len(F), 3), 1 / 3)
    cz = V[F].mean(1)[:, 2]
    color = np.where(cz[:, None] > 0.3, [[200.0, 50, 50]], [[0.0, 0, 0]])
    conf = (cz > 0.3).astype(np.float64)
    vc = _vertex_fill(F2, n, t, bary, color, conf)
    assert np.isfinite(vc).all()
    assert np.allclose(vc[: len(V)][V[:, 2] < -0.5], [200, 50, 50], atol=1)   # tek renk sınır → aynı renk
    assert np.allclose(vc[len(V):], np.median(vc[: len(V)][V[:, 2] > 0.5], 0), atol=1)  # ayrık parça: medyan


def test_single_view_keeps_best_view_in_region():
    """Kulak gibi bölge tek görünümden: en iyi gören (çarpansız) kalır, ötekiler bölgede kısılır, dışarıda aynen."""
    from texture.bake import _single_view

    region = np.array([1.0, 1.0, 0.5, 0.0], np.float32)          # çekirdek, çekirdek, geçiş, dışarı
    a = np.array([0.4, 0.4, 0.4, 0.4], np.float32)                # 45°: çarpan 1
    b = np.array([0.3, 0.3, 0.3, 0.3], np.float32)                # 90°: çarpan 0,5 → çarpansız 0,6, kulağı daha dik görür
    ws = [a, b]
    assert _single_view(ws, region, [1.0, 0.5]) == 1
    assert np.allclose(ws[1], [0.3, 0.3, 0.3, 0.3])                # seçilen değişmez
    assert np.allclose(ws[0], [0.0, 0.0, 0.2, 0.4])                # çekirdekte 0, geçişte yarı, dışarıda aynen


def test_single_view_none_when_unseen():
    from texture.bake import _single_view

    ws = [np.zeros(3, np.float32), np.zeros(3, np.float32)]
    assert _single_view(ws, np.array([1.0, 1.0, 0.0], np.float32), [1.0, 1.0]) is None
    assert _single_view(ws, np.zeros(3, np.float32), [1.0, 1.0]) is None

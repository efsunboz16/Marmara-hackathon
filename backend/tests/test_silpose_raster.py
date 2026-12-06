"""pipeline.silpose._raster: üçgen birleşimi, üçgen başına fillConvexPoly ile aynı (sentetik, yüz yok)."""

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from pipeline.silpose import _raster  # noqa: E402


def _reference(tri_uv, H, W):
    m = np.zeros((H, W), np.uint8)
    for t in np.round(tri_uv * 8).astype(np.int32):
        cv2.fillConvexPoly(m, t, 1, lineType=cv2.LINE_8, shift=3)
    return m


def _interior_lost(a, b):
    """Referansta dolu olup yeni maskede boş kalan, dış kenarda olmayan piksel sayısı."""
    inner = cv2.erode(b, np.ones((3, 3), np.uint8)) == 1
    return int((inner & (a == 0)).sum())


def _grid_mesh(rng):
    """Bükülmüş, kenara (boyun gibi) değen bağlı bir üçgen ağı; gerçek kafa ağının izdüşümüne benzer."""
    u, v = np.meshgrid(np.linspace(0, 1, 30), np.linspace(0, 1, 40))
    x = 20 + 90 * u + 8 * np.sin(3 * v) + rng.normal(0, 0.3, u.shape)
    y = 15 + 145 * v + 5 * np.sin(4 * u) + rng.normal(0, 0.3, u.shape)
    P = np.stack([x, y], -1)
    a, b, c, d = P[:-1, :-1], P[:-1, 1:], P[1:, :-1], P[1:, 1:]
    return np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 2), np.stack([b, d, c], 2).reshape(-1, 3, 2)])


def test_raster_matches_per_triangle_fill_on_mesh():
    tri = _grid_mesh(np.random.default_rng(0))
    a, b = _raster(tri, 160, 130), _reference(tri, 160, 130)
    assert a.dtype == np.uint8 and a.shape == (160, 130)
    assert _interior_lost(a, b) == 0                 # iç piksel kaybolmaz; fark yalnız dış kenarda ±1 px
    assert (a != b).sum() <= 0.005 * b.sum()


def test_raster_never_loses_pixels_on_scattered_triangles():
    rng = np.random.default_rng(1)
    tri = rng.uniform([5, 5], [120, 150], (300, 1, 2)) + rng.normal(0, 5, (300, 3, 2))
    a, b = _raster(tri, 160, 130), _reference(tri, 160, 130)
    assert _interior_lost(a, b) == 0                 # kapalı boşluklar dolabilir ama iç piksel kaybolmaz


def test_raster_empty():
    assert _raster(np.zeros((0, 3, 2)), 5, 7).sum() == 0

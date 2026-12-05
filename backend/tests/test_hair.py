"""pipeline.hair: sentetik saç (FLAME ortalama kafa + bilinen kalınlıkta saç kabuğu, bilinen kameralar).

Gerçek kafa = şablon + saç bölgesinde ~15 mm kabuk. Kişi maskeleri gerçek kafadan üretilir; saç kabuğu şablondan
başlayıp kalınlığı bulmalı, yüz köşelerine dokunmamalı, ters üçgen açmamalı. Kel kafada kabuk eklememeli.
"""

from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from pipeline.hair import FLAME_MASKS, HairView, _fill, hair_region, hair_shell, vertex_normals  # noqa: E402
from pipeline.profile import _base_rotation, rasterize  # noqa: E402

W, H, F_PX = 1152, 1536, 1300.0


def _setup():
    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict

    if not DEFAULT_PKL.exists() or not Path(FLAME_MASKS).exists():
        pytest.skip("FLAME / FLAME_masks yok")
    a = FlameArrays.from_dict(load_flame_dict())
    return a.v_template.astype(np.float64) * 1000.0, np.asarray(a.faces, np.int64)


def _views(V_true, F):
    t = np.array([0.0, 20.0, 600.0])
    cams = [("front", np.diag([1.0, -1.0, -1.0]))]
    cams += [(n, _base_rotation(s)) for n, s in (("right90", +1), ("left90", -1))]
    out = []
    for name, R in cams:
        X = V_true @ R.T + t
        uv = np.stack([F_PX * X[:, 0] / X[:, 2] + W / 2, F_PX * X[:, 1] / X[:, 2] + H / 2], -1)
        mask = cv2.GaussianBlur(rasterize(uv[F], H, W).astype(np.float32), (5, 5), 1.0)
        out.append(HairView(name, mask, R, t, F_PX, W / 2, H / 2))
    return out


def _hairy(V, F, mm=15.0):
    sel = hair_region(V)
    h = np.flatnonzero(sel)
    x = _fill(F, len(V), sel, h, np.full(len(h), mm))
    return V + x[:, None] * vertex_normals(V, F), sel, x


def test_hair_shell_recovers_thickness_and_keeps_face():
    from pipeline.tools import count_flipped

    V, F = _setup()
    V_true, sel, x_true = _hairy(V, F)
    D, info = hair_shell(V, F, _views(V_true, F))
    assert D is not None and info["applied"], info
    thick = np.linalg.norm(D, axis=1)
    assert np.all(thick[~sel] == 0)                                    # yüz, burun, kulak, boyun oynamaz
    top = sel & (x_true > 10)
    err = np.abs(thick[top] - x_true[top])
    assert np.median(err) < 4.0, np.median(err)                         # ~15 mm saçta medyan hata < 4 mm
    assert count_flipped(F, V, V + D) == 0


def test_bald_head_gets_no_shell():
    V, F = _setup()
    D, info = hair_shell(V, F, _views(V, F))
    assert D is None or np.linalg.norm(D, axis=1).max() < 3.0, info

"""pipeline.headrefine (görev 5): sentetik kafa. Gerçek kafa = şablon + serbest bölgede 4 mm; maskeler gerçek kafadan.
İnceltme kafa IoU'sunu artırmalı, ters üçgen açmamalı, burun/göz/dudak sabit kalmalı."""

from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

W, H, F_PX = 1152, 1536, 1300.0


def test_head_refine_grows_toward_masks():
    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict
    from pipeline.hair import FLAME_MASKS, vertex_normals
    from pipeline.headrefine import FROZEN, refine_head
    from pipeline.profile import _base_rotation, rasterize
    from pipeline.silpose import _masks

    if not DEFAULT_PKL.exists() or not Path(FLAME_MASKS).exists():
        pytest.skip("FLAME / FLAME_masks yok")
    a = FlameArrays.from_dict(load_flame_dict())
    V = a.v_template.astype(np.float64) * 1000.0
    F = np.asarray(a.faces, np.int64)
    fm = _masks()
    free = np.ones(len(V), bool)
    for k in FROZEN:
        free[np.asarray(fm[k])] = False
    V_true = V + 4.0 * free[:, None] * vertex_normals(V, F)
    t = np.array([0.0, 20.0, 600.0])
    cams, masks = [], {}
    rots = [("front", np.diag([1.0, -1.0, -1.0])), ("right90", _base_rotation(+1)), ("left90", _base_rotation(-1)),
            ("back", np.diag([-1.0, -1.0, 1.0]))]
    for name, R in rots:
        X = V_true @ R.T + t
        uv = np.stack([F_PX * X[:, 0] / X[:, 2] + W / 2, F_PX * X[:, 1] / X[:, 2] + H / 2], -1)
        masks[name] = cv2.GaussianBlur(rasterize(uv[F], H, W).astype(np.float32), (5, 5), 1.0)
        cams.append({"slot": name, "R": R, "t": t, "fx": F_PX, "cx": W / 2, "cy": H / 2})
    D, info = refine_head(V, F, cams, masks, iters=150)
    assert D is not None and info["applied"], info
    assert info["iou_after"] > info["iou_before"] + 0.01, info
    assert info["flipped"] == 0
    for k in ("nose", "eye_region", "lips"):
        assert np.abs(D[np.asarray(fm[k])]).max() < 1e-6

"""pipeline.silpose: bilinen açıdan çizilmiş FLAME silueti → poz, kaba önselden (WHENet yerine ±10° kaydırılmış)."""

from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from pipeline.silpose import FLAME_MASKS, find_pose, hypothesis_rotation, rotation_angle_deg  # noqa: E402

W, H, F_PX, DEPTH = 1152, 1536, 1300.0, 0.6


def _flame():
    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict

    if not DEFAULT_PKL.exists() or not Path(FLAME_MASKS).exists():
        pytest.skip("FLAME / FLAME_masks yok")
    a = FlameArrays.from_dict(load_flame_dict())
    return a.v_template.astype(np.float64), np.asarray(a.faces, np.int64)


def _mask(V, F, R, t):
    from pipeline.silpose import _raster

    X = V @ R.T + t
    uv = np.stack([F_PX * X[:, 0] / X[:, 2] + W / 2, F_PX * X[:, 1] / X[:, 2] + H / 2], -1)
    return cv2.GaussianBlur(_raster(uv[F], H, W).astype(np.float32), (5, 5), 1.0)


@pytest.mark.parametrize("yaw,elev", [(150.0, 10.0), (-120.0, -15.0), (180.0, 30.0)])
def test_pose_from_silhouette_with_rough_prior(yaw, elev):
    V, F = _flame()
    R = hypothesis_rotation(yaw, elev)
    c = V.mean(0)
    t = np.array([0.0, 0.02, DEPTH]) - R @ c
    p = find_pose(V, F, _mask(V, F, R, t), F_PX, DEPTH * 1.1, prior=(yaw + 10.0, 0.0, 10.0, 20.0))
    assert rotation_angle_deg(R, cv2.Rodrigues(p.rvec)[0]) < 8.0, (p.yaw_deg, p.elev_deg)
    cam_err = np.linalg.norm(-cv2.Rodrigues(p.rvec)[0].T @ p.tvec - (-R.T @ t))
    assert cam_err < 0.05, cam_err                                    # kamera konumu < 5 cm
    assert p.iou > 0.9

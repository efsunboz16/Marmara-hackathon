"""pipeline.nose_refine: sentetik veride burun inceltme (FLAME ortalama kafası, bilinen kameralar).

Gerçek burun = şablon burnu + 1,2 mm öne (kenarda sıfıra inen). Profil siluetleri ve ön görünüm noktaları
gerçek burundan üretilir; inceltme şablondan başlayıp gerçeğe yaklaşmalı. Doğru kafada burnu bozmamalı.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("torch")
cv2 = pytest.importorskip("cv2")

from pipeline.fit import View  # noqa: E402
from pipeline.nose_refine import nose_region, nose_window, refine_nose  # noqa: E402
from pipeline.profile import ProfileView, _base_rotation, load_chain, rasterize  # noqa: E402

ASSETS = Path(__file__).resolve().parents[1] / "pipeline" / "assets"
W, H, F_PX = 1152, 1536, 1300.0


def _setup():
    from pipeline.flame import DEFAULT_PKL, FlameArrays, load_flame_dict
    from pipeline.landmarks import MP_EMBEDDING, load_mp_embedding
    from pipeline.tools import flame_mirror

    if not DEFAULT_PKL.exists() or not Path(MP_EMBEDDING).exists():
        pytest.skip("FLAME / MediaPipe eşlemesi yok")
    a = FlameArrays.from_dict(load_flame_dict())
    V, F = a.v_template.astype(np.float64), np.asarray(a.faces)
    chain = load_chain(len(V))
    L = json.loads((ASSETS / "landmarks.json").read_text(encoding="utf-8"))
    return V, F, chain, L, load_mp_embedding(), flame_mirror(len(V))


def _cam(R, t):
    rvec, _ = cv2.Rodrigues(np.asarray(R, np.float64))
    return rvec.ravel(), np.asarray(t, np.float64)


def _project(X, R, t):
    Y = X @ np.asarray(R).T + t
    return np.stack([F_PX * Y[:, 0] / Y[:, 2] + W / 2, F_PX * Y[:, 1] / Y[:, 2] + H / 2], -1)


def _observations(V_true, F, emb):
    import torch

    t = np.array([0.0, 0.02, 0.55])
    profs, cams = [], []
    for name, side in (("right90", +1), ("left90", -1)):
        R = _base_rotation(side)
        mask = rasterize(_project(V_true, R, t)[F], H, W)
        conf = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 1.0)
        profs.append(ProfileView(name, conf, None, W, H))
        rvec, tvec = _cam(R, t)
        cams.append({"name": name, "rvec": rvec, "tvec": tvec, "focal_px": F_PX, "width": W, "height": H})
    Rf = np.diag([1.0, -1.0, -1.0])                                   # ön: kafa +Z kameraya bakar
    P = emb.points(torch.tensor(V_true[None], dtype=torch.float32), torch.as_tensor(F))[0].numpy()
    pts = _project(P, Rf, t)
    rvec, tvec = _cam(Rf, t)
    views = [View("front", pts, np.ones(len(pts)), W, H)]
    res = SimpleNamespace(rvecs=rvec[None], tvecs=tvec[None], focal_px=np.array([F_PX]))
    return views, res, SimpleNamespace(cams=cams), profs


def _bumped(V, F, L, mm=1.2):
    idx, w = nose_region(V * 1000.0, F, L)
    V_true = V.copy()
    V_true[idx, 2] += w * mm / 1000.0
    return V_true, idx


def _nose_mask(V, emb, F, L):
    import torch

    P = emb.points(torch.tensor(V[None], dtype=torch.float32), torch.as_tensor(F))[0].numpy()
    return np.linalg.norm(P - V[L["pronasale"]], axis=1) < 0.03


def test_nose_region_symmetric_and_local():
    V, F, chain, L, _, mirror = _setup()
    idx, w = nose_region(V * 1000.0, F, L)
    assert 80 < len(idx) < 400
    assert np.all((w > 0) & (w <= 1))
    assert w[list(idx).index(L["pronasale"])] > 0.99
    region = set(idx.tolist())
    assert np.mean([mirror[i] in region for i in idx]) > 0.95            # ayna eşi de bölgede
    assert L["glabella"] not in region                                   # alın dışarıda
    win = nose_window(V, chain, L)
    assert 5 < len(win) < len(chain)


def test_refine_moves_toward_true_nose():
    V, F, chain, L, emb, mirror = _setup()
    V_true, idx = _bumped(V, F, L)
    views, res, prof, pvs = _observations(V_true, F, emb)
    r = refine_nose(V, F, emb, views, _nose_mask(V, emb, F, L), res, prof, pvs, chain, L, mirror)
    assert r.accepted, r.reason
    assert r.flipped == 0
    for name, (before, after) in r.nose_err_mm.items():
        assert after < 0.7 * before, (name, before, after)
    err0 = np.linalg.norm(V[idx] - V_true[idx], axis=1).mean()
    err1 = np.linalg.norm(r.vertices[idx] - V_true[idx], axis=1).mean()
    assert err1 < 0.7 * err0, (err0, err1)


def test_refine_keeps_correct_nose():
    """Kafa zaten doğruysa inceltme burnu bozmaz (uydurma yok). Sentetik maskenin piksel kenarı gürültüsü
    (~0,42 mm/px) kadar oynayabilir: en çok ~1,5 px, ortalama çok daha az."""
    V, F, chain, L, emb, mirror = _setup()
    views, res, prof, pvs = _observations(V, F, emb)
    r = refine_nose(V, F, emb, views, _nose_mask(V, emb, F, L), res, prof, pvs, chain, L, mirror)
    idx, _ = nose_region(V * 1000.0, F, L)
    mean_mm = np.linalg.norm(r.vertices[idx] - V[idx], axis=1).mean() * 1000.0
    assert r.flipped == 0
    assert r.max_disp_mm < 0.6, r.max_disp_mm
    assert mean_mm < 0.2, mean_mm

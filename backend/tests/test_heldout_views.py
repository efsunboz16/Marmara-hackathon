"""pipeline.heldout_views: saklı görünüm raporu (görev 9). Model gerektirmeyen parçalar."""

from pathlib import Path

import numpy as np

import pipeline.heldout_views as HV
from pipeline.views import Photo


def _photo(name, hint=None, kind="face", used=True):
    p = Photo(name, Path(f"{name}.jpeg"), np.zeros((4, 4, 3), np.uint8), None, kind, 0.0, 0.0, "mediapipe", hint)
    p.info["used"] = used
    return p


def test_too_few_photos_gives_empty_report(tmp_path):
    assert HV.heldout_report([_photo("front", "front"), _photo("p01"), _photo("p02")], tmp_path) == []


def test_each_used_photo_held_out_once(tmp_path, monkeypatch):
    photos = [_photo("front", "front"), _photo("right45", "right45"), _photo("p01"), _photo("p02", kind="silhouette"),
              _photo("p03", used=False)]
    seen = []

    def fake_capture(inputs, out, options):
        seen.append(inputs)
        return np.zeros((3, 3)), np.zeros((1, 3), np.int64), {"level": "refined"}

    def fake_eval(V, F, path):
        if path.stem == "p02":
            raise RuntimeError("poz yok")
        return {"file": path.name, "sil_iou": 0.9, "lmk_err_px": 3.0, "lmk_err_pct": 0.2}

    monkeypatch.setattr(HV, "_capture_model", fake_capture)
    monkeypatch.setattr(HV, "evaluate_view", fake_eval)
    rows = HV.heldout_report(photos, tmp_path)
    assert [r["view"] for r in rows] == ["front", "right45", "p01", "p02"]       # kullanılmayan p03 ölçülmez
    # saklanan fotoğraf girdide yok, yuva ipuçları korunuyor
    assert "front" not in seen[0] and seen[1]["front"] == Path("front.jpeg")
    assert Path("p01.jpeg") not in seen[2]["photos"] and Path("p03.jpeg") in seen[2]["photos"]
    assert "error" in rows[3] and rows[0]["n_fit"] == 4
    s = HV.heldout_summary(rows)
    assert s == {"views": 4, "sil_iou_mean": 0.9, "sil_iou_min": 0.9, "lmk_err_px_mean": 3.0, "lmk_err_pct_mean": 0.2}

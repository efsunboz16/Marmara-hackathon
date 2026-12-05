"""Saklı görünüm testi, N fotoğraf (görev 9: "gerçeğe en yakın" kanıtı). Sahip: Efsun.

Her saklı fotoğraf için kafa onsuz kurulur, sonra o fotoğrafta ölçülür (fit onu hiç görmedi):
  - yüz bulunan fotoğraf: modelin yüz noktaları PnP ile oturtulur → nokta hatası (px, görüntü köşegeninin %'si)
  - her fotoğraf: kafa silueti IoU'su (boyun kesiğinin üstü), poz siluetle (WHENet/MediaPipe önseliyle) bulunur

    python -m pipeline.heldout_views --photos <klasör> --out <repo DIŞI> [--base on,sag45,sol30,sag90,sol90]

--base verilirse ayrıca "yalnız bu fotoğraflarla kurulan kafa" da aynı saklı fotoğraflarda ölçülür (ablasyon:
fotoğraf sayısı arttıkça saklı hata düşüyor mu).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def _capture_model(photos: list[Path], out: Path, options: dict):
    """run_real'i çalıştırır, yazılan GLB'nin köşelerini (kafa çerçevesi mm, saç dahil) yakalar."""
    from . import real as R

    cap = {}
    orig = R.write_glb

    def spy(path, V_mm, faces, *a, **k):
        cap["V"], cap["F"] = np.asarray(V_mm, np.float64).copy(), np.asarray(faces, np.int64)
        return orig(path, V_mm, faces, *a, **k)

    R.write_glb = spy
    try:
        res = R.run_real({"photos": photos}, out, options, lambda *a: None)
    finally:
        R.write_glb = orig
    return cap["V"], cap["F"], res


def evaluate_view(V_mm: np.ndarray, F: np.ndarray, path: Path) -> dict:
    """Sabit modeli (kafa çerçevesi mm) bir fotoğrafta ölç."""
    from .fit import F35_DEFAULT_MM, View, focal_px_from_35mm, init_pose_pnp
    from .landmarks import load_image, view_weights
    from .real import _headpose, _models, _segmenter
    from .silpose import find_pose

    flame, emb, lmk = _models()
    img, f35 = load_image(path)
    H, W = img.shape[:2]
    f = focal_px_from_35mm(f35 or F35_DEFAULT_MM, W, H)
    mask = _segmenter().person_mask(img)
    det = lmk.detect(img)
    V = V_mm / 1000.0
    out = {"file": path.name}
    yaw = None
    if det is not None and abs(det.yaw_deg) <= 50:
        import torch

        idx = emb.lmk_idx
        P = emb.points(torch.tensor(V[None], dtype=torch.float32), torch.as_tensor(F))[0].numpy()
        w = view_weights(det)[idx]
        v = View(path.stem, det.pts2d[idx], w, W, H, f35)
        try:
            import cv2

            rv, tv = init_pose_pnp(P.astype(np.float64), v, np.ones(len(P), bool), f)
            K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
            uv, _ = cv2.projectPoints(P.astype(np.float64), rv, tv, K, None)
            d = np.linalg.norm(uv[:, 0] - v.pts2d, axis=1)[w > 0]
            out["lmk_err_px"] = round(float(d.mean()), 2)
            out["lmk_err_pct"] = round(float(100 * d.mean() / np.hypot(W, H)), 3)
        except Exception as exc:  # noqa: BLE001
            out["lmk_err_px"] = f"{type(exc).__name__}"
        yaw = det.yaw_deg
    if yaw is None:
        hp = _headpose()
        yaw = hp.estimate(img, mask)[0] if hp is not None else None
    sp = find_pose(V, F, mask, f, None, prior=(yaw, 0.0, 10.0, 12.0) if yaw is not None else None)
    out.update(sil_iou=sp.iou, edge_err_px=sp.err_px, pose_yaw=sp.yaw_deg)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--photos", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--base", default=None, help="virgüllü dosya adı kökleri (ablasyon tabanı)")
    ap.add_argument("--only", default=None, help="yalnız bu saklı fotoğraflar (virgüllü kökler)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    photos = sorted(a.photos.glob("*.jp*g"))
    stem = {p.stem.split("_", 1)[-1]: p for p in photos}
    held = [stem[k] for k in a.only.split(",")] if a.only else photos
    rows = []
    base_model = None
    if a.base:
        base = [stem[k] for k in a.base.split(",")]
        base_model = _capture_model(base, a.out / "base", {})[:2]
    for p in held:
        rest = [q for q in photos if q != p]
        V, F, res = _capture_model(rest, a.out / f"wo_{p.stem}", {})
        r = {"held": p.name, "level": res["level"], "n_fit": len(rest), "all_but_one": evaluate_view(V, F, p)}
        if base_model is not None and p not in base:
            r["base"] = evaluate_view(*base_model, p)
        rows.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
    (a.out / "heldout_views.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

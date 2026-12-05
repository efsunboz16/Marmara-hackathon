"""Saklı görünüm testi, N fotoğraf (görev 9: "gerçeğe en yakın" kanıtı). Sahip: Efsun.

Her saklı fotoğraf için kafa onsuz kurulur, sonra o fotoğrafta ölçülür (fit onu hiç görmedi):
  - yüz bulunan fotoğraf: modelin yüz noktaları PnP ile oturtulur → nokta hatası (px, görüntü köşegeninin %'si)
  - her fotoğraf: kafa silueti IoU'su (çene ucunun üstü; boyun/yaka modelde yok). Poz yüz noktalarının PnP pozundan
    (±5°) ya da yüzsüzde WHENet önseliyle siluetten bulunur. sil_iou_neck: boyun kesiğine kadar (eski ölçü)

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


def _capture_model(photos, out: Path, options: dict):
    """run_real'i dokusuz çalıştırır → (köşeler: kafa çerçevesi mm, saç dahil; üçgenler; sonuç).
    photos: [Path] ya da hazır inputs sözlüğü (yuva ipuçlarıyla)."""
    from . import real as R

    inputs = photos if isinstance(photos, dict) else {"photos": list(photos)}
    res = R.run_real(inputs, out, {**options, "heldout": False, "_return_mesh": True}, lambda *a: None)
    V, F = res.pop("mesh")
    return np.asarray(V, np.float64), np.asarray(F, np.int64), res


def heldout_report(photos: list, out_tmp: Path, options: dict | None = None, on_progress=None,
                   max_views: int = 12) -> list[dict]:
    """Hattın kullandığı her fotoğraf için kafa onsuz kurulur ve o fotoğrafta ölçülür (görev 9, report.heldout).

    photos: views.Photo listesi (path, hint, name, kind). Fotoğraf 4'ten azsa boş liste (3 fotoğrafın birini
    çıkarmak modeli ölçülecek kadar kurmaz). Her satır: {view, file, kind, n_fit, level, sil_iou, edge_err_px,
    lmk_err_px?, lmk_err_pct?} ya da {view, file, error}."""
    import shutil

    usable = [p for p in photos if p.path is not None and p.info.get("used", True)]
    if len(usable) < 4:
        return []
    rows = []
    for k, p in enumerate(usable[:max_views]):
        rest = [q for q in photos if q is not p and q.path is not None]
        inputs = {"photos": [q.path for q in rest if not q.hint]}
        inputs.update({q.hint: q.path for q in rest if q.hint})
        d = out_tmp / f"wo_{k:02d}"
        row = {"view": p.name, "file": p.path.name, "kind": p.kind, "n_fit": len(rest)}
        try:
            V, F, res = _capture_model(inputs, d, options or {})
            row["level"] = res["level"]
            row.update({kk: v for kk, v in evaluate_view(V, F, p.path).items() if kk != "file"})
        except Exception as exc:  # noqa: BLE001 — tek görünümün ölçümü düşerse ötekiler sürer
            row["error"] = f"{type(exc).__name__}: {exc}"[:200]
        finally:
            shutil.rmtree(d, ignore_errors=True)
        rows.append(row)
        if on_progress:
            on_progress((k + 1) / min(len(usable), max_views))
    return rows


def heldout_summary(rows: list[dict]) -> dict | None:
    iou = [r["sil_iou"] for r in rows if isinstance(r.get("sil_iou"), (int, float))]
    lm = [r["lmk_err_px"] for r in rows if isinstance(r.get("lmk_err_px"), (int, float))]
    lp = [r["lmk_err_pct"] for r in rows if isinstance(r.get("lmk_err_pct"), (int, float))]
    if not iou and not lm:
        return None
    return {"views": len(rows), "sil_iou_mean": round(float(np.mean(iou)), 3) if iou else None,
            "sil_iou_min": round(float(np.min(iou)), 3) if iou else None,
            "lmk_err_px_mean": round(float(np.mean(lm)), 2) if lm else None,
            "lmk_err_pct_mean": round(float(np.mean(lp)), 3) if lp else None}


SHOULDER_K = 1.15


def head_iou(V: np.ndarray, F: np.ndarray, sp, mask: np.ndarray) -> float:
    """Kafa silueti IoU'su: çene ucunun ve omuz/yaka çizgisinin üstü (boyun, omuz ve yaka modelde yok; Talha ön
    fotoğrafında çene hizasında omuz görünüyor, alt bantta maskenin %36'sı modelin dışındaydı)."""
    import cv2

    from .silpose import LOW, _masks, _project_np, _raster, _Target, silhouette_vertices

    m = _masks()
    sel, ring = silhouette_vertices(V, m)
    Fh = F[sel[F].all(1)]
    tg = _Target(mask, "cpu")
    R = cv2.Rodrigues(np.asarray(sp.rvec, np.float64).reshape(3, 1))[0]
    uv = _project_np(V, R, np.asarray(sp.tvec, np.float64).ravel(), sp.focal_px, tg.W / 2, tg.H / 2) / LOW
    face = np.asarray(m["face"])
    y1 = int(np.clip(min(uv[ring, 1].min(), uv[face, 1].max()), 1, tg.H // LOW))
    a_full = _raster(uv[Fh], tg.H // LOW, tg.W // LOW).astype(bool)
    # omuz/yaka çizgisi: maske genişliği baştaki en geniş yerin SHOULDER_K katını aşınca (Talha ön: çene hizasında
    # maske 330 px, kafa 250 px)
    wb = tg.low.sum(1).astype(np.float64)
    rows = np.flatnonzero(a_full.any(1))
    if len(rows):
        top = rows[0]
        mid = int(top + 0.6 * (y1 - top))
        head_w = wb[top:max(mid, top + 1)].max()
        over = np.flatnonzero(wb[mid:y1] > SHOULDER_K * head_w)
        if len(over):
            y1 = mid + int(over[0])
    a = a_full[:y1]
    b = tg.low[:y1]
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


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
    prior = None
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
            # siluet pozu yüz noktalarının pozundan başlar (önselsiz aramada ön fotoğraf 26° kayabiliyordu)
            from .silpose import head_vertices, view_angles

            Rm = cv2.Rodrigues(rv)[0]
            py, pe = view_angles(Rm, np.asarray(tv, np.float64).ravel(), V[head_vertices(V)].mean(0))
            prior = (py, pe, 5.0, 5.0)
        except Exception as exc:  # noqa: BLE001
            out["lmk_err_px"] = f"{type(exc).__name__}"
        yaw = det.yaw_deg
    if yaw is None:
        hp = _headpose()
        yaw = hp.estimate(img, mask)[0] if hp is not None else None
    if prior is None and yaw is not None:
        prior = (yaw, 0.0, 10.0, 12.0)
    sp = find_pose(V, F, mask, f, None, prior=prior)
    out.update(sil_iou=round(head_iou(V, F, sp, mask), 3), sil_iou_neck=round(float(sp.iou), 3),
               edge_err_px=round(float(sp.err_px), 2), pose_yaw=round(float(sp.yaw_deg), 1))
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

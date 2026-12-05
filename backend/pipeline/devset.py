"""Geliştirme seti koşucusu: klasördeki herkes için gerçek hat + örtüşme görselleri + özet tablo. Sahip: Efsun.
Dosya adı biçimi: <kişi>_0_on, <kişi>_45_sag, <kişi>_45_sol, <kişi>_90_sag, <kişi>_90_sol (.jpg/.jpeg/.png).
Çıktılar kişisel veridir: repo DIŞINDAKİ --out klasörüne yazılır.

    python -m pipeline.devset --data C:\...\data --out C:\...\out
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

SLOT_SUFFIX = {"front": "0_on", "right45": "45_sag", "left45": "45_sol", "right90": "90_sag", "left90": "90_sol"}


def find_people(data: Path) -> dict[str, dict[str, Path]]:
    people: dict[str, dict[str, Path]] = {}
    for f in sorted(data.iterdir()):
        for slot, suf in SLOT_SUFFIX.items():
            if f.stem.endswith("_" + suf) and f.suffix.lower() in (".jpg", ".jpeg", ".png"):
                people.setdefault(f.stem[: -len(suf) - 1], {})[slot] = f
    return {k: v for k, v in people.items() if {"front", "right45", "left45"} <= v.keys()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    from .devviz import overlay
    from .real import _models, run_real

    t = time.perf_counter()
    _models()
    print(f"ısınma (model yükleme): {time.perf_counter() - t:.1f} sn\n")
    rows = []
    for name, photos in find_people(a.data).items():
        out = a.out / name
        t = time.perf_counter()
        res = run_real(photos, out, {}, lambda s, p: None)
        total = time.perf_counter() - t
        overlay(out, photos)
        rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
        meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
        rows.append((name, total, res["timings"], rep, meta["scale"], meta["measurements_before"],
                     [w["code"] for w in res["warnings"]]))
    print(f"{'kişi':10s} {'toplam':>7s} {'fit':>6s}  {'px ön/sağ/sol':18s} {'burun px':16s} {'ölçek':>6s}  ölçümler  uyarılar")
    for name, total, tm, rep, sc, m, w in rows:
        e, en = rep["landmark_err_px"], rep["landmark_err_px_nose"]
        print(f"{name:10s} {total:6.1f}s {tm['fit_s']:5.1f}s  "
              f"{e['front']:4.1f}/{e['right45']:4.1f}/{e['left45']:4.1f}     "
              f"{en['front']:4.1f}/{en['right45']:4.1f}/{en['left45']:4.1f}  ×{sc['factor']:.3f}  "
              f"NF {m['nasofrontal_deg']:.0f}° NL {m['nasolabial_deg']:.0f}° uzunluk {m['nasal_length_mm']:.0f}mm  {w}")
        if rep.get("profile_err_mm"):
            print(f"{'':10s} profil {tm.get('profile_s', 0):4.1f}s  hata mm {rep['profile_err_mm']}  IoU {rep['silhouette_iou']}"
                  f"  kabul {rep['profile_accepted']}")
        if rep.get("nose_profile_err_mm") or "nose_refine_s" in tm:
            print(f"{'':10s} burun  {tm.get('nose_refine_s', 0):4.1f}s  {rep['nose_profile_err_mm']}  kabul {rep['nose_refine_accepted']}")


if __name__ == "__main__":
    main()

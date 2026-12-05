"""Saklı profil değerlendirmesi (geliştirme seti). Sahip: Efsun. Çıktılar kişisel veri: repo DIŞINA yazılır.

Her kişi için üç fit: profilsiz / yalnız sağ profil / yalnız sol profil. Sonra her modelin şekli SABİT
tutularak öteki profildeki siluet hatası ölçülür (yalnız poz aranır). Çapraz hücre (sağ ile fit → sol) saklı
görünümdür: şekil o fotoğrafı hiç görmedi, yani profil hizalamasının genelleyip genellemediğini gösterir.

    python -m pipeline.heldout --data <foto klasörü> --out <repo dışı çıktı klasörü>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from .devset import find_people
from .landmarks import load_image
from .nose_refine import nose_window
from .profile import ProfileView, Segmenter, heldout_error_mm, load_chain
from .real import _models, run_real


def _verts(d: Path) -> np.ndarray:
    import trimesh

    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    m = trimesh.load(d / "model.glb", force="mesh", process=False)
    V = np.zeros((meta["topology"]["n_vertices"], 3))
    V[meta["topology"]["glb_to_topo"]] = m.vertices
    return V


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    data, out = a.data, a.out / "heldout"
    flame, _, _ = _models()
    seg, chain = Segmenter(), load_chain(flame.n_vertices)
    L = json.loads((Path(__file__).parent / "assets" / "landmarks.json").read_text(encoding="utf-8"))
    # Koşullar: profilsiz; tek profille fit (öteki saklı), inceltme kapalı/açık.
    conds = {"profilsiz": ([], False), "sağ": (["right90"], False), "sol": (["left90"], False),
             "sağ+burun": (["right90"], True), "sol+burun": (["left90"], True)}
    held = {"sağ": "left90", "sol": "right90", "sağ+burun": "left90", "sol+burun": "right90"}
    tot = {}
    print("saklı profil hatası, mm (tüm zincir / burun penceresi)")
    for name, photos in find_people(data).items():
        if not all(s in photos for s in ("right90", "left90")):
            continue
        pvs = {}
        for s in ("right90", "left90"):
            img, f35 = load_image(photos[s])
            pvs[s] = ProfileView(s, seg.person_mask(img), f35, img.shape[1], img.shape[0])
        line = {}
        for cond, (use, refine) in conds.items():
            ph = {k: v for k, v in photos.items() if k not in ("right90", "left90") or k in use}
            d = out / name / cond.replace("+", "_")
            r = run_real(ph, d, {"nose_refine": refine}, lambda s, p: None)
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            depth = next(c["t"][2] for c in meta["input_cameras"] if c["slot"] == "front") / 1000.0
            V = _verts(d)
            win = nose_window(V, chain, L)
            views = [held[cond]] if cond in held else ["right90", "left90"]
            errs = [heldout_error_mm(V, chain, pvs[s], depth, win=win) for s in views]
            line[cond] = (float(np.mean([e[0] for e in errs])), float(np.mean([e[1] for e in errs])),
                          r["level"])
        for cond, (full, nose, level) in line.items():
            tot.setdefault(cond, []).append((full, nose))
        pr = lambda c: f"{line[c][0]:.2f}/{line[c][1]:.2f}"  # noqa: E731
        ref_ok = [line[c][2] for c in ("sağ+burun", "sol+burun")]
        print(f"{name:9s} profilsiz {pr('profilsiz')} | sağ→sol {pr('sağ')} → +burun {pr('sağ+burun')} | "
              f"sol→sağ {pr('sol')} → +burun {pr('sol+burun')} | level {ref_ok}", flush=True)
    if tot:
        m = {c: np.mean(v, axis=0) for c, v in tot.items()}
        base = (m["sağ"] + m["sol"]) / 2
        nose = (m["sağ+burun"] + m["sol+burun"]) / 2
        better = sum(int((tot["sağ+burun"][i][1] + tot["sol+burun"][i][1]) < (tot["sağ"][i][1] + tot["sol"][i][1]))
                     for i in range(len(tot["sağ"])))
        print(f"ortalama: profilsiz {m['profilsiz'][0]:.2f}/{m['profilsiz'][1]:.2f} → saklı profil "
              f"{base[0]:.2f}/{base[1]:.2f} → + burun inceltme {nose[0]:.2f}/{nose[1]:.2f} mm; "
              f"burun penceresi iyileşen kişi {better}/{len(tot['sağ'])}")


if __name__ == "__main__":
    main()

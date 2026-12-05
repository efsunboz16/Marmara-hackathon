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
    tot = {}
    for name, photos in find_people(data).items():
        if not all(s in photos for s in ("right90", "left90")):
            continue
        pvs = {}
        for s in ("right90", "left90"):
            img, f35 = load_image(photos[s])
            pvs[s] = ProfileView(s, seg.person_mask(img), f35, img.shape[1], img.shape[0])
        line = {}
        for cond, use in (("profilsiz", []), ("sağ", ["right90"]), ("sol", ["left90"])):
            ph = {k: v for k, v in photos.items() if k not in ("right90", "left90") or k in use}
            d = out / name / cond
            run_real(ph, d, {}, lambda s, p: None)
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            depth = next(c["t"][2] for c in meta["input_cameras"] if c["slot"] == "front") / 1000.0
            V = _verts(d)
            line[cond] = {s: heldout_error_mm(V, chain, pvs[s], depth) for s in ("right90", "left90")}
        print(f"{name:9s} saklı sol: profilsiz {line['profilsiz']['left90']:.2f} → sağ ile {line['sağ']['left90']:.2f} mm | "
              f"saklı sağ: profilsiz {line['profilsiz']['right90']:.2f} → sol ile {line['sol']['right90']:.2f} mm", flush=True)
        tot.setdefault("profilsiz", []).append((line["profilsiz"]["left90"] + line["profilsiz"]["right90"]) / 2)
        tot.setdefault("saklı", []).append((line["sağ"]["left90"] + line["sol"]["right90"]) / 2)
    if tot:
        print(f"ortalama: profilsiz {np.mean(tot['profilsiz']):.2f} mm → saklı profil {np.mean(tot['saklı']):.2f} mm")


if __name__ == "__main__":
    main()

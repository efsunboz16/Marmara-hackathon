"""FLAME 2023 Open ortalama kafası → gerçek hat biçiminde örnek çıktı (kişisel veri yok).

Çıktı: shared/mock/flame_mean_head.glb + flame_mean_meta.json (+ FLAME_ATTRIBUTION.md atıf).
Gerçek hatla (pipeline/real.py) aynı adımlar: mm → Frankfort çerçevesi → orta düzlem → tam simetri (yalnız burada) →
landmark'lar (assets/landmarks.json) → 12 araç (tools.py) → GLB + meta. Fit, ölçek ve doku yok.
Amaç: Editor ve Vitest testlerini FLAME topolojisinde denemek (Talha).

Çalıştır (repo kökünde): backend\.venv\Scripts\python.exe shared\mock\make_flame_mean.py
Gerekli: backend/models/flame/flame2023_Open.pkl (git dışı).
"""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))

from pipeline.flame import FlameArrays, load_flame_dict  # noqa: E402
from pipeline.output import build_meta, write_glb, write_json  # noqa: E402
from pipeline.scale import apply_frame, head_frame, symmetrize_midplane  # noqa: E402
from pipeline.tools import extreme_flips, flame_mirror, measurements  # noqa: E402

LANDMARKS = ("glabella", "nasion", "rhinion", "supratip", "pronasale", "columella", "subnasale",
             "labrale_superius", "alar_crease_l", "alar_crease_r", "alar_lateral_l", "alar_lateral_r")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    a = FlameArrays.from_dict(load_flame_dict())
    faces = a.faces
    V = a.v_template.astype(np.float64) * 1000.0
    tl = json.loads((HERE.parents[1] / "backend" / "pipeline" / "assets" / "landmarks.json").read_text(encoding="utf-8"))
    Rf, o = head_frame(*(V[tl[k]] for k in ("tragion_l", "tragion_r", "orbitale_l", "orbitale_r")))
    V = apply_frame(V, Rf, o)
    mirror = flame_mirror(len(V))
    V = V - np.array([symmetrize_midplane(V, mirror), 0.0, 0.0])
    # Referans kafa tam simetrik: her köşe aynasıyla ortalanır (FLAME şablonu ~1,4 mm asimetrik).
    # Gerçek kişilerin kafası asimetrik kalır; bu yalnız örnek/test kafası.
    m = np.asarray(mirror)
    V = (V + V[m] * np.array([-1.0, 1.0, 1.0])) / 2
    L = {k: tl[k] for k in LANDMARKS}

    glb = HERE / "flame_mean_head.glb"
    g2t = write_glb(glb, V, faces)
    scale = {"method": "flame", "iris_mm": 11.7, "uncertainty_pct": None, "factor": 1.0, "model_iris_mm": None}
    meta = build_meta("flame_mean", "flame", V, faces, L, g2t, scale, [], {"total_s": 0.0}, mirror=mirror)
    write_json(HERE / "flame_mean_meta.json", meta, compact=True)

    bad = extreme_flips(V, faces, meta["tools"], meta.get("mirror"))
    m = np.asarray(mirror)
    print("ayna hatası ort/maks mm", np.linalg.norm(V[m] * [-1, 1, 1] - V, axis=1).mean().round(2),
          np.linalg.norm(V[m] * [-1, 1, 1] - V, axis=1).max().round(2))
    print("köşe", len(V), "üçgen", len(faces), "araç", len(meta["tools"]))
    print("ölçümler", measurements(V, L))
    print("uç değerde ters üçgen", bad or "yok")
    print(f"glb {glb.stat().st_size // 1024} KB, meta {(HERE / 'flame_mean_meta.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

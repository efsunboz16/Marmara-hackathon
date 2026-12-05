"""Araç keskinliği ölçümü: her aracı min/max'ta tarayıcının kendi koduyla (frontend/src/tools/noseTools.js,
Node) uygular; burun bölgesinde komşu üçgenler arası açının (dihedral) en büyük ARTIŞINI yazar.
Görüntü gerekmez: "sırt kemeri sert/köşeli" gibi gözlemler sayıya döner.

Kullanım (backend klasöründe):
    .venv\\Scripts\\python.exe scripts\\tool_sharpness.py <klasör: meta.json + model.glb>
    ör. data\\outputs\\<job_id>   ya da   ..\\shared\\mock  (--meta flame_mean_meta.json --glb flame_mean_head.glb)
Okuma: maks_artis (derece) küçük olmalı; ">10°" sütunu yüzeyde kırılma oluşan kenar sayısı (hedef 0-5).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

FRONTEND_SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"
JS = """
import fs from 'node:fs'
const [metaPath, src, basePath, outPath] = process.argv.slice(2)
const T = await import('file:///' + src.replaceAll('\\\\', '/') + '/tools/noseTools.js')
const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'))
const base = Float64Array.from(JSON.parse(fs.readFileSync(basePath, 'utf8')))
const res = {}
for (const t of meta.tools) for (const v of [t.min, t.max]) {
  const P = T.applyTools(base, meta, { [t.id]: v })
  res[`${t.id}@${v}`] = { pos: Array.from(P),
    measured: T.measureProbe(P, meta, t.id) - T.measureProbe(base, meta, t.id) }
}
fs.writeFileSync(outPath, JSON.stringify(res))
"""


def main() -> None:
    import trimesh

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--meta", default="meta.json")
    ap.add_argument("--glb", default="model.glb")
    ap.add_argument("--radius", type=float, default=45.0, help="burun ucundan bu mm içi ölçülür")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    meta = json.loads((a.folder / a.meta).read_text(encoding="utf-8"))
    mesh = trimesh.load(a.folder / a.glb, force="mesh", process=False)
    g2t = np.asarray(meta["topology"]["glb_to_topo"])
    P = np.zeros((meta["topology"]["n_vertices"], 3))
    P[g2t] = np.asarray(mesh.vertices) * 1000.0
    F = g2t[np.asarray(mesh.faces)]

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "apply.mjs").write_text(JS, encoding="utf-8")
        (td / "base.json").write_text(json.dumps(P.ravel().tolist()))
        subprocess.run(["node", str(td / "apply.mjs"), str(a.folder / a.meta), str(FRONTEND_SRC),
                        str(td / "base.json"), str(td / "out.json")], check=True)
        out = json.loads((td / "out.json").read_text())

    edges: dict = {}
    for i, f in enumerate(F):
        for u, v in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            edges.setdefault((min(u, v), max(u, v)), []).append(i)
    pairs = np.array([v for v in edges.values() if len(v) == 2])

    def dihedral(Q):
        n = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        return np.degrees(np.arccos(np.clip((n[pairs[:, 0]] * n[pairs[:, 1]]).sum(1), -1, 1)))

    tip = P[meta["landmarks"]["pronasale"]["v"]]
    near = np.linalg.norm(P[F].mean(1)[pairs[:, 0]] - tip, axis=1) < a.radius
    d0 = dihedral(P)
    print(f"{'araç@değer':28s} {'maks_artış°':>11s} {'>10°':>6s} {'ölçülen':>9s}")
    for k, r in out.items():
        inc = (dihedral(np.array(r["pos"]).reshape(-1, 3)) - d0)[near]
        print(f"{k:28s} {inc.max():11.1f} {int((inc > 10).sum()):6d} {r['measured']:9.2f}")


if __name__ == "__main__":
    main()

"""Gerçek yüz içermeyen mock kafa + meta/report/changes üretir (docs/ARCHITECTURE.md §12.5-12.8, §13.4).

Kafa prosedüreldir: elipsoid + burun. UV dikişi kafanın arkasındadır, bu yüzden
GLB köşe sayısı topo köşe sayısından fazladır ve `glb_to_topo` gerçek bir eşleme olur
(FLAME + xatlas durumunu taklit eder).

Çalıştırma (repo kökünden):
    backend\\.venv\\Scripts\\python.exe shared\\mock\\make_mock.py
Çıktılar bu klasöre yazılır: mock_head.glb, mock_meta.json, mock_report.json, mock_changes.json
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

OUT = Path(__file__).resolve().parent
NLON, NLAT = 144, 160          # boylam sütunu, enlem bölümü
A, B, C, CY = 75.0, 110.0, 95.0, 10.0   # elipsoid yarıçapları (mm), merkez y


# ---------------------------------------------------------------- geometri (mm)
def nose_offset(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Yüzün önüne (+Z) eklenen burun yüksekliği."""
    h = np.zeros_like(x)
    w = np.ones_like(x)
    dor = (y <= 36) & (y >= -6)
    t = (36 - y[dor]) / 42.0
    h[dor] = 24.0 * t ** 1.3
    w[dor] = 6.0 + 3.0 * t
    low = (y < -6) & (y >= -20)
    s = (-6 - y[low]) / 14.0
    h[low] = 24.0 * (1 - s) ** 1.6
    w[low] = 9.0 + 6.0 * s
    ridge = h * np.exp(-((x / w) ** 2))
    hump = 1.5 * np.exp(-(((y - 15) / 6) ** 2)) * np.exp(-((x / 6) ** 2))
    alar = 8.0 * np.exp(-(((np.abs(x) - 15) / 5.5) ** 2) - ((y + 12) / 6) ** 2)
    return np.maximum(ridge + hump, alar)


def build_topo():
    phis = 2 * np.pi * np.arange(NLON) / NLON
    phis = np.where(phis > np.pi, phis - 2 * np.pi, phis)          # (-π, π], 0 = ön
    lats = -np.pi / 2 + np.pi * np.arange(1, NLAT) / NLAT          # kutuplar hariç
    lat, phi = np.meshgrid(lats, phis, indexing="ij")              # [ring, lon]
    x = A * np.cos(lat) * np.sin(phi)
    y = CY + B * np.sin(lat)
    z = C * np.cos(lat) * np.cos(phi)
    front = np.clip(z / C, 0, 1) ** 2
    z = z + front * nose_offset(x, y)
    ring = np.stack([x, y, z], -1).reshape(-1, 3)
    poles = np.array([[0, CY - B, 0], [0, CY + B, 0]], float)
    return np.vstack([ring, poles])


NR = NLAT - 1
SOUTH, NORTH = NR * NLON, NR * NLON + 1


def topo_index(ring: int, j: int) -> int:
    return ring * NLON + (j % NLON)


def build_glb_grid():
    """(NLON+1) x (NLAT+1) UV ızgarası; dikiş arkada, kutuplar çoğaltılmış."""
    g2t, uvs = [], []
    for i in range(NLAT + 1):
        for k in range(NLON + 1):
            j = (k + NLON // 2) % NLON           # sütun k → φ = -π + 2πk/NLON
            if i == 0:
                t = SOUTH
            elif i == NLAT:
                t = NORTH
            else:
                t = topo_index(i - 1, j)
            g2t.append(t)
            uvs.append([k / NLON, i / NLAT])
    faces = []
    W = NLON + 1
    for i in range(NLAT):
        for k in range(NLON):
            a, b, c, d = i * W + k, i * W + k + 1, (i + 1) * W + k, (i + 1) * W + k + 1
            faces += [[a, b, d], [a, d, c]]
    return np.array(g2t), np.array(uvs, float), np.array(faces)


def mirror_map() -> list[int]:
    m = []
    for r in range(NR):
        for j in range(NLON):
            m.append(topo_index(r, -j))
    return m + [SOUTH, NORTH]


# ---------------------------------------------------------------- araçlar
# Tek kaynak: backend/pipeline/tools.py (FLAME'de de aynı kod çalışır).
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from pipeline.tools import find_landmarks, make_tools, measurements, mirror_map as mirror_nn, r3  # noqa: E402


def topo_faces():
    g2t, _, faces = build_glb_grid()
    f = g2t[faces]
    return f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


# ---------------------------------------------------------------- yazım
def checker_texture(n=512, cells=8):
    yy, xx = np.mgrid[0:n, 0:n] // (n // cells)
    alt = ((xx + yy) % 2).astype(float)
    base = np.array([224, 178, 150], float)
    img = base[None, None, :] * (0.94 + 0.06 * alt[..., None])
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))


def main():
    P = build_topo()
    L = find_landmarks(P)
    tools, dorsum, sag_n = make_tools(P, topo_faces(), L)

    g2t, uv, faces = build_glb_grid()
    V = P[g2t] / 1000.0
    mesh = trimesh.Trimesh(vertices=V, faces=faces, process=False)
    if np.mean(np.sum(mesh.face_normals * mesh.triangles_center, axis=1)) < 0:
        faces = faces[:, ::-1]
    tex = trimesh.visual.TextureVisuals(uv=uv, image=checker_texture())
    mesh = trimesh.Trimesh(vertices=V, faces=faces, visual=tex, process=False)
    glb = OUT / "mock_head.glb"
    glb.write_bytes(mesh.export(file_type="glb"))

    back = trimesh.load(glb, force="mesh", process=False)
    assert len(back.vertices) == len(V), "GLB köşe sayısı değişti"
    assert np.allclose(back.vertices, V, atol=1e-6), "GLB köşe sırası/konumu değişti"

    meta = {
        "schema": "prosicht.meta/1",
        "job_id": "mock",
        "level": "refined",
        "mock": True,
        "units": {"glb": "m", "meta": "mm"},
        "frame": {"axes": "+X kişinin solu, +Y yukarı, +Z ileri", "aligned_to": "frankfort", "origin": "tragion_mid"},
        "scale": {"method": "iris", "iris_mm": 11.7, "uncertainty_pct": 5.5,
                  "checks": {"intercanthal_mm": 31.8, "outer_canthal_mm": 92.4, "flame_vs_iris_pct": 3.1}},
        "topology": {"name": "mock_ellipsoid", "n_vertices": int(len(P)), "glb_to_topo": [int(t) for t in g2t]},
        "mirror": mirror_map(),
        "landmarks": {k: {"v": int(v), "pos": r3(P[v])} for k, v in L.items()},
        "nose_frame": {"x": [1, 0, 0], "dorsum": r3(dorsum), "sagittal_normal": r3(sag_n)},
        "midline_chain": [L[k] for k in ("glabella", "nasion", "rhinion", "pronasale", "subnasale", "labrale_superius")],
        "tools": tools,
        "views": {
            "front": {"azimuth_deg": 0, "elevation_deg": 0},
            "right45": {"azimuth_deg": 45, "elevation_deg": 0},
            "right90": {"azimuth_deg": 90, "elevation_deg": 0},
            "left45": {"azimuth_deg": -45, "elevation_deg": 0},
            "left90": {"azimuth_deg": -90, "elevation_deg": 0},
            "bottom": {"azimuth_deg": 0, "elevation_deg": -65},
        },
        "camera": {"fov_deg": 15, "target": [0.0, 5.0, 40.0], "distance_mm": 1000},
        "input_cameras": [],
        "measurements_before": measurements(P, L),
        "timings": {"total_s": 3.0},
    }
    (OUT / "mock_meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    report = {
        "level": "refined",
        "mock": True,
        "landmark_err_px": {"front": 2.1, "right45": 2.8, "left45": 2.6},
        "silhouette_iou": {"right90": 0.962, "left90": 0.958},
        "nose_profile_err_mm": {"flame_only": 2.4, "refined": 1.1, "median": 1.0, "p90": 1.9,
                                "view": "right90", "held_out": True},
        "scale_uncertainty_pct": 5.5,
        "nose_refine_accepted": True,
    }
    (OUT / "mock_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    changes = {
        "schema": "prosicht.changes/1",
        "subject": "kisi1",
        "created_at": "2026-12-06T12:41:10+03:00",
        "model": {"file": "kisi1_original.glb", "sha256": hashlib.sha256((OUT / "mock_head.glb").read_bytes()).hexdigest(), "job_id": "mock", "level": "refined"},
        "units": {"length": "mm", "angle": "deg", "model": "m"},
        "frame": "+X kişinin solu, +Y yukarı, +Z ileri; Frankfort",
        "scale": {"method": "iris", "uncertainty_pct": 5.5},
        "final": [
            {"tool": "dorsal_hump", "label": "Burun sırtı kemeri", "value": -2.0, "unit": "mm", "range": [-4, 2], "measured": -2.0},
            {"tool": "tip_rotation", "label": "Burun ucu kalkıklığı", "value": 10.0, "unit": "deg", "range": [-15, 15], "measured": 10.0},
        ],
        "history": [
            {"seq": 1, "tool": "dorsal_hump", "from": 0.0, "to": -2.0, "t": "2026-12-06T12:40:01+03:00"},
            {"seq": 2, "tool": "tip_rotation", "from": 0.0, "to": 10.0, "t": "2026-12-06T12:40:20+03:00"},
        ],
        "measurements": {"before": meta["measurements_before"], "after": meta["measurements_before"]},
        "max_displacement_mm": 2.6,
        "app_version": "0.1.0",
    }
    (OUT / "mock_changes.json").write_text(json.dumps(changes, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"topo={len(P)} glb={len(V)} yüz={len(faces)} araç={len(tools)}")
    print("landmarks:", {k: r3(P[v]) for k, v in L.items()})
    print("ölçümler:", meta["measurements_before"])
    print("glb boyutu:", glb.stat().st_size // 1024, "KB; meta:", (OUT / "mock_meta.json").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()

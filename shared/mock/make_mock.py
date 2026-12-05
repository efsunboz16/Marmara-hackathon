"""Gerçek yüz içermeyen mock kafa + meta/report/changes üretir (docs/ARCHITECTURE.md §12.5-12.8, §13.4).

Kafa prosedüreldir: elipsoid + burun. UV dikişi kafanın arkasındadır, bu yüzden
GLB köşe sayısı topo köşe sayısından fazladır ve `glb_to_topo` gerçek bir eşleme olur
(FLAME + xatlas durumunu taklit eder).

Çalıştırma (repo kökünden):
    backend\\.venv\\Scripts\\python.exe shared\\mock\\make_mock.py
Çıktılar bu klasöre yazılır: mock_head.glb, mock_meta.json, mock_report.json, mock_changes.json
"""

from __future__ import annotations

import json
import math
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


# ---------------------------------------------------------------- yardımcılar
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def nearest_front(P, x, y):
    front = np.where(P[:, 2] > 20)[0]
    d = (P[front, 0] - x) ** 2 + (P[front, 1] - y) ** 2
    return int(front[np.argmin(d)])


def wendland(q):
    q = np.clip(q, 0, 1)
    return (1 - q) ** 4 * (4 * q + 1)


def ball(P, centers, r, mask=None):
    """Merkezlere en yakın uzaklıktan Wendland ağırlığı; seyrek (indeks, ağırlık)."""
    d = np.min([np.linalg.norm(P - P[c], axis=1) for c in centers], axis=0)
    w = wendland(d / r)
    if mask is not None:
        w = w * mask
    idx = np.where(w > 1e-3)[0]
    return idx, w[idx]


def r3(v):
    return [round(float(a), 3) for a in v]


# ---------------------------------------------------------------- araçlar
def make_tools(P, L):
    pos = lambda n: P[L[n]]
    nas, prn, sn = pos("nasion"), pos("pronasale"), pos("subnasale")
    dorsum = unit(prn - nas)
    sag_n = unit(np.cross([1, 0, 0], dorsum))
    if sag_n[2] < 0:
        sag_n = -sag_n
    front = (P[:, 2] > 20).astype(float)
    tools = []

    def add(tid, label, level, unit_, lo, hi, step, view, typ, idx, w, dirs=None,
            pivot=None, axis=None, probe=None):
        tools.append({
            "id": tid, "label": label, "level": level, "unit": unit_, "min": lo, "max": hi,
            "step": step, "view": view, "type": typ,
            "vertices": [int(i) for i in idx], "weights": [round(float(a), 4) for a in w],
            "directions": None if dirs is None else [r3(d) for d in dirs],
            "pivot": None if pivot is None else r3(pivot), "axis": axis, "probe": probe,
        })

    lateral = lambda idx: [[0.5 * np.sign(P[i, 0]), 0, 0] for i in idx]

    hump = L["rhinion"]
    idx, w = ball(P, [hump], 14, front)
    add("dorsal_hump", "Burun sırtı kemeri", "temel", "mm", -4, 2, 0.1, "right90", "translate",
        idx, w, [sag_n] * len(idx),
        probe={"kind": "point_line_distance", "vertex": hump, "line": ["nasion", "pronasale"]})

    idx, w = ball(P, [L["pronasale"]], 10, front)
    add("tip_projection", "Burun ucu çıkıklığı", "temel", "mm", -4, 4, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["pronasale"], "direction": [0, 0, 1]})

    pivot = (pos("alar_crease_l") + pos("alar_crease_r")) / 2
    pivot[1] = sn[1]
    idx, w = ball(P, [L["pronasale"]], 12, front)
    add("tip_rotation", "Burun ucu kalkıklığı", "temel", "deg", -15, 15, 0.5, "right90", "rotate",
        idx, w, pivot=pivot, axis=[-1, 0, 0],
        probe={"kind": "angle_about_pivot", "vertex": L["pronasale"]})

    dl, dr = nearest_front(P, 5, -6), nearest_front(P, -5, -6)
    idx, w = ball(P, [dl, dr], 7, front)
    add("tip_width", "Burun ucu genişliği", "temel", "mm", -3, 1, 0.1, "front", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [dl, dr]})

    al, ar = L["alar_crease_l"], L["alar_crease_r"]
    idx, w = ball(P, [al, ar], 9, front)
    add("alar_base_width", "Kanat tabanı genişliği", "temel", "mm", -4, 2, 0.1, "front", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [al, ar]})

    wl, wr = nearest_front(P, 5, 15), nearest_front(P, -5, 15)
    idx, w = ball(P, [wl, wr], 8, front)
    add("dorsal_width", "Burun sırtı genişliği", "temel", "mm", -2, 2, 0.1, "front", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [wl, wr]})

    idx, w = ball(P, [L["nasion"]], 12, front)
    add("radix", "Burun kökü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, 0, 1]] * len(idx),
        probe={"kind": "displacement_along", "vertex": L["nasion"], "direction": [0, 0, 1]})

    idx, w = ball(P, [L["pronasale"]], 14, front)
    add("nasal_length", "Burun uzunluğu", "ek", "mm", -5, 5, 0.1, "right90", "translate",
        idx, w, [dorsum] * len(idx),
        probe={"kind": "axis_length", "from": "nasion", "to": "pronasale"})

    col = L["columella"]
    idx, w = ball(P, [col], 6, front)
    add("columella_show", "Delikler arası köprü", "ek", "mm", -3, 3, 0.1, "right90", "translate",
        idx, w, [[0, -1, 0]] * len(idx),
        probe={"kind": "displacement_along", "vertex": col, "direction": [0, -1, 0]})

    fl, fr = nearest_front(P, 17, -9), nearest_front(P, -17, -9)
    idx, w = ball(P, [fl, fr], 7, front)
    add("alar_flare", "Kanat açıklığı", "ek", "mm", -2, 2, 0.1, "bottom", "translate",
        idx, w, lateral(idx), probe={"kind": "pair_distance", "vertices": [fl, fr]})

    idx, w = ball(P, [nearest_front(P, 0, 5)], 30, front)
    add("deviation_correction", "Eğrilik düzeltme", "ek", "%", 0, 100, 1, "front", "symmetrize",
        idx, w, probe={"kind": "asymmetry"})

    st = L["supratip"]
    n_st = unit(sag_n + np.array([0, 0.2, 0]))
    idx, w = ball(P, [st], 6, front)
    add("supratip_break", "Uç üstü çukurluğu", "ek", "mm", -2, 2, 0.1, "right45", "translate",
        idx, w, [n_st] * len(idx),
        probe={"kind": "displacement_along", "vertex": st, "direction": r3(n_st)})
    return tools, dorsum, sag_n


def angle(a, o, b):
    u, v = unit(a - o), unit(b - o)
    return math.degrees(math.acos(float(np.clip(np.dot(u, v), -1, 1))))


def measurements(P, L):
    p = lambda n: P[L[n]]
    al = (p("alar_crease_l") + p("alar_crease_r")) / 2
    return {
        "nasofrontal_deg": round(angle(p("glabella"), p("nasion"), p("pronasale")), 1),
        "nasolabial_deg": round(angle(p("columella"), p("subnasale"), p("labrale_superius")), 1),
        "goode_ratio": round(float((p("pronasale")[2] - al[2]) / np.linalg.norm(p("pronasale") - p("nasion"))), 3),
        "nasal_length_mm": round(float(np.linalg.norm(p("nasion") - p("subnasale"))), 1),
    }


# ---------------------------------------------------------------- yazım
def checker_texture(n=512, cells=8):
    yy, xx = np.mgrid[0:n, 0:n] // (n // cells)
    alt = ((xx + yy) % 2).astype(float)
    base = np.array([224, 178, 150], float)
    img = base[None, None, :] * (0.94 + 0.06 * alt[..., None])
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))


def main():
    P = build_topo()
    mid = lambda y: min(range(NR), key=lambda r: abs(P[topo_index(r, 0), 1] - y))
    midv = lambda y: topo_index(mid(y), 0)
    mid_idx = [topo_index(r, 0) for r in range(NR)]
    prn = max(mid_idx, key=lambda i: P[i, 2])
    L = {
        "glabella": midv(46), "nasion": midv(35), "rhinion": midv(15), "pronasale": prn,
        "supratip": midv(P[prn, 1] + 7), "columella": midv(-14), "subnasale": midv(-20),
        "labrale_superius": midv(-30),
        "alar_crease_l": nearest_front(P, 16, -15), "alar_crease_r": nearest_front(P, -16, -15),
    }
    tools, dorsum, sag_n = make_tools(P, L)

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
        "model": {"file": "kisi1_original.glb", "sha256": "mock", "job_id": "mock", "level": "refined"},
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

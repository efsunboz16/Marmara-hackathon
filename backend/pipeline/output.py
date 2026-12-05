"""Aşama 8: model.glb + meta.json + report.json (ARCHITECTURE §12.5, §12.8). Sahip: Efsun.

GLB yazımı geçici olarak burada (trimesh). Muharrem'in export/ modülü hazır olunca bu fonksiyon
onu çağıracak; sözleşme aynı: GLB metre, düzenlenmemiş, glb_to_topo ile topo'ya bağlı.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .tools import make_tools, measurements, mirror_map, r3

VIEWS = {
    "front": {"azimuth_deg": 0, "elevation_deg": 0},
    "right45": {"azimuth_deg": 45, "elevation_deg": 0},
    "right90": {"azimuth_deg": 90, "elevation_deg": 0},
    "left45": {"azimuth_deg": -45, "elevation_deg": 0},
    "left90": {"azimuth_deg": -90, "elevation_deg": 0},
    "bottom": {"azimuth_deg": 0, "elevation_deg": -65},
}


def textured_material(img):
    """Dokulu PBR malzemesi: renk çarpanı 1 (trimesh varsayılanı 0,4 → başka görüntüleyicide yüz %60 koyu),
    metalik 0, pürüzlü 1 (ten)."""
    import trimesh

    return trimesh.visual.material.PBRMaterial(baseColorTexture=img, baseColorFactor=[255, 255, 255, 255],
                                               metallicFactor=0.0, roughnessFactor=1.0)


def write_glb(path: Path, topo_mm: np.ndarray, faces: np.ndarray, uv=None, glb_to_topo=None,
              glb_faces=None, texture=None) -> np.ndarray:
    """→ glb_to_topo. UV yoksa GLB köşeleri = topo köşeleri (birim eşleme), düz ten rengi."""
    import trimesh
    from PIL import Image

    if glb_to_topo is None:
        glb_to_topo = np.arange(len(topo_mm))
        glb_faces = faces
    V = topo_mm[glb_to_topo] / 1000.0
    if uv is not None and texture is not None:
        img = texture if isinstance(texture, Image.Image) else Image.fromarray(texture)
        visual = trimesh.visual.TextureVisuals(uv=uv, material=textured_material(img))
    else:
        visual = trimesh.visual.ColorVisuals(vertex_colors=np.tile([224, 182, 156, 255], (len(V), 1)))
    mesh = trimesh.Trimesh(vertices=V, faces=glb_faces, visual=visual, process=False)
    Path(path).write_bytes(mesh.export(file_type="glb"))

    back = trimesh.load(path, force="mesh", process=False)       # geri okuma testi (§18.4)
    if len(back.vertices) != len(V) or not np.allclose(back.vertices, V, atol=1e-6):
        raise RuntimeError("GLB geri okuma: köşe sırası/sayısı değişti")
    return np.asarray(glb_to_topo)


def build_meta(job_id: str, level: str, topo_mm: np.ndarray, faces: np.ndarray, L: dict[str, int],
               glb_to_topo: np.ndarray, scale_info: dict, input_cameras: list, timings: dict,
               topology_name: str = "flame2023_open", mirror=None) -> dict:
    if mirror is None:
        mirror = mirror_map(topo_mm)
    tools, dorsum, sag_n = make_tools(topo_mm, faces, L, mirror=mirror)
    lm = {k: {"v": int(v), "pos": r3(topo_mm[v])} for k, v in L.items()}
    tgt = topo_mm[L["pronasale"]] * np.array([0, 1, 0.5])   # kamera hedefi: burun yüksekliği, kafa ortası-önü
    return {
        "schema": "prosicht.meta/1",
        "job_id": job_id,
        "level": level,
        "units": {"glb": "m", "meta": "mm"},
        "frame": {"axes": "+X kişinin solu, +Y yukarı, +Z ileri", "aligned_to": "frankfort", "origin": "tragion_mid"},
        "scale": scale_info,
        "topology": {"name": topology_name, "n_vertices": int(len(topo_mm)),
                     "glb_to_topo": [int(t) for t in glb_to_topo]},
        "mirror": [int(i) for i in mirror],
        "landmarks": lm,
        "nose_frame": {"x": [1, 0, 0], "dorsum": r3(dorsum), "sagittal_normal": r3(sag_n)},
        "midline_chain": [L[k] for k in ("glabella", "nasion", "rhinion", "pronasale", "subnasale", "labrale_superius")],
        "tools": tools,
        "views": VIEWS,
        "camera": {"fov_deg": 15, "target": r3(tgt), "distance_mm": 1000},
        "input_cameras": input_cameras,
        "measurements_before": measurements(topo_mm, L),
        "timings": timings,
    }


def write_json(path: Path, obj: dict, compact: bool = False) -> None:
    kw = {"separators": (",", ":")} if compact else {"indent": 2}
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, **kw), encoding="utf-8")

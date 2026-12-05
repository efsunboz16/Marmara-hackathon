"""GLB → OBJ + MTL + doku zip'i: `GET /api/jobs/{id}/model_obj.zip` (ARCHITECTURE §12.1, F12). Sahip: Muharrem.

İş bitince değil, ilk istendiğinde üretilir (çoğu iş OBJ istemez; GLB'yi yeniden okumak ~1 sn) ve iş klasöründe
saklanır; iş silinince o da silinir. Model düzenlenmemiş GLB'nin aynısı: metre, kafa çerçevesi (+X kişinin solu,
+Y yukarı, +Z ileri). OBJ'de `vt` ayrı tutulduğu için doku dikişlerinde köşe çoğaltma sorunu yok (§18).
"""

from __future__ import annotations

import threading
import zipfile
from pathlib import Path

README = """Pro Sicht 3B kafa modeli (düzenlenmemiş)

model.obj  geometri (birim: metre)
model.mtl  malzeme
*.png/jpg  doku

Kafa çerçevesi: +X kişinin solu, +Y yukarı, +Z ileri (Frankfort düzlemi).
Aynı model GLB olarak: model.glb. Burun değişiklikleri changes.json'da (teslim paketi).
Bu dosya kişisel veri içerir (yüz dokusu); paylaşmadan önce kişinin onayını alın.
"""

_lock = threading.Lock()   # aynı işe aynı anda iki istek gelirse bir kez üretilsin


def write_obj_zip(glb: Path, dst: Path, stem: str = "model") -> Path:
    """glb → dst (zip: {stem}.obj, {stem}.mtl, doku, BENIOKU.txt). dst varsa dokunmaz."""
    import trimesh
    from trimesh.exchange.obj import export_obj

    with _lock:
        if dst.exists():
            return dst
        mesh = trimesh.load(glb, force="mesh", process=False)
        obj, files = export_obj(mesh, include_normals=True, include_texture=True, return_texture=True,
                                mtl_name=f"{stem}.mtl", header=None)
        tmp = dst.with_name(dst.name + ".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{stem}.obj", obj)
            for name, data in files.items():
                z.writestr(name, data)
            z.writestr("BENIOKU.txt", README)
        tmp.replace(dst)                                   # yarım dosya hiç servis edilmez
    return dst

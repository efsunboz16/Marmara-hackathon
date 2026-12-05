"""export/obj.py: GLB → OBJ + MTL + doku zip'i. Gerçek yüz yok: dokulu küçük sentetik ağ."""

import zipfile

import numpy as np
import trimesh
from PIL import Image

from export.obj import write_obj_zip


def test_textured_glb_to_obj_zip(tmp_path):
    box = trimesh.creation.box(extents=(0.1, 0.2, 0.3))
    uv = np.random.default_rng(0).random((len(box.vertices), 2))
    img = Image.new("RGB", (64, 64), (200, 120, 90))
    box.visual = trimesh.visual.TextureVisuals(uv=uv, image=img)
    glb = tmp_path / "model.glb"
    glb.write_bytes(trimesh.Scene(box).export(file_type="glb"))

    dst = write_obj_zip(glb, tmp_path / "model_obj.zip")
    with zipfile.ZipFile(dst) as z:
        names = z.namelist()
        obj = z.read("model.obj").decode()
        mtl = z.read("model.mtl").decode()
    assert "model.obj" in names and "BENIOKU.txt" in names
    tex = [n for n in names if n.lower().endswith((".png", ".jpg", ".jpeg"))]
    assert tex, names                                                    # doku zip'te
    assert tex[0] in mtl                                                 # MTL dokuya bağlı
    assert "\nvt " in obj and "\nf " in obj
    v = np.array([[float(x) for x in ln.split()[1:4]] for ln in obj.splitlines() if ln.startswith("v ")])
    assert np.allclose(np.ptp(v, 0), (0.1, 0.2, 0.3), atol=1e-6)        # metre, eksenler korunur
    assert not (tmp_path / "model_obj.zip.tmp").exists()


def test_existing_zip_is_kept(tmp_path):
    dst = tmp_path / "model_obj.zip"
    dst.write_bytes(b"PK-eski")
    assert write_obj_zip(tmp_path / "yok.glb", dst).read_bytes() == b"PK-eski"   # yeniden üretmez

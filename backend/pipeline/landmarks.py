"""Aşama 0: görüntü okuma + MediaPipe 478 nokta + poz + iris (ARCHITECTURE §5.3, §8.2). Sahip: Efsun.

- load_image: EXIF döndürme, uzun kenar 1536 px, EXIF 35 mm eşdeğeri odak (GPS okunmaz, §8.12).
- Landmarker.detect: 478 nokta (piksel), kanonik→gözlenen 4×4 matris, yaw/pitch/roll, blendshape.
- nose_mask / contour_weights: fit için burun ve kontur noktalarının ağırlıkları.
- load_mp_embedding: MediaPipe → FLAME (yüz + barisentrik) eşlemesi.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models"
FACE_LANDMARKER = MODELS / "mediapipe" / "face_landmarker.task"
MP_EMBEDDING = MODELS / "flame" / "mediapipe_landmark_embedding.npz"
MAX_SIDE = 1536

# MediaPipe yüz konturu (FACEMESH_FACE_OVAL sırası). Yan görünümde uzak taraf görünmez.
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
             152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
NOSE_TIP, NASION, SUBNASALE = 1, 168, 2
OUTER_CANTHUS_R, OUTER_CANTHUS_L = 33, 263      # görüntüdeki sol / sağ değil, kişinin sağı / solu
IRIS_R = [468, 469, 470, 471, 472]              # merkez + 4 kenar (kişinin sağ gözü)
IRIS_L = [473, 474, 475, 476, 477]


# ---------------------------------------------------------------- görüntü
def load_image(path: Path, max_side: int = MAX_SIDE):
    """→ (RGB uint8 dizi, f35_mm veya None). Dosya adı loglanmaz."""
    from PIL import Image, ImageOps

    img = Image.open(path)
    f35 = None
    try:
        exif = img.getexif()
        sub = exif.get_ifd(0x8769)                 # Exif IFD; GPS IFD'ye hiç dokunulmaz
        v = sub.get(41989)                         # FocalLengthIn35mmFilm
        f35 = float(v) if v else None
    except Exception:  # noqa: BLE001
        pass
    img = ImageOps.exif_transpose(img).convert("RGB")
    s = max_side / max(img.size)
    if s < 1:
        img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    return np.asarray(img), f35


# ---------------------------------------------------------------- MediaPipe
@dataclass
class Detection:
    pts2d: np.ndarray        # (478, 2) piksel
    pts3d: np.ndarray        # (478, 3) normalize (x, y görüntüye göre; z x ölçeğinde)
    matrix: np.ndarray       # (4, 4) kanonik → gözlenen
    yaw_deg: float
    pitch_deg: float
    roll_deg: float
    blendshapes: dict
    width: int
    height: int

    def iris_diameter_px(self) -> float:
        """İki irisin ortalama çapı (piksel); yatay ve dikey kenar çiftlerinin ortalaması."""
        ds = []
        for idx in (IRIS_R, IRIS_L):
            p = self.pts2d[idx]
            ds += [np.linalg.norm(p[1] - p[3]), np.linalg.norm(p[2] - p[4])]
        return float(np.mean(ds))


def _euler_from_matrix(M: np.ndarray):
    """Kanonik → gözlenen dönüşten yaw/pitch/roll (derece).
    Geliştirme setinde doğrulandı: `right45` (kişinin SAĞ yanı görünür) → yaw > 0. ±90°'de MediaPipe yüz bulmaz."""
    R = M[:3, :3] / np.linalg.norm(M[:3, 0])
    yaw = np.degrees(np.arctan2(R[0, 2], R[2, 2]))
    pitch = np.degrees(np.arcsin(np.clip(-R[1, 2], -1, 1)))
    roll = np.degrees(np.arctan2(R[1, 0], R[1, 1]))
    return float(yaw), float(pitch), float(roll)


class Landmarker:
    def __init__(self, model_path: Path = FACE_LANDMARKER):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        if not Path(model_path).exists():
            raise FileNotFoundError(f"{model_path} yok: scripts/download_models.ps1 çalıştırın.")
        self._mp = mp
        opts = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
        )
        self._lm = vision.FaceLandmarker.create_from_options(opts)

    def detect(self, rgb: np.ndarray) -> Detection | None:
        mp = self._mp
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        res = self._lm.detect(img)
        if not res.face_landmarks:
            return None
        h, w = rgb.shape[:2]
        lm = res.face_landmarks[0]
        p3 = np.array([[q.x, q.y, q.z] for q in lm], np.float32)
        p2 = p3[:, :2] * np.array([w, h], np.float32)
        M = np.array(res.facial_transformation_matrixes[0], np.float64).reshape(4, 4)
        yaw, pitch, roll = _euler_from_matrix(M)
        bs = {c.category_name: float(c.score) for c in res.face_blendshapes[0]} if res.face_blendshapes else {}
        return Detection(p2, p3, M, yaw, pitch, roll, bs, w, h)

    def close(self):
        self._lm.close()


# ---------------------------------------------------------------- ağırlıklar
def nose_mask_from_front(det: Detection, radius_ratio: float = 0.42) -> np.ndarray:
    """Ön görünümden burun noktaları: burun ucuna uzaklığı < oran × dış kantus mesafesi
    ve nasion ile subnasale arasında kalanlar. Tüm görünümlerde aynı maske kullanılır."""
    p = det.pts3d * np.array([det.width, det.height, det.width])
    icd = np.linalg.norm(p[OUTER_CANTHUS_R] - p[OUTER_CANTHUS_L])
    d = np.linalg.norm(p - p[NOSE_TIP], axis=1)
    y0, y1 = p[NASION, 1] - 0.05 * icd, p[SUBNASALE, 1] + 0.08 * icd
    m = (d < radius_ratio * icd) & (p[:, 1] > y0) & (p[:, 1] < y1)
    m[NASION] = m[NOSE_TIP] = m[SUBNASALE] = True
    m[468:] = False
    return m


def view_weights(det: Detection, n: int = 478) -> np.ndarray:
    """Görünüm başına nokta ağırlığı: iris hariç; yan görünümde uzak taraf konturu 0, yakın taraf 0,5."""
    w = np.ones(n, np.float32)
    w[468:] = 0.0
    oval = np.array(FACE_OVAL)
    if abs(det.yaw_deg) < 20:
        w[oval] = 0.5
        return w
    tip_x = det.pts2d[NOSE_TIP, 0]
    dx = det.pts2d[oval, 0] - tip_x
    # Baş dönünce burun ucu bir kenara yaklaşır; o taraftaki kontur yüzün arkasında kalır.
    span_neg, span_pos = -dx.min(), dx.max()
    far = dx < 0 if span_neg < span_pos else dx > 0
    w[oval[far]] = 0.0
    w[oval[~far]] = 0.5
    return w


# ---------------------------------------------------------------- MediaPipe → FLAME
def load_mp_embedding(path: Path = MP_EMBEDDING):
    """FLAME sitesindeki mediapipe_landmark_embedding.npz → fit.Embedding.
    Lisans notu: ARCHITECTURE §19 — geliştirmede kullanılır, README'de işaretlenir; B planı kendi eşlememiz."""
    from .fit import Embedding

    d = np.load(path, allow_pickle=True)
    keys = set(d.files)
    face = d["lmk_face_idx"] if "lmk_face_idx" in keys else d["face_idx"]
    bary = d["lmk_b_coords"] if "lmk_b_coords" in keys else d["bary_coords"]
    mp_idx = d["landmark_indices"] if "landmark_indices" in keys else d["mediapipe_idx"]
    return Embedding(lmk_idx=np.asarray(mp_idx, np.int64), face_idx=np.asarray(face, np.int64),
                     bary=np.asarray(bary, np.float32))

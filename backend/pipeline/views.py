"""Girdi fotoğraflarını sınıflandırma ve adlandırma (görev 1-3, jüri güncellemesi). Sahip: Efsun.

Fotoğraflar her açıdan, sırasız ve etiketsiz gelebilir. Her fotoğraf için:
  - yüz bulundu ve |yaw| ≤ FACE_MAX_YAW → "face": yüz noktalarıyla FLAME fit'ine girer,
  - yüz yok ya da çok yandan, öğrenilmiş baş pozu (WHENet) profile yakın → "profile": profil siluet hizalaması,
  - kalanlar (arka, arka çapraz, üst) → "silhouette": poz siluet + WHENet önseliyle bulunur (pipeline.silpose).

Adlandırma geriye uyumlu: kullanıcının verdiği yuva adı (front/right45/left45/right90/left90) korunur. Etiketsiz
fotoğrafa en yakın boş yuvanın adı verilir; doldurulamayanlar p01, p02, ... olur.

    photos, warnings = classify(inputs, landmarker, segmenter, headpose)

inputs: {yuva: Path} (eski sözleşme) ve/veya {"photos": [Path, ...]}; tanınmayan anahtarlar da etiketsiz fotoğraf.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SLOTS = ("front", "right45", "left45", "right90", "left90")
FACE_SLOTS = ("front", "right45", "left45")
SKIP_KEYS = ("video", "video_frames")
FACE_MAX_YAW = 65.0           # MediaPipe yüz noktaları bundan yanda güvenilmez (uzak yarı yüz kapanır)
CHECK_YAW = 50.0             # MediaPipe |yaw| bundan büyükse WHENet'le profil mi diye bakılır
PROFILE_YAW = (65.0, 115.0)   # |yaw| bu aralıkta ve yüz yok → profil siluet hizalaması
SLOT_YAW = {"front": 0.0, "right45": 45.0, "left45": -45.0, "right90": 90.0, "left90": -90.0}
ROTATIONS = (2, 1, 3)        # np.rot90 k (saat yönü tersine 90°·k): önce 180°, sonra iki yan
SLOT_TOL = {"front": 22.0, "right45": 22.0, "left45": 22.0, "right90": 25.0, "left90": 25.0}


@dataclass
class Photo:
    name: str                       # görünüm adı: yuva adı ya da pNN
    path: Path | None
    img: np.ndarray
    f35: float | None
    kind: str                       # face | profile | silhouette
    yaw: float | None               # yaw > 0 → kişinin sağı görünür
    pitch: float | None
    source: str                     # mediapipe | whenet
    hint: str | None = None         # kullanıcının verdiği yuva
    det: object | None = None       # landmarks.Detection (face)
    mask: np.ndarray | None = None  # kişi olasılığı (gerekince)
    info: dict = field(default_factory=dict)

    def summary(self) -> dict:
        return {"name": self.name, "file": self.path.name if self.path else None, "kind": self.kind,
                "yaw_deg": None if self.yaw is None else round(float(self.yaw), 1),
                "pitch_deg": None if self.pitch is None else round(float(self.pitch), 1),
                "source": self.source, "hint": self.hint, **self.info}


def _items(inputs: dict) -> list[tuple[str | None, Path]]:
    out = []
    for k, v in inputs.items():
        if k in SKIP_KEYS or v is None:
            continue
        if k == "photos":
            out += [(None, Path(p)) for p in v]
        elif k in SLOTS:
            out.append((k, Path(v)))
        elif isinstance(v, (str, Path)):
            out.append((None, Path(v)))
    return out


def classify(inputs: dict, lmk, seg, hp=None) -> tuple[list[Photo], list[dict]]:
    """→ (fotoğraflar, uyarılar). Yüz bulunan hiç fotoğraf yoksa ValueError("NO_FACE")."""
    from .landmarks import load_image

    warnings: list[dict] = []
    photos: list[Photo] = []
    for hint, path in _items(inputs):
        img, f35 = load_image(path)
        det = None if hint in ("right90", "left90") else lmk.detect(img)   # ±90°'de MediaPipe yüz bulmaz
        rot = 0
        if det is None and hint not in ("right90", "left90") and isinstance(img, np.ndarray):
            # Baş aşağı ya da yan çevrilmiş fotoğraf (EXIF'siz): döndürüp yeniden dene (sağlamlık testi, görev 10)
            for k in ROTATIONS:
                d = lmk.detect(np.ascontiguousarray(np.rot90(img, k)))
                if d is not None and abs(d.yaw_deg) <= FACE_MAX_YAW and abs(d.roll_deg) < 30:
                    img, det, rot = np.ascontiguousarray(np.rot90(img, k)), d, 90 * k
                    warnings.append({"code": "PHOTO_ROTATED", "severity": "info",
                                     "message": f"Bir fotoğraf {90 * k}° döndürülmüş görünüyor; düzelttik."})
                    break
        if det is not None and abs(det.yaw_deg) > CHECK_YAW and hp is not None and seg is not None:
            # Profile yakın fotoğrafta MediaPipe yaw'ı küçük gösterir (Talha sağ 90°: MediaPipe 61°, WHENet 82°)
            # ve uzak yarı yüzün noktaları uydurmadır → WHENet de profil diyorsa profil say
            try:
                m0 = seg.person_mask(img)
                if abs(hp.estimate(img, m0)[0]) >= PROFILE_YAW[0] + 5:
                    det = None
            except Exception:  # noqa: BLE001
                pass
        if det is not None and abs(det.yaw_deg) <= FACE_MAX_YAW:
            photos.append(Photo(hint or "", path, img, f35, "face", det.yaw_deg, det.pitch_deg, "mediapipe",
                                hint, det, info={"rotated_deg": rot} if rot else {}))
            continue
        mask = seg.person_mask(img) if seg is not None else None
        yaw = pitch = None
        src = "hint"
        if hp is not None and mask is not None:
            try:
                yaw, pitch, conf = hp.estimate(img, mask)
                src = "whenet"
            except Exception:  # noqa: BLE001 — önsel yoksa yuva ipucu / siluet araması
                yaw = None
        if hint in ("right90", "left90"):
            if yaw is not None and np.sign(yaw) != np.sign(SLOT_YAW[hint]) and abs(yaw) > 45:
                warnings.append({"code": "SWAPPED", "severity": "info",
                                 "message": f"{hint} fotoğrafı öteki yandan çekilmiş görünüyor; düzelttik."})
                hint = "left90" if hint == "right90" else "right90"
            yaw = SLOT_YAW[hint] if yaw is None else yaw
            photos.append(Photo("", path, img, f35, "profile", yaw, pitch, src, hint, None, mask))
            continue
        if hint in FACE_SLOTS:
            warnings.append({"code": "NO_FACE_VIEW", "severity": "warn",
                             "message": f"{hint} fotoğrafında yüz bulunamadı; siluetle kullanılacak."})
        kind = "profile" if yaw is not None and PROFILE_YAW[0] <= abs(yaw) <= PROFILE_YAW[1] else "silhouette"
        photos.append(Photo("", path, img, f35, kind, yaw, pitch, src, None, None, mask))

    if not any(p.kind == "face" for p in photos):
        raise ValueError("NO_FACE")
    _name(photos, warnings)
    return photos, warnings


def _name(photos: list[Photo], warnings: list[dict]) -> None:
    """Yuva adları: önce kullanıcı ipuçları, sonra en yakın açı; kalanlar pNN. Her türden en çok bir yuva."""
    taken: set[str] = set()
    # 45° ipuçlarında yön hatası (MediaPipe yaw işaretiyle): ikisi de terse dönükse yer değiştir
    r = next((p for p in photos if p.hint == "right45" and p.kind == "face"), None)
    l_ = next((p for p in photos if p.hint == "left45" and p.kind == "face"), None)
    if r and l_ and r.yaw < 0 < l_.yaw:
        r.hint, l_.hint = "left45", "right45"
        warnings.append({"code": "SWAPPED", "severity": "info",
                         "message": "Sağ ve sol fotoğraflar yer değiştirmiş görünüyor; düzelttik."})
    for p in photos:
        ok = p.hint and p.hint not in taken and ((p.kind == "face") == (p.hint in FACE_SLOTS))
        if ok:
            p.name = p.hint
            taken.add(p.hint)
    for slot in SLOTS:                                          # boş yuvaya en yakın etiketsiz fotoğraf
        if slot in taken:
            continue
        want = "face" if slot in FACE_SLOTS else "profile"
        cand = [p for p in photos if not p.name and p.kind == want and p.yaw is not None
                and abs(p.yaw - SLOT_YAW[slot]) <= SLOT_TOL[slot]]
        if cand:
            best = min(cand, key=lambda p: abs(p.yaw - SLOT_YAW[slot]) + 0.5 * abs(p.pitch or 0.0))
            best.name = slot
            taken.add(slot)
    if "front" not in taken:                                    # ön yoksa en düz yüz referans olur
        faces = [p for p in photos if p.kind == "face" and p.name in ("", None)] or \
                [p for p in photos if p.kind == "face"]
        best = min(faces, key=lambda p: abs(p.yaw))
        if best.name:
            taken.discard(best.name)
        best.name = "front"
        taken.add("front")
        warnings.append({"code": "NO_FRONT", "severity": "warn",
                         "message": f"Ön fotoğraf yok; en düz yüz ({best.yaw:+.0f}°) referans alındı."})
    k = 1
    for p in photos:
        if not p.name:
            if p.kind == "profile":                             # her yanda tek profil; fazlası siluet görünümü
                p.kind = "silhouette"
            p.name = f"p{k:02d}"
            k += 1

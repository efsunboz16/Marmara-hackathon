"""Video → eksik açılar için kareler (GOREVLER §9 görev 8). Sahip: Backend (Üye2).

Video tek tur çekim (kişinin etrafında ya da kişi başını çeviriyor). Kareler sırayla çözülür (atlama yavaş:
4K'da kare başına ~1,5 sn), saniyede SAMPLE_HZ kare küçültülüp MediaPipe ile yaw/pitch ölçülür.
- Fotoğraf da varsa yalnız EKSİK yuvalar (front, right45, left45, right90, left90) videodan doldurulur: tam bir
  fotoğraf seti videoyla da aynı modeli verir (video karesinde EXIF odak yok, 16:9 kırpık; fotoğraf daha iyi).
- Yalnız video varsa her BIN_DEG derecelik yaw dilimine en keskin kare: 5-10 sn'lik turda 8-9 farklı açı.
Seçilen kareler iş klasörüne pNN.jpg olarak yazılır; açıları views.resolve yeniden ölçer (fotoğrafla aynı yol).
Odak: video karesinde EXIF yok; hat 26 mm önselinden başlar ve odağı ancak az oynatabilir (fit logf). Telefotoyla
(~1,4 m) çekilen videoda 26 mm "35 cm'den güçlü perspektif" demek: kafatası siluette küçük kalıyor, saç kabuğu
38-39 mm'ye (fotoğrafta 15-24) ve kafa ~%10 büyüyordu. lens_f35: video dosyasındaki lens türü (Honor
`com.honor.lens.model = back_tele`, iPhone "telephoto") → 80 mm; aynı işte fotoğraf varsa onların EXIF odağı.
Ölçüm (4 video, 80 mm): saç medyanı 25,8-39,1 → 14,6-25,9 mm; Efsun'un videosu fotoğraf modeliyle aynı boyda.
Video dosyasındaki konum (GPS) okunmaz; kareler yeni JPEG olarak yazılır.
Görüntü saklanmaz, loglanmaz; kareler işle birlikte silinir. Yalnız açı sayıları iş durumunda döner.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

SAMPLE_HZ = 4.0        # saniyede ölçülen kare (5 sn'lik 4K video: ~6 sn çözme + ~1 sn tespit)
MAX_SAMPLES = 60       # uzun videoda örnekleme seyrekleşir
STORE_SIDE = 1536      # hat görüntüleri zaten bu boya küçültüyor (pipeline/landmarks.MAX_SIDE)
DETECT_SIDE = 1024
BIN_DEG = 15.0
SHARP_MIN = 0.5        # en keskin adayın bu oranından bulanık kare seçilmez (hareket bulanıklığı)
F35_TELE_MM = 80.0     # telefoto lens (geliştirme seti telefonunun fotoğraf EXIF'i; 4 videoda doğrulandı)
LENS_SCAN = 4 << 20    # meta veri (moov/udta) dosyanın başında ya da sonunda: yalnız bu kadarı okunur
TARGET = {"front": 0.0, "right45": 45.0, "left45": 45.0, "right90": 90.0, "left90": 90.0}


def _resize(rgb: np.ndarray, side: int) -> np.ndarray:
    import cv2  # noqa: PLC0415

    s = side / max(rgb.shape[:2])
    return cv2.resize(rgb, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else rgb


def sample_frames(path: Path, detect) -> list[dict]:
    """→ [{t, rgb (STORE_SIDE), sharp, kind, yaw_deg, pitch_deg, roll_deg}] yalnız yüzü bulunan kareler.
    detect(rgb) → Detection | None (MediaPipe; kilit çağıranda)."""
    import cv2  # noqa: PLC0415

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return []
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step = max(1, int(round(fps / SAMPLE_HZ)))
    if n > step * MAX_SAMPLES:
        step = int(np.ceil(n / MAX_SAMPLES))
    out, i = [], 0
    try:
        while cap.grab():
            if i % step == 0:
                ok, bgr = cap.retrieve()
                if ok:
                    rgb = _resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), STORE_SIDE)
                    det = detect(_resize(rgb, DETECT_SIDE))
                    if det is not None:
                        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                        out.append({"t": round(i / fps, 2), "rgb": rgb,
                                    "sharp": float(cv2.Laplacian(gray, cv2.CV_64F).var()), "kind": "face",
                                    "yaw_deg": round(det.yaw_deg, 1), "pitch_deg": round(det.pitch_deg, 1),
                                    "roll_deg": round(det.roll_deg, 1), "side": None})
            i += 1
    finally:
        cap.release()
    return out


def _sharp_enough(frames: list[dict]) -> list[dict]:
    if not frames:
        return []
    best = max(f["sharp"] for f in frames)
    return [f for f in frames if f["sharp"] >= SHARP_MIN * best]


def pick_bins(frames: list[dict], pitch_max: float) -> list[dict]:
    """Yalnız video: her BIN_DEG yaw dilimine (merkez 0, ±15, …) dilim merkezine en yakın keskin kare."""
    best: dict[int, tuple[float, dict]] = {}
    for f in _sharp_enough([f for f in frames if abs(f["pitch_deg"]) <= pitch_max]):
        b = int(np.round(f["yaw_deg"] / BIN_DEG))
        d = abs(f["yaw_deg"] - b * BIN_DEG)
        if b not in best or d < best[b][0]:
            best[b] = (d, f)
    return [best[b][1] for b in sorted(best)]


def pick_missing(frames: list[dict], missing: list[str], label) -> dict[str, dict]:
    """Fotoğraflarda olmayan yuvalar → {yuva: kare}. label(ölçüm) → yuva adı (views.label, aynı eşikler)."""
    out: dict[str, dict] = {}
    used: set[int] = set()
    cands = _sharp_enough(frames)
    for slot in missing:
        best = None
        for k, f in enumerate(cands):
            if k in used or label(f) != slot:
                continue
            d = abs(abs(f["yaw_deg"]) - TARGET[slot])
            if best is None or d < best[0]:
                best = (d, k)
        if best is not None:
            used.add(best[1])
            out[slot] = cands[best[1]]
    return out


def lens_f35(path: Path) -> float | None:
    """Video dosyasındaki lens türü → 35 mm eşdeğeri odak önseli; bilinmiyorsa None (hat önseli)."""
    import re  # noqa: PLC0415

    p = Path(path)
    n = p.stat().st_size
    with open(p, "rb") as f:
        blob = f.read(LENS_SCAN)
        if n > LENS_SCAN:
            f.seek(max(LENS_SCAN, n - LENS_SCAN))
            blob += f.read()
    return F35_TELE_MM if re.search(rb"back_tele|telephoto", blob, re.IGNORECASE) else None


def photo_f35(paths) -> float | None:
    """Fotoğrafların EXIF 35 mm odağı (medyan; görüntü çözülmez). Yoksa None."""
    from PIL import Image  # noqa: PLC0415

    vals = []
    for p in paths:
        try:
            with Image.open(p) as im:
                v = im.getexif().get_ifd(0x8769).get(41989)
            if v:
                vals.append(float(v))
        except Exception:  # noqa: BLE001
            pass
    return float(np.median(vals)) if vals else None


def write_frame(rgb: np.ndarray, path: Path, f35_mm: float | None = None) -> None:
    """JPEG; f35_mm verilirse EXIF FocalLengthIn35mmFilm (hat odak önseli, pipeline/landmarks.load_image)."""
    from PIL import Image  # noqa: PLC0415

    img = Image.fromarray(rgb)
    if f35_mm:
        exif = Image.Exif()
        exif.get_ifd(0x8769)[41989] = int(round(f35_mm))
        img.save(path, "JPEG", quality=95, exif=exif.tobytes())
    else:
        img.save(path, "JPEG", quality=95)

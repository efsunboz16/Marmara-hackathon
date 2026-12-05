"""Fotoğraf kalite kontrolü ve dosya doğrulama (ARCHITECTURE §8.4, F2). Sahip: Backend (Üye2).

check_photo: MediaPipe (pipeline.landmarks) ile yaw/pitch/roll, yuva tespiti, bulanıklık, ışık, yüz oranı,
EXIF odak + iris ile çekim mesafesi, ifade. Yanıt şekli §12.2 ile sabit. Görüntü saklanmaz ve loglanmaz.
MULTI_FACE ve GLASSES yok (num_faces=1; gözlük için model yok).
"""

from __future__ import annotations

import io
import threading

import numpy as np

from errors import ApiError

PHOTO_SLOTS = ("front", "right45", "left45", "right90", "left90")
REQUIRED_SLOTS = ("front", "right45", "left45")
MAX_PHOTO = 25 * 1024 * 1024
MAX_VIDEO = 200 * 1024 * 1024


def sniff(data: bytes) -> str | None:
    """Dosya adına değil içeriğe bakar."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"):
            return "heic"
        return "video"                      # mp4 / mov (isom, mp42, qt  ...)
    return None


def validate_photo(data: bytes, field: str) -> str:
    if len(data) > MAX_PHOTO:
        raise ApiError("FILE_TOO_LARGE", "Fotoğraf 25 MB'tan büyük.", field)
    kind = sniff(data)
    if kind not in ("jpg", "png", "heic"):
        raise ApiError("BAD_FILE_TYPE", "Bu dosya bir fotoğraf değil (JPG, PNG veya HEIC olmalı).", field)
    return kind


def validate_video(data: bytes, field: str = "video") -> None:
    if len(data) > MAX_VIDEO:
        raise ApiError("FILE_TOO_LARGE", "Video 200 MB'tan büyük.", field)
    if sniff(data) != "video":
        raise ApiError("BAD_FILE_TYPE", "Bu dosya bir video değil (MP4 veya MOV olmalı).", field)


# ---------------------------------------------------------------- check-photo (§8.4, §12.2)
# Eşikler: §8.4 ilk değerleri; geliştirme seti (4 kişi × 5 açı + Honor telefoto) ile ayarlandı.
TH = {
    "front_yaw": 12.0, "diag_min": 30.0, "diag_max": 60.0, "profile_min": 70.0, "profile_split": 65.0,
    "pitch": 15.0, "roll": 12.0, "blur": 60.0, "dark": 70.0, "bright": 200.0, "overexp": 0.05,
    "uneven": 1.6, "small_face": 0.20, "min_dist_cm": 60.0, "low_res": 720,
    "smile": 0.4, "blink": 0.5, "jaw": 0.2,
}
SLOT_TR = {"front": "ön", "right45": "sağ 45°", "left45": "sol 45°", "right90": "sağ profil", "left90": "sol profil"}
MSG = {
    "NO_FACE": "Bu fotoğrafta yüz bulamadık. Yüzünüz kadrajın ortasında ve açıkta olsun.",
    "NO_FACE_PROFILE": "Profilde yüz noktaları bulunamadı; bu normal, profil siluetle kullanılır.",
    "TILT": "Başınızı dik tutun; çene ne yukarı ne aşağı.",
    "BLUR": "Fotoğraf bulanık. Telefonu sabit tutup yeniden çekin.",
    "DARK": "Işık yetersiz. Yüzünüze eşit ışık gelecek bir yerde çekin.",
    "BRIGHT": "Fotoğraf çok parlak. Yüzünüze eşit ışık gelecek bir yerde çekin.",
    "UNEVEN_LIGHT": "Yüzünüzün bir tarafı karanlık. Işığa karşıdan bakın.",
    "SMALL_FACE": "Yüzünüz küçük görünüyor. Yakınlaştırın (2-3x) ya da biraz yaklaşın (ama 60 cm'den yakın değil).",
    "TOO_CLOSE": "Çok yakından çekilmiş (~{d} cm); burun olduğundan büyük görünebilir. 1-1,5 m'den, yakınlaştırarak çekin.",
    "EXPRESSION": "Nötr ifadeyle, gözler açık ve ağız kapalı çekin.",
    "LOW_RES": "Fotoğraf çözünürlüğü düşük.",
    "NO_EXIF": "Fotoğraf bilgileri (EXIF) yok; mesajlaşma uygulamaları bunu siler. Fotoğrafı telefondan kabloyla aktarın.",
}

_LMK = None
_LMK_LOCK = threading.Lock()


def _landmarker():
    global _LMK
    if _LMK is None:
        from pipeline.landmarks import Landmarker   # noqa: PLC0415 — MediaPipe yalnız gerekince yüklenir
        _LMK = Landmarker()
    return _LMK


def _w(code: str, severity: str = "warn", message: str | None = None) -> dict:
    return {"code": code, "severity": severity, "message": message or MSG[code]}


def detect_slot(yaw: float) -> str:
    """Yaw → yuva. right45 = kişinin sağ yanı görünür (pipeline.real.RIGHT_YAW_SIGN)."""
    from pipeline.real import RIGHT_YAW_SIGN   # noqa: PLC0415

    a = abs(yaw)
    if a < 15:
        return "front"
    side = "right" if yaw * RIGHT_YAW_SIGN > 0 else "left"
    return f"{side}45" if a < TH["profile_split"] else f"{side}90"


def _angle_warnings(slot: str, yaw: float, detected: str) -> list[dict]:
    a, side = abs(yaw), slot[:-2] if slot != "front" else None
    if slot == "front":
        if a > TH["front_yaw"]:
            return [_w("WRONG_ANGLE", message="Bu fotoğraf ön için fazla yan. Kameraya düz bakın.")]
        return []
    if detected != "front" and not detected.startswith(side):
        other = "sol" if side == "right" else "sağ"
        return [_w("SWAPPED", message=f"Bu fotoğrafta yüzün {other} tarafı görünüyor; "
                                      f"{SLOT_TR[slot]} yerine {other} yuvasına ait olabilir.")]
    turn = "sola" if side == "right" else "sağa"      # kişinin sağ yanı için başı sola çevirir
    if slot.endswith("45"):
        if a < TH["diag_min"]:
            return [_w("WRONG_ANGLE", message=f"Bu fotoğraf {SLOT_TR[slot]} için fazla düz ({a:.0f}°). "
                                              f"Başınızı biraz daha {turn} çevirin (hedef ~45°).")]
        if a > TH["diag_max"]:
            return [_w("WRONG_ANGLE", message=f"Bu fotoğraf {SLOT_TR[slot]} için fazla yan ({a:.0f}°). "
                                              f"Başınızı biraz geri çevirin (hedef ~45°).")]
        return []
    if a < TH["profile_min"]:                          # 90 yuvası, yüz bulundu ve az dönük
        return [_w("WRONG_ANGLE", message=f"Bu fotoğraf {SLOT_TR[slot]} için yeterince yan değil ({a:.0f}°). "
                                          f"Tam yandan çekin.")]
    return []


def _measure(rgb, det, f35):
    """Yüz bölgesinden sayılar. Görüntü saklanmaz, loglanmaz."""
    import cv2   # noqa: PLC0415

    h, w = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    P = det.pts2d[:468]
    x0, y0 = np.maximum(P.min(0).astype(int), 0)
    x1, y1 = np.minimum(P.max(0).astype(int), [w, h])
    face = gray[y0:y1, x0:x1]
    fs = cv2.resize(face, (256, max(1, round(256 * face.shape[0] / max(face.shape[1], 1)))), interpolation=cv2.INTER_AREA)
    r = max(2, int(0.06 * (x1 - x0)))

    def patch(i):
        cx, cy = det.pts2d[i].astype(int)
        return float(gray[max(cy - r, 0):cy + r, max(cx - r, 0):cx + r].mean())

    iris = det.iris_diameter_px()
    dist_cm = (f35 / 36.0 * max(w, h)) * 11.7 / iris / 10 if f35 and iris > 0 else None
    bs = det.blendshapes
    return {
        "blur": float(cv2.Laplacian(fs, cv2.CV_64F).var()),
        "brightness": float(face.mean()),
        "overexposed": float((face > 245).mean()),
        "face_ratio": float((y1 - y0) / h),
        "cheeks": (patch(50), patch(280)),             # kişinin sağ / sol yanağı
        "dist_cm": dist_cm,
        "smile": (bs.get("mouthSmileLeft", 0) + bs.get("mouthSmileRight", 0)) / 2,
        "blink": (bs.get("eyeBlinkLeft", 0) + bs.get("eyeBlinkRight", 0)) / 2,
        "jaw": bs.get("jawOpen", 0),
    }


SILHOUETTE_MSG = {   # yuva verilmeden (§9.1, açısız yükleme) yüz bulunamayınca; anahtar views.label
    "right90": ("info", "Yüz noktaları bulunamadı; sağ profil olarak siluetiyle kullanılacak."),
    "left90": ("info", "Yüz noktaları bulunamadı; sol profil olarak siluetiyle kullanılacak."),
    "back": ("info", "Yüz görünmüyor (arka ya da üst); siluetiyle ek görünüm olarak kullanılacak. En az bir "
                     "fotoğraf yüzü önden göstermeli."),
    None: ("warn", "Bu fotoğrafta yüz bulamadık ve açısını çıkaramadık. Yüzünüz açıkta ve kadrajda olsun."),
}


def check_photo(data: bytes, slot: str | None = None) -> dict:
    """§12.2 yanıtı. Uyarılar akışı durdurmaz; yalnız ön/45° yuvada yüz yoksa `block`.
    slot yoksa (§9.1 açısız yükleme) açıyı bulur, hiçbir fotoğrafı engellemez; detected_slot views.label ile
    işin yuva atamasıyla aynı eşiklerden gelir (top/bottom/back dahil)."""
    import views   # noqa: PLC0415 — views quality'yi içe aktarır

    kind = validate_photo(data, "file")
    out = {"slot": slot, "ok": True, "face_found": False, "kind": None, "detected_slot": None, "yaw_deg": None,
           "pitch_deg": None, "roll_deg": None, "blur": None, "brightness": None, "face_ratio": None,
           "neutral": None, "warnings": []}
    warns = out["warnings"]
    if kind == "heic":
        warns.append(_w("HEIC", "info", "HEIC fotoğraf sunucuda kontrol edilemedi; JPG olarak çekmeniz önerilir."))
        return out
    from pipeline.landmarks import load_image   # noqa: PLC0415

    try:
        rgb, f35 = load_image(io.BytesIO(data))
    except Exception:  # noqa: BLE001
        raise ApiError("BAD_FILE_TYPE", "Fotoğraf açılamadı.", "file") from None
    if min(rgb.shape[:2]) < TH["low_res"]:
        warns.append(_w("LOW_RES"))
    if not f35:
        warns.append(_w("NO_EXIF", "info"))
    with _LMK_LOCK:
        det = _landmarker().detect(rgb)
    if det is None:
        side, _, frac = views.silhouette_side(rgb)
        detected = views.label({"kind": "silhouette", "side": side, "skin_frac": frac})
        out |= {"kind": "silhouette", "detected_slot": detected}
        if slot is None:
            sev, msg = SILHOUETTE_MSG[detected]
            warns.append(_w("NO_FACE", sev, msg))
        elif slot.endswith("90"):
            warns.append(_w("NO_FACE", "info", MSG["NO_FACE_PROFILE"]))
        else:
            warns.append(_w("NO_FACE", "block"))
            out["ok"] = False
        return out

    m = _measure(rgb, det, f35)
    detected = views.label({"kind": "face", "yaw_deg": det.yaw_deg, "pitch_deg": det.pitch_deg})
    out |= {"face_found": True, "kind": "face", "detected_slot": detected, "yaw_deg": round(det.yaw_deg, 1),
            "pitch_deg": round(det.pitch_deg, 1), "roll_deg": round(det.roll_deg, 1), "blur": round(m["blur"], 1),
            "brightness": round(m["brightness"], 1), "face_ratio": round(m["face_ratio"], 3)}
    if slot is not None:                               # elle seçilen yuva: açı ona uyuyor mu (eski eşikler, §8.4)
        warns += _angle_warnings(slot, det.yaw_deg, detect_slot(det.yaw_deg))
    slot = slot or detected                            # aşağıdaki kurallar için yuva yerine bulunan açı
    tilted_on_purpose = slot in ("top", "bottom")      # açısız yüklemede üst/alt fotoğrafı bilerek eğik
    if not tilted_on_purpose and (abs(det.pitch_deg) > TH["pitch"] or abs(det.roll_deg) > TH["roll"]):
        warns.append(_w("TILT"))
    if m["blur"] < TH["blur"]:
        warns.append(_w("BLUR"))
    if m["brightness"] < TH["dark"]:
        warns.append(_w("DARK"))
    elif m["brightness"] > TH["bright"] or m["overexposed"] > TH["overexp"]:
        warns.append(_w("BRIGHT"))
    if slot == "front" and min(m["cheeks"]) > 0 and max(m["cheeks"]) / min(m["cheeks"]) > TH["uneven"]:
        warns.append(_w("UNEVEN_LIGHT"))
    if m["face_ratio"] < TH["small_face"]:
        warns.append(_w("SMALL_FACE", "info"))
    if m["dist_cm"] is not None and m["dist_cm"] < TH["min_dist_cm"] and not slot.endswith("90"):
        warns.append(_w("TOO_CLOSE", message=MSG["TOO_CLOSE"].format(d=round(m["dist_cm"]))))
    out["neutral"] = m["smile"] <= TH["smile"] and m["blink"] <= TH["blink"] and m["jaw"] <= TH["jaw"]
    if not out["neutral"]:
        warns.append(_w("EXPRESSION"))
    return out

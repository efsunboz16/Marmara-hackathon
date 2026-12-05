"""Fotoğraf kalite kontrolü ve dosya doğrulama (ARCHITECTURE §8.4, F2). Sahip: Backend (Üye2).

Şu an yalnız dosya tipi + basit parlaklık var. MediaPipe ile yaw/pitch/roll, yuva doğrulama,
bulanıklık ve §8.4'teki 14 uyarı kodu Üye2 tarafından eklenecek. Yanıt şekli §12.2 ile sabit.
"""

from __future__ import annotations

import io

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


def check_photo(data: bytes, slot: str) -> dict:
    """§12.2 yanıtı. TODO(Üye2): MediaPipe poz, yuva tespiti, blur, yüz oranı, ifade."""
    kind = validate_photo(data, "file")
    brightness = None
    warnings = []
    if kind in ("jpg", "png"):
        try:
            from PIL import Image, ImageStat
            img = Image.open(io.BytesIO(data)).convert("L")
            brightness = round(ImageStat.Stat(img).mean[0], 1)
            if brightness < 60:
                warnings.append({"code": "DARK", "severity": "warn",
                                 "message": "Fotoğraf karanlık. Daha aydınlık bir yerde çekin."})
        except Exception:  # noqa: BLE001
            pass
    return {
        "slot": slot, "ok": not any(w["severity"] == "block" for w in warnings),
        "detected_slot": None, "yaw_deg": None, "pitch_deg": None, "roll_deg": None,
        "blur": None, "brightness": brightness, "face_ratio": None, "neutral": None,
        "warnings": warnings,
    }

"""Öğrenilmiş geniş açılı baş pozu (görev 3): WHENet, 360° yaw (arkadan da). Sahip: Efsun.

Yüz bulunmayan fotoğrafta (arka, arka çapraz, profil) siluet pozu önden/arkadan simetrik olduğu için tek başına
belirsiz; WHENet kaba açıyı verir, pipeline.silpose onu siluetle inceltir.

    hp = HeadPose(); yaw, pitch, guven = hp.estimate(rgb, kişi_maskesi)

yaw işareti bizim sözleşmemizde: yaw > 0 → kişinin SAĞ yanı görünür (MediaPipe, `right45` ile aynı; WHENet'in
kendi işaretinin tersi). Geliştirme setinde (4 kişi × ön/45°/90°, doğru cevap nokta fit'i ve profil hizalaması)
ortalama yaw hatası 6,3°. Arka görünümde ölçülmedi (veri yok).

Model: WHENet (Zhou & Gregson 2020, BSD-3-Clause), int8 TFLite, NXP dönüşümü (MIT): huggingface.co/nxp/whenet-imx
→ backend/models/whenet/whenet.tflite. Çalıştırıcı: ai-edge-litert. Eğitim verisi 300W-LP + CMU Panoptic (araştırma).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

WHENET = Path(__file__).resolve().parents[1] / "models" / "whenet" / "whenet.tflite"
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def head_crop(rgb: np.ndarray, conf: np.ndarray, k: float = 1.0) -> np.ndarray:
    """Kişi maskesinden baş kutusu (kare): tepe + en geniş baş genişliği × 1,25 yükseklik."""
    import cv2

    from .profile import largest_component

    m = largest_component(conf > 0.5)
    rows = np.flatnonzero(m.any(1))
    if len(rows) == 0:
        return rgb
    top = int(rows[0])
    wid = m.sum(1).astype(np.float64)
    hw = max(float(wid[top: top + int(wid[top: top + 400].max())].max()), 10.0)
    hh = 1.25 * hw
    xs = m[top: int(top + hh)].nonzero()[1]
    xc, yc = float(xs.mean()), top + hh / 2
    side = int(k * hh)
    x0, y0 = int(xc - side / 2), int(yc - side / 2)
    pad = side
    big = cv2.copyMakeBorder(rgb, pad, pad, pad, pad, cv2.BORDER_CONSTANT)
    return big[y0 + pad: y0 + pad + side, x0 + pad: x0 + pad + side]


class HeadPose:
    def __init__(self, model_path: Path = WHENET):
        from ai_edge_litert.interpreter import Interpreter

        if not Path(model_path).exists():
            raise FileNotFoundError(f"{model_path} yok (huggingface.co/nxp/whenet-imx)")
        self._it = Interpreter(str(model_path))
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]
        self._out = self._it.get_output_details()

    def _deq(self, o):
        a = self._it.get_tensor(o["index"]).astype(np.float32)[0]
        s, z = o["quantization"]
        return (a - z) * s if s else a

    def estimate(self, rgb: np.ndarray, conf: np.ndarray) -> tuple[float, float, float]:
        """→ (yaw°, pitch°, güven 0-1: yaw dağılımının en yüksek olasılığı)."""
        import cv2

        x = cv2.resize(head_crop(rgb, conf), (224, 224)).astype(np.float32) / 255.0
        x = (x - MEAN) / STD
        s, z = self._in["quantization"]
        x = np.round(x / s + z) if s else x
        self._it.set_tensor(self._in["index"], x[None].astype(self._in["dtype"]))
        self._it.invoke()
        outs = [self._deq(o) for o in self._out]
        y = next(o for o in outs if len(o) == 120)
        p = [o for o in outs if len(o) == 66]

        def sm(v):
            e = np.exp(v - v.max())
            return e / e.sum()

        py = sm(y)
        ang = np.radians(np.arange(120) * 3.0 - 180.0 + 1.5)
        yaw = float(np.degrees(np.arctan2((py * np.sin(ang)).sum(), (py * np.cos(ang)).sum())))   # dairesel ortalama
        pitch = float((sm(p[0]) * (np.arange(66) * 3.0 - 99.0 + 1.5)).sum()) if p else 0.0
        return -yaw, pitch, float(py.max())

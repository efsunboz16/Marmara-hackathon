// 6 standart görünüm (ARCHITECTURE §8.11, §12.6). Sahip: Üye3.
// Kamera konumu = hedef + D·(−sinθ·cosφ, sinφ, cosθ·cosφ); θ azimut, φ yükseklik. Birim: m.

export const VIEW_LABELS = {
  front: 'Ön',
  right45: 'Sağ 45°',
  right90: 'Sağ profil',
  left45: 'Sol 45°',
  left90: 'Sol profil',
  bottom: 'Alttan',
}

export function cameraPose(meta, viewId) {
  const v = meta.views[viewId]
  const th = (v.azimuth_deg * Math.PI) / 180
  const ph = (v.elevation_deg * Math.PI) / 180
  const D = meta.camera.distance_mm / 1000
  const t = meta.camera.target.map((x) => x / 1000)
  return {
    position: [t[0] - D * Math.sin(th) * Math.cos(ph), t[1] + D * Math.sin(ph), t[2] + D * Math.cos(th) * Math.cos(ph)],
    target: t,
    fov: meta.camera.fov_deg,
  }
}

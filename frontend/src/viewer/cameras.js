// 6 standart görünüm (ARCHITECTURE §8.11, §12.6) + isteğe bağlı arka/üst (GOREVLER §9 görev 12). Sahip: Talha.
// Kamera konumu = hedef + D·(−sinθ·cosφ, sinφ, cosθ·cosφ); θ azimut, φ yükseklik. Birim: m.

/** Standart görünümler: pafta ve teslim bunları kullanır (sıra ve adlar sözleşmede). */
export const VIEW_LABELS = {
  front: 'Ön',
  right45: 'Sağ 45°',
  right90: 'Sağ profil',
  left45: 'Sol 45°',
  left90: 'Sol profil',
  bottom: 'Alttan',
}

/**
 * Ek görünümler: yalnız ekranda (pafta 6 standart görünümde kalır). Saç kabuğu ve arka/üst fotoğraflar geldiğinden
 * beri kafanın arkası ve tepesi de modelde. meta.views aynı adla tanım verirse o kullanılır.
 * `target_offset_mm`: hedefi kafa merkezine doğru kaydırır (meta.camera.target burun yüksekliğinde, yüzün önünde).
 */
export const EXTRA_VIEWS = {
  back: { label: 'Arka', azimuth_deg: 180, elevation_deg: 0, target_offset_mm: [0, 15, -50] },
  top: { label: 'Üstten', azimuth_deg: 0, elevation_deg: 60, target_offset_mm: [0, 25, -45] },
}

/** Ek görünümler hangi modelde anlamlı: kafanın tamamı olan FLAME topolojisinde (yedek model yalnız yüz maskesi). */
export function extraViewIds(meta) {
  const topo = meta?.topology?.name ?? ''
  return topo.startsWith('flame') ? Object.keys(EXTRA_VIEWS) : []
}

function viewDef(meta, viewId) {
  const v = meta.views?.[viewId] ?? EXTRA_VIEWS[viewId]
  if (!v) throw new Error(`Bilinmeyen görünüm: ${viewId}`)
  return v
}

export function cameraPose(meta, viewId) {
  const v = viewDef(meta, viewId)
  const th = (v.azimuth_deg * Math.PI) / 180
  const ph = (v.elevation_deg * Math.PI) / 180
  const D = meta.camera.distance_mm / 1000
  const off = v.target_offset_mm ?? [0, 0, 0]
  const t = meta.camera.target.map((x, i) => (x + off[i]) / 1000)
  return {
    position: [t[0] - D * Math.sin(th) * Math.cos(ph), t[1] + D * Math.sin(ph), t[2] + D * Math.cos(th) * Math.cos(ph)],
    target: t,
    fov: meta.camera.fov_deg,
  }
}

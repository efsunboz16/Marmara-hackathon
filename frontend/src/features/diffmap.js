// Öncesi/sonrası mm fark haritası (F16, ARCHITECTURE §6). Sahip: Talha. Saf fonksiyonlar.
// Değer = köşenin yer değiştirmesinin ÖNCESİ yüzey normali üzerindeki bileşeni (mm):
//   + dışarı (büyütme, dolgu), − içeri (küçültme, törpüleme), 0 değişmedi.
// Renk: zıt yönlü ölçek, mavi (içeri) ↔ nötr gri ↔ kırmızı (dışarı); iki kol eşit (dataviz kuralı).

/** Alan ağırlıklı köşe normalleri (topo). P: konumlar, faces: topo üçgen indisleri. */
export function topoNormals(P, faces) {
  const N = new Float32Array(P.length)
  for (let f = 0; f + 2 < faces.length; f += 3) {
    const a = 3 * faces[f], b = 3 * faces[f + 1], c = 3 * faces[f + 2]
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2]
    const vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2]
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx
    for (const i of [a, b, c]) {
      N[i] += nx
      N[i + 1] += ny
      N[i + 2] += nz
    }
  }
  for (let i = 0; i < N.length; i += 3) {
    const l = Math.hypot(N[i], N[i + 1], N[i + 2]) || 1
    N[i] /= l
    N[i + 1] /= l
    N[i + 2] /= l
  }
  return N
}

/** Köşe başına işaretli yer değiştirme (mm): (sonrası − öncesi) · n_öncesi. */
export function signedDisplacement(base, edited, faces, normals = topoNormals(base, faces)) {
  const out = new Float32Array(base.length / 3)
  for (let v = 0; v < out.length; v++) {
    const i = 3 * v
    out[v] = (edited[i] - base[i]) * normals[i] + (edited[i + 1] - base[i + 1]) * normals[i + 1]
      + (edited[i + 2] - base[i + 2]) * normals[i + 2]
  }
  return out
}

/**
 * Ölçek: simetrik [−max, +max]. max en az 1 mm, 0,5 mm'ye yukarı yuvarlı (lejant okunaklı kalsın).
 * peak = mutlak değeri en büyük köşe (işaretiyle); outward/inward = en çok dışarı (≥ 0) ve en çok içeri (≤ 0).
 */
export function diffScale(signed) {
  let peak = 0
  let vertex = -1
  let outward = 0
  let inward = 0
  for (let v = 0; v < signed.length; v++) {
    const d = signed[v]
    if (Math.abs(d) > Math.abs(peak)) {
      peak = d
      vertex = v
    }
    if (d > outward) outward = d
    if (d < inward) inward = d
  }
  return { max: Math.max(1, Math.ceil(Math.abs(peak) * 2 - 1e-9) / 2), peak, vertex, outward, inward }
}

// Renkler (sRGB hex): dataviz varsayılan paleti, zıt yönlü çift mavi ↔ kırmızı, nötr orta nokta.
export const DIFF_COLORS = { inward: '#1757ac', neutral: '#efefef', outward: '#c62f30' }

const hexToLinear = (hex) => [1, 3, 5].map((i) => {
  const c = parseInt(hex.slice(i, i + 2), 16) / 255
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
})
const LIN = Object.fromEntries(Object.entries(DIFF_COLORS).map(([k, v]) => [k, hexToLinear(v)]))

/** Değer → doğrusal RGB [0..1] (three.js köşe rengi doğrusal ister). |v| < 0,05 mm: tam nötr. */
export function divergingColor(v, max) {
  const t = Math.min(1, Math.abs(v) / max)
  if (t < 0.05 / max) return LIN.neutral.slice()
  const pole = v < 0 ? LIN.inward : LIN.outward
  const s = Math.sqrt(t) // küçük değişimler de görünsün (0,5 mm'lik törpüleme kaybolmasın)
  return LIN.neutral.map((n, k) => n + (pole[k] - n) * s)
}

/** GLB köşe renk dizisi (doğrusal RGB), meta.topology.glb_to_topo ile. */
export function diffColors(signed, max, glbToTopo) {
  const out = new Float32Array(glbToTopo.length * 3)
  for (let g = 0; g < glbToTopo.length; g++) out.set(divergingColor(signed[glbToTopo[g]], max), 3 * g)
  return out
}

/** Lejant için CSS gradyanı (soldan sağa: −max → 0 → +max), aynı karekök eğrisiyle. */
export function legendGradient(steps = 8) {
  const stops = []
  const hex = (lin) => '#' + lin.map((c) => {
    const s = c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055
    return Math.round(Math.min(1, Math.max(0, s)) * 255).toString(16).padStart(2, '0')
  }).join('')
  for (let i = 0; i <= 2 * steps; i++) {
    const v = (i - steps) / steps
    stops.push(`${hex(divergingColor(v, 1))} ${((i / (2 * steps)) * 100).toFixed(1)}%`)
  }
  return `linear-gradient(to right, ${stops.join(', ')})`
}

// Klinik ölçümler (ARCHITECTURE §12.9). Sahip: Üye4. Konumlar topo, mm.
// TODO(Üye4): ölçüm tanımlarını klinik literatürle doğrula; profil görünümünde çizgileri çiz.

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const norm = (a) => Math.hypot(a[0], a[1], a[2])
const get = (P, i) => [P[3 * i], P[3 * i + 1], P[3 * i + 2]]

function angle(a, o, b) {
  const u = sub(a, o)
  const v = sub(b, o)
  const c = (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (norm(u) * norm(v))
  return (Math.acos(Math.max(-1, Math.min(1, c))) * 180) / Math.PI
}

const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d

/** → {nasofrontal_deg, nasolabial_deg, goode_ratio, nasal_length_mm} */
export function measurements(positions, meta) {
  const L = (n) => get(positions, meta.landmarks[n].v)
  const al = L('alar_crease_l')
  const ar = L('alar_crease_r')
  const alarZ = (al[2] + ar[2]) / 2
  const prn = L('pronasale')
  const nas = L('nasion')
  const col = meta.landmarks.columella ? L('columella') : prn
  return {
    nasofrontal_deg: round(angle(L('glabella'), nas, prn), 1),
    nasolabial_deg: round(angle(col, L('subnasale'), L('labrale_superius')), 1),
    goode_ratio: round((prn[2] - alarZ) / norm(sub(prn, nas)), 3),
    nasal_length_mm: round(norm(sub(nas, L('subnasale'))), 1),
  }
}

export const MEASUREMENT_LABELS = {
  nasofrontal_deg: 'Alın-burun açısı (°)',
  nasolabial_deg: 'Burun-dudak açısı (°)',
  goode_ratio: 'Goode oranı',
  nasal_length_mm: 'Burun uzunluğu (mm)',
}

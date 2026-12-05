// Klinik ölçümler ve ölçüm çizgileri (ARCHITECTURE §8.7, §12.9, §18.3). Sahip: Talha.
// Konumlar topo köşeleri, mm. Kafa çerçevesi: +X kişinin solu, +Y yukarı, +Z ileri (Frankfort).
// Bilgi amaçlıdır; klinik tavsiye değildir.

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const norm = (a) => Math.hypot(a[0], a[1], a[2])
const get = (P, i) => [P[3 * i], P[3 * i + 1], P[3 * i + 2]]

/** a-o-b açısı (derece), o tepe noktası. */
export function angle(a, o, b) {
  const u = sub(a, o)
  const v = sub(b, o)
  const c = (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (norm(u) * norm(v))
  return (Math.acos(Math.max(-1, Math.min(1, c))) * 180) / Math.PI
}

const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d

function points(positions, meta) {
  const L = (n) => get(positions, meta.landmarks[n].v)
  const al = L('alar_crease_l')
  const ar = L('alar_crease_r')
  const prn = L('pronasale')
  return {
    g: L('glabella'),
    n: L('nasion'),
    r: L('rhinion'),
    prn,
    col: meta.landmarks.columella ? L('columella') : prn,
    sn: L('subnasale'),
    ls: L('labrale_superius'),
    // Kanat tabanı ortası (orta hat), Goode payının başlangıcı.
    ac: [(al[0] + ar[0]) / 2, (al[1] + ar[1]) / 2, (al[2] + ar[2]) / 2],
  }
}

/**
 * → {nasofrontal_deg, nasolabial_deg, goode_ratio, nasal_length_mm}
 * - Alın-burun: glabella-nasion doğrusu ile nasion-rhinion (sırt teğeti) arası açı.
 * - Burun-dudak: subnasale tepede; kolumella ile labrale superius arası açı.
 * - Goode: kanat tabanından uca Frankfort'a paralel (Z) uzaklık / nasion-pronasale.
 * - Burun boyu: nasion-subnasale (n-sn). #8 "kök-uç uzunluğu" aracı ise n-prn ölçer.
 */
export function measurements(positions, meta) {
  const p = points(positions, meta)
  return {
    nasofrontal_deg: round(angle(p.g, p.n, p.r), 1),
    nasolabial_deg: round(angle(p.col, p.sn, p.ls), 1),
    goode_ratio: round((p.prn[2] - p.ac[2]) / norm(sub(p.prn, p.n)), 3),
    nasal_length_mm: round(norm(sub(p.n, p.sn)), 1),
  }
}

export const MEASUREMENT_LABELS = {
  nasofrontal_deg: 'Alın-burun açısı (°)',
  nasolabial_deg: 'Burun-dudak açısı (°)',
  goode_ratio: 'Goode oranı (uç çıkıklığı)',
  nasal_length_mm: 'Burun boyu, n-sn (mm)',
}

/**
 * İki ayrı referans (araştırma notu: docs/progress/talha.md, 5 Aralık 19:30):
 * - typical: nüfusta tipik aralık. Ölçümle AYNI nokta yöntemiyle ölçülmüş çalışmanın ortalama ± 1 SS'si,
 *   iki cinsiyetin birleşimi (uygulama cinsiyeti bilmiyor). Renk (yeşil/turuncu) buna göre.
 * - aesthetic: cerrahi estetik hedef (klinik literatür, teğet yöntemi). Çoğu insan bunun dışındadır;
 *   "sonrası" değerinin hedefe yaklaşıp yaklaşmadığını görmek için ayrı sütunda gösterilir.
 * null: güvenilir kaynak yok (renksiz).
 */
const MOSHKELGOSHA = 'Moshkelgosha ve ark. 2015 (2D profil fotoğrafı, nokta yöntemi, n=240, 16-18 yaş, İran)'
export const MEASUREMENT_REFS = {
  nasofrontal_deg: {
    // E 138,2 ± 7,9; K 140,7 ± 5,1 (glabella-nasion-pronasale)
    typical: { min: 130, max: 146, note: `Tipik: E 138 ± 8°, K 141 ± 5°. ${MOSHKELGOSHA}` },
    aesthetic: { min: 115, max: 130, note: 'Estetik hedef: E 120-130°, K 115-125° (Zojaji 2019; teğet yöntemi)' },
  },
  nasolabial_deg: {
    // E 107,3 ± 12,0; K 111,2 ± 7,9 (kolumella-subnasale-labrale superius)
    typical: { min: 95, max: 119, note: `Tipik: E 107 ± 12°, K 111 ± 8°. ${MOSHKELGOSHA}` },
    aesthetic: { min: 90, max: 105, note: 'Estetik hedef: E 90-95°, K 100-105° (Zojaji 2019)' },
  },
  goode_ratio: {
    typical: null, // nokta yöntemiyle nüfus normu bulunamadı
    aesthetic: { min: 0.55, max: 0.6, note: 'Estetik hedef 0,55-0,60 (Goode; birincil kaynak doğrulanamadı)' },
  },
  nasal_length_mm: { typical: null, aesthetic: null },
}

const inBand = (b, v) => v >= b.min && v <= b.max

/** Tipik aralığa göre: 'in', 'out' ya da null (bant yok / değer yok). Renk bunu kullanır. */
export function measurementStatus(key, value) {
  const band = MEASUREMENT_REFS[key]?.typical
  if (!band || !Number.isFinite(value)) return null
  return inBand(band, value) ? 'in' : 'out'
}

/** Estetik hedefe göre: true (hedefte), false (dışında) ya da null (hedef yok / değer yok). */
export function inAestheticTarget(key, value) {
  const band = MEASUREMENT_REFS[key]?.aesthetic
  if (!band || !Number.isFinite(value)) return null
  return inBand(band, value)
}

/** Tabloda göstermek için "130–146" biçiminde bant metni; yoksa "—". */
export function bandText(band) {
  return band ? `${band.min}–${band.max}` : '—'
}

/**
 * Profil görünümünde çizilecek ölçüm çizgileri.
 * → [{id, value, status, segments: [[p, q], ...] (mm), anchor: etiket noktası (mm)}]
 */
export function measurementLines(positions, meta) {
  const p = points(positions, meta)
  const m = measurements(positions, meta)
  // Goode payı: kanat tabanından Z ekseni boyunca ucun derinliğine kadar.
  const goodeEnd = [p.ac[0], p.ac[1], p.prn[2]]
  const lines = {
    nasofrontal_deg: { segments: [[p.g, p.n], [p.n, p.r]], anchor: p.n },
    nasolabial_deg: { segments: [[p.col, p.sn], [p.sn, p.ls]], anchor: p.sn },
    goode_ratio: { segments: [[p.ac, goodeEnd], [p.n, p.prn]], anchor: goodeEnd },
    nasal_length_mm: { segments: [[p.n, p.sn]], anchor: [(p.n[0] + p.sn[0]) / 2, (p.n[1] + p.sn[1]) / 2, (p.n[2] + p.sn[2]) / 2] },
  }
  return Object.entries(lines).map(([id, l]) => ({ id, value: m[id], status: measurementStatus(id, m[id]), ...l }))
}

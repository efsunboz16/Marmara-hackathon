// PDF pafta (F17, ARCHITECTURE §8.5): öncesi/sonrası karşılaştırma sayfaları. Sahip: Talha.
// Sayfa 1: 6 standart görünüm × öncesi/sonrası + yapılan değişiklikler + ölçüm tablosu.
// Sayfa 2: ayrıntı — sağ profilde ölçüm çizgileri (öncesi/sonrası) + fark haritası (ön, sağ 45°).
//
// jsPDF'in yerleşik fontlarında Türkçe karakter (ş, ğ, ı, İ) yok. Bu yüzden her sayfa önce tarayıcı
// tuvaline çizilir (sistem fontu) ve PDF'e tek görüntü olarak girer.
import { jsPDF } from 'jspdf'
import { VIEW_LABELS } from '../viewer/cameras'
import { diffColors, diffScale, legendGradient, signedDisplacement, topoNormals } from './diffmap'
import { bandText, MEASUREMENT_LABELS, MEASUREMENT_REFS, measurementStatus } from '../tools/measure'

const PAGE_W = 1754 // A4 yatay, 150 dpi
const PAGE_H = 1240
const M = 56 // kenar boşluğu (px)
const INK = '#1b1f24'
const MUTED = '#5b6270'
const RULE = '#d9dce1'
const STATUS = { in: '#1d6b38', out: '#b0620a' }
const VIEW_ORDER = ['front', 'right45', 'right90', 'left45', 'left90', 'bottom']

const UNIT = { mm: 'mm', deg: '°', '%': '%' }
const fmtNum = (v, d = 1) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d).replace('.', ',')
export const fmtTool = (v, unit) => `${fmtNum(v)}${unit === 'deg' ? '' : ' '}${UNIT[unit] ?? unit}`
const fmtPlain = (v, d) => (Number.isFinite(v) ? v.toFixed(d).replace('.', ',') : '—')

/** "kemer −2,0 mm (ölçülen −1,9 mm)" satırları; pafta ve testler için saf. */
export function changeLines(final) {
  if (!final?.length) return ['Değişiklik yok (model düzenlenmemiş).']
  return final.map((f) => {
    const m = Number.isFinite(f.measured) ? ` (ölçülen ${fmtTool(f.measured, f.unit)})` : ''
    return `${f.label}: ${fmtTool(f.value, f.unit)}${m}`
  })
}

function page() {
  const c = document.createElement('canvas')
  c.width = PAGE_W
  c.height = PAGE_H
  const g = c.getContext('2d')
  g.fillStyle = '#ffffff'
  g.fillRect(0, 0, PAGE_W, PAGE_H)
  g.textBaseline = 'alphabetic'
  return { c, g }
}

const font = (g, px, weight = 400) => { g.font = `${weight} ${px}px system-ui, "Segoe UI", Arial, sans-serif` }

function text(g, s, x, y, { px = 22, weight = 400, color = INK, align = 'left' } = {}) {
  font(g, px, weight)
  g.fillStyle = color
  g.textAlign = align
  g.fillText(s, x, y)
}

function header(g, title, meta) {
  text(g, title, M, M + 30, { px: 34, weight: 700 })
  text(g, meta, PAGE_W - M, M + 30, { px: 22, color: MUTED, align: 'right' })
  g.fillStyle = RULE
  g.fillRect(M, M + 50, PAGE_W - 2 * M, 2)
}

function footer(g, note) {
  g.fillStyle = RULE
  g.fillRect(M, PAGE_H - M - 34, PAGE_W - 2 * M, 1)
  text(g, note, M, PAGE_H - M - 8, { px: 17, color: MUTED })
}

function image(g, canvas, x, y, w, h) {
  g.drawImage(canvas, x, y, w, h)
  g.strokeStyle = RULE
  g.lineWidth = 1
  g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
}

function measurementTable(g, x, y, w, before, after) {
  const cols = [0, 0.42, 0.56, 0.7, 0.85].map((f) => x + f * w)
  const heads = ['Ölçüm', 'Öncesi', 'Sonrası', 'Tipik', 'Estetik hedef']
  heads.forEach((h, i) => text(g, h, cols[i], y, { px: 19, weight: 600, color: MUTED }))
  let yy = y + 34
  for (const [k, label] of Object.entries(MEASUREMENT_LABELS)) {
    const d = k === 'goode_ratio' ? 3 : 1
    const { typical, aesthetic } = MEASUREMENT_REFS[k]
    text(g, label, cols[0], yy, { px: 20 })
    text(g, fmtPlain(before?.[k], d), cols[1], yy, { px: 20, weight: 600, color: STATUS[measurementStatus(k, before?.[k])] ?? INK })
    text(g, fmtPlain(after?.[k], d), cols[2], yy, { px: 20, weight: 600, color: STATUS[measurementStatus(k, after?.[k])] ?? INK })
    text(g, bandText(typical).replaceAll('.', ','), cols[3], yy, { px: 18, color: MUTED })
    text(g, bandText(aesthetic).replaceAll('.', ','), cols[4], yy, { px: 18, color: MUTED })
    yy += 32
  }
  text(g, 'Renk: tipik aralık (nüfus ortalaması ± 1 SS); yeşil içinde, turuncu dışında.', x, yy + 6, { px: 16, color: MUTED })
}

/**
 * Pafta PDF'ini üretir. Görüntüleyicinin geçici durumunu (ölçüm çizgileri, fark haritası) değiştirir;
 * çağıran sonra kendi durumunu geri yüklemelidir (Editor bunu yapar).
 * @returns {{ blob: Blob, base64: string, filename: string }}
 */
export function buildPafta({ viewer, overlay, meta, base, edited, faces, changes, measBefore, measAfter }) {
  const subject = changes.subject
  const when = changes.created_at.replace('T', ' ').slice(0, 16)
  const metaLine = `${subject} · ${when} · model düzeyi: ${changes.model.level ?? '—'}`
  const note = 'Bilgi amaçlıdır, klinik tavsiye değildir. Model ve ölçümler 3B rekonstrüksiyondan; ölçek iris çapıyla (±%5-6).'

  // Sayfa 1 için temiz görüntü: çizgi ve fark haritası kapalı.
  overlay?.setVisible(false)
  viewer.setDiffColors(null)

  const p1 = page()
  header(p1.g, 'Burun simülasyonu — öncesi / sonrası', metaLine)
  const labelW = 120
  const gap = 12
  const cell = Math.floor((PAGE_W - 2 * M - labelW - 5 * gap) / 6)
  const top = M + 100
  VIEW_ORDER.forEach((id, i) => {
    const x = M + labelW + i * (cell + gap)
    text(p1.g, VIEW_LABELS[id], x + cell / 2, top - 12, { px: 20, weight: 600, align: 'center' })
    image(p1.g, viewer.renderView(id, 'before', 512), x, top, cell, cell)
    image(p1.g, viewer.renderView(id, 'after', 512), x, top + cell + gap, cell, cell)
  })
  text(p1.g, 'Öncesi', M, top + cell / 2, { px: 22, weight: 700 })
  text(p1.g, 'Sonrası', M, top + cell + gap + cell / 2, { px: 22, weight: 700 })

  const tablesY = top + 2 * cell + gap + 60
  text(p1.g, 'Yapılan değişiklikler', M, tablesY, { px: 22, weight: 700 })
  changeLines(changes.final).slice(0, 12).forEach((line, i) => text(p1.g, line, M, tablesY + 36 + i * 30, { px: 20 }))
  text(p1.g, 'Ölçümler', PAGE_W / 2, tablesY, { px: 22, weight: 700 })
  measurementTable(p1.g, PAGE_W / 2, tablesY + 36, PAGE_W / 2 - M, measBefore, measAfter)
  footer(p1.g, note)

  // Sayfa 2: ayrıntı.
  const p2 = page()
  header(p2.g, 'Ayrıntı — ölçüm çizgileri ve fark haritası', metaLine)
  const big = Math.floor((PAGE_W - 2 * M - 3 * gap) / 4)
  const y2 = M + 110
  overlay?.update(base, edited, meta)
  overlay?.setView('right90')
  overlay?.setVisible(true)
  const shots = [['Sağ profil, öncesi (ölçüm çizgileri)', 'right90', 'before'], ['Sağ profil, sonrası (ölçüm çizgileri)', 'right90', 'after']]
  shots.forEach(([label, id, which], i) => {
    const x = M + i * (big + gap)
    text(p2.g, label, x, y2 - 12, { px: 18, weight: 600 })
    image(p2.g, viewer.renderView(id, which, 768), x, y2, big, big)
  })
  overlay?.setVisible(false)

  const signed = signedDisplacement(base, edited, faces, topoNormals(base, faces))
  const scale = diffScale(signed)
  viewer.setDiffColors(diffColors(signed, scale.max, meta.topology.glb_to_topo))
  ;[['Fark haritası, ön', 'front'], ['Fark haritası, sağ 45°', 'right45']].forEach(([label, id], i) => {
    const x = M + (i + 2) * (big + gap)
    text(p2.g, label, x, y2 - 12, { px: 18, weight: 600 })
    image(p2.g, viewer.renderView(id, 'after', 768), x, y2, big, big)
  })
  viewer.setDiffColors(null)

  // Fark haritası lejantı (renk çubuğu + yazılı değerler; renk tek başına bilgi taşımaz).
  const lx = M + 2 * (big + gap)
  const ly = y2 + big + 40
  const lw = 2 * big + gap
  const grad = p2.g.createLinearGradient(lx, 0, lx + lw, 0)
  for (const stop of legendGradient().match(/#[0-9a-f]{6} [\d.]+%/g)) {
    const [hex, pct] = stop.split(' ')
    grad.addColorStop(parseFloat(pct) / 100, hex)
  }
  p2.g.fillStyle = grad
  p2.g.fillRect(lx, ly, lw, 16)
  text(p2.g, `−${fmtPlain(scale.max, 1)} mm`, lx, ly + 42, { px: 18 })
  text(p2.g, '0', lx + lw / 2, ly + 42, { px: 18, align: 'center' })
  text(p2.g, `+${fmtPlain(scale.max, 1)} mm`, lx + lw, ly + 42, { px: 18, align: 'right' })
  text(p2.g, 'mavi: içeri (küçültme)', lx, ly + 70, { px: 17, color: MUTED })
  text(p2.g, 'kırmızı: dışarı (büyütme)', lx + lw, ly + 70, { px: 17, color: MUTED, align: 'right' })
  const extremes = scale.peak === 0 ? 'Değişiklik yok.'
    : `En çok içeri: ${scale.inward < -0.05 ? `${fmtNum(scale.inward)} mm` : '—'}   ·   En çok dışarı: ${scale.outward > 0.05 ? `${fmtNum(scale.outward)} mm` : '—'}`
  text(p2.g, extremes, lx, ly + 104, { px: 20, weight: 600 })
  text(p2.g, 'Ölçüm çizgileri: alın-burun, burun-dudak, Goode, burun boyu (n-sn). Değerler sayfa 1 tablosunda.', M, y2 + big + 56, { px: 17, color: MUTED })
  footer(p2.g, note)

  const pdf = new jsPDF({ orientation: 'landscape', unit: 'mm', format: 'a4', compress: true })
  pdf.addImage(p1.c, 'JPEG', 0, 0, 297, 210, undefined, 'FAST')
  pdf.addPage('a4', 'landscape')
  pdf.addImage(p2.c, 'JPEG', 0, 0, 297, 210, undefined, 'FAST')
  const buf = pdf.output('arraybuffer')
  return { blob: new Blob([buf], { type: 'application/pdf' }), base64: arrayBufferToBase64(buf), filename: `${subject}_pafta.pdf` }
}

export function arrayBufferToBase64(buf) {
  const bytes = new Uint8Array(buf)
  let s = ''
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(s)
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

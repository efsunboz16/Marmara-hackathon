// changes.json üretimi ve doğrulaması (ARCHITECTURE §12.7, §8.5). Sahip: Talha.
// TODO(Talha): pafta.js (jsPDF, 6 görünüm × öncesi/sonrası) → pafta_pdf_base64.
import { localIso } from '../tools/history'
import { clampToolValue, measureProbe, toolById } from '../tools/noseTools'

export async function sha256Hex(arrayBuffer) {
  const h = await crypto.subtle.digest('SHA-256', arrayBuffer)
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

const r = (x, d = 2) => Math.round(x * 10 ** d) / 10 ** d
const decimals = (step) => Math.max(0, Math.ceil(-Math.log10(step || 1) - 1e-9))

/** Teslim dosya adlarındaki kişi etiketi (backend ile aynı kural): harf, rakam, _ ve -; en çok 32. */
export const SUBJECTS = ['kisi1', 'kisi2', 'kisi3']
export const safeSubject = (s) => (/^[A-Za-z0-9_-]{1,32}$/.test(s ?? '') ? s : 'kisi1')

/**
 * Geometriden ölçülen değer, aracın kendi biriminde.
 * symmetrize (%): asimetrideki azalma yüzdesi; ötekiler: probe farkı (mm / derece).
 */
function measuredValue(tool, meta, base, edited) {
  const before = measureProbe(base, meta, tool.id)
  const after = measureProbe(edited, meta, tool.id)
  if (tool.type === 'symmetrize') return before > 1e-9 ? r((1 - after / before) * 100, 1) : 0
  return r(after - before)
}

/**
 * @param {object} p
 * @param {object} p.meta meta.json
 * @param {object} p.job iş durumu (job_id, level)
 * @param {Record<string,number>} p.values son araç değerleri
 * @param {Array} p.history createHistory().entries()
 * @param {Float32Array} p.base düzenlenmemiş topo konumları (mm)
 * @param {Float32Array} p.edited düzenlenmiş topo konumları (mm)
 * @param {object} p.measBefore / p.measAfter measurements() çıktıları
 * @param {string} p.glbSha256
 * @param {number} p.maxDisplacementMm
 * @param {string} [p.subject] kisi1 | kisi2 | kisi3 (dosya adları buna göre)
 */
export function buildChanges({ meta, job, values, history, base, edited, measBefore, measAfter, glbSha256,
  maxDisplacementMm, subject = 'kisi1', now = localIso }) {
  const subj = safeSubject(subject)
  // Sıra meta.tools sırası (kaydırma sırasından bağımsız); değer applyTools ile aynı sınırlamadan geçer.
  const final = meta.tools
    .map((t) => ({ t, v: Number(clampToolValue(t, values?.[t.id] ?? 0).toFixed(decimals(t.step))) }))
    .filter(({ v }) => v !== 0)
    .map(({ t, v }) => ({
      tool: t.id, label: t.label, value: v, unit: t.unit, range: [t.min, t.max],
      measured: measuredValue(t, meta, base, edited),
    }))
  return {
    schema: 'prosicht.changes/1',
    subject: subj,
    created_at: now(),
    model: { file: `${subj}_original.glb`, sha256: glbSha256, job_id: job.job_id, level: job.level },
    units: { length: 'mm', angle: 'deg', model: 'm' },
    frame: '+X kişinin solu, +Y yukarı, +Z ileri; Frankfort',
    scale: { method: meta.scale?.method ?? null, uncertainty_pct: meta.scale?.uncertainty_pct ?? null },
    final,
    history: history.map((e) => ({ seq: e.seq, tool: e.tool, from: e.from, to: e.to, t: e.t })),
    measurements: { before: measBefore, after: measAfter },
    max_displacement_mm: r(maxDisplacementMm),
    app_version: '0.1.0',
  }
}

const ISO_LOCAL = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)$/
const isNum = (x) => typeof x === 'number' && Number.isFinite(x)

/**
 * §12.7 şema denetimi. → hata metinleri dizisi (boşsa geçerli).
 * Teslimden önce Editor'de çağrılır; testlerde mock_changes.json ve buildChanges çıktısı için kullanılır.
 */
export function validateChanges(c, meta = null) {
  const e = []
  const need = (cond, msg) => cond || e.push(msg)
  need(c?.schema === 'prosicht.changes/1', 'schema prosicht.changes/1 değil')
  need(/^[A-Za-z0-9_-]{1,32}$/.test(c?.subject ?? ''), 'subject geçersiz')
  need(ISO_LOCAL.test(c?.created_at ?? ''), 'created_at ISO 8601 değil')
  need(c?.model?.file === `${c?.subject}_original.glb`, 'model.file subject ile uyuşmuyor')
  need(/^[0-9a-f]{64}$/.test(c?.model?.sha256 ?? ''), 'model.sha256 64 haneli hex değil')
  need(typeof c?.model?.job_id === 'string', 'model.job_id yok')
  need(c?.units?.length === 'mm' && c?.units?.angle === 'deg' && c?.units?.model === 'm', 'units yanlış')
  need(Array.isArray(c?.final), 'final dizi değil')
  for (const f of c?.final ?? []) {
    const t = meta ? toolById(meta, f.tool) : null
    need(isNum(f.value) && f.value !== 0, `final.${f.tool}: değer 0 ya da sayı değil`)
    need(Array.isArray(f.range) && f.value >= f.range[0] && f.value <= f.range[1], `final.${f.tool}: aralık dışı`)
    need(isNum(f.measured), `final.${f.tool}: measured sayı değil`)
    if (meta) need(t && t.unit === f.unit && t.min === f.range[0] && t.max === f.range[1], `final.${f.tool}: meta ile uyuşmuyor`)
  }
  need(Array.isArray(c?.history), 'history dizi değil')
  ;(c?.history ?? []).forEach((h, i) => {
    need(h.seq === i + 1, `history[${i}].seq ${i + 1} olmalı`)
    need(isNum(h.from) && isNum(h.to) && h.from !== h.to, `history[${i}]: from/to`)
    need(ISO_LOCAL.test(h.t ?? ''), `history[${i}].t ISO 8601 değil`)
  })
  for (const k of ['before', 'after']) {
    const m = c?.measurements?.[k]
    need(m && ['nasofrontal_deg', 'nasolabial_deg', 'goode_ratio', 'nasal_length_mm'].every((x) => isNum(m[x])),
      `measurements.${k} eksik`)
  }
  need(isNum(c?.max_displacement_mm) && c.max_displacement_mm >= 0, 'max_displacement_mm')
  // Tutarlılık: her aracın son değeri, geçmişteki son "to" ile aynı olmalı (geçmişte yoksa 0).
  const last = {}
  for (const h of c?.history ?? []) last[h.tool] = h.to
  for (const f of c?.final ?? []) need(Math.abs((last[f.tool] ?? 0) - f.value) < 1e-6, `final.${f.tool}: geçmişle tutarsız`)
  for (const [tool, v] of Object.entries(last)) {
    if (v !== 0) need((c?.final ?? []).some((f) => f.tool === tool), `history'de ${tool}=${v} ama final'de yok`)
  }
  return e
}

export function downloadJson(obj, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 2)], { type: 'application/json' }))
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

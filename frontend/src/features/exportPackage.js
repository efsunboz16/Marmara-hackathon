// changes.json üretimi (ARCHITECTURE §12.7). Sahip: Üye4.
// TODO(Üye4): pafta.js (jsPDF, 6 görünüm × öncesi/sonrası) → pafta_pdf_base64.
import { clampToolValue, measureProbe, toolById } from '../tools/noseTools'

export async function sha256Hex(arrayBuffer) {
  const h = await crypto.subtle.digest('SHA-256', arrayBuffer)
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

const r = (x, d = 2) => Math.round(x * 10 ** d) / 10 ** d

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
 */
export function buildChanges({ meta, job, values, history, base, edited, measBefore, measAfter, glbSha256,
  maxDisplacementMm, subject = 'kisi1' }) {
  // applyTools ile aynı sınırlama: JSON'daki değer geometriye uygulanan değerle aynı olsun.
  const final = Object.entries(values)
    .map(([id, raw]) => {
      const t = toolById(meta, id)
      return { id, t, v: clampToolValue(t, raw) }
    })
    .filter(({ v }) => v)
    .map(({ id, t, v }) => ({
      tool: id, label: t.label, value: v, unit: t.unit, range: [t.min, t.max],
      measured: r(measureProbe(edited, meta, id) - measureProbe(base, meta, id)),
    }))
  return {
    schema: 'prosicht.changes/1',
    subject,
    created_at: new Date().toISOString(),
    model: { file: `${subject}_original.glb`, sha256: glbSha256, job_id: job.job_id, level: job.level },
    units: { length: 'mm', angle: 'deg', model: 'm' },
    frame: '+X kişinin solu, +Y yukarı, +Z ileri; Frankfort',
    scale: { method: meta.scale?.method, uncertainty_pct: meta.scale?.uncertainty_pct },
    final,
    history,
    measurements: { before: measBefore, after: measAfter },
    max_displacement_mm: r(maxDisplacementMm),
    app_version: '0.1.0',
  }
}

export function downloadJson(obj, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 2)], { type: 'application/json' }))
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

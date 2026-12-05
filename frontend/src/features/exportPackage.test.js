// changes.json (ARCHITECTURE §12.7): üretim + şema denetimi, FLAME ortalama kafada uçtan uca.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { createHistory, localIso } from '../tools/history'
import { measurements } from '../tools/measure'
import { applyTools, gatherFromGlb, maxDisplacement } from '../tools/noseTools'
import { buildChanges, safeSubject, validateChanges } from './exportPackage'

const MOCK = new URL('../../../shared/mock/', import.meta.url)
const meta = JSON.parse(readFileSync(new URL('flame_mean_meta.json', MOCK), 'utf8'))

function glbPositions(buf) {
  const L = buf.readUInt32LE(12)
  const j = JSON.parse(buf.subarray(20, 20 + L).toString())
  const a = j.accessors[j.meshes[0].primitives[0].attributes.POSITION]
  const v = j.bufferViews[a.bufferView]
  const o = buf.byteOffset + 20 + L + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0)
  return new Float32Array(buf.buffer.slice(o, o + a.count * 12))
}
const base = gatherFromGlb(glbPositions(readFileSync(new URL('flame_mean_head.glb', MOCK))), meta)

const SHA = 'a'.repeat(64)
const job = { job_id: 'j_test', level: 'flame' }

/** Editor akışını taklit eder: kaydırıcı bırak (commit), geri al, sıfırla... */
function session(steps, subject) {
  let t = 0
  const h = createHistory(() => localIso(new Date(Date.UTC(2026, 11, 6, 9, 40, t++))))
  let values = {}
  for (const [op, tool, v] of steps) {
    if (op === 'set') {
      h.commit(tool, values[tool] ?? 0, v)
      values = { ...values, [tool]: v }
    } else if (op === 'undo') {
      const r = h.undo()
      values = { ...values, [r.tool]: r.value }
    } else if (op === 'reset') {
      h.reset(values)
      values = {}
    }
  }
  const edited = applyTools(base, meta, values)
  return buildChanges({
    meta, job, values, history: h.entries(), base, edited,
    measBefore: measurements(base, meta), measAfter: measurements(edited, meta),
    glbSha256: SHA, maxDisplacementMm: maxDisplacement(base, edited), subject,
  })
}

describe('localIso', () => {
  it('ofsetli yerel ISO 8601', () => {
    expect(localIso(new Date())).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$/)
  })
})

describe('buildChanges + validateChanges', () => {
  it('tipik oturum şemaya uyar', () => {
    const c = session([['set', 'dorsal_hump', -2], ['set', 'tip_rotation', 10], ['set', 'alar_base_width', -2]])
    expect(validateChanges(c, meta)).toEqual([])
    expect(c.final.map((f) => f.tool)).toEqual(['dorsal_hump', 'tip_rotation', 'alar_base_width'])
    // Birlikte kullanımda araçlar birbirinin ölçüm referansını kaydırabilir (ör. uç kalkıklığı
    // nasion-uç doğrusunu değiştirir → kemer ölçümü −2,0 yerine ~−1,9). measured bu gerçeği yazar.
    for (const f of c.final) expect(Math.abs(f.measured - f.value)).toBeLessThan(0.25 * Math.abs(f.value))
  })

  it('tek araçta measured = value ("X uygula → X ölç")', () => {
    for (const [tool, v] of [['dorsal_hump', -2], ['tip_rotation', 10], ['alar_base_width', -2], ['radix', 1.5]]) {
      const f = session([['set', tool, v]]).final[0]
      expect(f.measured).toBeCloseTo(v, 1)
    }
  })

  it('final sırası meta.tools sırası, kaydırma sırası değil; 0 olanlar yok', () => {
    const c = session([['set', 'alar_base_width', -2], ['set', 'dorsal_hump', -1], ['set', 'radix', 1], ['set', 'radix', 0]])
    const order = meta.tools.map((t) => t.id)
    expect(c.final.map((f) => f.tool)).toEqual(['dorsal_hump', 'alar_base_width'].sort((a, b) => order.indexOf(a) - order.indexOf(b)))
    expect(validateChanges(c, meta)).toEqual([])
  })

  it('geri alma bir kayıttır (from/to ters) ve final ile tutarlıdır', () => {
    const c = session([['set', 'tip_projection', 2], ['set', 'tip_width', -1], ['undo']])
    expect(c.history.map((h) => [h.tool, h.from, h.to])).toEqual([
      ['tip_projection', 0, 2], ['tip_width', 0, -1], ['tip_width', -1, 0],
    ])
    expect(c.final.map((f) => f.tool)).toEqual(['tip_projection'])
    expect(validateChanges(c, meta)).toEqual([])
  })

  it('sıfırla sonrası final boş, geçmiş korunur', () => {
    const c = session([['set', 'dorsal_hump', -2], ['reset']])
    expect(c.final).toEqual([])
    expect(c.history).toHaveLength(2)
    expect(validateChanges(c, meta)).toEqual([])
  })

  it('eğrilik düzeltme ölçümü yüzde (asimetri azalması), mm değil', () => {
    const c = session([['set', 'deviation_correction', 100]])
    const f = c.final.find((x) => x.tool === 'deviation_correction')
    expect(f.unit).toBe('%')
    expect(f.measured).toBeGreaterThanOrEqual(0)
    expect(f.measured).toBeLessThanOrEqual(100)
  })

  it('kişi etiketi dosya adına girer; geçersiz etiket kisi1 olur', () => {
    expect(session([], 'kisi2').model.file).toBe('kisi2_original.glb')
    expect(session([], '../kötü ad').subject).toBe('kisi1')
    expect(safeSubject(undefined)).toBe('kisi1')
  })

  it('denetim bozuk dosyaları yakalar', () => {
    const c = session([['set', 'dorsal_hump', -2]])
    expect(validateChanges({ ...c, final: [{ ...c.final[0], value: -1 }] }, meta).join()).toMatch(/geçmişle tutarsız/)
    expect(validateChanges({ ...c, model: { ...c.model, file: 'kisi9_original.glb' } }, meta).join()).toMatch(/model.file/)
    expect(validateChanges({ ...c, created_at: 'dün' }, meta).join()).toMatch(/created_at/)
    expect(validateChanges({ ...c, final: [{ ...c.final[0], value: 9 }] }, meta).join()).toMatch(/aralık dışı/)
  })
})

describe('shared/mock/mock_changes.json', () => {
  it('şemaya uyar (mock meta ile)', () => {
    const mockMeta = JSON.parse(readFileSync(new URL('mock_meta.json', MOCK), 'utf8'))
    const c = JSON.parse(readFileSync(new URL('mock_changes.json', MOCK), 'utf8'))
    expect(validateChanges(c, mockMeta)).toEqual([])
  })
})

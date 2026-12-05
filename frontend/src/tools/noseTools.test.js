// "1.00 mm uygula → 1.00 mm ölç" sözleşmesi (ARCHITECTURE §6, §12.9) mock kafa üzerinde.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { createHistory } from './history'
import { measurements } from './measure'
import { applyTools, gatherFromGlb, measureProbe, scatterToGlb } from './noseTools'

const MOCK = new URL('../../../shared/mock/', import.meta.url)
const meta = JSON.parse(readFileSync(new URL('mock_meta.json', MOCK), 'utf8'))

/** Küçük GLB okuyucu: ilk mesh'in POSITION dizisi (float32, m). */
function readGlbPositions(buf) {
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength)
  const jsonLen = dv.getUint32(12, true)
  const json = JSON.parse(new TextDecoder().decode(buf.subarray(20, 20 + jsonLen)))
  const binStart = 20 + jsonLen + 8
  const acc = json.accessors[json.meshes[0].primitives[0].attributes.POSITION]
  const view = json.bufferViews[acc.bufferView]
  const off = binStart + (view.byteOffset ?? 0) + (acc.byteOffset ?? 0)
  return new Float32Array(buf.buffer.slice(buf.byteOffset + off, buf.byteOffset + off + acc.count * 12))
}

const glb = readGlbPositions(readFileSync(new URL('mock_head.glb', MOCK)))
const base = gatherFromGlb(glb, meta)

describe('mock meta', () => {
  it('glb_to_topo GLB köşe sayısıyla uyumlu', () => {
    expect(meta.topology.glb_to_topo.length * 3).toBe(glb.length)
    expect(base.length).toBe(meta.topology.n_vertices * 3)
  })
  it('12 araç var', () => expect(meta.tools).toHaveLength(12))
})

describe('applyTools ↔ measureProbe', () => {
  const linear = meta.tools.filter((t) => t.type !== 'symmetrize')
  for (const tool of linear) {
    for (const v of [1, -1, tool.max]) {
      it(`${tool.id}: ${v} ${tool.unit} uygula → ${v} ${tool.unit} ölç`, () => {
        const out = applyTools(base, meta, { [tool.id]: v })
        const delta = measureProbe(out, meta, tool.id) - measureProbe(base, meta, tool.id)
        expect(delta).toBeCloseTo(v, 1) // ±0.05
      })
    }
  }

  it('değer 0 iken konumlar değişmez', () => {
    const out = applyTools(base, meta, Object.fromEntries(meta.tools.map((t) => [t.id, 0])))
    expect(out).toEqual(base)
  })

  it('saf fonksiyon: temel dizi değişmez', () => {
    const copy = new Float32Array(base)
    applyTools(base, meta, { dorsal_hump: -2, tip_rotation: 10 })
    expect(base).toEqual(copy)
  })

  it('eğrilik düzeltme %100 simetrik kafada etkisiz', () => {
    const out = applyTools(base, meta, { deviation_correction: 100 })
    expect(measureProbe(out, meta, 'deviation_correction')).toBeLessThan(0.05)
  })
})

describe('scatterToGlb', () => {
  it('topo → GLB → topo döngüsü kayıpsız', () => {
    const arr = new Float32Array(glb.length)
    scatterToGlb(base, meta, arr)
    const back = gatherFromGlb(arr, meta)
    for (let i = 0; i < base.length; i += 997) expect(back[i]).toBeCloseTo(base[i], 3)
  })
})

describe('measurements', () => {
  it('mock meta measurements_before ile aynı', () => {
    const m = measurements(base, meta)
    for (const [k, v] of Object.entries(meta.measurements_before)) expect(m[k]).toBeCloseTo(v, 0)
  })
})

describe('history', () => {
  it('geri al bir kayıttır, yinele çalışır', () => {
    const h = createHistory(() => 't')
    h.commit('dorsal_hump', 0, -2)
    expect(h.undo()).toEqual({ tool: 'dorsal_hump', value: 0 })
    expect(h.redo()).toEqual({ tool: 'dorsal_hump', value: -2 })
    expect(h.entries().map((e) => [e.from, e.to])).toEqual([[0, -2], [-2, 0], [0, -2]])
  })
})

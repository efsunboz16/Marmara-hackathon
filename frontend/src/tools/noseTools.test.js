// "1.00 mm uygula → 1.00 mm ölç" sözleşmesi (ARCHITECTURE §6, §12.9) mock kafa üzerinde.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { createHistory } from './history'
import { measurements } from './measure'
import {
  applyTools,
  clampToolValue,
  countFlippedTriangles,
  gatherFromGlb,
  measureProbe,
  scatterToGlb,
} from './noseTools'

const MOCK = new URL('../../../shared/mock/', import.meta.url)
const meta = JSON.parse(readFileSync(new URL('mock_meta.json', MOCK), 'utf8'))

/** Küçük GLB okuyucu: ilk mesh'in POSITION (float32, m) ve indis dizisi. */
function readGlb(buf) {
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength)
  const jsonLen = dv.getUint32(12, true)
  const json = JSON.parse(new TextDecoder().decode(buf.subarray(20, 20 + jsonLen)))
  const binStart = 20 + jsonLen + 8
  const prim = json.meshes[0].primitives[0]
  const read = (accIndex, Type, size) => {
    const acc = json.accessors[accIndex]
    const view = json.bufferViews[acc.bufferView]
    const off = buf.byteOffset + binStart + (view.byteOffset ?? 0) + (acc.byteOffset ?? 0)
    return new Type(buf.buffer.slice(off, off + acc.count * size))
  }
  const IndexType = { 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array }[json.accessors[prim.indices].componentType]
  return {
    positions: read(prim.attributes.POSITION, Float32Array, 12),
    indices: read(prim.indices, IndexType, IndexType.BYTES_PER_ELEMENT),
  }
}

const mockGlb = readGlb(readFileSync(new URL('mock_head.glb', MOCK)))
const glb = mockGlb.positions
const base = gatherFromGlb(glb, meta)
// Üçgenler topo köşeleri üzerinden: UV dikişinde bölünmüş GLB köşeleri aynı topo köşesine düşer.
const topoTriangles = Uint32Array.from(mockGlb.indices, (g) => meta.topology.glb_to_topo[g])

describe('mock meta', () => {
  it('glb_to_topo GLB köşe sayısıyla uyumlu', () => {
    expect(meta.topology.glb_to_topo.length * 3).toBe(glb.length)
    expect(base.length).toBe(meta.topology.n_vertices * 3)
  })
  it('12 araç var', () => expect(meta.tools).toHaveLength(12))
})

// Brief "Burun araçları" tablosu: birim ve aralık. Gerçek meta.json da bunlara uymak zorunda.
const BRIEF_RANGES = {
  dorsal_hump: ['mm', -4, 2],
  tip_projection: ['mm', -4, 4],
  tip_rotation: ['deg', -15, 15],
  tip_width: ['mm', -3, 1],
  alar_base_width: ['mm', -4, 2],
  dorsal_width: ['mm', -2, 2],
  radix: ['mm', -3, 3],
  nasal_length: ['mm', -5, 5],
  columella_show: ['mm', -3, 3],
  alar_flare: ['mm', -2, 2],
  deviation_correction: ['%', 0, 100],
  supratip_break: ['mm', -2, 2],
}

describe('araç tanımları (meta.tools)', () => {
  it('12 aracın birimi ve aralığı brief ile aynı', () => {
    const got = Object.fromEntries(meta.tools.map((t) => [t.id, [t.unit, t.min, t.max]]))
    expect(got).toEqual(BRIEF_RANGES)
  })

  for (const tool of meta.tools) {
    it(`${tool.id}: köşe, ağırlık ve yön dizileri tutarlı`, () => {
      expect(tool.weights).toHaveLength(tool.vertices.length)
      if (tool.type === 'translate') expect(tool.directions).toHaveLength(tool.vertices.length)
      for (const v of tool.vertices) expect(v >= 0 && v < meta.topology.n_vertices).toBe(true)
      for (const w of tool.weights) expect(w >= 0 && w <= 1).toBe(true)
      expect(Math.max(...tool.weights)).toBeCloseTo(1, 6) // tepe köşesi: değer = yer değiştirme
    })
  }
})

describe('applyTools ↔ measureProbe', () => {
  const linear = meta.tools.filter((t) => t.type !== 'symmetrize')
  for (const tool of linear) {
    for (const v of new Set([1, -1, tool.min, tool.max])) {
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

describe('aralık sınırı (clamp)', () => {
  it('clampToolValue aralık dışını uca çeker, geçersizi 0 yapar', () => {
    const t = { min: -4, max: 2 }
    expect(clampToolValue(t, 10)).toBe(2)
    expect(clampToolValue(t, -10)).toBe(-4)
    expect(clampToolValue(t, 1.5)).toBe(1.5)
    expect(clampToolValue(t, Number.NaN)).toBe(0)
    expect(clampToolValue(t, undefined)).toBe(0)
    expect(clampToolValue(t, 2)).toBe(2)
    expect(clampToolValue(t, -4)).toBe(-4)
    expect(clampToolValue(t, Infinity)).toBe(0) // sonsuz da geçersiz sayılır (uca değil 0'a)
    expect(clampToolValue(t, '1.5')).toBe(0) // string sayı kabul edilmez; arayüz +e.target.value ile sayı verir
  })

  for (const tool of meta.tools) {
    it(`${tool.id}: aralık dışı değer uç değerle aynı sonucu verir`, () => {
      const span = tool.max - tool.min
      expect(applyTools(base, meta, { [tool.id]: tool.max + span })).toEqual(applyTools(base, meta, { [tool.id]: tool.max }))
      expect(applyTools(base, meta, { [tool.id]: tool.min - span })).toEqual(applyTools(base, meta, { [tool.id]: tool.min }))
    })
  }
})

describe('uç değerlerde mesh bütünlüğü', () => {
  it('countFlippedTriangles: boş indis, Uint32Array ve eksik üçgen', () => {
    const before = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
    const after = new Float32Array([0, 0, 0, -1, 0, 0, 0, 1, 0])
    expect(countFlippedTriangles([], before, after)).toBe(0)
    expect(countFlippedTriangles(new Uint32Array([0, 1, 2]), before, after)).toBe(1)
    expect(countFlippedTriangles([0, 1], before, after)).toBe(0)
  })

  it('countFlippedTriangles: GLB ölçeğinde (metre) küçük üçgen sayılır, dejenere atlanır, çökme ters sayılır', () => {
    const s = 1e-3 // 1 mm kenar = 1e-3 m; dejenere eşiği kenarlara göreli olduğundan birimden bağımsız
    const before = new Float32Array([0, 0, 0, s, 0, 0, 0, s, 0])
    expect(countFlippedTriangles([0, 1, 2], before, new Float32Array([0, 0, 0, -s, 0, 0, 0, s, 0]))).toBe(1)
    const line = new Float32Array([0, 0, 0, s, 0, 0, 2 * s, 0, 0])
    expect(countFlippedTriangles([0, 1, 2], line, new Float32Array([0, 0, 0, -s, 0, 0, 0, s, 0]))).toBe(0)
    expect(countFlippedTriangles([0, 1, 2], before, line)).toBe(1)
  })

  it('countFlippedTriangles: aynı konumda 0, aynalanmış üçgende 1', () => {
    const before = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
    expect(countFlippedTriangles([0, 1, 2], before, before)).toBe(0)
    const after = new Float32Array([0, 0, 0, -1, 0, 0, 0, 1, 0])
    expect(countFlippedTriangles([0, 1, 2], before, after)).toBe(1)
  })

  // Bilinen hatalar: test hatanın sürdüğünü (ters üçgen > 0) doğrular. Ağırlıklar düzelince
  // test kırmızıya döner; o zaman satırı buradan sil. Ayrıntı: docs/progress/talha.md.
  const KNOWN_FOLDS = {
    // Uç üstünde ~2 mm aralıklı komşu köşelerde w 0,73 → 0,32; +13°'den itibaren katlanma (mock_meta).
    'tip_rotation:15': 'ağırlık geçişi çok dik (Efsun: tools.py / make_tools)',
  }

  for (const tool of meta.tools) {
    for (const v of [tool.min, tool.max]) {
      const known = KNOWN_FOLDS[`${tool.id}:${v}`]
      if (known) {
        it(`${tool.id} = ${v} ${tool.unit}: BİLİNEN HATA sürüyor (${known}); düzelince bu satırı sil`, () => {
          const out = applyTools(base, meta, { [tool.id]: v })
          expect(countFlippedTriangles(topoTriangles, base, out)).toBeGreaterThan(0)
        })
        continue
      }
      it(`${tool.id} = ${v} ${tool.unit}: ters dönmüş üçgen yok`, () => {
        const out = applyTools(base, meta, { [tool.id]: v })
        expect(countFlippedTriangles(topoTriangles, base, out)).toBe(0)
      })
    }
  }

  // Not: araçlar birlikteyken öteki araçların kayması tek başına olan katlanmayı örtebilir;
  // bu test tek araç testlerinin yerine geçmez.
  for (const end of ['min', 'max']) {
    it(`12 araç birlikte ${end} değerinde: ters dönmüş üçgen yok`, () => {
      const out = applyTools(base, meta, Object.fromEntries(meta.tools.map((t) => [t.id, t[end]])))
      expect(countFlippedTriangles(topoTriangles, base, out)).toBe(0)
    })
  }

  it('hiçbir aracın bölgesinde olmayan köşeler kıpırdamaz', () => {
    const inRegion = new Set(meta.tools.flatMap((t) => t.vertices))
    for (const end of ['min', 'max']) {
      const out = applyTools(base, meta, Object.fromEntries(meta.tools.map((t) => [t.id, t[end]])))
      let moved = 0
      for (let v = 0; v < meta.topology.n_vertices; v++) {
        if (inRegion.has(v)) continue
        if (out[3 * v] !== base[3 * v] || out[3 * v + 1] !== base[3 * v + 1] || out[3 * v + 2] !== base[3 * v + 2]) moved++
      }
      expect(moved).toBe(0)
    }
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

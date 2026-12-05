// Fark haritası (F16): FLAME ortalama kafada işaret, büyüklük ve renk ölçeği.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { applyTools, gatherFromGlb } from '../tools/noseTools'
import { diffColors, diffScale, divergingColor, legendGradient, signedDisplacement } from './diffmap'

const MOCK = new URL('../../../shared/mock/', import.meta.url)
const meta = JSON.parse(readFileSync(new URL('flame_mean_meta.json', MOCK), 'utf8'))
const buf = readFileSync(new URL('flame_mean_head.glb', MOCK))
const L = buf.readUInt32LE(12)
const j = JSON.parse(buf.subarray(20, 20 + L).toString())
const prim = j.meshes[0].primitives[0]
const read = (ai, T, s) => {
  const a = j.accessors[ai]
  const v = j.bufferViews[a.bufferView]
  const o = buf.byteOffset + 20 + L + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0)
  return new T(buf.buffer.slice(o, o + a.count * s))
}
const base = gatherFromGlb(read(prim.attributes.POSITION, Float32Array, 12), meta)
const faces = Uint32Array.from(read(prim.indices, Uint32Array, 4), (g) => meta.topology.glb_to_topo[g])
const diff = (values) => signedDisplacement(base, applyTools(base, meta, values), faces)

describe('signedDisplacement', () => {
  it('düzenleme yoksa her yer 0', () => {
    expect(diffScale(diff({})).peak).toBe(0)
  })

  it('kemer küçültme içeri (−), tepe değeri kaydırıcıya yakın', () => {
    const { peak, vertex } = diffScale(diff({ dorsal_hump: -2 }))
    expect(peak).toBeLessThan(0)
    expect(Math.abs(peak)).toBeGreaterThan(1.6) // yer değiştirme sagital normal boyunca; yüzey normaliyle neredeyse aynı
    expect(Math.abs(peak)).toBeLessThanOrEqual(2.0001)
    expect(meta.tools.find((t) => t.id === 'dorsal_hump').vertices).toContain(vertex)
  })

  it('uç çıkıklığı dışarı (+), uç genişliği daraltma içeri (−)', () => {
    expect(diffScale(diff({ tip_projection: 3 })).peak).toBeGreaterThan(1.5)
    expect(diffScale(diff({ tip_width: -2 })).peak).toBeLessThan(0)
  })

  it('iki yön ayrı raporlanır: kemer −2 ve uç +3 birlikte', () => {
    const s = diffScale(diff({ dorsal_hump: -2, tip_projection: 3 }))
    expect(s.outward).toBeGreaterThan(1.5)
    expect(s.inward).toBeLessThan(-1.5)
    expect(s.peak).toBe(s.outward)
  })

  it('araç bölgesi dışında 0', () => {
    const d = diff({ radix: 2, alar_base_width: -3 })
    const region = new Set(meta.tools.filter((t) => ['radix', 'alar_base_width'].includes(t.id)).flatMap((t) => t.vertices))
    let outside = 0
    for (let v = 0; v < d.length; v++) if (!region.has(v)) outside = Math.max(outside, Math.abs(d[v]))
    expect(outside).toBe(0)
  })
})

describe('ölçek ve renk', () => {
  it('ölçek en az 1 mm, 0,5 mm adımlı, simetrik', () => {
    expect(diffScale(new Float32Array([0, 0.3])).max).toBe(1)
    expect(diffScale(new Float32Array([-2.0, 0.4])).max).toBe(2)
    expect(diffScale(new Float32Array([2.1])).max).toBe(2.5)
  })

  it('0 nötr gri, −max mavi, +max kırmızı; kollarda açıklık tekdüze azalır', () => {
    const lum = ([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b
    const n = divergingColor(0, 2)
    const blue = divergingColor(-2, 2)
    const red = divergingColor(2, 2)
    expect(n[0]).toBeCloseTo(n[2], 5) // gri
    expect(blue[2]).toBeGreaterThan(blue[0]) // mavi
    expect(red[0]).toBeGreaterThan(red[2]) // kırmızı
    for (const sign of [-1, 1]) {
      let prev = lum(n)
      for (let k = 1; k <= 10; k++) {
        const l = lum(divergingColor((sign * k) / 5, 2))
        expect(l).toBeLessThanOrEqual(prev + 1e-9)
        prev = l
      }
    }
  })

  it('GLB renk dizisi glb_to_topo uzunluğunda; lejant gradyanı geçerli', () => {
    const c = diffColors(diff({ dorsal_hump: -2 }), 2, meta.topology.glb_to_topo)
    expect(c).toHaveLength(meta.topology.glb_to_topo.length * 3)
    expect(legendGradient()).toMatch(/^linear-gradient\(to right, #[0-9a-f]{6} 0\.0%/)
  })
})

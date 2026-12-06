// "1.00 mm uygula → 1.00 mm ölç" sözleşmesi (ARCHITECTURE §6, §12.9) mock ve FLAME kafalarında.
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { createHistory } from './history'
import {
  angle,
  bandText,
  inAestheticTarget,
  MEASUREMENT_LABELS,
  MEASUREMENT_REFS,
  measurementLines,
  measurements,
  measurementStatus,
} from './measure'
import {
  applyTools,
  clampToolValue,
  countFlippedTriangles,
  foldSharpness,
  gatherFromGlb,
  limitToFoldFree,
  measureProbe,
  scatterToGlb,
} from './noseTools'

const MOCK = new URL('../../../shared/mock/', import.meta.url)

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

// Testler iki kafada koşar: mock elipsoit ve FLAME ortalama kafa (gerçek topoloji; Efsun, PR #20).
const FIXTURES = [
  ['mock', new URL('mock_meta.json', MOCK), new URL('mock_head.glb', MOCK)],
  ['flame_mean', new URL('flame_mean_meta.json', MOCK), new URL('flame_mean_head.glb', MOCK)],
]

// Gerçek fit'ler (ARCHITECTURE §7.3): kişisel veri, repoya girmez; yalnız yerelde koşar.
// TEST_FITS_DIR=<klasör> → her alt klasörde meta.json + model.glb (ör. C:\pro-sicht-dev\fits).
const FITS_DIR = process.env.TEST_FITS_DIR
if (FITS_DIR) {
  for (const d of readdirSync(FITS_DIR, { withFileTypes: true })) {
    const dir = join(FITS_DIR, d.name)
    if (d.isDirectory() && existsSync(join(dir, 'meta.json')) && existsSync(join(dir, 'model.glb'))) {
      FIXTURES.push([`fit:${d.name}`, join(dir, 'meta.json'), join(dir, 'model.glb')])
    }
  }
}

for (const [fixture, metaFile, glbFile] of FIXTURES) {
  describe(fixture, () => {
    const meta = JSON.parse(readFileSync(metaFile, 'utf8'))
    const mockGlb = readGlb(readFileSync(glbFile))
    const glb = mockGlb.positions
    const base = gatherFromGlb(glb, meta)
    // Üçgenler topo köşeleri üzerinden: UV dikişinde bölünmüş GLB köşeleri aynı topo köşesine düşer.
    const topoTriangles = Uint32Array.from(mockGlb.indices, (g) => meta.topology.glb_to_topo[g])

    describe('meta + GLB', () => {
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

      // Örnek kafalar (mock, flame_mean) tam simetrik üretildi; gerçek yüz hiçbir zaman değildir.
      it.skipIf(fixture.startsWith('fit:'))('eğrilik düzeltme %100 simetrik kafada etkisiz', () => {
        const out = applyTools(base, meta, { deviation_correction: 100 })
        expect(measureProbe(out, meta, 'deviation_correction')).toBeLessThan(0.05)
      })

      it('eğrilik düzeltme %100: tam ağırlıklı köşeler simetrik olur, toplam asimetri artmaz', () => {
        const t = meta.tools.find((x) => x.id === 'deviation_correction')
        const out = applyTools(base, meta, { deviation_correction: 100 })
        const pairErr = (P, v) => {
          const m = meta.mirror[v]
          return Math.hypot(P[3 * v] + P[3 * m], P[3 * v + 1] - P[3 * m + 1], P[3 * v + 2] - P[3 * m + 2])
        }
        t.vertices.forEach((v, k) => {
          const wm = t.weights[t.vertices.indexOf(meta.mirror[v])] ?? 0
          if (t.weights[k] >= 0.999 && wm >= 0.999) expect(pairErr(out, v)).toBeLessThan(0.01)
        })
        expect(measureProbe(out, meta, 'deviation_correction'))
          .toBeLessThanOrEqual(measureProbe(base, meta, 'deviation_correction') + 1e-6)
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

      it('limitToFoldFree: katlayan değerde son geçerli step değerinde durur', () => {
        // Tek üçgen; araç 1. köşeyi −X'e iter. Değer ≥ 1 mm olunca üçgen ters döner.
        const tri = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
        const m = {
          tools: [{ id: 't', type: 'translate', unit: 'mm', min: -5, max: 5, step: 0.1,
            vertices: [1], weights: [1], directions: [[-1, 0, 0]] }],
        }
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', 0.5)).toEqual({ value: 0.5, limited: false })
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', -3)).toEqual({ value: -3, limited: false })
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', 3)).toEqual({ value: 0.9, limited: true })
        expect(limitToFoldFree(tri, m, [0, 1, 2], { t: 0.4 }, 't', 9)).toEqual({ value: 0.9, limited: true })
      })

      it('coupled: bağlı bölge aracın tipinden bağımsız değer × vektör ekler (döndürmede de)', () => {
        const base = new Float32Array([0, 0, 10, 5, 0, 0, -5, 0, 0])
        const m = {
          tools: [{ id: 'r', type: 'rotate', unit: 'deg', min: -15, max: 15, step: 0.5,
            vertices: [0], weights: [1], pivot: [0, 0, 0], axis: [-1, 0, 0],
            coupled: { vertices: [1, 2], vectors: [[0.1, 0, 0], [-0.1, 0, 0]] } }],
        }
        const out = applyTools(base, m, { r: 10 })
        expect(out[3]).toBeCloseTo(6, 6)   // sol kanat +1 mm dışa
        expect(out[6]).toBeCloseTo(-6, 6)  // sağ kanat −1 mm dışa
        expect(Math.hypot(out[0], out[1], out[2])).toBeCloseTo(10, 5) // döndürme aynen
        expect(applyTools(base, m, { r: 0 })).toEqual(base)
      })

      it('limitToFoldFree: katlanmış durumdan güvenli yöne çıkılabilir, daha kötüsüne gidilemez', () => {
        // Geri al/yinele ile t = 2 (katlanmış) gelinmiş olsun.
        const tri = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
        const m = {
          tools: [{ id: 't', type: 'translate', unit: 'mm', min: -5, max: 5, step: 0.1,
            vertices: [1], weights: [1], directions: [[-1, 0, 0]] }],
        }
        expect(limitToFoldFree(tri, m, [0, 1, 2], { t: 2 }, 't', 0)).toEqual({ value: 0, limited: false })
        expect(limitToFoldFree(tri, m, [0, 1, 2], { t: 2 }, 't', 1.5)).toEqual({ value: 1.5, limited: false })
      })

      it('limitToFoldFree: sürükleme önbelleği sınırı hatırlar ve sonucu değiştirmez', () => {
        const tri = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
        const m = {
          tools: [{ id: 't', type: 'translate', unit: 'mm', min: -5, max: 5, step: 0.1,
            vertices: [1], weights: [1], directions: [[-1, 0, 0]] }],
        }
        const cache = {}
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', 3, cache)).toEqual({ value: 0.9, limited: true })
        expect(cache).toMatchObject({ id: 't', good: 0.9 })
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', 4, cache)).toEqual({ value: 0.9, limited: true })
        expect(limitToFoldFree(tri, m, [0, 1, 2], {}, 't', 0.5, cache)).toEqual({ value: 0.5, limited: false })
      })

      it('limitToFoldFree: gerçek kafada uç değerler sınırlanmaz', () => {
        for (const t of meta.tools) {
          for (const v of [t.min, t.max]) {
            expect(limitToFoldFree(base, meta, topoTriangles, {}, t.id, v)).toEqual({ value: v, limited: false })
          }
        }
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
        // (boş) tip_rotation:15 düzeldi: tools.py RADII_MM tip_rotation 12 → 36 mm (Efsun).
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

      // Keskinlik (Muharrem'in tool_sharpness.py ölçümü). Hedef ≤ 12° / ≤ 5 kenar henüz çoğu araçta
      // tutmuyor (ağırlıklar Efsun'da; rapor: `npm run keskinlik`). Burada yalnız gerileme/patlama koruması.
      it('keskinlik: hiçbir araç uç değerde 65°\'den fazla kırılma yapmaz', () => {
        const tip = Array.from(base.subarray(3 * meta.landmarks.pronasale.v, 3 * meta.landmarks.pronasale.v + 3))
        for (const t of meta.tools) {
          for (const v of [t.min, t.max]) {
            const s = foldSharpness(topoTriangles, base, applyTools(base, meta, { [t.id]: v }), tip)
            expect(s.maxIncreaseDeg, `${t.id}@${v}`).toBeLessThan(65)
          }
        }
      })

      it('keskinlik: eğrilik düzeltme %100 pürüzsüz (hedefte)', () => {
        const tip = Array.from(base.subarray(3 * meta.landmarks.pronasale.v, 3 * meta.landmarks.pronasale.v + 3))
        const s = foldSharpness(topoTriangles, base, applyTools(base, meta, { deviation_correction: 100 }), tip)
        expect(s.maxIncreaseDeg).toBeLessThanOrEqual(12)
        expect(s.edgesOver10).toBeLessThanOrEqual(5)
      })

      it('asimetri ölçümü ağırlıklı: düşük ağırlıklı kenar kuşağı sonucu sulandırmaz', () => {
        const t = meta.tools.find((x) => x.id === 'deviation_correction')
        // Yalnız en düşük ağırlıklı köşeyi asimetrik yap: ağırlıklı ortalama bunu küçük göstermeli.
        const k = t.weights.indexOf(Math.min(...t.weights))
        const P = new Float32Array(base)
        P[3 * t.vertices[k]] += 5
        const raised = measureProbe(P, meta, 'deviation_correction') - measureProbe(base, meta, 'deviation_correction')
        const wsum = t.weights.reduce((a, b) => a + b, 0)
        expect(raised).toBeLessThanOrEqual((5 * t.weights[k]) / wsum + 1e-6 + 5 * 1e-3)
      })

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
      // Backend (tools.py measurements) ile aynı tanım: alın-burun = glabella-nasion-rhinion (PR #23).
      it('meta measurements_before ile aynı (backend ve frontend aynı tanım)', () => {
        const m = measurements(base, meta)
        for (const [k, v] of Object.entries(meta.measurements_before)) expect(m[k]).toBeCloseTo(v, 0)
      })

      it('alın-burun açısı glabella-nasion-rhinion üçlüsünden', () => {
        const P = (n) => Array.from(base.subarray(3 * meta.landmarks[n].v, 3 * meta.landmarks[n].v + 3))
        expect(measurements(base, meta).nasofrontal_deg).toBeCloseTo(angle(P('glabella'), P('nasion'), P('rhinion')), 1)
      })

      // Kemer ucu değerin ~%40'ı kadar taşır (sponsor referansı, pipeline/tools.py hump_tip): kolumella da
      // gelir, burun-dudak açısı yalnız biraz değişir; asıl etki alın-burun açısında.
      it('kemer aracı alın-burun açısını belirgin, burun-dudak açısını az değiştirir', () => {
        const before = measurements(base, meta)
        const after = measurements(applyTools(base, meta, { dorsal_hump: 2 }), meta)
        const dFront = Math.abs(after.nasofrontal_deg - before.nasofrontal_deg)
        expect(dFront).toBeGreaterThan(0.5)
        expect(Math.abs(after.nasolabial_deg - before.nasolabial_deg)).toBeLessThan(Math.max(1.5, dFront / 2))
      })

      it('uç kalkıklığı burun-dudak açısını artırır', () => {
        const before = measurements(base, meta).nasolabial_deg
        const after = measurements(applyTools(base, meta, { tip_rotation: 10 }), meta).nasolabial_deg
        expect(after).toBeGreaterThan(before)
      })

      it('her ölçümün etiketi ve iki referans alanı (tipik, estetik) var; yoksa bilinçli null', () => {
        for (const k of Object.keys(measurements(base, meta))) {
          expect(MEASUREMENT_LABELS[k]).toBeTruthy()
          expect('typical' in MEASUREMENT_REFS[k] && 'aesthetic' in MEASUREMENT_REFS[k]).toBe(true)
          for (const b of [MEASUREMENT_REFS[k].typical, MEASUREMENT_REFS[k].aesthetic]) {
            if (b) expect(b.min < b.max && b.note.length > 10).toBe(true) // kaynaksız bant yok
          }
        }
      })

      it('measurementStatus tipik aralığa göre: içi in, dışı out, bant yoksa null', () => {
        expect(measurementStatus('nasolabial_deg', 110)).toBe('in')
        expect(measurementStatus('nasolabial_deg', 90)).toBe('out') // estetik hedefte ama tipik değil
        expect(measurementStatus('nasofrontal_deg', 140)).toBe('in')
        expect(measurementStatus('nasofrontal_deg', 125)).toBe('out')
        expect(measurementStatus('goode_ratio', 0.5)).toBe(null) // tipik bant yok
        expect(measurementStatus('nasal_length_mm', 50)).toBe(null)
        expect(measurementStatus('nasolabial_deg', Number.NaN)).toBe(null)
      })

      it('inAestheticTarget estetik hedefe göre; bandText', () => {
        expect(inAestheticTarget('nasolabial_deg', 100)).toBe(true)
        expect(inAestheticTarget('nasolabial_deg', 110)).toBe(false)
        expect(inAestheticTarget('goode_ratio', 0.6)).toBe(true)
        expect(inAestheticTarget('nasal_length_mm', 50)).toBe(null)
        expect(bandText(MEASUREMENT_REFS.nasofrontal_deg.typical)).toBe('130–146')
        expect(bandText(null)).toBe('—')
      })

      it('bant sınırları dahil (min/max), hemen dışı hariç', () => {
        for (const [k, r] of Object.entries(MEASUREMENT_REFS)) {
          if (r.typical) {
            expect(measurementStatus(k, r.typical.min)).toBe('in')
            expect(measurementStatus(k, r.typical.max)).toBe('in')
            expect(measurementStatus(k, r.typical.max + 0.001)).toBe('out')
            expect(measurementStatus(k, r.typical.min - 0.001)).toBe('out')
          }
          if (r.aesthetic) {
            expect(inAestheticTarget(k, r.aesthetic.max)).toBe(true)
            expect(inAestheticTarget(k, r.aesthetic.max + 0.001)).toBe(false)
          }
        }
        expect(measurementStatus('nasofrontal_deg', Infinity)).toBe(null)
      })

      it('columella landmark yoksa pronasale yedeği: değerler sonlu', () => {
        const noCol = { ...meta, landmarks: { ...meta.landmarks } }
        delete noCol.landmarks.columella
        const m = measurements(base, noCol)
        for (const v of Object.values(m)) expect(Number.isFinite(v)).toBe(true)
        for (const l of measurementLines(base, noCol)) for (const pt of [...l.segments.flat(), l.anchor]) for (const x of pt) expect(Number.isFinite(x)).toBe(true)
      })

      it('uç kanat tabanının gerisindeyse goode negatif', () => {
        const moved = Float32Array.from(base)
        moved[3 * meta.landmarks.pronasale.v + 2] -= 100 // araç aralığı yetmez; ucu doğrudan geri çek
        const g = measurements(moved, meta).goode_ratio
        expect(g).toBeLessThan(measurements(base, meta).goode_ratio)
        expect(g).toBeLessThan(0)
      })

      it('tüm araçlar 0 iken ölçümler değişmez', () => {
        const zero = Object.fromEntries(meta.tools.map((t) => [t.id ?? t.name, 0]))
        expect(measurements(applyTools(base, meta, zero), meta)).toEqual(measurements(base, meta))
      })
    })

    describe('measurementLines', () => {
      const lines = measurementLines(base, meta)

      it('dört ölçümün çizgisi var, değerleri measurements ile aynı', () => {
        const m = measurements(base, meta)
        expect(lines.map((l) => l.id).sort()).toEqual(Object.keys(m).sort())
        for (const l of lines) {
          expect(l.value).toBe(m[l.id])
          expect(l.status).toBe(measurementStatus(l.id, m[l.id]))
        }
      })

      it('bütün noktalar sonlu, segmentler sıfır uzunlukta değil', () => {
        for (const l of lines) {
          expect(l.segments.length).toBeGreaterThan(0)
          for (const p of [...l.segments.flat(), l.anchor]) for (const x of p) expect(Number.isFinite(x)).toBe(true)
          for (const [a, b] of l.segments) expect(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])).toBeGreaterThan(0.5)
        }
      })

      it('çizgilerden geri hesaplanan açılar ölçümle aynı', () => {
        for (const id of ['nasofrontal_deg', 'nasolabial_deg']) {
          const [[a, o], [, b]] = lines.find((l) => l.id === id).segments
          expect(angle(a, o, b)).toBeCloseTo(lines.find((l) => l.id === id).value, 0)
        }
      })

      it('çizgiler araçla birlikte hareket eder', () => {
        const moved = measurementLines(applyTools(base, meta, { tip_projection: 3 }), meta)
        const tipZ = (ls) => ls.find((l) => l.id === 'goode_ratio').anchor[2]
        expect(tipZ(moved) - tipZ(lines)).toBeCloseTo(3, 1)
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
  })
}

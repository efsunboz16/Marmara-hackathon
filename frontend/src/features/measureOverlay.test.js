// Ölçüm çizgileri katmanı (F15): "Ölçüm çizgileri" düğmesi update + setView çağırır. Bu ikisi atmamalı
// (PR #85 sonrası update tanımsız değişkenle atıyor, uygulama çöküyordu) ve etiketler her görünümde yerinde olmalı.
import { readFileSync } from 'node:fs'
import * as THREE from 'three'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { applyTools, gatherFromGlb } from '../tools/noseTools'
import { createMeasureOverlay } from './measureOverlay'

const MOCK = new URL('../../../shared/mock/', import.meta.url)
const meta = JSON.parse(readFileSync(new URL('flame_mean_meta.json', MOCK), 'utf8'))
const buf = readFileSync(new URL('flame_mean_head.glb', MOCK))
const L = buf.readUInt32LE(12)
const j = JSON.parse(buf.subarray(20, 20 + L).toString())
const a = j.accessors[j.meshes[0].primitives[0].attributes.POSITION]
const v = j.bufferViews[a.bufferView]
const o = buf.byteOffset + 20 + L + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0)
const base = gatherFromGlb(new Float32Array(buf.buffer.slice(o, o + a.count * 12)), meta)

// Vitest node ortamında: etiket çizimi için en küçük canvas taklidi.
beforeAll(() => {
  const ctx = { font: '', fillStyle: '', textBaseline: '', measureText: (t) => ({ width: t.length * 20 }), fillRect() {}, fillText() {} }
  vi.stubGlobal('document', { createElement: () => ({ width: 0, height: 0, getContext: () => ctx }) })
})
afterAll(() => vi.unstubAllGlobals())

const viewer = () => ({ before: new THREE.Object3D(), after: new THREE.Object3D() })
const labels = (obj) => {
  const out = []
  obj.traverse((x) => { if (x.isSprite) out.push(x.position.clone()) })
  return out
}

describe('createMeasureOverlay', () => {
  it('update ve setView atmıyor; her ölçümün çizgisi ve etiketi var', () => {
    const vw = viewer()
    const ov = createMeasureOverlay(vw)
    expect(() => ov.update(base, applyTools(base, meta, { dorsal_hump: -2 }), meta)).not.toThrow()
    for (const id of ['right90', 'left90', 'front', 'right45', 'bottom']) expect(() => ov.setView(id)).not.toThrow()
    const ls = labels(vw.after)
    expect(ls.length).toBe(4)
    for (const p of ls) for (const c of p.toArray()) expect(Number.isFinite(c)).toBe(true)
    ov.dispose()
  })

  it('alttan görünümde dört etiket ayrı yerde; profile dönünce yine çizginin gerisinde', () => {
    const vw = viewer()
    const ov = createMeasureOverlay(vw)
    ov.update(base, base, meta)
    ov.setView('bottom')
    const bottom = labels(vw.after)
    for (let i = 0; i < bottom.length; i++)
      for (let k = i + 1; k < bottom.length; k++) expect(bottom[i].distanceTo(bottom[k])).toBeGreaterThan(10)
    ov.setView('right90')
    const prof = labels(vw.after)
    expect(prof.some((p, i) => p.distanceTo(bottom[i]) > 1)).toBe(true)
    ov.dispose()
  })

  it('kaydırıcı oynayınca (ikinci update) etiket yeni çizgiyle gelir', () => {
    const vw = viewer()
    const ov = createMeasureOverlay(vw)
    ov.setView('right90')
    ov.update(base, base, meta)
    const before = labels(vw.after)
    ov.update(base, applyTools(base, meta, { nasal_length: 5 }), meta)
    const after = labels(vw.after)
    expect(after.some((p, i) => p.distanceTo(before[i]) > 0.5)).toBe(true)
    ov.dispose()
  })
})

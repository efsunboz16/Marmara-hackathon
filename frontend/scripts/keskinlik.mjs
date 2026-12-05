// Araç keskinliği raporu: her aracı min/max'ta uygular, burun bölgesinde dihedral açı artışını yazar.
// Muharrem'in backend/scripts/tool_sharpness.py ölçümünün aynısı (noseTools.foldSharpness).
// Kullanım (frontend klasöründe):  npm run keskinlik            → mock + FLAME ortalama kafa
//                                  TEST_FITS_DIR=<klasör> npm run keskinlik  → + gerçek fit'ler (repo dışı)
// Hedef (Muharrem, klinik ilke): maks artış ≤ 12°, 10°'den fazla kırılan kenar ≤ 5 → ✓
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { applyTools, foldSharpness, gatherFromGlb, measureProbe } from '../src/tools/noseTools.js'

const MAX_DEG = 12
const MAX_EDGES = 5
const MOCK = new URL('../../shared/mock/', import.meta.url)

function load(metaPath, glbPath) {
  const meta = JSON.parse(readFileSync(metaPath, 'utf8'))
  const buf = readFileSync(glbPath)
  const L = buf.readUInt32LE(12)
  const j = JSON.parse(buf.subarray(20, 20 + L).toString())
  const pr = j.meshes[0].primitives[0]
  const rd = (ai, T, s) => {
    const a = j.accessors[ai]
    const v = j.bufferViews[a.bufferView]
    const o = buf.byteOffset + 20 + L + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0)
    return new T(buf.buffer.slice(o, o + a.count * s))
  }
  const IT = { 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array }[j.accessors[pr.indices].componentType]
  const base = gatherFromGlb(rd(pr.attributes.POSITION, Float32Array, 12), meta)
  const faces = Uint32Array.from(rd(pr.indices, IT, IT.BYTES_PER_ELEMENT), (g) => meta.topology.glb_to_topo[g])
  return { meta, base, faces }
}

const heads = [
  ['mock', new URL('mock_meta.json', MOCK), new URL('mock_head.glb', MOCK)],
  ['flame_mean', new URL('flame_mean_meta.json', MOCK), new URL('flame_mean_head.glb', MOCK)],
]
const fits = process.env.TEST_FITS_DIR
if (fits) {
  for (const d of readdirSync(fits, { withFileTypes: true })) {
    const dir = join(fits, d.name)
    if (d.isDirectory() && existsSync(join(dir, 'meta.json')) && existsSync(join(dir, 'model.glb'))) {
      heads.push([`fit:${d.name}`, join(dir, 'meta.json'), join(dir, 'model.glb')])
    }
  }
}

const results = {} // araç@değer → {kafa: {deg, edges}}
for (const [name, mp, gp] of heads) {
  const { meta, base, faces } = load(mp, gp)
  const tip = Array.from(base.subarray(3 * meta.landmarks.pronasale.v, 3 * meta.landmarks.pronasale.v + 3))
  for (const t of meta.tools) {
    for (const v of [t.min, t.max]) {
      const out = applyTools(base, meta, { [t.id]: v })
      const s = foldSharpness(faces, base, out, tip)
      const measured = measureProbe(out, meta, t.id) - measureProbe(base, meta, t.id)
      ;(results[`${t.id}@${v}`] ??= {})[name] = { ...s, measured }
    }
  }
}

const names = heads.map(([n]) => n)
const cell = (r) => `${(r.maxIncreaseDeg <= MAX_DEG && r.edgesOver10 <= MAX_EDGES ? '✓' : '✗')} ${r.maxIncreaseDeg.toFixed(1).padStart(5)}° ${String(r.edgesOver10).padStart(3)}`
console.log(`Hedef: maks artış ≤ ${MAX_DEG}°, >10° kenar ≤ ${MAX_EDGES}  (✓ tutuyor, ✗ sert)\n`)
console.log('araç@değer'.padEnd(26) + names.map((n) => n.padStart(17)).join(''))
let ok = 0
let all = 0
for (const [k, byHead] of Object.entries(results)) {
  console.log(k.padEnd(26) + names.map((n) => (byHead[n] ? cell(byHead[n]).padStart(17) : ''.padStart(17))).join(''))
  for (const n of names) {
    if (!byHead[n]) continue
    all++
    if (byHead[n].maxIncreaseDeg <= MAX_DEG && byHead[n].edgesOver10 <= MAX_EDGES) ok++
  }
}
console.log(`\nHedefi tutan: ${ok}/${all}`)

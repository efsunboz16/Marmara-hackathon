// 12 burun aracı: saf fonksiyonlar (ARCHITECTURE §12.9). Sahip: Entegrasyon + araçlar (Üye4).
// Tüm konumlar TOPO köşelerinde ve mm cinsinden. GLB'ye geçiş scatterToGlb ile (m).
//
// Araç tipleri (meta.tools[i].type):
//   translate  : p += value · w · direction            (value mm)
//   rotate     : p = R(axis, value·w) (p − pivot) + pivot (value derece)
//   symmetrize : p += (value/100) · w · (ayna(p) − p)/2   (value %)
// İsteğe bağlı tool.coupled = {vertices, vectors}: aracın tipinden bağımsız bağlı bölge, p += value · vector
// (ör. uç ↔ kanat kuralı: ucu kanat tabanına yaklaştıran araç kanadı açar; pipeline/tools.py). Yoksa etkisiz.

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const norm = (a) => Math.hypot(a[0], a[1], a[2])
const unit = (a) => {
  const n = norm(a) || 1
  return [a[0] / n, a[1] / n, a[2] / n]
}
const get = (P, i) => [P[3 * i], P[3 * i + 1], P[3 * i + 2]]
const DEG = Math.PI / 180

export const toolById = (meta, id) => meta.tools.find((t) => t.id === id)

/** Değeri aracın [min, max] aralığına çeker (ARCHITECTURE §7.1). Sayı olmayan değer 0 olur. */
export function clampToolValue(tool, value) {
  if (!Number.isFinite(value)) return 0
  return Math.min(tool.max, Math.max(tool.min, value))
}

function rotateAbout(p, pivot, axis, rad) {
  // Rodrigues
  const k = unit(axis)
  const v = sub(p, pivot)
  const c = Math.cos(rad)
  const s = Math.sin(rad)
  const kxv = cross(k, v)
  const kv = dot(k, v) * (1 - c)
  return [
    pivot[0] + v[0] * c + kxv[0] * s + k[0] * kv,
    pivot[1] + v[1] * c + kxv[1] * s + k[1] * kv,
    pivot[2] + v[2] * c + kxv[2] * s + k[2] * kv,
  ]
}

/**
 * @param {Float32Array} basePositions topo köşeleri (mm), düzenlenmemiş
 * @param {object} meta meta.json
 * @param {Record<string, number>} values {tool_id: değer}; aralık dışı değerler [min, max]'a çekilir
 * @returns {Float32Array} yeni konumlar; her çağrıda temelden hesaplanır (sıra bağımsız toplama)
 */
export function applyTools(basePositions, meta, values) {
  const out = new Float32Array(basePositions)
  for (const tool of meta.tools) {
    const value = clampToolValue(tool, values?.[tool.id] ?? 0)
    if (!value) continue
    const { vertices: V, weights: W } = tool
    if (tool.type === 'translate') {
      for (let k = 0; k < V.length; k++) {
        const d = tool.directions[k]
        const s = value * W[k]
        const i = 3 * V[k]
        out[i] += s * d[0]
        out[i + 1] += s * d[1]
        out[i + 2] += s * d[2]
      }
    } else if (tool.type === 'rotate') {
      for (let k = 0; k < V.length; k++) {
        // Döndürme temel konumdan hesaplanır, öteki araçların kayması üstüne eklenir.
        const p = get(basePositions, V[k])
        const q = rotateAbout(p, tool.pivot, tool.axis, value * W[k] * DEG)
        const i = 3 * V[k]
        out[i] += q[0] - p[0]
        out[i + 1] += q[1] - p[1]
        out[i + 2] += q[2] - p[2]
      }
    } else if (tool.type === 'symmetrize') {
      const s = value / 100
      for (let k = 0; k < V.length; k++) {
        const p = get(basePositions, V[k])
        const m = get(basePositions, meta.mirror[V[k]])
        const target = [-m[0], m[1], m[2]]
        const i = 3 * V[k]
        for (let a = 0; a < 3; a++) out[i + a] += (s * W[k] * (target[a] - p[a])) / 2
      }
    }
    const cp = tool.coupled
    if (cp) {
      for (let k = 0; k < cp.vertices.length; k++) {
        const i = 3 * cp.vertices[k]
        const d = cp.vectors[k]
        out[i] += value * d[0]
        out[i + 1] += value * d[1]
        out[i + 2] += value * d[2]
      }
    }
  }
  return out
}

function landmark(positions, meta, name) {
  return get(positions, meta.landmarks[name].v)
}

/** Aracın probe tanımına göre geometriden ölçülen mutlak değer (mm veya derece).
 *  Kullanım: measureProbe(sonra) − measureProbe(önce) ≈ kaydırıcı değeri. */
export function measureProbe(positions, meta, toolId) {
  const tool = toolById(meta, toolId)
  const pr = tool.probe
  switch (pr.kind) {
    case 'displacement_along':
      return dot(get(positions, pr.vertex), unit(pr.direction))
    case 'pair_distance':
      return norm(sub(get(positions, pr.vertices[0]), get(positions, pr.vertices[1])))
    case 'axis_length':
      return norm(sub(landmark(positions, meta, pr.to), landmark(positions, meta, pr.from)))
    case 'point_line_distance': {
      // İşaretli: orta sagital düzlemde çizgiye dik yön (+X × doğru yönü).
      const a = landmark(positions, meta, pr.line[0])
      const b = landmark(positions, meta, pr.line[1])
      const n = unit(cross([1, 0, 0], sub(b, a)))
      return dot(sub(get(positions, pr.vertex), a), n[2] < 0 ? n.map((x) => -x) : n)
    }
    case 'angle_about_pivot': {
      const k = unit(tool.axis)
      const v = sub(get(positions, pr.vertex), tool.pivot)
      // Eksene dik düzlemde açı; referans ekseni sabit (+Z ya da +Y).
      const ref = Math.abs(k[2]) < 0.9 ? [0, 0, 1] : [0, 1, 0]
      const e1 = unit(sub(ref, k.map((x) => x * dot(ref, k))))
      const e2 = cross(k, e1)
      return Math.atan2(dot(v, e2), dot(v, e1)) / DEG
    }
    case 'asymmetry': {
      // Ağırlıklı ortalama Σw·a / Σw: aracın etki ettiği çekirdek baskın; kenardaki geçiş kuşağı
      // (w → 0, araç zaten dokunmuyor) sonucu sulandırmaz. (Efsun'un önerisi, 5 Aralık.)
      let sum = 0
      let wsum = 0
      tool.vertices.forEach((v, k) => {
        const w = tool.weights[k]
        const p = get(positions, v)
        const m = get(positions, meta.mirror[v])
        sum += w * norm(sub(p, [-m[0], m[1], m[2]]))
        wsum += w
      })
      return wsum > 0 ? sum / wsum : 0
    }
    default:
      throw new Error(`Bilinmeyen probe: ${pr.kind}`)
  }
}

/**
 * Yüz normali yön değiştiren (ters dönen) üçgen sayısı (ARCHITECTURE §7.1).
 * Arayüz: değişiklikten sonra > 0 ise son geçerli değerde kalınır ve uyarı gösterilir.
 * İki konum dizisi aynı uzayda olmalı (ikisi de topo mm ya da ikisi de GLB m).
 * Önceden (neredeyse) dejenere üçgenler sayılmaz: eşik kenar uzunluklarına göreli, birimden bağımsız.
 * @param {ArrayLike<number>} indices üçgen köşe indisleri (3'erli)
 * @param {ArrayLike<number>} before
 * @param {ArrayLike<number>} after
 */
export function countFlippedTriangles(indices, before, after) {
  let flipped = 0
  for (let t = 0; t + 2 < indices.length; t += 3) {
    const a = indices[t]
    const b = indices[t + 1]
    const c = indices[t + 2]
    const ab = sub(get(before, b), get(before, a))
    const ac = sub(get(before, c), get(before, a))
    const n0 = cross(ab, ac)
    // |ab × ac| = |ab|·|ac|·sin(açı); sin < 1e-6 ise üçgen çizgiye çökmüş sayılır.
    if (norm(n0) <= 1e-6 * norm(ab) * norm(ac)) continue
    const n1 = cross(sub(get(after, b), get(after, a)), sub(get(after, c), get(after, a)))
    if (dot(n0, n1) <= 0) flipped++
  }
  return flipped
}

/**
 * Kaydırıcı koruması (ARCHITECTURE §7.1 "ters üçgen varsa son geçerli değerde kal").
 * `id` aracını şu anki değerinden `to`'ya götürür; ters üçgen oluşursa katlanmadan gidilebilecek
 * en uzak değeri (aracın step'ine yuvarlı) döndürür. Öteki araçların değerleri sabit kalır.
 *
 * Varsayım: from ile to arasında tek bir geçerli→katlanan sınırı var (ikiye bölme onu bulur).
 * Hızlı sürüklemede olay katlanan bölgenin ötesine atlarsa ve orası geçerliyse değer kabul edilir.
 *
 * @param {Float32Array} base düzenlenmemiş topo konumları (mm)
 * @param {ArrayLike<number>} faces topo üçgen indisleri (viewer.topoFaces)
 * @param {Record<string, number>} values şu anki araç değerleri
 * @param {object} [cache] sürükleme boyunca aynı nesne verilirse bulunan sınır hatırlanır;
 *   hedef bilinen sınırın ötesindeyse hiç hesaplama yapılmaz
 * @returns {{value: number, limited: boolean}}
 */
export function limitToFoldFree(base, meta, faces, values, id, to, cache) {
  const tool = toolById(meta, id)
  const target = clampToolValue(tool, to)
  const from = clampToolValue(tool, values?.[id] ?? 0)
  const others = JSON.stringify({ ...values, [id]: undefined })
  const flips = (v) => countFlippedTriangles(faces, base, applyTools(base, meta, { ...values, [id]: v }))
  const ok = (v) => flips(v) === 0

  // Bu sürüklemede bulunmuş sınırın ötesine gidiliyorsa: doğrudan bilinen son geçerli değer.
  if (cache?.id === id && cache.others === others) {
    const beyond = cache.bad > cache.good ? target >= cache.bad : target <= cache.bad
    if (beyond) return { value: cache.good, limited: true }
  }

  const fTarget = flips(target)
  if (fTarget === 0) return { value: target, limited: false }

  const fFrom = flips(from)
  if (fFrom > 0) {
    // Geri al/yinele ile katlanmış bir duruma gelinmiş olabilir: katlanmayı azaltan harekete izin ver.
    return fTarget <= fFrom ? { value: target, limited: false } : { value: from, limited: true }
  }

  const step = tool.step || 0.1
  const iterations = Math.max(1, Math.ceil(Math.log2(Math.abs(target - from) / step)) + 1)
  let good = from
  let bad = target
  for (let i = 0; i < iterations; i++) {
    const mid = (good + bad) / 2
    if (ok(mid)) good = mid
    else bad = mid
  }
  // step'e, geçerli tarafa (from yönüne) yuvarla; yuvarlanan değer katlarsa bir step daha geri çekil.
  const up = target > from
  const snapTo = (x) => Number(((up ? Math.floor(x / step + 1e-9) : Math.ceil(x / step - 1e-9)) * step).toFixed(6))
  const towardFrom = (v) => (up ? Math.max(from, v) : Math.min(from, v))
  let value = towardFrom(snapTo(good))
  if (value !== from && !ok(value)) value = towardFrom(snapTo(value + (up ? -step : step)))
  if (value !== from && !ok(value)) value = from
  if (cache) Object.assign(cache, { id, others, good: value, bad })
  return { value, limited: true }
}

/**
 * Araç keskinliği (Muharrem'in tool_sharpness.py ölçümünün aynısı): bölgedeki her iç kenarda iki komşu
 * üçgenin arasındaki açının (dihedral) düzenlemeyle ne kadar ARTTIĞI. "Sırt sert/köşeli" gözlemini sayıya
 * çevirir. Hedef (Muharrem, klinik ilke): maxIncreaseDeg ≲ 12°, 10°'den fazla kırılan kenar ≤ 5.
 * @param {ArrayLike<number>} faces topo üçgenleri
 * @param {ArrayLike<number>} before / after topo konumları (mm)
 * @param {number[]} center ölçüm bölgesi merkezi (mm), ör. pronasale
 * @param {number} radius bölge yarıçapı (mm): kenarın ilk yüzünün ağırlık merkezi bu mesafede (Python ile aynı)
 * @returns {{maxIncreaseDeg: number, edgesOver10: number}}
 */
export function foldSharpness(faces, before, after, center, radius = 45) {
  const faceNormal = (P, f) => {
    const a = get(P, faces[f]), b = get(P, faces[f + 1]), c = get(P, faces[f + 2])
    return unit(cross(sub(b, a), sub(c, a)))
  }
  const centroidNear = (f) => {
    const a = get(before, faces[f]), b = get(before, faces[f + 1]), c = get(before, faces[f + 2])
    return norm(sub([(a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3], center)) < radius
  }
  const edgeFaces = new Map() // "küçük-büyük" köşe çifti → yüz başlangıç indisleri
  for (let f = 0; f + 2 < faces.length; f += 3) {
    for (let e = 0; e < 3; e++) {
      const a = faces[f + e], b = faces[f + ((e + 1) % 3)]
      const key = a < b ? `${a}-${b}` : `${b}-${a}`
      const list = edgeFaces.get(key)
      if (list) list.push(f)
      else edgeFaces.set(key, [f])
    }
  }
  const dihedral = (P, f1, f2) => Math.acos(Math.max(-1, Math.min(1, dot(faceNormal(P, f1), faceNormal(P, f2))))) / DEG
  let maxIncreaseDeg = 0
  let edgesOver10 = 0
  for (const list of edgeFaces.values()) {
    if (list.length !== 2 || !centroidNear(list[0])) continue // sınır/manifold olmayan kenar ya da bölge dışı
    const inc = dihedral(after, list[0], list[1]) - dihedral(before, list[0], list[1])
    if (inc > maxIncreaseDeg) maxIncreaseDeg = inc
    if (inc > 10) edgesOver10++
  }
  return { maxIncreaseDeg, edgesOver10 }
}

/** En büyük köşe yer değiştirmesi (mm): changes.json max_displacement_mm ve uyarılar için. */
export function maxDisplacement(a, b) {
  let m = 0
  for (let i = 0; i < a.length; i += 3) m = Math.max(m, Math.hypot(a[i] - b[i], a[i + 1] - b[i + 1], a[i + 2] - b[i + 2]))
  return m
}

/** GLB köşelerinden (m) topo konumlarına (mm). glb_to_topo çok→bir; ilk görülen alınır. */
export function gatherFromGlb(glbPositions, meta) {
  const g2t = meta.topology.glb_to_topo
  const out = new Float32Array(meta.topology.n_vertices * 3)
  for (let g = 0; g < g2t.length; g++) {
    const t = 3 * g2t[g]
    out[t] = glbPositions[3 * g] * 1000
    out[t + 1] = glbPositions[3 * g + 1] * 1000
    out[t + 2] = glbPositions[3 * g + 2] * 1000
  }
  return out
}

/** Topo konumlarını (mm) GLB köşe dizisine (m) kopyalar. glbPositionAttr: THREE.BufferAttribute veya Float32Array. */
export function scatterToGlb(topoPositions, meta, glbPositionAttr) {
  const g2t = meta.topology.glb_to_topo
  const arr = glbPositionAttr.array ?? glbPositionAttr
  for (let g = 0; g < g2t.length; g++) {
    const t = 3 * g2t[g]
    arr[3 * g] = topoPositions[t] / 1000
    arr[3 * g + 1] = topoPositions[t + 1] / 1000
    arr[3 * g + 2] = topoPositions[t + 2] / 1000
  }
  if (glbPositionAttr.isBufferAttribute) glbPositionAttr.needsUpdate = true
}

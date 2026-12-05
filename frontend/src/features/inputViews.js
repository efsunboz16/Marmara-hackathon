// Örtüşme modu görünüm listesi: modeli kuran bütün giriş fotoğrafları (GOREVLER §9, görev 12). Sahip: Talha. Saf.
//
// Hat artık 1-24 fotoğrafı açısız alıp kendisi sınıflandırıyor; meta.input_cameras eski yuvaların (front, right45, …)
// yanında p01, p02, … görünümlerini de içerir (ARCHITECTURE §12.8 views_used). Etiket kameranın bakış yönünden
// hesaplanır: kafa çerçevesi +X kişinin solu, +Y yukarı, +Z ileri; R'nin 3. satırı optik eksen (OpenCV +z), kafadan
// kameraya yön = −R[2]. Konumdan (C = −Rᵀ·t) hesaplamak kamera burna bakarken açıyı küçültüyor (gerçek fit'te
// profil −84° yerine bakış yönüyle −89,7°).

const KNOWN = { front: 'Ön', right45: 'Sağ 45°', left45: 'Sol 45°', right90: 'Sağ profil', left90: 'Sol profil' }
const KNOWN_ORDER = Object.keys(KNOWN)
const DEG = 180 / Math.PI

/** Giriş kamerasının kafaya göre açısı. yaw < 0: kişinin sağı görünür; pitch > 0: kamera yukarıda. */
export function cameraAngles(cam) {
  const d = cam.R[2].map((x) => -x)
  return {
    yaw: Math.atan2(d[0], d[2]) * DEG,
    pitch: Math.atan2(d[1], Math.hypot(d[0], d[2])) * DEG,
  }
}

/** Açıdan okunur etiket: "Ön", "Sağ 70°", "Arka", "Üstten · Sol 135°", "Alttan · Ön". 5°'ye yuvarlanır. */
export function angleLabel({ yaw, pitch }) {
  const a = Math.abs(yaw)
  const r5 = Math.round(a / 5) * 5
  const horiz = r5 <= 10 ? 'Ön' : r5 >= 165 ? 'Arka' : `${yaw < 0 ? 'Sağ' : 'Sol'} ${r5}°`
  if (pitch >= 30) return `Üstten · ${horiz}`
  if (pitch <= -25) return `Alttan · ${horiz}`
  return horiz
}

/**
 * Örtüşme modunda seçilebilecek görünümler. Eski yuvalar bilinen sırayla, ek görünümler sağdan sola açıya göre.
 * @param {object|null} meta meta.json
 * @param {Array<{name, file}>} [viewsUsed] job/report views_used (dosya adı eşleştirmesi için; isteğe bağlı)
 * @returns {Array<{slot, label, yaw, pitch, file: string|null}>}
 */
export function overlayViews(meta, viewsUsed) {
  const cams = (meta?.input_cameras ?? []).filter((c) => c?.slot && Array.isArray(c.R?.[2]))
  // İş durumunda `name` yükleme adı (p00…), hattın görünüm adı `view` (p01, front…); report'ta yalnız `name` (= görünüm).
  // Listede `view` varsa yalnız ona bakılır: kullanılmayan fotoğrafın yükleme adı (p03) başka bir kameranın adıyla çakışabilir.
  const used = (viewsUsed ?? []).filter(Boolean)
  const key = used.some((v) => v.view) ? (v) => v.view : (v) => v.name
  const files = new Map(used.filter(key).map((v) => [key(v), v.file ?? null]))
  const list = cams.map((c) => {
    const ang = cameraAngles(c)
    return { slot: c.slot, label: KNOWN[c.slot] ?? angleLabel(ang), yaw: ang.yaw, pitch: ang.pitch, file: files.get(c.slot) ?? null }
  })
  const rank = (v) => (KNOWN_ORDER.includes(v.slot) ? KNOWN_ORDER.indexOf(v.slot) : KNOWN_ORDER.length)
  list.sort((a, b) => rank(a) - rank(b) || a.yaw - b.yaw || a.slot.localeCompare(b.slot))
  // Aynı etiket iki kez çıkarsa (ör. iki "Sağ 70°") görünüm adıyla ayır.
  const seen = new Map()
  for (const v of list) seen.set(v.label, (seen.get(v.label) ?? 0) + 1)
  return list.map((v) => (seen.get(v.label) > 1 ? { ...v, label: `${v.label} (${v.slot})` } : v))
}

/** Varsayılan görünüm: "front" varsa o, yoksa öne en yakın (en küçük |yaw| + |pitch|). */
export function defaultView(views) {
  if (!views?.length) return null
  const front = views.find((v) => v.slot === 'front')
  if (front) return front.slot
  return views.reduce((a, b) => (Math.abs(b.yaw) + Math.abs(b.pitch) < Math.abs(a.yaw) + Math.abs(a.pitch) ? b : a)).slot
}

/**
 * Çoklu seçilen fotoğrafları dosya adıyla görünümlere eşler (views_used[].file). Büyük/küçük harf duyarsız.
 * @param {Array<{name: string}>} files File listesi
 * @param {Array<{slot, file}>} views overlayViews çıktısı
 * @returns {{assigned: Record<string, File>, unmatched: string[]}}
 */
export function matchPhotos(files, views) {
  const bySlotFile = new Map(views.filter((v) => v.file).map((v) => [v.file.toLowerCase(), v.slot]))
  const assigned = {}
  const unmatched = []
  for (const f of files ?? []) {
    const slot = bySlotFile.get(String(f.name).toLowerCase())
    if (slot) assigned[slot] = f
    else unmatched.push(f.name)
  }
  return { assigned, unmatched }
}

/**
 * Yüklemeden gelen fotoğrafları görünüm adına göre düzler. Eski yuvalar ({front: File, …}) aynen kalır;
 * çoklu yükleme bir dizi olarak gelirse ({photos: [File, …]}) dosya adıyla eşlenir.
 */
export function normalizePhotos(given, views) {
  if (!given) return {}
  const out = {}
  for (const [k, v] of Object.entries(given)) if (!Array.isArray(v) && v) out[k] = v
  for (const v of Object.values(given)) if (Array.isArray(v)) Object.assign(out, matchPhotos(v, views).assigned)
  return out
}

// Açısız toplu yükleme yardımcıları (GOREVLER §9 görev 7, sözleşme §9.1). Sahip: Muharrem.
// Saf fonksiyonlar: Upload.jsx kullanır, uploadPhotos.test.js test eder.

export const MAX_PHOTOS = 24 // backend/views.py MAX_PHOTOS
export const MAX_TOTAL_BYTES = 300 * 1024 * 1024 // backend/views.py MAX_TOTAL_BYTES

/** check-photo detected_slot → ekrandaki etiket. null: yüz yok ve yön çıkarılamadı. */
export const ANGLE_TR = {
  front: 'Ön',
  right45: 'Sağ 45°',
  left45: 'Sol 45°',
  right90: 'Sağ profil',
  left90: 'Sol profil',
  top: 'Üstten',
  bottom: 'Alttan',
  back: 'Arka',
}

/** Kapsama göstergesi: hangi açılar var. need: bugünkü hat için gerekli (yoksa uyarı). */
export const COVERAGE = [
  { id: 'front', label: 'Ön', need: true },
  { id: 'right45', label: 'Sağ 45°', need: true },
  { id: 'left45', label: 'Sol 45°', need: true },
  { id: 'right90', label: 'Sağ profil' },
  { id: 'left90', label: 'Sol profil' },
  { id: 'back', label: 'Arka' },
  { id: 'top', label: 'Üst / alt', also: ['bottom'] },
]

export function angleLabel(check) {
  if (!check) return 'Açı bulunuyor…'
  if (check.error) return 'Kullanılamaz'
  return ANGLE_TR[check.detected_slot] ?? 'Açı belirsiz'
}

/** Kullanılabilir fotoğraflar: kontrolü bitmiş ve dosya hatası olmayanlar (hatalı dosya işi 415 ile düşürür). */
export const usable = (items) => items.filter((i) => i.check && !i.check.error)

/**
 * items: [{check}], manual: {slot: File} (elle seçilen yuvalar) → {covered: Set, missing: [{id,label}], hasFace, pending}.
 * hasFace: en az bir fotoğrafta yüz (yoksa sunucu NO_FACE verir).
 */
export function coverage(items, manual = {}) {
  const covered = new Set(Object.keys(manual).filter((k) => manual[k]))
  for (const i of usable(items)) if (i.check.detected_slot) covered.add(i.check.detected_slot)
  for (const c of COVERAGE) if (c.also?.some((a) => covered.has(a))) covered.add(c.id)
  return {
    covered,
    missing: COVERAGE.filter((c) => c.need && !covered.has(c.id)),
    hasFace: !!manual.front || usable(items).some((i) => i.check.face_found),
    pending: items.some((i) => !i.check),
  }
}

/** Eklenecek dosyalar → {accepted, rejected: [mesaj]}. Fotoğraf olmayanı, 24'ü ve 300 MB'ı aşanı ayıklar. */
export function admit(current, incoming) {
  const accepted = []
  const rejected = []
  let total = current.reduce((s, i) => s + i.file.size, 0)
  let skippedType = 0
  for (const f of incoming) {
    const isImage = f.type?.startsWith('image/') || /\.(jpe?g|png|heic|heif)$/i.test(f.name)
    if (!isImage) { skippedType++; continue }
    if (current.length + accepted.length >= MAX_PHOTOS) {
      rejected.push(`En fazla ${MAX_PHOTOS} fotoğraf yüklenebilir; fazlası eklenmedi.`)
      break
    }
    if (total + f.size > MAX_TOTAL_BYTES) {
      rejected.push('Fotoğrafların toplamı 300 MB\'ı aşıyor; fazlası eklenmedi.')
      break
    }
    total += f.size
    accepted.push(f)
  }
  if (skippedType) rejected.unshift(`${skippedType} dosya fotoğraf olmadığı için atlandı (JPG, PNG veya HEIC).`)
  return { accepted, rejected }
}

/**
 * İş bitince örtüşme modu için Editor `photos`. sent: işe gönderilen photos dizisi (sırası p00, p01…).
 * Anahtarlar: yükleme adı (p00…; N görünümlü hatta `slots_used` ek görünümü buna eşler, ör. p01 → p00) ve
 * atanan yuva (front…). Elle seçilen yuva her zaman önceliklidir. photoForSlot(photos, job, slot) ikisini de bulur.
 */
export function slotFiles(viewsUsed, sent, manual = {}) {
  const out = {}
  sent.forEach((f, i) => { out[`p${String(i).padStart(2, '0')}`] = f })
  for (const v of viewsUsed ?? []) {
    const m = /^p(\d+)$/.exec(v.name ?? '')
    if (v.slot && m && sent[Number(m[1])]) out[v.slot] = sent[Number(m[1])]
  }
  for (const [k, f] of Object.entries(manual)) if (f) out[k] = f
  return out
}

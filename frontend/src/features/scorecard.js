// Benzerlik karnesi (ARCHITECTURE §8.1, §12.8): report.json → okunur satırlar. Sahip: Talha. Saf.
// Amaç: jürinin gözle verdiği benzerlik puanını (A, 40) ölçümle desteklemek.
//
// Eşikler takımın geliştirme setine göre (4 kişi, Efsun): profil hatası 0,53-0,74 mm, siluet IoU 0,99,
// nokta hatası ~2-5 px (1152×1536 görüntü). "iyi/orta/zayıf" bir kalite etiketi, klinik bir yargı değil.

import { angleLabel, overlayViews } from './inputViews'

const VIEW = { front: 'ön', right45: 'sağ 45°', left45: 'sol 45°', right90: 'sağ', left90: 'sol' }
const n1 = (v) => v.toFixed(1).replace('.', ',')
// 1 mm altındaki hatalar iki ondalıkla: 0,34 → 0,25 tek ondalıkta "0,3 → 0,3" görünür, iyileşme kaybolur.
const mm = (v) => v.toFixed(Math.abs(v) < 1 ? 2 : 1).replace('.', ',')

export const THRESHOLDS = {
  landmark_px: { good: 3, ok: 6 }, // küçük daha iyi
  iou: { good: 0.97, ok: 0.93 }, // büyük daha iyi
  profile_mm: { good: 1, ok: 2 }, // küçük daha iyi
  // Arka/üst siluet görünümü: saç ve boyun maskeyi bozar; Efsun'un 10 açılı setinde 0,90-0,95, hat 0,80 altını atar.
  silhouette_iou: { good: 0.93, ok: 0.88 },
}

const lowerBetter = (v, t) => (v <= t.good ? 'good' : v <= t.ok ? 'ok' : 'weak')
const higherBetter = (v, t) => (v >= t.good ? 'good' : v >= t.ok ? 'ok' : 'weak')

/** {görünüm: sayı|null} → [[görünüm, sayı], ...] (null'lar atılır, bilinen sıra korunur). */
function perView(obj) {
  if (!obj || typeof obj !== 'object') return []
  return Object.keys(VIEW).filter((k) => Number.isFinite(obj[k])).map((k) => [k, obj[k]])
}

export const STATUS_LABEL = { good: 'iyi', ok: 'orta', weak: 'zayıf' }

/**
 * @param {object|null} report report.json
 * @returns {{rows: Array<{id, label, value, status: 'good'|'ok'|'weak'|null, help}>, note: string|null}}
 */
export function scorecardRows(report) {
  if (!report) return { rows: [], note: 'Bu model için benzerlik raporu yok.' }
  const rows = []

  const LEVEL = {
    refined: ['Kişiye özgü burun inceltmesi uygulandı', 'good'],
    flame: ['FLAME + profil hizalama (burun inceltmesi uygulanmadı)', 'ok'],
    fallback: ['Yedek model: yalnız ön fotoğraf (profil yok)', 'weak'],
  }
  const [levelText, levelStatus] = LEVEL[report.level] ?? [String(report.level ?? '—'), null]
  rows.push({ id: 'level', label: 'Model düzeyi', value: levelText, status: levelStatus,
    help: 'refined: burun profil fotoğraflarına göre ayrıca inceltildi; flame: yüz şablonu + profil; fallback: yedek hat.' })

  for (const [id, key, label] of [
    ['landmarks', 'landmark_err_px', 'Yüz noktaları uyumu'],
    ['landmarks_nose', 'landmark_err_px_nose', 'Burun noktaları uyumu'],
  ]) {
    const v = perView(report[key])
    if (!v.length) continue
    rows.push({ id, label,
      value: `${v.map(([, x]) => n1(x)).join(' · ')} px (${v.map(([k]) => VIEW[k]).join(' · ')})`,
      status: lowerBetter(Math.max(...v.map(([, x]) => x)), THRESHOLDS.landmark_px),
      help: 'Modelin yüz noktaları fotoğrafa izdüşürüldüğünde fotoğraftaki yerlerine ortalama uzaklık (piksel). Küçük daha iyi.' })
  }

  const iou = perView(report.silhouette_iou)
  if (iou.length) {
    rows.push({ id: 'iou', label: 'Profil siluet uyumu',
      value: `${iou.map(([, x]) => `%${Math.round(x * 100)}`).join(' · ')} (${iou.map(([k]) => VIEW[k]).join(' · ')})`,
      status: higherBetter(Math.min(...iou.map(([, x]) => x)), THRESHOLDS.iou),
      help: 'Yandan bakınca model silueti ile fotoğraftaki yüz siluetinin örtüşmesi (IoU). %100 tam örtüşme.' })
  }

  const prof = perView(report.profile_err_mm)
  if (prof.length) {
    const rejected = report.profile_accepted === false
    rows.push({ id: 'profile', label: 'Profil çizgisi hatası',
      value: `${prof.map(([, x]) => mm(x)).join(' · ')} mm (${prof.map(([k]) => VIEW[k]).join(' · ')})${rejected ? ' — kabul edilmedi' : ''}`,
      status: rejected ? 'weak' : lowerBetter(Math.max(...prof.map(([, x]) => x)), THRESHOLDS.profile_mm),
      help: rejected
        ? 'Profil hizalaması kabul testini geçemedi; model profilsiz fit ile üretildi.'
        : 'Modelin alından çeneye profil çizgisinin fotoğraftaki profilden ortalama sapması (mm). Küçük daha iyi.' })
  }

  const nose = report.nose_profile_err_mm
  if (nose && Number.isFinite(nose.flame_only) && Number.isFinite(nose.refined)) {
    const gain = nose.flame_only > 0 ? Math.round((1 - nose.refined / nose.flame_only) * 100) : 0
    rows.push({ id: 'nose', label: 'Burun profili hatası',
      value: `yalnız FLAME ${mm(nose.flame_only)} → bizim ${mm(nose.refined)} mm${gain > 0 ? ` (−%${gain})` : ''}`,
      status: nose.refined < nose.flame_only ? 'good' : 'ok',
      help: `Burun penceresinde (kök → burun altı) siluet hatası; hazır yüz şablonuna göre iyileşme. ${nose.held_out ? 'Fit\'e girmeyen (saklı) profilde ölçüldü.' : 'Fit\'e giren profilde ölçüldü.'}` })
  }

  if (Number.isFinite(report.scale_uncertainty_pct)) {
    rows.push({ id: 'scale', label: 'Ölçek belirsizliği', value: `±%${n1(report.scale_uncertainty_pct)}`, status: null,
      help: 'mm değerleri iris çapından (11,7 mm) ölçeklenir; insanlar arası iris farkı bu kadar belirsizlik getirir.' })
  }

  return { rows, note: typeof report.note === 'string' ? report.note : null }
}

const KIND = { face: 'yüz', profile: 'profil', silhouette: 'siluet' }
const RANK = { good: 0, ok: 1, weak: 2 }
const worst = (...st) => st.filter(Boolean).sort((a, b) => RANK[b] - RANK[a])[0] ?? null
const pct = (x) => `%${Math.round(x * 100)}`

/**
 * Fotoğraf başına uyum (GOREVLER §9 görev 12): her giriş fotoğrafında modelin ne kadar oturduğu.
 * Bunlar FİT hatasıdır (fotoğraf modele girdi); bağımsız doğruluk saklı görünüm testinde (pipeline.heldout_views).
 * @param {object|null} report report.json (views_used, landmark_err_px, silhouette_iou, profile_err_mm, silhouette_fit)
 * @param {object|null} meta meta.json (input_cameras → açı etiketi ve sıra)
 * @param {Array} [jobViews] iş durumundaki views_used (kullanılmayan fotoğrafın nedeni: `reason`, eşleşme `view`)
 * @returns {Array<{slot, label, kind, file, used, value, status, help}>}
 */
export function photoRows(report, meta, jobViews) {
  const used = Array.isArray(report?.views_used) ? report.views_used.filter((v) => v?.name) : []
  if (!used.length) return []
  const cams = overlayViews(meta)
  const order = new Map(cams.map((v, i) => [v.slot, i]))
  const camBy = new Map(cams.map((v) => [v.slot, v]))
  const reasons = new Map((jobViews ?? []).filter((v) => v?.view && v.reason).map((v) => [v.view, v.reason]))
  const lm = report.landmark_err_px ?? {}
  const iou = report.silhouette_iou ?? {}
  const prof = report.profile_err_mm ?? {}
  const edgeAfter = report.silhouette_fit?.accepted ? report.silhouette_fit.views ?? {} : {}

  const rows = used.map((v) => {
    // views_used yaw'ı +sağ (MediaPipe/WHENet); kamera etiketi −sağ. Kamerası olmayan fotoğrafta yalnız yatay açı.
    const label = camBy.get(v.name)?.label ?? (Number.isFinite(v.yaw_deg) ? angleLabel({ yaw: -v.yaw_deg, pitch: 0 }) : v.name)
    const row = { slot: v.name, label, kind: KIND[v.kind] ?? String(v.kind ?? '—'), file: v.file ?? null, used: v.used !== false }
    if (v.used === false) {
      return { ...row, value: 'kullanılmadı', status: null,
        help: reasons.get(v.name) ?? 'Hat bu fotoğrafın açısını bulamadı ya da kabul testini geçmedi; model onsuz kuruldu.' }
    }
    if (v.kind === 'face' && Number.isFinite(lm[v.name])) {
      return { ...row, value: `nokta ${n1(lm[v.name])} px`, status: lowerBetter(lm[v.name], THRESHOLDS.landmark_px),
        help: 'Modelin yüz noktaları bu fotoğrafa izdüşürüldüğünde fotoğraftaki yerlerine ortalama uzaklık (piksel).' }
    }
    if (v.kind === 'face') {
      const e = edgeAfter[v.name]?.[1]
      return { ...row, value: `kamera bulundu${Number.isFinite(e) ? ` · kenar ${n1(e)} px` : ''}`, status: null,
        help: 'Üstten/alttan yüz fotoğrafı şekle girmez; yalnız kamerası bulunur (doku ve örtüşme modu için).' }
    }
    if (v.kind === 'profile') {
      const i = iou[v.name], m = prof[v.name]
      const parts = [Number.isFinite(m) && `profil ${mm(m)} mm`, Number.isFinite(i) && `siluet ${pct(i)}`].filter(Boolean)
      return { ...row, value: parts.join(' · ') || 'kullanıldı',
        status: worst(Number.isFinite(m) && lowerBetter(m, THRESHOLDS.profile_mm), Number.isFinite(i) && higherBetter(i, THRESHOLDS.iou)),
        help: 'Yandan profil: alından çeneye profil çizgisinin fotoğraftan sapması (mm) ve siluet örtüşmesi.' }
    }
    const i = v.silhouette_iou
    const e = edgeAfter[v.name]?.[1] ?? v.edge_err_px
    const parts = [Number.isFinite(i) && `siluet ${pct(i)}`, Number.isFinite(e) && `kenar ${n1(e)} px`].filter(Boolean)
    return { ...row, value: parts.join(' · ') || 'kullanıldı',
      status: Number.isFinite(i) ? higherBetter(i, THRESHOLDS.silhouette_iou) : null,
      help: 'Yüzün görünmediği fotoğraf (arka, üst): kafa silueti ile modelin örtüşmesi ve ortalama kenar uzaklığı.' }
  })
  const pos = (r) => order.get(r.slot) ?? Number.MAX_SAFE_INTEGER
  return rows.sort((a, b) => pos(a) - pos(b) || Number(b.used) - Number(a.used) || a.slot.localeCompare(b.slot))
}

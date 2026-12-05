// Benzerlik karnesi: üç kaynağın raporu (FLAME hattı, level 0 yedeği, mock) ve eksik alanlar.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { photoRows, scorecardRows, STATUS_LABEL } from './scorecard'

// FLAME hattının (pipeline/real.py) ürettiği biçim; değerler geliştirme setine benzer, kişisel değil.
const REAL = {
  level: 'flame',
  landmark_err_px: { front: 2.82, right45: 4.81, left45: 4.45 },
  landmark_err_px_nose: { front: 1.62, right45: 3.01, left45: null },
  silhouette_iou: { right90: 0.989, left90: 0.99 },
  profile_err_mm: { right90: 0.6, left90: 0.69 },
  profile_accepted: true,
  nose_profile_err_mm: null,
  scale_uncertainty_pct: 5.5,
  nose_refine_accepted: false,
}
// Muharrem'in level 0 yedeği (backend/fallback.py).
const FALLBACK = {
  level: 'fallback', landmark_err_px: null, silhouette_iou: null, nose_profile_err_mm: null,
  scale_uncertainty_pct: 8.0, nose_refine_accepted: false, note: 'Level 0: yalnız ön fotoğraf; profil ve kafa arkası yok.',
}
const row = (r, id) => r.rows.find((x) => x.id === id)

describe('scorecardRows', () => {
  it('FLAME hattı raporu: satırlar, değerler ve durumlar', () => {
    const r = scorecardRows(REAL)
    expect(r.rows.map((x) => x.id)).toEqual(['level', 'landmarks', 'landmarks_nose', 'iou', 'profile', 'scale'])
    expect(row(r, 'landmarks').value).toBe('2,8 · 4,8 · 4,5 px (ön · sağ 45° · sol 45°)')
    expect(row(r, 'landmarks').status).toBe('ok') // en kötüsü 4,8 px
    expect(row(r, 'landmarks_nose').value).toBe('1,6 · 3,0 px (ön · sağ 45°)') // null görünüm atlanır
    expect(row(r, 'iou')).toMatchObject({ value: '%99 · %99 (sağ · sol)', status: 'good' })
    expect(row(r, 'profile')).toMatchObject({ value: '0,60 · 0,69 mm (sağ · sol)', status: 'good' })
    expect(row(r, 'level').status).toBe('ok')
    expect(row(r, 'scale')).toMatchObject({ value: '±%5,5', status: null })
  })

  it('burun inceltmesi: iyileşme yüzdesi ve saklı profil açıklaması', () => {
    const r = scorecardRows({ ...REAL, level: 'refined', nose_profile_err_mm: { flame_only: 2.4, refined: 1.1, view: 'right90', held_out: true } })
    expect(row(r, 'nose')).toMatchObject({ value: 'yalnız FLAME 2,4 → bizim 1,1 mm (−%54)', status: 'good' })
    expect(row(r, 'nose').help).toMatch(/saklı/)
    expect(row(r, 'level').status).toBe('good')
  })

  it('1 mm altındaki burun hatası iki ondalıkla: iyileşme görünür kalır', () => {
    const r = scorecardRows({ ...REAL, nose_profile_err_mm: { flame_only: 0.34, refined: 0.25, held_out: false } })
    expect(row(r, 'nose').value).toBe('yalnız FLAME 0,34 → bizim 0,25 mm (−%26)')
  })

  it('profil kabul edilmediyse zayıf ve açıklamalı', () => {
    const p = row(scorecardRows({ ...REAL, profile_accepted: false }), 'profile')
    expect(p.status).toBe('weak')
    expect(p.value).toMatch(/kabul edilmedi/)
  })

  it('level 0 yedeği: boş alanlar çökmeden atlanır, not gösterilir', () => {
    const r = scorecardRows(FALLBACK)
    expect(r.rows.map((x) => x.id)).toEqual(['level', 'scale'])
    expect(row(r, 'level').status).toBe('weak')
    expect(r.note).toMatch(/yalnız ön fotoğraf/)
  })

  it('rapor yoksa açıklama; mock rapor işlenir', () => {
    expect(scorecardRows(null)).toEqual({ rows: [], note: 'Bu model için benzerlik raporu yok.' })
    const mock = JSON.parse(readFileSync(new URL('../../../shared/mock/mock_report.json', import.meta.url), 'utf8'))
    expect(scorecardRows(mock).rows.length).toBeGreaterThan(2)
  })

  it('her durumun Türkçe etiketi var (renk tek başına bilgi taşımaz)', () => {
    for (const s of ['good', 'ok', 'weak']) expect(STATUS_LABEL[s]).toBeTruthy()
  })
})

// Kamera: yaw/pitch (derece; − = kişinin sağı), 400 mm'den kafa merkezine bakar (inputViews.test ile aynı kurulum).
function cam(slot, yaw, pitch = 0) {
  const r = Math.PI / 180
  const d = [Math.sin(yaw * r) * Math.cos(pitch * r), Math.sin(pitch * r), Math.cos(yaw * r) * Math.cos(pitch * r)]
  return { slot, R: [[1, 0, 0], [0, 1, 0], d.map((x) => -x)], t: [0, 0, 400] }
}
// 10 fotoğraflı etiketsiz iş (görev 3/4 biçimi; değerler sentetik).
const N_META = {
  input_cameras: [cam('front', 0), cam('right45', -42), cam('left45', 40), cam('right90', -85), cam('left90', 84),
    cam('p01', -20), cam('p02', 0, 45), cam('p03', 178)],
}
const N_REPORT = {
  ...REAL,
  landmark_err_px: { front: 2.8, right45: 4.2, left45: 3.9, p01: 7.1 },
  views_used: [
    { name: 'p03', file: 'arka.jpeg', kind: 'silhouette', yaw_deg: -175, used: true, silhouette_iou: 0.91, edge_err_px: 6.2 },
    { name: 'front', file: 'on.jpeg', kind: 'face', yaw_deg: 1, used: true },
    { name: 'right45', file: 'sag45.jpeg', kind: 'face', yaw_deg: 42, used: true },
    { name: 'left45', file: 'sol45.jpeg', kind: 'face', yaw_deg: -40, used: true },
    { name: 'right90', file: 'sag90.jpeg', kind: 'profile', yaw_deg: 85, used: true },
    { name: 'left90', file: 'sol90.jpeg', kind: 'profile', yaw_deg: -84, used: true },
    { name: 'p01', file: 'sag20.jpeg', kind: 'face', yaw_deg: 20, used: true },
    { name: 'p02', file: 'ust.jpeg', kind: 'face', yaw_deg: 0, pitch_deg: 50, used: true, pose: 'pnp', fit: 'steep' },
    { name: 'p04', file: 'bulanik.jpeg', kind: 'silhouette', yaw_deg: 120, used: false, silhouette_iou: 0.62 },
  ],
  silhouette_fit: { accepted: true, views: { p03: [9.4, 4.1], p02: [6.0, 3.2] } },
}

describe('photoRows (fotoğraf başına uyum)', () => {
  it('views_used yoksa boş (eski rapor, level 0, rapor yok)', () => {
    expect(photoRows(REAL, N_META)).toEqual([])
    expect(photoRows(FALLBACK, null)).toEqual([])
    expect(photoRows(null, null)).toEqual([])
  })

  it('her fotoğraf türü kendi ölçüsüyle; sıra örtüşme listesiyle aynı, kullanılmayan sonda', () => {
    const rows = photoRows(N_REPORT, N_META)
    expect(rows.map((r) => r.slot)).toEqual(['front', 'right45', 'left45', 'right90', 'left90', 'p01', 'p02', 'p03', 'p04'])
    const by = Object.fromEntries(rows.map((r) => [r.slot, r]))
    expect(by.front).toMatchObject({ label: 'Ön', kind: 'yüz', value: 'nokta 2,8 px', status: 'good', file: 'on.jpeg' })
    expect(by.right45).toMatchObject({ value: 'nokta 4,2 px', status: 'ok' })
    expect(by.p01).toMatchObject({ label: 'Sağ 20°', value: 'nokta 7,1 px', status: 'weak' })
    expect(by.right90).toMatchObject({ kind: 'profil', value: 'profil 0,60 mm · siluet %99', status: 'good' })
    // Üstten yüz: şekle girmez, kamera bulunur; kenar hatası siluet fit'i SONRASI
    expect(by.p02).toMatchObject({ label: 'Üstten · Ön', value: 'kamera bulundu · kenar 3,2 px', status: null })
    // Arka: siluet IoU + siluet fit sonrası kenar
    expect(by.p03).toMatchObject({ label: 'Arka', kind: 'siluet', value: 'siluet %91 · kenar 4,1 px', status: 'ok' })
    // Kullanılmayan: kamerası yok, etiket views_used yaw'ından (+sağ → −), durum yok, neden açıklamada
    expect(by.p04).toMatchObject({ label: 'Sağ 120°', value: 'kullanılmadı', status: null, used: false })
    expect(by.p04.help).toMatch(/onsuz/)
  })

  it('kullanılmama nedeni iş durumundan (views_used[].view eşleşmesi)', () => {
    const job = [{ name: 'p07', view: 'p04', reason: 'p04 fotoğrafının açısı bulunamadı (IoU 0.62).' }]
    expect(photoRows(N_REPORT, N_META, job).find((r) => r.slot === 'p04').help).toBe('p04 fotoğrafının açısı bulunamadı (IoU 0.62).')
  })

  it('siluet fit reddedildiyse kenar hatası poz aramasından; profil eşik dışıysa en kötü durum', () => {
    const rep = { ...N_REPORT, silhouette_fit: { accepted: false, views: { p03: [9.4, 4.1] } },
      silhouette_iou: { right90: 0.9, left90: 0.99 } }
    const by = Object.fromEntries(photoRows(rep, N_META).map((r) => [r.slot, r]))
    expect(by.p03.value).toBe('siluet %91 · kenar 6,2 px')
    expect(by.right90.status).toBe('weak') // profil 0,6 mm iyi ama siluet %90 zayıf → zayıf
  })

  it('meta yoksa da çalışır: etiket açıdan, sıra adla', () => {
    const rows = photoRows(N_REPORT, null)
    expect(rows).toHaveLength(9)
    expect(rows.find((r) => r.slot === 'right45').label).toBe('Sağ 40°')
  })
})

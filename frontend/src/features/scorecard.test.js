// Benzerlik karnesi: üç kaynağın raporu (FLAME hattı, level 0 yedeği, mock) ve eksik alanlar.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { scorecardRows, STATUS_LABEL } from './scorecard'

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

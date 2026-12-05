import { describe, expect, it } from 'vitest'
import { cameraPose, EXTRA_VIEWS, extraViewIds, VIEW_LABELS } from './cameras'
import flameMeta from '../../../shared/mock/flame_mean_meta.json'
import mockMeta from '../../../shared/mock/mock_meta.json'

describe('cameraPose', () => {
  it('standart görünümler meta.views tanımından (sağ = −X)', () => {
    const p = cameraPose(flameMeta, 'right90')
    expect(p.position[0]).toBeLessThan(p.target[0] - 0.9)
    expect(p.fov).toBe(flameMeta.camera.fov_deg)
  })

  it('arka: kamera kafanın arkasında, hedef kafa merkezine kaydırılmış', () => {
    const p = cameraPose(flameMeta, 'back')
    const t = flameMeta.camera.target.map((x) => x / 1000)
    expect(p.position[2]).toBeLessThan(p.target[2] - 0.99)
    expect(p.target[2]).toBeLessThan(t[2]) // yüzün önünden kafanın ortasına
    expect(Math.hypot(...p.position.map((x, i) => x - p.target[i]))).toBeCloseTo(flameMeta.camera.distance_mm / 1000, 6)
  })

  it('üst: kamera yukarıda ve önde', () => {
    const p = cameraPose(flameMeta, 'top')
    expect(p.position[1] - p.target[1]).toBeCloseTo(Math.sin((60 * Math.PI) / 180), 6)
    expect(p.position[2]).toBeGreaterThan(p.target[2])
  })

  it('meta.views aynı adla tanım verirse o kullanılır; bilinmeyen görünüm hata', () => {
    const meta = { ...flameMeta, views: { ...flameMeta.views, back: { azimuth_deg: 170, elevation_deg: 10 } } }
    const p = cameraPose(meta, 'back')
    expect(p.target).toEqual(flameMeta.camera.target.map((x) => x / 1000)) // meta tanımında kaydırma yok
    expect(() => cameraPose(flameMeta, 'yok')).toThrow(/Bilinmeyen/)
  })
})

describe('extraViewIds', () => {
  it('FLAME kafada arka/üst var; yedek ve mock modelde yok', () => {
    expect(extraViewIds(flameMeta)).toEqual(['back', 'top'])
    expect(extraViewIds({ topology: { name: 'mediapipe_face_468' } })).toEqual([])
    expect(extraViewIds(mockMeta)).toEqual([])
    expect(extraViewIds(null)).toEqual([])
  })

  it('ek görünümler standart listeye (pafta) karışmaz', () => {
    for (const id of Object.keys(EXTRA_VIEWS)) expect(VIEW_LABELS[id]).toBeUndefined()
  })
})

import { describe, expect, it } from 'vitest'
import { admit, angleLabel, coverage, MAX_PHOTOS, slotFiles, usable } from './uploadPhotos'
import { photoForSlot } from '../viewer/overlay'

const face = (slot) => ({ check: { face_found: true, kind: 'face', detected_slot: slot, warnings: [] } })
const sil = (slot) => ({ check: { face_found: false, kind: 'silhouette', detected_slot: slot, warnings: [] } })
const file = (name, size = 1000, type = 'image/jpeg') => ({ name, size, type })

describe('angleLabel', () => {
  it('etiketler', () => {
    expect(angleLabel(null)).toBe('Açı bulunuyor…')
    expect(angleLabel({ detected_slot: 'right45' })).toBe('Sağ 45°')
    expect(angleLabel({ detected_slot: 'back' })).toBe('Arka')
    expect(angleLabel({ detected_slot: null })).toBe('Açı belirsiz')
    expect(angleLabel({ error: true })).toBe('Kullanılamaz')
  })
})

describe('coverage', () => {
  it('ön + iki 45° yeterli', () => {
    const c = coverage([face('front'), face('right45'), face('left45'), sil('back')])
    expect(c.missing).toEqual([])
    expect(c.hasFace).toBe(true)
    expect(c.covered.has('back')).toBe(true)
  })
  it('eksik 45° söylenir; alt üst/alt çipini yakar', () => {
    const c = coverage([face('front'), face('bottom')])
    expect(c.missing.map((m) => m.id)).toEqual(['right45', 'left45'])
    expect(c.covered.has('top')).toBe(true)
  })
  it('yüz yoksa hasFace false; bekleyen varsa pending', () => {
    expect(coverage([sil('back'), sil('right90')]).hasFace).toBe(false)
    expect(coverage([face('front'), { check: null }]).pending).toBe(true)
  })
  it('hatalı dosya sayılmaz; elle seçilen yuva sayılır', () => {
    const bad = { check: { error: true, warnings: [] } }
    expect(usable([bad, face('front')])).toHaveLength(1)
    const c = coverage([bad], { front: file('on.jpg'), right45: file('r.jpg') })
    expect(c.hasFace).toBe(true)
    expect(c.missing.map((m) => m.id)).toEqual(['left45'])
  })
})

describe('admit', () => {
  it('fotoğraf olmayanı atlar', () => {
    const { accepted, rejected } = admit([], [file('a.jpg'), file('v.mp4', 10, 'video/mp4'), file('b.HEIC', 10, '')])
    expect(accepted.map((f) => f.name)).toEqual(['a.jpg', 'b.HEIC'])
    expect(rejected[0]).toMatch(/1 dosya/)
  })
  it(`${MAX_PHOTOS} sınırı`, () => {
    const current = Array.from({ length: MAX_PHOTOS - 1 }, (_, i) => ({ file: file(`${i}.jpg`) }))
    const { accepted, rejected } = admit(current, [file('x.jpg'), file('y.jpg')])
    expect(accepted).toHaveLength(1)
    expect(rejected[0]).toMatch(/En fazla/)
  })
  it('toplam boyut sınırı', () => {
    const { accepted, rejected } = admit([], [file('a.jpg', 200 * 1024 * 1024), file('b.jpg', 200 * 1024 * 1024)])
    expect(accepted).toHaveLength(1)
    expect(rejected[0]).toMatch(/300 MB/)
  })
})

describe('slotFiles', () => {
  it('views_used pNN → gönderilen dosya; elle seçilen öncelikli', () => {
    const sent = ['A', 'B', 'C']
    const vu = [{ name: 'p00', slot: 'right45' }, { name: 'p01', slot: 'front' }, { name: 'p02', slot: null }]
    const up = { p00: 'A', p01: 'B', p02: 'C' } // yükleme adları: ek görünümler için (slots_used p01 → p02 gibi)
    expect(slotFiles(vu, sent)).toEqual({ ...up, right45: 'A', front: 'B' })
    expect(slotFiles(vu, sent, { front: 'M' })).toEqual({ ...up, right45: 'A', front: 'M' })
    expect(slotFiles(undefined, [], { front: 'M', left45: null })).toEqual({ front: 'M' })
  })
})

describe('slotFiles + photoForSlot (N görünümlü hat)', () => {
  it('ek görünüm yükleme adıyla bulunur', () => {
    const photos = slotFiles([{ name: 'p01', slot: 'front' }], ['A', 'B', 'C'])
    const job = { slots_used: { front: 'front', p01: 'p00', p02: 'p02' } }
    expect(photoForSlot(photos, job, 'front')).toBe('B')
    expect(photoForSlot(photos, job, 'p01')).toBe('A')
    expect(photoForSlot(photos, job, 'p02')).toBe('C')
  })
})

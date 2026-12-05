import { describe, expect, it } from 'vitest'
import { angleLabel, cameraAngles, defaultView, matchPhotos, normalizePhotos, overlayViews } from './inputViews'

const RAD = Math.PI / 180

/** yaw/pitch'teki (derece) kamera, 400 mm uzaktan `target`a bakar. OpenCV ekseni: x sağ, y aşağı, z ileri. */
function cam(slot, yaw, pitch = 0, target = [0, 0, 0]) {
  const C = [Math.sin(yaw * RAD) * Math.cos(pitch * RAD), Math.sin(pitch * RAD), Math.cos(yaw * RAD) * Math.cos(pitch * RAD)]
    .map((x, i) => target[i] + 400 * x)
  const n = (v) => v.map((x) => x / Math.hypot(...v))
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
  const z = n(C.map((x, i) => target[i] - x))
  const x = n(cross(z, [0, -1, 0]).some((v) => Math.abs(v) > 1e-9) ? cross(z, [0, -1, 0]) : [1, 0, 0])
  const y = cross(z, x)
  const R = [x, y, z]
  const t = R.map((row) => -(row[0] * C[0] + row[1] * C[1] + row[2] * C[2]))
  return { slot, R, t, fx: 1000, fy: 1000, cx: 576, cy: 768, width: 1152, height: 1536 }
}

describe('cameraAngles', () => {
  it('kamera konumundan yaw/pitch (sağ = negatif, üst = pozitif)', () => {
    for (const [yaw, pitch] of [[0, 0], [-45, 0], [45, 5], [-90, -10], [135, 40], [180, 0]]) {
      const a = cameraAngles(cam('x', yaw, pitch))
      expect(Math.abs(((a.yaw - yaw + 540) % 360) - 180)).toBeLessThan(1e-6)
      expect(a.pitch).toBeCloseTo(pitch, 6)
    }
  })

  it('kafa merkezine değil buruna bakan kamera: açı bakış yönünden (konum kaydırmaz)', () => {
    // Kamera hedefi burun önü (Z +90 mm): konumdan hesaplasaydık 90° profil ~78° çıkardı.
    for (const yaw of [-90, -45, 70, 135]) expect(cameraAngles(cam('x', yaw, 0, [0, 20, 90])).yaw).toBeCloseTo(yaw, 6)
  })
})

describe('angleLabel', () => {
  it.each([
    [{ yaw: 3, pitch: 0 }, 'Ön'],
    [{ yaw: -9, pitch: 4 }, 'Ön'],
    [{ yaw: -21, pitch: 0 }, 'Sağ 20°'],
    [{ yaw: 68, pitch: 0 }, 'Sol 70°'],
    [{ yaw: -134, pitch: 10 }, 'Sağ 135°'],
    [{ yaw: 178, pitch: 0 }, 'Arka'],
    [{ yaw: -170, pitch: 0 }, 'Arka'],
    [{ yaw: 0, pitch: 45 }, 'Üstten · Ön'],
    [{ yaw: 175, pitch: 50 }, 'Üstten · Arka'],
    [{ yaw: 2, pitch: -30 }, 'Alttan · Ön'],
  ])('%o → %s', (ang, label) => expect(angleLabel(ang)).toBe(label))
})

describe('overlayViews', () => {
  it('meta yoksa ya da kamera yoksa boş', () => {
    expect(overlayViews(null)).toEqual([])
    expect(overlayViews({})).toEqual([])
    expect(overlayViews({ input_cameras: [{ slot: 'p01' }] })).toEqual([]) // R/t eksik
  })

  it('eski 5 yuva: bilinen etiketler, bilinen sıra', () => {
    const meta = { input_cameras: [cam('left90', 85), cam('right45', -40), cam('front', 1), cam('left45', 38), cam('right90', -84)] }
    expect(overlayViews(meta).map((v) => [v.slot, v.label])).toEqual([
      ['front', 'Ön'], ['right45', 'Sağ 45°'], ['left45', 'Sol 45°'], ['right90', 'Sağ profil'], ['left90', 'Sol profil'],
    ])
  })

  it('15 görünümlü iş: eski yuvalar önce, ekler sağdan sola, açıdan etiket, dosya adı views_used\'tan', () => {
    const extra = [[-20, 0], [20, 0], [-70, 0], [70, 0], [-135, 0], [135, 0], [180, 0], [0, 45], [180, 45], [0, -30]]
    const meta = {
      input_cameras: [
        cam('front', 0), cam('right45', -45), cam('left45', 45), cam('right90', -90), cam('left90', 90),
        ...extra.map(([y, p], i) => cam(`p${String(i + 1).padStart(2, '0')}`, y, p)),
      ],
    }
    const used = extra.map((_, i) => ({ name: `p${String(i + 1).padStart(2, '0')}`, file: `IMG_${i + 1}.jpeg` }))
    const views = overlayViews(meta, used)
    expect(views).toHaveLength(15)
    expect(views.slice(0, 5).map((v) => v.slot)).toEqual(['front', 'right45', 'left45', 'right90', 'left90'])
    const extras = views.slice(5)
    expect(extras.map((v) => v.yaw)).toEqual([...extras.map((v) => v.yaw)].sort((a, b) => a - b))
    const labels = Object.fromEntries(extras.map((v) => [v.slot, v.label]))
    expect(labels).toMatchObject({
      p01: 'Sağ 20°', p02: 'Sol 20°', p03: 'Sağ 70°', p04: 'Sol 70°', p05: 'Sağ 135°', p06: 'Sol 135°',
      p07: 'Arka', p08: 'Üstten · Ön', p09: 'Üstten · Arka', p10: 'Alttan · Ön',
    })
    expect(extras.find((v) => v.slot === 'p07').file).toBe('IMG_7.jpeg')
    expect(views[0].file).toBeNull() // views_used'da yok
  })

  it('iş durumundaki views_used: kamera adı `view` alanında, `name` yükleme adı (Muharrem, #68)', () => {
    const meta = { input_cameras: [cam('front', 0), cam('p01', -70), cam('p02', 180), cam('p03', 20)] }
    const used = [
      { name: 'p00', view: 'front', file: 'on.jpeg' },
      { name: 'p01', view: 'p02', file: 'arka.jpeg' }, // yükleme p01 → hatta p02
      { name: 'p02', view: 'p01', file: 'sag70.jpeg' },
      { name: 'p03', file: 'kullanilmadi.jpeg' }, // hat kullanmadı (view yok); hattın p03 kamerası başka fotoğraf
    ]
    const files = Object.fromEntries(overlayViews(meta, used).map((v) => [v.slot, v.file]))
    expect(files).toEqual({ front: 'on.jpeg', p01: 'sag70.jpeg', p02: 'arka.jpeg', p03: null })
  })

  it('aynı etiketli iki görünüm adla ayrılır', () => {
    const views = overlayViews({ input_cameras: [cam('p01', -70), cam('p02', -71)] })
    expect(views.map((v) => v.label)).toEqual(['Sağ 70° (p02)', 'Sağ 70° (p01)'])
  })
})

describe('matchPhotos / normalizePhotos', () => {
  const views = [
    { slot: 'front', file: 'front.jpg' },
    { slot: 'p01', file: 'IMG_0001.JPEG' },
    { slot: 'p02', file: 'IMG_0002.jpeg' },
    { slot: 'p03', file: null },
  ]
  const f = (name) => ({ name })

  it('dosya adıyla eşler (büyük/küçük harf duyarsız), eşleşmeyeni bildirir', () => {
    const { assigned, unmatched } = matchPhotos([f('img_0001.jpeg'), f('IMG_0002.jpeg'), f('baska.jpg')], views)
    expect(Object.keys(assigned).sort()).toEqual(['p01', 'p02'])
    expect(assigned.p01.name).toBe('img_0001.jpeg')
    expect(unmatched).toEqual(['baska.jpg'])
  })

  it('eski yuvalar aynen; dizi gelirse dosya adıyla görünüme', () => {
    const front = f('a.jpg')
    expect(normalizePhotos({ front, right45: f('b.jpg') }, views)).toEqual({ front, right45: f('b.jpg') })
    const out = normalizePhotos({ front, photos: [f('IMG_0002.jpeg'), f('x.jpg')] }, views)
    expect(Object.keys(out).sort()).toEqual(['front', 'p02'])
    expect(normalizePhotos(null, views)).toEqual({})
  })
})

describe('defaultView', () => {
  it('front varsa front, yoksa öne en yakın, boşsa null', () => {
    expect(defaultView([])).toBeNull()
    expect(defaultView(overlayViews({ input_cameras: [cam('p01', -20), cam('front', 3)] }))).toBe('front')
    expect(defaultView(overlayViews({ input_cameras: [cam('p01', -135), cam('p02', 15, 5), cam('p03', -8, 40)] }))).toBe('p02')
  })
})

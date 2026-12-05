// overlay.js kamera matematiği: three.js izdüşümü = OpenCV formülü (devviz.py ile aynı). Sahip: Efsun.
import { describe, expect, it } from 'vitest'
import { inputCamera, overlayCamera, photoForSlot, projectToPixel } from './overlay'

/** OpenCV: x = R X(mm) + t; u = fx x/z + cx; v = fy y/z + cy */
function cvProject(cam, Xmm) {
  const x = [0, 1, 2].map((i) => cam.R[i][0] * Xmm[0] + cam.R[i][1] * Xmm[1] + cam.R[i][2] * Xmm[2] + cam.t[i])
  return [(cam.fx * x[0]) / x[2] + cam.cx, (cam.fy * x[1]) / x[2] + cam.cy]
}

function rotY(deg) {
  const a = (deg * Math.PI) / 180
  return [[Math.cos(a), 0, Math.sin(a)], [0, 1, 0], [-Math.sin(a), 0, Math.cos(a)]]
}

// Fotoğrafa bakan kamera: OpenCV'de kamera +z ileri, +y aşağı → kafa çerçevesinden (+Y yukarı, +Z ileri/kameraya)
// geçiş X ekseni etrafında 180°: diag(1, −1, −1). Sağ 45° için önce Y etrafında döndür.
function camFor(yawDeg, { cx = 768, cy = 1024 } = {}) {
  const flip = [[1, 0, 0], [0, -1, 0], [0, 0, -1]]
  const Ry = rotY(yawDeg)
  const R = flip.map((row) => [0, 1, 2].map((j) => row.reduce((s, v, k) => s + v * Ry[k][j], 0)))
  return { slot: 'x', width: 1536, height: 2048, fx: 1800, fy: 1800, cx, cy, R, t: [3, -12, 450] }
}

const POINTS_MM = [[0, 0, 0], [30, 20, 60], [-25, -40, 80], [60, 10, -20], [0, -15, 110]]

describe('overlayCamera', () => {
  for (const yaw of [0, 45, -45]) {
    it(`yaw ${yaw}°: three.js izdüşümü OpenCV formülüyle aynı (< 0,01 px)`, () => {
      const cam = camFor(yaw)
      const camera = overlayCamera(cam)
      for (const X of POINTS_MM) {
        const [u, v] = projectToPixel(camera, cam, X.map((a) => a / 1000))
        const [u0, v0] = cvProject(cam, X)
        expect(Math.abs(u - u0)).toBeLessThan(0.01)
        expect(Math.abs(v - v0)).toBeLessThan(0.01)
      }
    })
  }

  it('asal nokta merkez dışında da doğru', () => {
    const cam = camFor(20, { cx: 700, cy: 1100 })
    const camera = overlayCamera(cam)
    const [u, v] = projectToPixel(camera, cam, [0.02, 0.01, 0.05])
    const [u0, v0] = cvProject(cam, [20, 10, 50])
    expect(u).toBeCloseTo(u0, 2)
    expect(v).toBeCloseTo(v0, 2)
  })

  it('projeksiyonun tersi senkron (raycast/unproject için)', () => {
    const camera = overlayCamera(camFor(0))
    const I = camera.projectionMatrix.clone().multiply(camera.projectionMatrixInverse).elements
    I.forEach((x, i) => expect(x).toBeCloseTo([0, 5, 10, 15].includes(i) ? 1 : 0, 6))
  })
})

describe('inputCamera', () => {
  it('slot ile bulur; level 0 (boş liste) için null', () => {
    const meta = { input_cameras: [{ slot: 'front' }, { slot: 'right45' }] }
    expect(inputCamera(meta, 'right45').slot).toBe('right45')
    expect(inputCamera(meta, 'left90')).toBeNull()
    expect(inputCamera({ input_cameras: [] }, 'front')).toBeNull()
  })
})

describe('photoForSlot', () => {
  const photos = { front: 'F', right45: 'R', left45: 'L' }
  it('normalde aynı slot', () => expect(photoForSlot(photos, { slots_used: { right45: 'right45' } }, 'right45')).toBe('R'))
  it('sağ/sol düzeltildiyse yüklenen öteki dosya', () => {
    const job = { slots_used: { front: 'front', right45: 'left45', left45: 'right45' } }
    expect(photoForSlot(photos, job, 'right45')).toBe('L')
    expect(photoForSlot(photos, job, 'left45')).toBe('R')
  })
  it('dosya yoksa null', () => expect(photoForSlot({}, {}, 'front')).toBeNull())
})

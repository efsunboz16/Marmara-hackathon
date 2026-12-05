// Örtüşme modu: model, giriş fotoğrafının üstünde, fotoğrafı çeken kameranın gözünden (GOREVLER §6.3). Sahip: Efsun.
//
// Fotoğraf tarayıcı belleğinden gelir (File/Blob); sunucudan indirilmez. Kamera meta.input_cameras'tan:
//   x_cam = R · X_head(mm) + t,  u = fx·x/z + cx,  v = fy·y/z + cy  (OpenCV: +y aşağı, +z ileri)
// Bu, backend/pipeline/devviz.py ile aynı hesap; orada dört kişide yüze oturduğu doğrulandı.
// Geometri Viewer ile paylaşılır: araçlarla yapılan değişiklik fotoğrafın üstünde de anında görünür.
//
// Kullanım (Editor):
//   const ov = new Overlay(kapsayici, viewer)
//   await ov.setPhoto(photoForSlot(photos, job, 'front'), inputCamera(meta, 'front'))   // → { aspectMismatch }
//   ov.setSource('after'); ov.setOpacity(0.5); ov.setWireframe(false)
//   ov.dispose()
import * as THREE from 'three'

const NEAR = 0.05 // m
const FAR = 5 // m

/** meta.input_cameras içinden slot kamerası (yoksa null). */
export function inputCamera(meta, slot) {
  return meta?.input_cameras?.find((c) => c.slot === slot) ?? null
}

/**
 * Kamera slotunun fotoğrafı. Hat sağ/sol yer değişikliğini düzeltirse (uyarı SWAPPED) kamera 'right45',
 * 'left45' diye yüklenen dosyaya aittir: job.slots_used = { right45: 'left45', ... }.
 * @param {Record<string, Blob>} photos yüklemede seçilen dosyalar, yükleme slotuna göre
 */
export function photoForSlot(photos, job, slot) {
  return photos?.[job?.slots_used?.[slot] ?? slot] ?? null
}

/** Görünüm matrisi (dünya → three kamera): diag(1,−1,−1) · [R | t/1000]. GLB metre, t mm. */
export function viewMatrix(cam) {
  const R = cam.R
  const t = cam.t.map((x) => x / 1000)
  const s = [1, -1, -1]
  const m = new THREE.Matrix4()
  m.set(
    s[0] * R[0][0], s[0] * R[0][1], s[0] * R[0][2], s[0] * t[0],
    s[1] * R[1][0], s[1] * R[1][1], s[1] * R[1][2], s[1] * t[1],
    s[2] * R[2][0], s[2] * R[2][1], s[2] * R[2][2], s[2] * t[2],
    0, 0, 0, 1,
  )
  return m
}

/** İç parametrelerden OpenGL projeksiyonu (asal nokta merkez dışı olabilir). Görüntü boyutundan bağımsız. */
export function projectionMatrix(cam, near = NEAR, far = FAR) {
  const { fx, fy, cx, cy, width: W, height: H } = cam
  const m = new THREE.Matrix4()
  m.set(
    (2 * fx) / W, 0, 1 - (2 * cx) / W, 0,
    0, (2 * fy) / H, (2 * cy) / H - 1, 0,
    0, 0, -(far + near) / (far - near), (-2 * far * near) / (far - near),
    0, 0, -1, 0,
  )
  return m
}

/** Giriş kamerasına denk three.js kamerası. updateProjectionMatrix() ÇAĞRILMAMALI (projeksiyonu ezer). */
export function overlayCamera(cam) {
  const c = new THREE.PerspectiveCamera()
  viewMatrix(cam).invert().decompose(c.position, c.quaternion, c.scale)
  c.updateMatrixWorld(true)
  c.projectionMatrix.copy(projectionMatrix(cam))
  c.projectionMatrixInverse.copy(c.projectionMatrix).invert()
  return c
}

/** Başın (GLB, metre) bir noktasının fotoğraftaki pikseli; test ve hata ayıklama için. */
export function projectToPixel(camera, cam, pointM) {
  const p = new THREE.Vector3(...pointM).project(camera)
  return [((p.x + 1) / 2) * cam.width, ((1 - p.y) / 2) * cam.height]
}

export class Overlay {
  /**
   * @param {HTMLElement} container boş bir kutu; içine fotoğraf + şeffaf tuval yerleşir
   * @param {import('./Viewer').Viewer} viewer yüklenmiş görüntüleyici (before/after geometrisi paylaşılır)
   */
  constructor(container, viewer) {
    this.viewer = viewer
    this.wrap = document.createElement('div')
    Object.assign(this.wrap.style, { position: 'relative', width: '100%', maxHeight: '100%', margin: '0 auto' })
    this.img = document.createElement('img')
    this.img.alt = 'Giriş fotoğrafı'
    Object.assign(this.img.style, { display: 'block', width: '100%', height: '100%', objectFit: 'fill' })
    this.wrap.appendChild(this.img)
    container.appendChild(this.wrap)

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(window.devicePixelRatio)
    this.renderer.setClearColor(0x000000, 0)
    Object.assign(this.renderer.domElement.style, { position: 'absolute', inset: '0', width: '100%', height: '100%' })
    this.wrap.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.6))
    const key = new THREE.DirectionalLight(0xffffff, 1.2)
    key.position.set(0, 0.3, 1)
    this.scene.add(key)

    // İki geçiş: önce yalnız derinlik, sonra renk. Yarı saydam başta arkadaki yüzeyler görünmez.
    this.depthMat = new THREE.MeshBasicMaterial({ colorWrite: false })
    this.colorMat = new THREE.MeshStandardMaterial({
      color: 0xf0b8a0, roughness: 0.8, transparent: true, opacity: 0.5, depthWrite: false,
      depthFunc: THREE.LessEqualDepth,
    })
    this.wireMat = new THREE.MeshBasicMaterial({
      color: 0x2bd9a8, wireframe: true, transparent: true, opacity: 0.5, depthFunc: THREE.LessEqualDepth,
    })
    this.depthMesh = new THREE.Mesh(undefined, this.depthMat)
    this.colorMesh = new THREE.Mesh(undefined, this.colorMat)
    this.depthMesh.renderOrder = 0
    this.colorMesh.renderOrder = 1
    this.scene.add(this.depthMesh, this.colorMesh)
    this.setSource('after')

    this.camera = null
    this._resize = () => this.resize()
    window.addEventListener('resize', this._resize)
    const loop = () => {
      this._raf = requestAnimationFrame(loop)
      if (this.camera) this.renderer.render(this.scene, this.camera)
    }
    loop()
  }

  /**
   * @param {Blob} photo giriş fotoğrafı (tarayıcı belleğinden)
   * @param {object} cam inputCamera(meta, slot)
   * @returns {Promise<{aspectMismatch: boolean}>} oran tutmuyorsa yanlış fotoğraf olabilir
   */
  async setPhoto(photo, cam) {
    if (!cam) throw new Error('Bu görünüm için giriş kamerası yok (level 0 modelde örtüşme yok).')
    if (this._url) URL.revokeObjectURL(this._url)
    this._url = URL.createObjectURL(photo)
    this.img.src = this._url
    await this.img.decode() // tarayıcı EXIF yönünü uygular; backend de exif_transpose kullanıyor
    this.cam = cam
    this.camera = overlayCamera(cam)
    this.wrap.style.aspectRatio = `${cam.width} / ${cam.height}`
    this.resize()
    const photoAspect = this.img.naturalWidth / this.img.naturalHeight
    return { aspectMismatch: Math.abs(photoAspect / (cam.width / cam.height) - 1) > 0.01 }
  }

  /** 'before' (düzenlenmemiş) ya da 'after' (araçlar uygulanmış). */
  setSource(which) {
    const src = which === 'before' ? this.viewer.before : this.viewer.after
    if (!src) return
    this.depthMesh.geometry = src.geometry
    this.colorMesh.geometry = src.geometry
  }

  setOpacity(x) {
    const o = Math.min(1, Math.max(0, x))
    this.colorMat.opacity = o
    this.wireMat.opacity = o
  }

  setWireframe(on) {
    this.colorMesh.material = on ? this.wireMat : this.colorMat
  }

  resize() {
    const w = this.wrap.clientWidth || 1
    const h = this.wrap.clientHeight || 1
    this.renderer.setSize(w, h, false) // projeksiyon normalize; tuval boyutu kamerayı değiştirmez
  }

  dispose() {
    cancelAnimationFrame(this._raf)
    window.removeEventListener('resize', this._resize)
    if (this._url) URL.revokeObjectURL(this._url)
    for (const m of [this.depthMat, this.colorMat, this.wireMat]) m.dispose()
    this.renderer.dispose()
    this.wrap.remove()
  }
}

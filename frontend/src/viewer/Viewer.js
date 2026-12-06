// three.js görüntüleyici (ARCHITECTURE §12.9 görüntüleyici API'si). Sahip: Frontend (Üye3).
//   await viewer.load(glbArrayBuffer, meta)   → temel topo konumlarını (mm) döndürür
//   viewer.setPositions(topoPositions)        → "sonrası" kafasını günceller
//   viewer.setView(id, {animate})              → 6 standart görünümden biri (animate: kamera yumuşak döner)
//   viewer.setMode('single'|'side'|'curtain'), viewer.setCurtain(0..1)
//   viewer.renderView(id, 'before'|'after')    → canvas (pafta için)
// Normaller topoda hesaplanır ve GLB köşelerine dağıtılır: UV dikişinde çizgi oluşmaz (§6).
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { gatherFromGlb, scatterToGlb } from '../tools/noseTools'
import { cameraPose } from './cameras'

// Dokusuz model (FLAME, doku henüz yok) için ten rengi; dokulu modelde kullanılmaz.
const SKIN = 0xd2a185
// Görünüm geçişi (araç kaydırılmaya başlanınca ya da görünüm düğmesinde) süresi, ms.
const VIEW_MS = 450

// Dokulu model: ışık fotoğrafın içinde → unlit doku (ARCH §8.9). Düzenlenen bölgede şekil değişimi
// görünsün diye "oran tabanlı yeniden gölgeleme": renk × clamp((n·l + a)/(n0·l + a), 0,7, 1,3).
// n0 = orijinal normal; düzenlenmemiş yerde oran tam 1 → birebir fotoğraf dokusu.
const RESHADE_VERT = /* glsl */ `
  attribute vec3 normal0;
  varying vec2 vUv;
  varying vec3 vN;
  varying vec3 vN0;
  void main() {
    vUv = uv;
    vN = normal;
    vN0 = normal0;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`
const RESHADE_FRAG = /* glsl */ `
  uniform sampler2D map;
  uniform vec3 lightDir;
  uniform float ambient;
  varying vec2 vUv;
  varying vec3 vN;
  varying vec3 vN0;
  void main() {
    vec4 c = texture2D(map, vUv);
    float now = max(dot(normalize(vN), lightDir), 0.0) + ambient;
    float was = max(dot(normalize(vN0), lightDir), 0.0) + ambient;
    gl_FragColor = vec4(c.rgb * clamp(now / was, 0.7, 1.3), c.a);
    #include <colorspace_fragment>
  }`

function makeMaterial(srcMaterial) {
  const map = srcMaterial?.map
  if (map) {
    map.colorSpace = THREE.SRGBColorSpace
    return new THREE.ShaderMaterial({
      uniforms: {
        map: { value: map },
        lightDir: { value: new THREE.Vector3(-0.25, 0.45, 1).normalize() }, // kafa çerçevesinde ön-üst
        ambient: { value: 0.35 },
      },
      vertexShader: RESHADE_VERT,
      fragmentShader: RESHADE_FRAG,
    })
  }
  return new THREE.MeshStandardMaterial({ color: SKIN, roughness: 0.62, metalness: 0 })
}

export class Viewer {
  constructor(container) {
    this.container = container
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(window.devicePixelRatio)
    this.renderer.setScissorTest(true)
    container.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.scene.background = new THREE.Color(0xeef0f3)
    // Üç noktalı ışık (yalnız dokusuz modeli etkiler; dokulu model unlit). Işıklar kameraya bağlı:
    // her görünümde (profil, alt) yüz aynı biçimde aydınlanır, burun şekli okunur.
    this.scene.add(new THREE.HemisphereLight(0xfff6ee, 0x8a8f99, 1.1))
    this.camera = new THREE.PerspectiveCamera(15, 1, 0.01, 10)
    const light = (color, intensity, x, y, z) => {
      const l = new THREE.DirectionalLight(color, intensity)
      l.position.set(x, y, z)
      this.camera.add(l)
    }
    light(0xffffff, 1.9, -0.6, 0.7, 1) // ana ışık: sol-üst-ön
    light(0xfff1e6, 0.6, 0.8, 0.1, 0.6) // dolgu: sağ
    light(0xffffff, 0.9, 0, 0.8, -1) // kenar: arka-üst (siluet)
    this.scene.add(this.camera)

    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    // Kullanıcı kafayı elle döndürmeye başlarsa süren görünüm geçişi bırakılır.
    this.controls.addEventListener('start', () => { this._anim = null })
    this.mode = 'single'
    this.curtain = 0.5
    this.before = null
    this.after = null

    this._resize = () => this.resize()
    window.addEventListener('resize', this._resize)
    this.resize()
    const loop = () => {
      this._raf = requestAnimationFrame(loop)
      this._stepView()
      this.controls.update()
      this.render()
    }
    loop()
  }

  async load(glbArrayBuffer, meta) {
    this.meta = meta
    const gltf = await new GLTFLoader().parseAsync(glbArrayBuffer, '')
    let src = null
    gltf.scene.traverse((o) => {
      if (!src && o.isMesh) src = o
    })
    if (!src) throw new Error('GLB içinde mesh yok')
    src.geometry.deleteAttribute('normal')
    this._buildTopoFaces(src.geometry)

    const mk = () => {
      const g = src.geometry.clone()
      g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3), 3))
      const mat = makeMaterial(src.material)
      mat.side = THREE.FrontSide
      const m = new THREE.Mesh(g, mat)
      this.scene.add(m)
      return m
    }
    for (const m of [this.before, this.after]) if (m) this.scene.remove(m)
    this.before = mk()
    this.after = mk()
    this.textured = !!src.material?.map
    this.base = gatherFromGlb(src.geometry.attributes.position.array, meta)
    this._applyTopo(this.before, this.base)
    this._applyTopo(this.after, this.base)
    // Orijinal normaller (yeniden gölgeleme referansı): düzenlenmemiş kafanın normalleri.
    for (const m of [this.before, this.after]) {
      m.geometry.setAttribute('normal0', m.geometry.attributes.normal.clone())
    }
    this.setView('front')
    return this.base
  }

  _buildTopoFaces(geom) {
    const g2t = this.meta.topology.glb_to_topo
    const idx = geom.index.array
    this.topoFaces = new Uint32Array(idx.length)
    for (let i = 0; i < idx.length; i++) this.topoFaces[i] = g2t[idx[i]]
  }

  _topoNormals(P) {
    const N = new Float32Array(P.length)
    const F = this.topoFaces
    for (let f = 0; f < F.length; f += 3) {
      const a = 3 * F[f], b = 3 * F[f + 1], c = 3 * F[f + 2]
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2]
      const vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2]
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx // alan ağırlıklı
      for (const i of [a, b, c]) {
        N[i] += nx
        N[i + 1] += ny
        N[i + 2] += nz
      }
    }
    for (let i = 0; i < N.length; i += 3) {
      const l = Math.hypot(N[i], N[i + 1], N[i + 2]) || 1
      N[i] /= l
      N[i + 1] /= l
      N[i + 2] /= l
    }
    return N
  }

  _applyTopo(mesh, topo) {
    const g = mesh.geometry
    scatterToGlb(topo, this.meta, g.attributes.position)
    const N = this._topoNormals(topo)
    const g2t = this.meta.topology.glb_to_topo
    const n = g.attributes.normal.array
    for (let i = 0; i < g2t.length; i++) {
      n[3 * i] = N[3 * g2t[i]]
      n[3 * i + 1] = N[3 * g2t[i] + 1]
      n[3 * i + 2] = N[3 * g2t[i] + 2]
    }
    g.attributes.normal.needsUpdate = true
    g.computeBoundingSphere()
  }

  setPositions(topoPositions) {
    if (this.after) this._applyTopo(this.after, topoPositions)
  }

  /**
   * Fark haritası (F16): "sonrası" kafasını köşe renkleriyle (doğrusal RGB, GLB köşe sırası) boyar.
   * null → orijinal malzemeye döner. Işıklı malzeme: renk + şekil birlikte okunur.
   */
  setDiffColors(colors) {
    const m = this.after
    if (!m) return
    if (!colors) {
      if (m.userData.baseMaterial) {
        m.material = m.userData.baseMaterial
        delete m.userData.baseMaterial
      }
      return
    }
    const g = m.geometry
    const attr = g.getAttribute('color')
    if (attr && attr.array.length === colors.length) {
      attr.array.set(colors)
      attr.needsUpdate = true
    } else {
      g.setAttribute('color', new THREE.BufferAttribute(Float32Array.from(colors), 3))
    }
    if (!m.userData.baseMaterial) {
      m.userData.baseMaterial = m.material
      this._diffMaterial ??= new THREE.MeshLambertMaterial({ vertexColors: true })
      m.material = this._diffMaterial
    }
  }

  /**
   * Standart görünüm. animate: kamera hedefin çevresinde yay çizerek VIEW_MS'de geçer (yarıçap, hedef ve
   * görüş açısı birlikte); yoksa (pafta, ilk yükleme, hareket azaltma tercihi) anında.
   */
  setView(id, { animate = false } = {}) {
    if (!this.meta) return
    const p = cameraPose(this.meta, id)
    const reduce = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
    if (animate && !reduce) {
      if (this._anim?.id === id) return // aynı görünüme geçiş zaten sürüyor
      const from = this._pose()
      const to = { pos: new THREE.Vector3(...p.position), tgt: new THREE.Vector3(...p.target), fov: p.fov }
      const s0 = new THREE.Spherical().setFromVector3(from.pos.clone().sub(from.tgt))
      const s1 = new THREE.Spherical().setFromVector3(to.pos.clone().sub(to.tgt))
      let dTheta = s1.theta - s0.theta
      dTheta = Math.atan2(Math.sin(dTheta), Math.cos(dTheta)) // en kısa yön
      // tam karşı yan (sağ profil ↔ sol profil): önden dolaş, kafanın arkasından değil
      if (Math.abs(Math.abs(dTheta) - Math.PI) < 1e-3) dTheta = s0.theta > 0 ? -Math.PI : Math.PI
      this._anim = { id, t0: performance.now(), from, to, s0, s1, dTheta }
      this.view = id
      return
    }
    this._anim = null
    this.camera.fov = p.fov
    this.camera.position.set(...p.position)
    this.controls.target.set(...p.target)
    this.camera.updateProjectionMatrix()
    this.controls.update()
    this.view = id
  }

  _pose() {
    return { pos: this.camera.position.clone(), tgt: this.controls.target.clone(), fov: this.camera.fov }
  }

  /** Her karede: süren görünüm geçişini bir adım ilerletir. */
  _stepView() {
    const a = this._anim
    if (!a) return
    const u = Math.min(1, (performance.now() - a.t0) / VIEW_MS)
    const e = u < 0.5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2 // easeInOutCubic
    const tgt = a.from.tgt.clone().lerp(a.to.tgt, e)
    const sph = new THREE.Spherical(
      a.s0.radius + (a.s1.radius - a.s0.radius) * e,
      a.s0.phi + (a.s1.phi - a.s0.phi) * e,
      a.s0.theta + a.dTheta * e,
    )
    this.camera.position.setFromSpherical(sph).add(tgt)
    this.controls.target.copy(tgt)
    this.camera.fov = a.from.fov + (a.to.fov - a.from.fov) * e
    this.camera.updateProjectionMatrix()
    if (u >= 1) {
      this._anim = null
      this.camera.position.copy(a.to.pos) // son kare tam poz (yuvarlama birikmesin)
      this.controls.target.copy(a.to.tgt)
    }
  }

  setMode(mode) {
    this.mode = mode
    this.resize()
  }

  setCurtain(x) {
    this.curtain = Math.min(1, Math.max(0, x))
  }

  resize() {
    const w = this.container.clientWidth || 1
    const h = this.container.clientHeight || 1
    this.renderer.setSize(w, h)
    this.camera.aspect = this.mode === 'side' ? w / 2 / h : w / h
    this.camera.updateProjectionMatrix()
  }

  /** Viewport önceden ayarlıdır; yalnız makas bölgesini çizer. */
  _draw(mesh, x, y, w, h) {
    this.before.visible = mesh === this.before
    this.after.visible = mesh === this.after
    this.renderer.setScissor(x, y, w, h)
    this.renderer.render(this.scene, this.camera)
  }

  render() {
    const w = this.container.clientWidth
    const h = this.container.clientHeight
    if (!this.after) {
      this.renderer.setScissor(0, 0, w, h)
      this.renderer.render(this.scene, this.camera)
      return
    }
    if (this.mode === 'side') {
      const half = Math.floor(w / 2)
      this.renderer.setScissor(0, 0, half, h)
      this.renderer.setViewport(0, 0, half, h)
      this.before.visible = true
      this.after.visible = false
      this.renderer.render(this.scene, this.camera)
      this.renderer.setScissor(half, 0, w - half, h)
      this.renderer.setViewport(half, 0, w - half, h)
      this.before.visible = false
      this.after.visible = true
      this.renderer.render(this.scene, this.camera)
    } else if (this.mode === 'curtain') {
      // Perde: solda öncesi, sağda sonrası; aynı kamera, aynı viewport.
      const cx = Math.round(w * this.curtain)
      this.renderer.setViewport(0, 0, w, h)
      this._draw(this.before, 0, 0, cx, h)
      this._draw(this.after, cx, 0, w - cx, h)
    } else {
      this.renderer.setViewport(0, 0, w, h)
      this._draw(this.after, 0, 0, w, h)
    }
  }

  /**
   * Pafta için tek görünümü ekran dışında çizer; kamera ve mod geri yüklenir.
   * Tek bir ekran dışı renderer yeniden kullanılır (her çağrıda yeni WebGL bağlamı açmak, tarayıcının
   * ~16 bağlam sınırında ana görüntüleyiciyi düşürebilirdi). Sonuç bağımsız bir 2D canvas'a kopyalanır.
   */
  renderView(id, which = 'after', size = 768) {
    const prev = { view: this.view, mode: this.mode, pos: this.camera.position.clone(), tgt: this.controls.target.clone(),
      fov: this.camera.fov, anim: this._anim }
    this._offscreen ??= new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    const r = this._offscreen
    r.setPixelRatio(1)
    r.setSize(size, size, false)
    this.setView(id)
    const cam = this.camera.clone()
    cam.aspect = 1
    cam.updateProjectionMatrix()
    this.before.visible = which === 'before'
    this.after.visible = which !== 'before'
    r.render(this.scene, cam)
    const out = document.createElement('canvas')
    out.width = out.height = size
    out.getContext('2d').drawImage(r.domElement, 0, 0)
    this.camera.position.copy(prev.pos)
    this.controls.target.copy(prev.tgt)
    this.controls.update()
    this.camera.fov = prev.fov
    this.camera.updateProjectionMatrix()
    this.view = prev.view
    this._anim = prev.anim // süren görünüm geçişi kaldığı yerden devam eder
    this.setMode(prev.mode)
    return out
  }

  dispose() {
    cancelAnimationFrame(this._raf)
    window.removeEventListener('resize', this._resize)
    this.controls.dispose()
    this._offscreen?.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}

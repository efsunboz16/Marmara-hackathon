// three.js görüntüleyici (ARCHITECTURE §12.9 görüntüleyici API'si). Sahip: Frontend (Üye3).
//   await viewer.load(glbArrayBuffer, meta)   → temel topo konumlarını (mm) döndürür
//   viewer.setPositions(topoPositions)        → "sonrası" kafasını günceller
//   viewer.setView(id)                         → 6 standart görünümden biri
//   viewer.setMode('single'|'side'|'curtain'), viewer.setCurtain(0..1)
//   viewer.renderView(id, 'before'|'after')    → canvas (pafta için)
// Normaller topoda hesaplanır ve GLB köşelerine dağıtılır: UV dikişinde çizgi oluşmaz (§6).
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { gatherFromGlb, scatterToGlb } from '../tools/noseTools'
import { cameraPose } from './cameras'

export class Viewer {
  constructor(container) {
    this.container = container
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    this.renderer.setPixelRatio(window.devicePixelRatio)
    this.renderer.setScissorTest(true)
    container.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.scene.background = new THREE.Color(0xeef0f3)
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.6))
    const key = new THREE.DirectionalLight(0xffffff, 1.4)
    key.position.set(-0.4, 0.6, 1)
    this.scene.add(key)

    this.camera = new THREE.PerspectiveCamera(15, 1, 0.01, 10)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.mode = 'single'
    this.curtain = 0.5
    this.before = null
    this.after = null

    this._resize = () => this.resize()
    window.addEventListener('resize', this._resize)
    this.resize()
    const loop = () => {
      this._raf = requestAnimationFrame(loop)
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
      const mat = src.material.clone()
      mat.side = THREE.FrontSide
      const m = new THREE.Mesh(g, mat)
      this.scene.add(m)
      return m
    }
    for (const m of [this.before, this.after]) if (m) this.scene.remove(m)
    this.before = mk()
    this.after = mk()
    this.base = gatherFromGlb(src.geometry.attributes.position.array, meta)
    this._applyTopo(this.before, this.base)
    this._applyTopo(this.after, this.base)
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

  setView(id) {
    if (!this.meta) return
    const p = cameraPose(this.meta, id)
    this.camera.fov = p.fov
    this.camera.position.set(...p.position)
    this.controls.target.set(...p.target)
    this.camera.updateProjectionMatrix()
    this.controls.update()
    this.view = id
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

  /** Pafta için tek görünümü ekran dışında çizer; kamera ve mod geri yüklenir. */
  renderView(id, which = 'after', size = 768) {
    const prev = { view: this.view, mode: this.mode, pos: this.camera.position.clone(), tgt: this.controls.target.clone() }
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = size
    const r = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true })
    this.setView(id)
    const cam = this.camera.clone()
    cam.aspect = 1
    cam.updateProjectionMatrix()
    this.before.visible = which === 'before'
    this.after.visible = which !== 'before'
    r.render(this.scene, cam)
    r.dispose()
    this.camera.position.copy(prev.pos)
    this.controls.target.copy(prev.tgt)
    this.view = prev.view
    this.setMode(prev.mode)
    return canvas
  }

  dispose() {
    cancelAnimationFrame(this._raf)
    window.removeEventListener('resize', this._resize)
    this.controls.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}

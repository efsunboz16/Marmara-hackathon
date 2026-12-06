// Profil görünümünde ölçüm çizgileri (F15, ARCHITECTURE §8.7). Sahip: Talha.
//   const ov = createMeasureOverlay(viewer)
//   ov.update(basePositions, editedPositions, meta)  // topo, mm
//   ov.setVisible(true | false)
//   ov.setView(viewId)                                // etiket yönü (profilde yüzün iç tarafına)
//   ov.dispose()
// Çizgiler öncesi ve sonrası kafalarının ÇOCUĞU olarak eklenir: tek, yan yana, perde ve
// renderView (pafta) modlarında kendiliğinden doğru kafayla birlikte görünür/gizlenir.
import * as THREE from 'three'
import { LineMaterial } from 'three/addons/lines/LineMaterial.js'
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js'
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js'
import { measurementLines } from '../tools/measure'

const COLORS = { in: '#2fbf6b', out: '#ff9a1f', none: '#4aa3ff' }
const LINE_WIDTH_PX = 3

const SHORT = {
  nasofrontal_deg: (v) => `Alın-burun ${v.toFixed(1)}°`,
  nasolabial_deg: (v) => `Burun-dudak ${v.toFixed(1)}°`,
  goode_ratio: (v) => `Goode ${v.toFixed(2)}`,
  nasal_length_mm: (v) => `Burun boyu ${v.toFixed(1)} mm`,
}

// Etiketler yüzün iç tarafına (yanağa) konur: yan yana modda bile kenardan taşmaz.
// Y kayması (mm) etiketlerin birbirinin üstüne binmemesi için; Z: çizginin en gerisinden 6 mm geri.
const LABEL_DY = { nasofrontal_deg: 4, nasal_length_mm: 0, goode_ratio: 6, nasolabial_deg: -9 }
const LABEL_BEHIND_MM = 6
// Alttan bakışta dört profil ölçümü aynı burun ucuna izdüşür. İki sütun ve iki sıra,
// etiketleri burun çevresinde ayırır; X yatay, Z bu kamerada ekrandaki dikey yöndür.
const BOTTOM_LABEL_OFFSETS = {
  nasofrontal_deg: [-36, 0, 20],
  nasal_length_mm: [36, 0, 20],
  goode_ratio: [-36, 0, -20],
  nasolabial_deg: [36, 0, -20],
}
const LABEL_HEIGHT_MM = 8

// Profilde etiket çizgiden geriye doğru uzasın: sağ profilde burun sağa bakar → etiketin sağ ucu
// noktaya oturur (center.x = 1); sol profilde tersi. Öteki görünümlerde ortalı.
const LABEL_CENTER_X = { right90: 1, right45: 1, left90: 0, left45: 0 }

function makeLabel() {
  const canvas = document.createElement('canvas')
  const texture = new THREE.CanvasTexture(canvas)
  texture.minFilter = THREE.LinearFilter
  texture.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, depthTest: false, transparent: true }))
  sprite.renderOrder = 1000
  sprite.userData.text = null
  return sprite
}

function drawLabel(sprite, text, color) {
  if (sprite.userData.text === text + color) return
  sprite.userData.text = text + color
  const canvas = sprite.material.map.image
  const ctx = canvas.getContext('2d')
  const px = 40
  ctx.font = `600 ${px}px system-ui, sans-serif`
  const w = Math.ceil(ctx.measureText(text).width) + 24
  const h = px + 16
  canvas.width = w
  canvas.height = h
  ctx.font = `600 ${px}px system-ui, sans-serif`
  ctx.fillStyle = 'rgba(255,255,255,0.88)'
  ctx.fillRect(0, 0, w, h)
  ctx.fillStyle = color
  ctx.fillRect(0, 0, 8, h)
  ctx.fillStyle = '#1b1f24'
  ctx.textBaseline = 'middle'
  ctx.fillText(text, 16, h / 2 + 2)
  sprite.material.map.needsUpdate = true
  sprite.scale.set((LABEL_HEIGHT_MM * w) / h, LABEL_HEIGHT_MM, 1)
}

/** Bir kafa (öncesi ya da sonrası) için çizgi + etiket grubu. Grup mm cinsinden; mesh metre. */
function makeLayer(mesh) {
  const group = new THREE.Group()
  group.scale.setScalar(0.001)
  group.visible = false
  mesh.add(group)
  const items = new Map()

  function item(id) {
    if (items.has(id)) return items.get(id)
    const geometry = new LineSegmentsGeometry()
    // Genişlik CSS pikseli; çözünürlüğü LineSegments2.onBeforeRender her çizimde günceller.
    const material = new LineMaterial({ linewidth: LINE_WIDTH_PX, depthTest: false, transparent: true })
    const lines = new LineSegments2(geometry, material)
    lines.renderOrder = 999
    lines.frustumCulled = false
    const label = makeLabel()
    group.add(lines, label)
    const it = { lines, label, anchor: null, minZ: 0 }
    items.set(id, it)
    return it
  }

  function positionLabel(id, it, view = group.userData.view) {
    if (!it.anchor) return
    if (view === 'bottom') {
      const [dx, dy, dz] = BOTTOM_LABEL_OFFSETS[id] ?? [0, 0, 0]
      it.label.position.set(it.anchor[0] + dx, it.anchor[1] + dy, it.minZ + dz)
      return
    }
    it.label.position.set(it.anchor[0], it.anchor[1] + (LABEL_DY[id] ?? 0), it.minZ - LABEL_BEHIND_MM)
  }

  return {
    group,
    update(positions, meta) {
      for (const l of measurementLines(positions, meta)) {
        const it = item(l.id)
        const { lines, label } = it
        const color = COLORS[l.status ?? 'none']
        // Kaydırıcı her oynadığında çağrılır: segment sayısı aynıysa tamponu yerinde güncelle
        // (setPositions her seferinde yeni GPU tamponu açar).
        const flat = l.segments.flat(2)
        const buf = lines.geometry.attributes.instanceStart?.data
        if (buf && buf.array.length === flat.length) {
          buf.array.set(flat)
          buf.needsUpdate = true
          lines.geometry.computeBoundingSphere()
        } else {
          lines.geometry.setPositions(flat)
        }
        lines.material.color.set(color)
        it.anchor = [...l.anchor]
        it.minZ = Math.min(...l.segments.flat().map((p) => p[2]))
        positionLabel(l.id, it)
        drawLabel(label, SHORT[l.id]?.(l.value) ?? `${l.id} ${l.value}`, color)
      }
    },
    setView(id) {
      const cx = LABEL_CENTER_X[id] ?? 0.5
      for (const [toolId, it] of items) {
        it.label.center.set(cx, 0.5)
        positionLabel(toolId, it, id)
      }
      group.userData.view = id
    },
    dispose() {
      mesh.remove(group)
      for (const { lines, label } of items.values()) {
        lines.geometry.dispose()
        lines.material.dispose()
        label.material.map.dispose()
        label.material.dispose()
      }
    },
  }
}

export function createMeasureOverlay(viewer) {
  const before = makeLayer(viewer.before)
  const after = makeLayer(viewer.after)
  return {
    update(basePositions, editedPositions, meta) {
      before.update(basePositions, meta)
      after.update(editedPositions ?? basePositions, meta)
    },
    /** Görünüm değişince çağır: etiketlerin hangi yöne uzanacağını ayarlar. */
    setView(id) {
      before.setView(id)
      after.setView(id)
    },
    setVisible(on) {
      before.group.visible = on
      after.group.visible = on
    },
    dispose() {
      before.dispose()
      after.dispose()
    },
  }
}

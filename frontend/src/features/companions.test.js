import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { activeCompanions, COMPANIONS } from './companions'

const tools = ['dorsal_hump', 'tip_projection', 'dorsal_width', 'alar_flare'].map((id) => ({ id }))

describe('activeCompanions', () => {
  it('eşik altında öneri yok', () => {
    expect(activeCompanions({ dorsal_hump: -1 }, tools)).toEqual([])
    expect(activeCompanions({}, tools)).toEqual([])
  })
  it('kemer indikçe önce uç, sonra sırt genişliği önerilir', () => {
    expect(activeCompanions({ dorsal_hump: -1.5 }, tools).map((c) => c.id)).toEqual(['hump_tip'])
    expect(activeCompanions({ dorsal_hump: -3 }, tools).map((c) => c.id)).toEqual(['hump_tip', 'hump_width'])
  })
  it('kemer büyütülünce (pozitif) öneri yok', () => {
    expect(activeCompanions({ dorsal_hump: 2 }, tools)).toEqual([])
  })
  it('hedef araç meta’da yoksa gösterilmez', () => {
    expect(activeCompanions({ tip_projection: -3 }, tools.filter((t) => t.id !== 'alar_flare'))).toEqual([])
  })
  it('her önerinin kaynağı ve geçerli araç kimlikleri var', () => {
    const known = new Set(['dorsal_hump', 'tip_projection', 'tip_rotation', 'tip_width', 'alar_base_width',
      'dorsal_width', 'radix', 'nasal_length', 'columella_show', 'alar_flare', 'deviation_correction', 'supratip_break'])
    for (const c of COMPANIONS) {
      expect(known.has(c.when.tool) && known.has(c.target)).toBe(true)
      expect(c.sources.length).toBeGreaterThan(0)
      for (const s of c.sources) expect(s.url).toMatch(/^https:\/\//)
    }
  })
})

describe('otomatik bağlar (#104)', () => {
  const meta = JSON.parse(readFileSync(new URL('../../../shared/mock/flame_mean_meta.json', import.meta.url), 'utf8'))
  const find = (values, id) => activeCompanions(values, meta.tools).find((c) => c.id === id)

  it('kemer −2: ucun otomatik geri gelişini mm ve oranla söyler', () => {
    const c = find({ dorsal_hump: -2 }, 'hump_tip')
    expect(c.automatic).toBeCloseTo(0.8, 1)
    expect(c.text).toContain('0,8 mm')
    expect(c.text).toContain('%40')
  })
  it('uç −2: kanatların otomatik açılmasını söyler', () => {
    const c = find({ tip_projection: -2 }, 'deproject_flare')
    expect(c.automatic).toBeGreaterThan(0.3)
    expect(c.text).toContain('otomatik')
  })
  it('bağ yoksa (yedek hat, eski iş) eski metin kalır', () => {
    const plain = meta.tools.map((t) => ({ ...t, coupled: null, ...(t.id === 'dorsal_hump' ? { vertices: [] } : {}) }))
    const ids = activeCompanions({ dorsal_hump: -3, tip_projection: -3 }, plain)
    const orig = Object.fromEntries(COMPANIONS.map((c) => [c.id, c.text]))
    for (const c of ids) {
      expect(c.text).toBe(orig[c.id])
      expect(c.automatic).toBeUndefined()
    }
  })
})

import { describe, expect, it } from 'vitest'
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

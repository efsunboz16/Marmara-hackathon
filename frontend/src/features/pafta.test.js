// Pafta: tarayıcı gerektirmeyen yardımcılar. Sayfa çizimi tarayıcıda (Playwright) denetlenir.
import { describe, expect, it } from 'vitest'
import { arrayBufferToBase64, changeLines, fmtTool } from './pafta'

describe('pafta yardımcıları', () => {
  it('değer biçimi: işaret, Türkçe ondalık virgül, birim', () => {
    expect(fmtTool(-2, 'mm')).toBe('−2,0 mm')
    expect(fmtTool(10, 'deg')).toBe('+10,0°')
    expect(fmtTool(0, '%')).toBe('0,0 %')
  })

  it('değişiklik satırları: ölçülen değerle birlikte; boşsa açıklama', () => {
    expect(changeLines([])).toEqual(['Değişiklik yok (model düzenlenmemiş).'])
    expect(changeLines([{ label: 'Burun sırtı kemeri', value: -2, unit: 'mm', measured: -1.9 }]))
      .toEqual(['Burun sırtı kemeri: −2,0 mm (ölçülen −1,9 mm)'])
  })

  it('base64: büyük tampon da bölünerek doğru kodlanır', () => {
    const bytes = new Uint8Array(70000).map((_, i) => i % 256)
    const b64 = arrayBufferToBase64(bytes.buffer)
    expect(Buffer.from(b64, 'base64')).toEqual(Buffer.from(bytes))
  })
})

// Cerrahi eşlik önerileri (ARCHITECTURE kararlar tablosu 5): bir araç eşiği geçince, gerçek ameliyatta genelde
// birlikte değişen ya da düzeltilen başka bir özelliği gösterir. Araçlar birbirini OTOMATİK değiştirmez (şartname:
// kaydırıcı değeri modelde gerçekten o kadar mm/derece değiştirir); öneri yalnız ilgili aracı açar, değeri kullanıcı
// seçer. Literatürde bu bağlar nitel; mm başına katsayı yok, bu yüzden katsayılı "bağlı etki" uygulanmaz.

export const COMPANIONS = [
  {
    id: 'hump_tip',
    when: { tool: 'dorsal_hump', at: -1.5 },
    target: 'tip_projection',
    text: 'Sırt (kemer) indirildiğinde burun ucunun desteği zayıflar; ameliyat sonrası uç çıkıklığı genelde azalır.',
    action: 'Burun ucu çıkıklığına bak',
    sources: [
      { label: 'Plast Reconstr Surg 2012;129(5):1163-7', url: 'https://utsouthwestern.elsevierpure.com/en/publications/a-multivariate-analysis-of-nasal-tip-deprojection' },
      { label: 'Arch Otolaryngol 1991;117(7):783-8', url: 'https://pubmed.ncbi.nlm.nih.gov/1863446/' },
    ],
  },
  {
    id: 'hump_width',
    when: { tool: 'dorsal_hump', at: -2 },
    target: 'dorsal_width',
    text: 'Kemer alınınca sırtın üstü açılır ("open roof"); cerrah genelde osteotomiyle sırtı daraltır.',
    action: 'Burun sırtı genişliğine bak',
    sources: [
      { label: 'Arch Plast Surg 2024;51(1):2-13', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10901595/' },
      { label: 'Plast Reconstr Surg 2023;152(4):596e-602e', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10521777/' },
    ],
  },
  {
    id: 'deproject_flare',
    when: { tool: 'tip_projection', at: -2 },
    target: 'alar_flare',
    text: 'Uç geri alındığında kanatların dışa açılması bilinen bir risktir; gerekirse kanat tabanı daraltılır.',
    action: 'Kanat açıklığına bak',
    sources: [
      { label: 'Arch Otolaryngol Head Neck Surg 2001;127(11):1341-6', url: 'https://jamanetwork.com/journals/jamaotolaryngology/fullarticle/482604' },
    ],
  },
]

/** Eşiği geçmiş öneriler: when.at < 0 ise değer ≤ at, > 0 ise ≥ at. Hedef araç meta'da yoksa öneri gösterilmez. */
export function activeCompanions(values, tools) {
  const ids = new Set((tools ?? []).map((t) => t.id))
  return COMPANIONS.filter(({ when, target }) => {
    if (!ids.has(when.tool) || !ids.has(target)) return false
    const v = values?.[when.tool] ?? 0
    return when.at < 0 ? v <= when.at : v >= when.at
  })
}

// Cerrahi eşlik önerileri (ARCHITECTURE kararlar tablosu 5): bir araç eşiği geçince, gerçek ameliyatta genelde
// birlikte değişen ya da düzeltilen başka bir özelliği gösterir; öneri ilgili aracı açar, değeri kullanıcı seçer.
// #104'ten beri bazı bağlar modelde otomatik (pipeline/tools.py COUPLING: kemer ucu %40 geri alır, ucu kanat
// tabanına yaklaştıran araç kanatları açar). O zaman öneri, otomatik etkinin mm'sini söyler ve yalnız "daha fazlası
// gerekirse" hedef aracı önerir. Bağı olmayan meta (yedek hat, eski iş) için eski metin kalır.

export const COMPANIONS = [
  {
    id: 'hump_tip',
    when: { tool: 'dorsal_hump', at: -1.5 },
    target: 'tip_projection',
    text: 'Sırt (kemer) indirildiğinde burun ucunun desteği zayıflar; ameliyat sonrası uç çıkıklığı genelde azalır.',
    auto: (v, byId) => tipFromHump(v, byId),
    autoText: (mm, v) => `Kemer alınınca uç desteği de iner: uç otomatik olarak ${fmt(mm)} mm geri geldi `
      + `(kemerin %${Math.round((100 * mm) / Math.abs(v))}'ı). Daha fazla geri alma planlanıyorsa uç çıkıklığını ayrıca azaltın.`,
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
    auto: (v, byId) => flareFrom(byId.tip_projection, byId.alar_flare, v),
    autoText: (mm) => `Uç geri alınınca kanatlar dışa açılır: model kanat açıklığını otomatik olarak ${fmt(mm)} mm `
      + 'artırdı. Fazla görünüyorsa kanat açıklığını ya da kanat tabanını daraltın.',
    action: 'Kanat açıklığına bak',
    sources: [
      { label: 'Arch Otolaryngol Head Neck Surg 2001;127(11):1341-6', url: 'https://jamanetwork.com/journals/jamaotolaryngology/fullarticle/482604' },
    ],
  },
]

const AUTO_MIN_MM = 0.05 // bunun altındaki otomatik etki yok sayılır (eski metin)
const fmt = (mm) => mm.toFixed(1).replace('.', ',')

/** Kemer aracının uç çıkıklığı ölçüm köşesini (pronasale) ölçüm yönünde ne kadar taşıdığı → mm (geri: +). */
function tipFromHump(v, byId) {
  const hump = byId.dorsal_hump
  const probe = byId.tip_projection?.probe
  if (!hump?.directions || probe?.kind !== 'displacement_along') return 0
  const k = hump.vertices.indexOf(probe.vertex)
  if (k < 0) return 0
  const d = hump.directions[k]
  const along = d[0] * probe.direction[0] + d[1] * probe.direction[1] + d[2] * probe.direction[2]
  return -v * hump.weights[k] * along
}

/** Bir aracın bağlı (coupled) yanal kaymasının kanat açıklığı ölçüm çiftini ne kadar açtığı → mm (açılma: +).
 *  Bağlı vektörler yalnız yanaldır (x) ve iki yanda zıt yönlüdür; açılma = |Δx_a − Δx_b|, işaret kuraldan. */
function flareFrom(tool, flare, v) {
  const cp = tool?.coupled
  const pair = flare?.probe?.kind === 'pair_distance' ? flare.probe.vertices : null
  if (!cp || !pair) return 0
  const dx = pair.map((i) => {
    const k = cp.vertices.indexOf(i)
    return k < 0 ? 0 : v * cp.vectors[k][0]
  })
  const opens = -(cp.per_unit_tip_base_mm ?? 0) * v > 0 // uç-taban mesafesi kısalıyorsa kanat açılır
  return (opens ? 1 : -1) * Math.abs(dx[0] - dx[1])
}

/** Eşiği geçmiş öneriler: when.at < 0 ise değer ≤ at, > 0 ise ≥ at. Hedef araç meta'da yoksa öneri gösterilmez.
 *  Modelde otomatik bağ varsa metin otomatik etkinin mm'siyle yazılır (auto). */
export function activeCompanions(values, tools) {
  const byId = Object.fromEntries((tools ?? []).map((t) => [t.id, t]))
  const out = []
  for (const c of COMPANIONS) {
    const { when, target } = c
    if (!byId[when.tool] || !byId[target]) continue
    const v = values?.[when.tool] ?? 0
    if (!(when.at < 0 ? v <= when.at : v >= when.at)) continue
    const mm = c.auto ? c.auto(v, byId) : 0
    out.push(mm > AUTO_MIN_MM ? { ...c, text: c.autoText(mm, v), automatic: mm } : c)
  }
  return out
}

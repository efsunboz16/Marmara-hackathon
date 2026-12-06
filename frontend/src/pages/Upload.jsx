// Yükleme + ilerleme + kronometre (ARCHITECTURE F1, F2, F4). Sahip: Muharrem.
// Toplu yükleme (GOREVLER §9 görev 7): açısız 1-24 fotoğraf, sürükle-bırak; her fotoğrafın açısını check-photo
// (yuvasız) bulur, kapsama göstergesi eksik açıyı söyler. Elle yuva seçmek (eski yöntem) isteğe bağlı kaldı.
// Fotoğraflar yalnız tarayıcı belleğinde ve kendi sunucumuzda; küçük resimler yerel blob adresi.
import { useEffect, useRef, useState } from 'react'
import { checkPhoto, createJob, pollJob, STAGES, USE_MOCK } from '../api'
import { admit, angleLabel, COVERAGE, coverage, slotFiles, usable } from './uploadPhotos'

const SLOTS = [
  { id: 'front', label: 'Ön görünüm', caption: 'Kameraya doğrudan bakın', required: true },
  { id: 'right45', label: 'Sağ 45°', caption: 'Sağ yanağınız görünsün', required: true },
  { id: 'left45', label: 'Sol 45°', caption: 'Sol yanağınız görünsün', required: true },
  { id: 'right90', label: 'Sağ profil', caption: 'Yüzünüzün sağ tarafı görünsün', required: false },
  { id: 'left90', label: 'Sol profil', caption: 'Yüzünüzün sol tarafı görünsün', required: false },
]

const POSE_GUIDES = [
  { side: 'front', label: 'Ön', angle: '0°' },
  { side: 'right45', label: 'Sağ çapraz', angle: '+45°' },
  { side: 'right90', label: 'Sağ profil', angle: '+90°' },
  { side: 'left45', label: 'Sol çapraz', angle: '−45°' },
  { side: 'left90', label: 'Sol profil', angle: '−90°' },
  { side: 'bottom', label: 'Alt', angle: 'alttan' },
]

const POSE_ART = {
  front: {
    head: 'M50 8 A27 42 0 1 0 50 92 A27 42 0 1 0 50 8Z',
    eyes: 'M36 36h8 M56 36h8',
    nose: 'M50 40 45 59 55 59',
  },
  right45: {
    head: 'M50 8 A27 42 0 1 0 50 92 A27 42 0 1 0 50 8Z',
    eyes: 'M37 35h7 M57 36h6',
    nose: 'M64 42 72 57 63 60',
  },
  right90: {
    head: 'M39 9 C58 6 71 18 72 37 L76 48 84 54 73 59 C74 78 65 93 50 96 C32 98 22 81 22 54 C22 26 26 12 39 9Z',
    eyes: 'M57 36h7',
    nose: 'M72 47 83 54 73 59',
  },
  bottom: {
    head: 'M50 26 A35 28 0 1 0 50 82 A35 28 0 1 0 50 26Z',
    eyes: 'M43 54h3 M54 54h3',
    nose: 'M50 31 37 54 Q50 61 63 54Z',
  },
}

function PoseDrawing({ side }) {
  const artSide = side === 'left45' ? 'right45' : side === 'left90' ? 'right90' : side
  const art = POSE_ART[artSide]
  return (
    <svg className={`pose-drawing pose-drawing-${side}`} viewBox="0 0 100 104" preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false">
      <g transform={side === 'left45' || side === 'left90' ? 'translate(100 0) scale(-1 1)' : undefined}>
        <path className="pose-head" d={art.head} />
        <path className="pose-eyes" d={art.eyes} />
        <path className="pose-nose" d={art.nose} />
      </g>
    </svg>
  )
}
const STAGE_LABELS = {
  quality: 'Fotoğraflar kontrol ediliyor',
  video: 'Video kareleri seçiliyor',
  david: 'Yüz bölgeleri ayrılıyor',
  fit: '3B kafa oturtuluyor',
  profile: 'Profil hizalanıyor',
  nose_refine: 'Burun inceltiliyor',
  scale: 'Ölçek hesaplanıyor',
  texture: 'Doku hazırlanıyor',
  export: 'Model kaydediliyor',
}

// Açı kadranı: kafa üstten, yüz aşağıya (kameraya) bakıyor. Kişinin sağı ekranın solunda.
const DIAL = [
  { id: 'right90', label: 'Sağ profil', deg: 180 },
  { id: 'right45', label: 'Sağ 45°', deg: 135 },
  { id: 'front', label: 'Ön', deg: 90 },
  { id: 'left45', label: 'Sol 45°', deg: 45 },
  { id: 'left90', label: 'Sol profil', deg: 0 },
]
const DIAL_IDS = new Set(DIAL.map((d) => d.id))
const NEED = new Set(COVERAGE.filter((c) => c.need).map((c) => c.id))
const CX = 220
const CY = 60
const R = 128

function polar(deg, r) {
  const a = (deg * Math.PI) / 180
  return [CX + r * Math.cos(a), CY + r * Math.sin(a)]
}

function AngleDial({ covered, pending }) {
  const [lx, ly] = polar(180, R)
  const [rx, ry] = polar(0, R)
  const ticks = []
  for (let d = 0; d <= 180; d += 15) {
    const major = d % 45 === 0
    const [x1, y1] = polar(d, R - (major ? 10 : 5))
    const [x2, y2] = polar(d, R)
    ticks.push(<line key={d} className={major ? 'tick major' : 'tick'} x1={x1} y1={y1} x2={x2} y2={y2} />)
  }
  const found = DIAL.filter((d) => covered.has(d.id)).map((d) => d.label)
  return (
    <svg className="dial" viewBox="0 0 440 232" role="img"
      aria-label={found.length ? `Bulunan açılar: ${found.join(', ')}` : 'Henüz fotoğraf yok'}>
      <path className="dial-arc" d={`M${lx} ${ly} A${R} ${R} 0 0 0 ${rx} ${ry}`} />
      {ticks}
      {DIAL.map((d) => {
        const on = covered.has(d.id)
        const [x, y] = polar(d.deg, R)
        const [hx, hy] = polar(d.deg, 44)
        const [tx, ty] = polar(d.deg, R + 22)
        const anchor = d.deg > 100 ? 'end' : d.deg < 80 ? 'start' : 'middle'
        return (
          <g key={d.id} className={`station ${on ? 'on' : ''} ${NEED.has(d.id) ? 'need' : ''} ${pending ? 'pending' : ''}`}>
            {on && <line className="ray" x1={x} y1={y} x2={hx} y2={hy} />}
            <circle cx={x} cy={y} r="8" />
            {on && <path className="mark" d={`M${x - 3.5} ${y} l2.5 2.6 l5 -5.4`} />}
            <text x={tx} y={d.deg === 90 ? ty + 6 : ty + 4} textAnchor={anchor}>{d.label}</text>
          </g>
        )
      })}
      <g className="head" transform={`translate(${CX} ${CY})`}>
        <ellipse cx="-31" cy="2" rx="4" ry="9" />
        <ellipse cx="31" cy="2" rx="4" ry="9" />
        <ellipse cx="0" cy="0" rx="30" ry="37" />
        <path d="M-6 35 L0 46 L6 35" />
      </g>
    </svg>
  )
}

const TOOL_ROWS = [
  { label: 'Burun sırtı kemeri', view: 'yandan', range: '−4 … +2 mm', linked: true },
  { label: 'Burun ucu çıkıklığı', view: 'yandan', range: '−4 … +4 mm', linked: true },
  { label: 'Burun ucu kalkıklığı', view: 'yandan', range: '−15 … +15°', linked: true },
  { label: 'Burun ucu genişliği', view: 'alttan', range: '−3 … +1 mm', linked: true },
  { label: 'Kanat tabanı genişliği', view: 'alttan', range: '−4 … +2 mm' },
  { label: 'Burun sırtı genişliği', view: 'önden', range: '−2 … +2 mm' },
  { label: 'Burun kökü', view: 'yandan', range: '−3 … +3 mm' },
  { label: 'Burun uzunluğu', view: 'yandan', range: '−5 … +5 mm', linked: true },
  { label: 'Delikler arası köprü', view: 'yandan', range: '−3 … +3 mm', linked: true },
  { label: 'Kanat açıklığı', view: 'alttan', range: '−2 … +2 mm' },
  { label: 'Eğrilik düzeltme', view: 'önden', range: '0 … %100' },
  { label: 'Uç üstü çukurluğu', view: 'çaprazdan', range: '−2 … +2 mm', linked: true },
]

function ArrowIcon() {
  return (
    <svg className="arrow-icon" viewBox="0 0 20 20" aria-hidden="true" focusable="false">
      <path d="M4 10h11m-4.5-4.5L15 10l-4.5 4.5" />
    </svg>
  )
}

function Asterisk() {
  return (
    <svg className="asterisk" viewBox="0 0 20 20" aria-hidden="true" focusable="false">
      <path d="M10 2v16M2 10h16M4.3 4.3l11.4 11.4M15.7 4.3 4.3 15.7" />
    </svg>
  )
}

function Stopwatch({ running, startedAt }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!running) return undefined
    const t = setInterval(() => setNow(Date.now()), 100)
    return () => clearInterval(t)
  }, [running])
  if (!startedAt) return null
  return <span className="stopwatch">{((now - startedAt) / 1000).toFixed(1)} sn</span>
}

export default function Upload({ onDone }) {
  const [files, setFiles] = useState({})
  const [checks, setChecks] = useState({})
  const [video, setVideo] = useState(null)
  const [job, setJob] = useState(null)
  const [error, setError] = useState(null)
  const [startedAt, setStartedAt] = useState(null)
  const abort = useRef(null)
  const [items, setItems] = useState([]) // toplu: [{id, file, url, check}]
  const [dragging, setDragging] = useState(false)
  const [notice, setNotice] = useState([])
  const itemsRef = useRef(items)
  const queue = useRef(Promise.resolve())
  const nextId = useRef(0)
  const removed = useRef(new Set()) // kontrolü sırada beklerken silinenler
  itemsRef.current = items

  useEffect(() => () => {
    abort.current?.abort()
    for (const i of itemsRef.current) URL.revokeObjectURL(i.url)
  }, [])

  const setCheck = (id, check) => setItems((xs) => xs.map((x) => (x.id === id ? { ...x, check } : x)))

  const addFiles = (list) => {
    if (job) return
    const { accepted, rejected } = admit(itemsRef.current, Array.from(list ?? []))
    setNotice(rejected)
    const added = accepted.map((file) => ({ id: nextId.current++, file, url: URL.createObjectURL(file), check: null }))
    if (!added.length) return
    setItems((xs) => [...xs, ...added])
    for (const it of added) {
      // sırayla: sunucu MediaPipe'ı zaten tek tek çalıştırıyor, 24 isteği birden yığmayalım
      queue.current = queue.current.then(async () => {
        if (removed.current.has(it.id)) return
        try {
          setCheck(it.id, await checkPhoto(it.file))
        } catch (e) {
          setCheck(it.id, { error: true, warnings: [{ code: e.code, severity: 'block', message: e.message }] })
        }
      })
    }
  }

  const removeItem = (id) => {
    removed.current.add(id)
    setItems((xs) => xs.filter((x) => {
      if (x.id === id) URL.revokeObjectURL(x.url)
      return x.id !== id
    }))
  }

  const onDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    addFiles(e.dataTransfer?.files)
  }

  const pick = async (slot, file) => {
    setFiles((f) => ({ ...f, [slot]: file }))
    setChecks((c) => ({ ...c, [slot]: null }))
    try {
      const res = await checkPhoto(file, slot)
      setChecks((c) => ({ ...c, [slot]: res }))
    } catch (e) {
      setChecks((c) => ({ ...c, [slot]: { ok: false, warnings: [{ code: e.code, severity: 'block', message: e.message }] } }))
    }
  }

  const missing = SLOTS.filter((s) => s.required && !files[s.id])
  const blocked = Object.values(checks).some((c) => c?.warnings?.some((w) => w.severity === 'block'))
  const cov = coverage(items, files)
  const bulkReady = items.length > 0 && !cov.pending && cov.hasFace // toplu: en az bir yüz yeter, eksik açı uyarıdır
  const checking = SLOTS.some((s) => files[s.id] && checks[s.id] === null)
  // video varsa eksik açıları (yalnız video ise bütün açıları) sunucu karelerinden seçer (backend/video.py)
  const canSubmit = (USE_MOCK || bulkReady || missing.length === 0 || !!video) && !blocked && !cov.pending && !checking && !job

  const submit = async () => {
    setError(null)
    const t0 = Date.now() // kronometre: butona basıldığı an
    setStartedAt(t0)
    abort.current = new AbortController()
    const sent = usable(items).map((i) => i.file) // sıra = sunucudaki p00, p01, …
    try {
      const created = await createJob({ ...files, photos: sent, video })
      setJob(created)
      const done = await pollJob(created.job_id, setJob, { signal: abort.current.signal })
      // fotoğraflar yalnız tarayıcı belleğinde: örtüşme modu için yuva → dosya (toplu yüklemede views_used'tan)
      onDone(done, (Date.now() - t0) / 1000, slotFiles(done.views_used, sent, files))
    } catch (e) {
      setError(e.message)
      setJob(null)
    }
  }

  const stageIdx = job?.stage ? STAGES.indexOf(job.stage) : -1

  return (
    <main className="home">
      <section className="hero" id="welcome">
        <div className="hero-card lime">
          <span className="hero-mark"><Asterisk /> Pro Sicht, 3B burun planlama</span>
          <h1>Burnunuzun yeni hâlini ameliyattan önce görün.</h1>
          <p className="hero-text">
            Telefonla çekilmiş birkaç fotoğraftan kişiye benzeyen, dokulu bir 3B kafa hazırlanır. Burun 12 araçla
            milimetre ve derece cinsinden değiştirilir.
          </p>
          <div className="hero-cta">
            <span className="hero-cta-hint">Önden ve iki yandan çekilmiş 3 fotoğraf yeterli</span>
            <a className="pill solid" href="#upload">Fotoğraf yükle <ArrowIcon /></a>
          </div>
        </div>
        <div className="hero-card photo">
          <img src="/images/digital-face-preview.png" alt="Dokusuz 3B kafa modeli örneği" />
          <span className="float-tag t1"><i /> Kemer −2 mm</span>
          <span className="float-tag t2"><i /> Uç kalkıklığı +4°</span>
          <span className="float-tag t3"><i /> Kanat tabanı −1 mm</span>
          <span className="hero-note">Öncesi ve sonrası, altı standart görünümde yan yana ya da perdeyle karşılaştırılır.</span>
        </div>
      </section>

      <section className="statement" id="upload">
        <h2>Fotoğraflarınızı yükleyin</h2>
        <p>
          Farklı açılardan çekilmiş fotoğrafları birlikte bırakın; hangi açıdan çekildiğini sistem bulur.
          Profil, arka ve üst fotoğraflar modeli güçlendirir.
        </p>
      </section>

      {USE_MOCK && (
        <p className="mock-notice">
          Örnek mod açık: fotoğraflar analiz edilmez, açılar gerçek kontrol sonucu değildir ve gösterilen model
          gerçek bir kişiye ait değildir.
        </p>
      )}

      <div className="upload-layout">
        <section
          className={`capture ${dragging ? 'dragging' : ''} ${job ? 'disabled' : ''}`}
          onDragOver={(e) => { e.preventDefault(); if (!job) setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          aria-label="Fotoğraf yükleme"
        >
          <label className="capture-drop">
            <input
              type="file"
              multiple
              accept="image/jpeg,image/png,image/heic"
              disabled={!!job}
              aria-label="Fotoğrafları seç (birden fazla)"
              onChange={(e) => { addFiles(e.target.files); e.target.value = '' }}
            />
            <AngleDial covered={cov.covered} pending={cov.pending} />
            <span className="pill solid capture-cta">{items.length ? 'Fotoğraf ekle' : 'Fotoğrafları seç'} <ArrowIcon /></span>
            <span className="capture-sub">ya da buraya sürükleyin. En fazla 24 fotoğraf: JPG, PNG ya da HEIC.</span>
          </label>
          {(items.length > 0 || Object.keys(files).length > 0) && (
            <div className="coverage" aria-label="Açı kapsaması">
              <span className="coverage-extra">
                {COVERAGE.filter((c) => !DIAL_IDS.has(c.id)).map((c) => (
                  <span key={c.id} className={`tag ${cov.covered.has(c.id) ? 'on' : ''}`}>
                    {c.label}{cov.covered.has(c.id) ? ' var' : ' yok'}
                  </span>
                ))}
              </span>
              <p className={`coverage-status ${cov.missing.length || !cov.hasFace ? 'warn' : 'ok'}`}>
                {cov.pending ? 'Açılar bulunuyor…'
                  : !cov.hasFace ? 'Hiçbir fotoğrafta yüz bulunamadı; en az bir fotoğraf yüzü önden göstermeli.'
                    : cov.missing.length ? `Eksik: ${cov.missing.map((m) => m.label).join(', ')}. Yine de oluşturabilirsiniz; bu açılar eklenirse model daha doğru olur.`
                      : 'Açılar yeterli.'}
              </p>
            </div>
          )}
        </section>

        <aside className="upload-side">
          {notice.map((m) => <p key={m} className="warn warn">{m}</p>)}
          {items.length > 0 && (
            <ul className="photo-grid">
              {items.map((it) => (
                <li key={it.id} className={`photo-card ${it.check?.error ? 'bad' : ''}`}>
                  <img src={it.url} alt="" onError={(e) => { e.currentTarget.style.visibility = 'hidden' }} />
                  <span className={`angle-tag ${it.check ? (it.check.error ? 'bad' : it.check.face_found ? 'face' : 'sil') : 'wait'}`}>
                    {angleLabel(it.check)}
                  </span>
                  <button type="button" className="photo-remove" disabled={!!job} aria-label={`${it.file.name} kaldır`}
                    onClick={() => removeItem(it.id)}>×</button>
                  <span className="photo-name" title={it.file.name}>{it.file.name}</span>
                  {it.check?.warnings?.filter((w) => w.severity !== 'info').map((w) => (
                    <span key={w.code} className={`warn ${w.severity}`}>{w.message}</span>
                  ))}
                </li>
              ))}
            </ul>
          )}

          <label className={`slot video-slot ${video ? 'filled' : ''}`}>
            <span className="slot-title">Kısa video ekle</span>
            <span className="slot-caption">5–10 saniye boyunca başınızı yavaşça bir yandan öbür yana çevirin. Eksik açılar videodan alınır.</span>
            <input
              type="file"
              accept="video/mp4,video/quicktime"
              disabled={!!job}
              aria-label="İsteğe bağlı kısa video"
              onChange={(e) => setVideo(e.target.files[0] ?? null)}
            />
            <span className="file-prompt">{video ? video.name : 'Video seç'}</span>
          </label>

          <details className="manual-slots">
            <summary>Açıları kendim seçeceğim</summary>
            <div className="slots">
              {SLOTS.map((s) => (
                <label key={s.id} className={`slot ${files[s.id] ? 'filled' : ''}`}>
                  <span className="slot-title">
                    {s.label}
                    {s.required && !items.length && <span className="slot-req"> (gerekli)</span>}
                  </span>
                  <span className="slot-caption">{s.caption}</span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/heic"
                    disabled={!!job}
                    aria-label={`${s.label} fotoğrafı`}
                    onChange={(e) => e.target.files[0] && pick(s.id, e.target.files[0])}
                  />
                  <span className="file-prompt">{files[s.id] ? files[s.id].name : 'Fotoğraf seç'}</span>
                  {checks[s.id]?.warnings?.map((w) => (
                    <span key={w.code} className={`warn ${w.severity}`}>{w.message}</span>
                  ))}
                </label>
              ))}
            </div>
          </details>

          <div className="actions">
            {error && <p className="error" role="alert">{error}</p>}
            <button className="submit-button" disabled={!canSubmit} onClick={submit}>
              <span>{job ? '3B model hazırlanıyor…' : '3B modeli oluştur'}</span>
              {!job && <span className="submit-arrow"><ArrowIcon /></span>}
            </button>
            <span className="submit-caption" role="status" aria-live="polite">
              {checking || cov.pending ? 'Fotoğrafların açıları kontrol ediliyor…'
                : 'Fotoğraflar bu bilgisayardaki sunucuda işlenir, internete gönderilmez.'}
            </span>
          </div>

          {job && (
            <div className="progress" aria-live="polite">
              <p>
                {STAGE_LABELS[job.stage] ?? 'Sırada'} <Stopwatch running startedAt={startedAt} />
              </p>
              <div className="bar"><div style={{ width: `${Math.round((job.progress ?? 0) * 100)}%` }} /></div>
              <ol className="stages">
                {STAGES.map((s, i) => (
                  <li key={s} className={i < stageIdx ? 'done' : i === stageIdx ? 'active' : ''}>{STAGE_LABELS[s]}</li>
                ))}
              </ol>
            </div>
          )}
        </aside>
      </div>

      <section className="steps" id="adimlar" aria-label="Nasıl çalışır">
        <span className="step-pill plain">Fotoğraf</span>
        <span className="step-pill image"><img src="/images/digital-face-preview.png" alt="" /><b>3B kafa</b></span>
        <span className="step-pill lime" aria-hidden="true"><ArrowIcon /></span>
        <span className="step-pill dark">Yeni burun</span>
      </section>

      <section className="tools" id="araclar">
        <div className="section-head">
          <h2>12 burun aracı</h2>
          <p>Her kaydırıcı modeli tam o kadar milimetre ya da derece değiştirir. Bağlı araçlar komşu bölgeleri de gerçekçi oranda taşır.</p>
        </div>
        <table className="tool-table">
          <thead>
            <tr><th scope="col">Araç</th><th scope="col">Özellik</th><th scope="col">Aralık</th></tr>
          </thead>
          <tbody>
            {TOOL_ROWS.map((t) => (
              <tr key={t.label}>
                <td className="tool-name">{t.label}</td>
                <td>
                  <span className="tag">{t.view}</span>
                  {t.linked && <span className="tag lime">bağlı</span>}
                </td>
                <td className="tool-range">{t.range}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="guide" id="rehber" aria-labelledby="guide-title">
        <div className="section-head">
          <h2 id="guide-title">Fotoğraf çekim rehberi</h2>
          <p>Yüz kadrajın ortasında olsun, gözlük çıkarılsın, ifade nötr kalsın. Pencere ışığı gibi yumuşak, gölgesiz bir ışık en iyi sonucu verir.</p>
        </div>
        <div className="pose-examples" role="group" aria-label="Altı temel fotoğraf açısı için çizim yönergeleri">
          {POSE_GUIDES.map((pose) => (
            <div className="pose-example" key={pose.side}>
              <PoseDrawing side={pose.side} />
              <span className="pose-label">{pose.label}</span>
              <span className="pose-angle">{pose.angle}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="privacy">
        <span className="pill outline small">Gizlilik</span>
        <div>
          <p className="privacy-lead">Fotoğraflarınız bu bilgisayardan çıkmaz. İşlem bitince silinir; 3B model “Yeni kişi” ile hemen, en geç 6 saat sonra kendiliğinden silinir.</p>
          <p className="privacy-small">Bu simülasyon bilgilendirme ve görselleştirme amaçlıdır; tıbbi tavsiye ya da sonuç garantisi değildir.</p>
        </div>
      </section>

      <footer className="site-footer">
        <span>Marmara Hackathonu, 2026</span>
        <span className="footer-brand">Pro Sicht</span>
        <span>3B burun simülasyonu</span>
      </footer>
    </main>
  )
}

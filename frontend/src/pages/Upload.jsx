// Yükleme + ilerleme + kronometre (ARCHITECTURE F1, F2, F4). Sahip: Muharrem.
// Toplu yükleme (GOREVLER §9 görev 7): açısız 1-24 fotoğraf, sürükle-bırak; her fotoğrafın açısını check-photo
// (yuvasız) bulur, kapsama göstergesi eksik açıyı söyler. Elle yuva seçmek (eski yöntem) isteğe bağlı kaldı.
// Fotoğraflar yalnız tarayıcı belleğinde ve kendi sunucumuzda; küçük resimler yerel blob adresi.
import { useEffect, useRef, useState } from 'react'
import { checkPhoto, createJob, pollJob, STAGES, USE_MOCK } from '../api'
import { admit, angleLabel, COVERAGE, coverage, slotFiles, usable } from './uploadPhotos'

const SLOTS = [
  { id: 'front', label: 'Ön görünüm', caption: 'Kameraya doğrudan bakın', number: '01', required: true },
  { id: 'right45', label: 'Sağ 45°', caption: 'Sağ yanağınız görünsün', number: '02', required: true },
  { id: 'left45', label: 'Sol 45°', caption: 'Sol yanağınız görünsün', number: '03', required: true },
  { id: 'right90', label: 'Sağ profil', caption: 'Yüzünüzün sağ tarafı görünsün', number: '04', required: false },
  { id: 'left90', label: 'Sol profil', caption: 'Yüzünüzün sol tarafı görünsün', number: '05', required: false },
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
    <main className="landing-page">
      <section className="welcome-hero" id="welcome">
        <div className="hero-copy">
          <p className="eyebrow"><span /> TIBBİ ESTETİK · 3B ÖNİZLEME</p>
          <h1>
            Yüzünüzü
            <span>yeniden keşfedin.</span>
          </h1>
          <p className="hero-description">
            Fotoğraflarınızla kişiye özel bir 3B önizleme oluşturun; farklı burun düzenleme
            seçeneklerini klinik değerlendirme sürecini desteklemek için keşfedin.
          </p>
          <div className="hero-actions">
            <a className="hero-cta" href="#upload">
              Önizlemeni oluşturmaya başla
              <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h11m-4-4 4 4-4 4" /></svg>
            </a>
            <span className="hero-note">Her açıdan 1–24 fotoğraf · Açıyı sistem kendisi bulur</span>
          </div>
          <div className="hero-facts" aria-label="Simülasyon özellikleri">
            <div><strong>6</strong><span>görünüm</span></div>
            <span className="fact-divider" />
            <div><strong>12</strong><span>düzenleme aracı</span></div>
            <span className="fact-divider" />
            <div><strong>3B</strong><span>anlık önizleme</span></div>
          </div>
        </div>

        <div className="hero-visual" aria-label="3B yüz önizlemesi">
          <div className="visual-orbit orbit-one" />
          <div className="visual-orbit orbit-two" />
          <div className="visual-glow" />
          <div className="portrait-card">
            <div className="portrait-topline">
              <span><i /> DİJİTAL YÜZ ÖNİZLEMESİ</span>
              <span>01 / 03</span>
            </div>
            <img className="portrait-art" src="/images/digital-face-preview.png" alt="Beyaz 3B insan yüzü modeli" />
            <div className="portrait-caption">
              <span className="caption-orb">✳</span>
              <span><strong>Klinik önizleme</strong><small>Kişiye özel 3B yüz profili</small></span>
            </div>
          </div>
          <div className="floating-badge badge-top"><span>✦</span> Kişiye özel</div>
          <div className="floating-badge badge-bottom"><span className="badge-check">✓</span> Kontrol sizde</div>
        </div>
      </section>

      <section className="journey" aria-label="Üç adımda simülasyon">
        <div className="journey-heading">
          <span className="eyebrow">NASIL ÇALIŞIR?</span>
          <p>Basit, güvenli ve tamamen sizin kontrolünüzde.</p>
        </div>
        <div className="journey-steps">
          <article className="journey-step">
            <span className="step-number">01</span>
            <div><h3>Fotoğraflarını ekle</h3><p>Farklı açılardan çekilmiş fotoğrafları toplu yükle; ön ve iki 45° açı yeterli.</p></div>
          </article>
          <article className="journey-step">
            <span className="step-number">02</span>
            <div><h3>3B önizlemeni oluştur</h3><p>Sistem fotoğrafları işleyip düzenlenebilir bir model hazırlar.</p></div>
          </article>
          <article className="journey-step">
            <span className="step-number">03</span>
            <div><h3>Görünümleri keşfet</h3><p>Farklı açıları karşılaştır, seçenekleri kontrollü biçimde dene.</p></div>
          </article>
        </div>
      </section>

      <section className="upload-section" id="upload">
        <div className="upload-heading">
          <div>
            <p className="eyebrow"><span /> BAŞLANGIÇ</p>
            <h2>Fotoğraflarınızı ekleyin</h2>
            <p className="upload-intro">
              Farklı açılardan çekilmiş fotoğrafları birlikte yükleyin; hangi açıdan çekildiğini sistem bulur.
              En az ön ve iki 45° açı olsun; profil, arka ve üst fotoğraflar modeli güçlendirir.
              Doğal ışık ve nötr ifade en iyi sonucu verir.
            </p>
          </div>
          <span className="required-note"><i /> Açı etiketi gerekmez</span>
        </div>

        {USE_MOCK && (
          <p className="mock-notice">
            <span aria-hidden="true">ⓘ</span>
            Örnek mod açık: Örnek model gerçek kişiye ait değildir; bu modda fotoğraflar analiz edilmez ve açı etiketleri gerçek kontrol sonucu değildir.
          </p>
        )}

        <div className="upload-layout">
          <div className="upload-main">
            <div
              className={`dropzone ${dragging ? 'dragging' : ''} ${job ? 'disabled' : ''}`}
              onDragOver={(e) => { e.preventDefault(); if (!job) setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
            >
              <label className="dropzone-inner">
                <input
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/heic"
                  disabled={!!job}
                  aria-label="Fotoğrafları seç (birden fazla)"
                  onChange={(e) => { addFiles(e.target.files); e.target.value = '' }}
                />
                <span className="dropzone-icon" aria-hidden="true">↑</span>
                <strong>Fotoğrafları buraya sürükleyin ya da seçin</strong>
                <span>Birden fazla seçebilirsiniz · en fazla 24 fotoğraf · JPG, PNG, HEIC</span>
              </label>
            </div>
            {notice.map((m) => <p key={m} className="warn warn">{m}</p>)}

            {(items.length > 0 || Object.keys(files).length > 0) && (
              <div className="coverage" aria-label="Açı kapsaması">
                <div className="coverage-chips">
                  {COVERAGE.map((c) => (
                    <span key={c.id} className={`chip ${cov.covered.has(c.id) ? 'on' : ''} ${c.need ? 'need' : ''}`}>
                      {cov.covered.has(c.id) ? '✓ ' : ''}{c.label}
                    </span>
                  ))}
                </div>
                <p className={`coverage-status ${cov.missing.length || !cov.hasFace ? 'warn' : 'ok'}`}>
                  {cov.pending ? 'Açılar bulunuyor…'
                    : !cov.hasFace ? 'Hiçbir fotoğrafta yüz bulunamadı; en az bir fotoğraf yüzü önden göstermeli.'
                      : cov.missing.length ? `Eksik: ${cov.missing.map((m) => m.label).join(', ')}. Yine de oluşturabilirsiniz; bu açılar eklenirse model daha doğru olur.`
                        : 'Kapsama yeterli.'}
                </p>
              </div>
            )}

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

            <details className="manual-slots">
              <summary>Açıları kendim seçeceğim (tek tek yükleme)</summary>
            <div className="slots">
              {SLOTS.map((s) => (
                <label key={s.id} className={`slot ${files[s.id] ? 'filled' : ''}`}>
                  <span className="slot-card-heading">
                    <span className="slot-number">{s.number}</span>
                    <span className="slot-heading-copy">
                      <span className="slot-title">{s.label}</span>
                      <span className="slot-caption">{s.caption}</span>
                    </span>
                    <span className={`slot-tag ${s.required && !items.length ? 'required' : ''}`}>
                      {s.required && !items.length ? 'Gerekli' : 'İsteğe bağlı'}
                    </span>
                  </span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/heic"
                    disabled={!!job}
                    aria-label={`${s.label} fotoğrafı`}
                    onChange={(e) => e.target.files[0] && pick(s.id, e.target.files[0])}
                  />
                  <span className="file-prompt">
                    <span className="file-prompt-icon" aria-hidden="true">↑</span>
                    <span>{files[s.id] ? 'Fotoğrafı değiştir' : 'Fotoğraf seç'}</span>
                  </span>
                  {files[s.id] && <span className="file-selected"><span>✓</span>{files[s.id].name}</span>}
                  {checks[s.id]?.warnings?.map((w) => (
                    <span key={w.code} className={`warn ${w.severity}`}>{w.message}</span>
                  ))}
                </label>
              ))}
            </div>
            </details>

            <div className="slots">
              <label className={`slot video-slot ${video ? 'filled' : ''}`}>
                <span className="slot-card-heading">
                  <span className="slot-number">06</span>
                  <span className="slot-heading-copy">
                    <span className="slot-title">Kısa video</span>
                    <span className="slot-caption">5–10 sn başınızı yavaşça çevirin</span>
                  </span>
                  <span className="slot-tag">İsteğe bağlı</span>
                </span>
                <input
                  type="file"
                  accept="video/mp4,video/quicktime"
                  disabled={!!job}
                  aria-label="İsteğe bağlı kısa video"
                  onChange={(e) => setVideo(e.target.files[0] ?? null)}
                />
                <span className="file-prompt">
                  <span className="file-prompt-icon" aria-hidden="true">↑</span>
                  <span>{video ? 'Videoyu değiştir' : 'Video seç'}</span>
                </span>
                {video && <span className="file-selected"><span>✓</span>{video.name}</span>}
              </label>
            </div>

            {error && <p className="error" role="alert">{error}</p>}
            <div className="submit-row">
              <button className="primary submit-button" disabled={!canSubmit} onClick={submit}>
                {job ? 'Önizlemeniz hazırlanıyor…' : '3B önizlememi oluştur'}
                {!job && <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h11m-4-4 4 4-4 4" /></svg>}
              </button>
              <span className="submit-caption" role="status" aria-live="polite">
                {checking || cov.pending ? 'Fotoğrafların açıları kontrol ediliyor…' : 'Devam ederek fotoğrafların işlenmesini başlatırsınız.'}
              </span>
            </div>
          </div>

          <aside className="upload-guide">
            <div className="guide-card">
              <span className="guide-icon" aria-hidden="true">✦</span>
              <p className="eyebrow">KÜÇÜK BİR İPUCU</p>
              <h3>Fotoğraflar nasıl çekilmeli?</h3>
              <div className="pose-examples" role="group" aria-label="Altı temel fotoğraf açısı için çizim yönergeleri">
                {POSE_GUIDES.map((pose) => (
                  <div className="pose-example" key={pose.side}>
                    <PoseDrawing side={pose.side} />
                    <span className="pose-label">{pose.label}</span>
                    <span className="pose-angle">{pose.angle}</span>
                  </div>
                ))}
              </div>
              <ul>
                <li><span>✓</span> Yüzünüz kadrajın ortasında olsun</li>
                <li><span>✓</span> Gözlük ve yoğun gölgeler olmasın</li>
                <li><span>✓</span> Nötr ifade ve doğal ışık tercih edin</li>
              </ul>
            </div>
            <div className="privacy-card">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="4.5" y="10" width="15" height="10" rx="2.5" />
                <path d="M7.5 10V7a4.5 4.5 0 0 1 9 0v3m-4.5 4v2" />
              </svg>
              <div>
                <strong>Yükleme gizliliği</strong>
                <p>Fotoğraflar yerel sunucuda işlenir ve işlem bitince silinir. Oluşan 3B model “Yeni kişi” ile hemen, en geç 6 saat sonra kendiliğinden silinir. Örnek pozlar şematik çizimlerle gösterilir.</p>
              </div>
            </div>
            <p className="medical-note">
              Bu simülasyon bilgilendirme ve görselleştirme amaçlıdır; tıbbi tavsiye veya sonuç garantisi vermez.
            </p>
          </aside>
        </div>

        {job && (
          <div className="progress" aria-live="polite">
            <div className="bar"><div style={{ width: `${Math.round((job.progress ?? 0) * 100)}%` }} /></div>
            <p>
              {STAGE_LABELS[job.stage] ?? 'Sırada'} <Stopwatch running startedAt={startedAt} />
            </p>
            <ol className="stages">
              {STAGES.map((s, i) => (
                <li key={s} className={i < stageIdx ? 'done' : i === stageIdx ? 'active' : ''}>{STAGE_LABELS[s]}</li>
              ))}
            </ol>
          </div>
        )}
      </section>

      <footer className="site-footer">
        <a className="footer-brand" href="#welcome">PRO SICHT</a>
        <span>3B simülasyon · Bilgilendirme amaçlıdır</span>
      </footer>
    </main>
  )
}

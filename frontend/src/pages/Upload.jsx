// Yükleme + ilerleme + kronometre (ARCHITECTURE F1, F2, F4). Sahip: Frontend (Üye3).
// TODO(Üye3): tarayıcıda MediaPipe poz rehberi, otomatik yuva atama, sürükle-bırak, canlı saat.
import { useEffect, useRef, useState } from 'react'
import { checkPhoto, createJob, pollJob, STAGES, USE_MOCK } from '../api'

const SLOTS = [
  { id: 'front', label: 'Ön görünüm', caption: 'Kameraya doğrudan bakın', number: '01', required: true },
  { id: 'right45', label: 'Sağ 45°', caption: 'Sağ yanağınız görünsün', number: '02', required: true },
  { id: 'left45', label: 'Sol 45°', caption: 'Sol yanağınız görünsün', number: '03', required: true },
  { id: 'right90', label: 'Sağ profil', caption: 'Yandan görünüm', number: '04', required: false },
  { id: 'left90', label: 'Sol profil', caption: 'Yandan görünüm', number: '05', required: false },
]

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

  useEffect(() => () => abort.current?.abort(), [])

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
  const canSubmit = (USE_MOCK || (missing.length === 0 && !blocked)) && !job

  const submit = async () => {
    setError(null)
    const t0 = Date.now() // kronometre: butona basıldığı an
    setStartedAt(t0)
    abort.current = new AbortController()
    try {
      const created = await createJob({ ...files, video })
      setJob(created)
      const done = await pollJob(created.job_id, setJob, { signal: abort.current.signal })
      onDone(done, (Date.now() - t0) / 1000, files) // fotoğraflar yalnız tarayıcı belleğinde: örtüşme modu için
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
          <p className="eyebrow"><span /> KİŞİYE ÖZEL 3B SİMÜLASYON</p>
          <h1>
            Hoş geldiniz.
            <span>Yeni bir açıdan</span>
            kendinizi keşfedin.
          </h1>
          <p className="hero-description">
            Fotoğraflarınızdan bir 3B önizleme oluşturun; farklı burun düzenleme seçeneklerinin
            yüzünüzde nasıl görünebileceğini güvenle keşfedin.
          </p>
          <div className="hero-actions">
            <a className="hero-cta" href="#upload">
              Önizlemeni oluşturmaya başla
              <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h11m-4-4 4 4-4 4" /></svg>
            </a>
            <span className="hero-note">3 temel fotoğraf · Profil görünümleri isteğe bağlı</span>
          </div>
          <div className="hero-facts" aria-label="Simülasyon özellikleri">
            <div><strong>6</strong><span>görünüm</span></div>
            <span className="fact-divider" />
            <div><strong>12</strong><span>düzenleme aracı</span></div>
            <span className="fact-divider" />
            <div><strong>3B</strong><span>anlık önizleme</span></div>
          </div>
        </div>

        <div className="hero-visual" aria-label="3B yüz simülasyonunu temsil eden illüstrasyon">
          <div className="visual-orbit orbit-one" />
          <div className="visual-orbit orbit-two" />
          <div className="visual-glow" />
          <div className="portrait-card">
            <div className="portrait-topline">
              <span><i /> SİMÜLASYON ALANI</span>
              <span>01 / 03</span>
            </div>
            <svg className="portrait-art" viewBox="0 0 520 520" role="img" aria-labelledby="portrait-title">
              <title id="portrait-title">Yüz profilini gösteren soyut 3B illüstrasyon</title>
              <defs>
                <linearGradient id="portrait-fill" x1="0" x2="1" y1="0" y2="1">
                  <stop offset="0" stopColor="#f4e7d6" />
                  <stop offset="1" stopColor="#d2dfd5" />
                </linearGradient>
                <linearGradient id="portrait-line" x1="0" x2="1">
                  <stop offset="0" stopColor="#57766b" />
                  <stop offset="1" stopColor="#263f39" />
                </linearGradient>
                <clipPath id="portrait-clip">
                  <path d="M315 66c-85 0-151 58-163 143-7 47 7 76 27 96 10 10 10 17-3 27-11 8-11 14 2 21 12 7 15 13 6 22-8 9-4 16 11 19 11 2 15 9 14 20-2 23 14 40 39 45 14 3 19 13 17 29-3 21-14 40-30 61h172c-4-25-3-47 8-69 27-55 38-126 31-212C439 137 387 66 315 66Z" />
                </clipPath>
              </defs>
              <circle cx="286" cy="260" r="205" fill="#e9eee7" />
              <circle cx="286" cy="260" r="174" fill="none" stroke="#b7c8bb" strokeDasharray="2 8" />
              <path className="portrait-shadow" d="M315 66c-85 0-151 58-163 143-7 47 7 76 27 96 10 10 10 17-3 27-11 8-11 14 2 21 12 7 15 13 6 22-8 9-4 16 11 19 11 2 15 9 14 20-2 23 14 40 39 45 14 3 19 13 17 29-3 21-14 40-30 61h172c-4-25-3-47 8-69 27-55 38-126 31-212C439 137 387 66 315 66Z" />
              <path className="portrait-fill" d="M315 66c-85 0-151 58-163 143-7 47 7 76 27 96 10 10 10 17-3 27-11 8-11 14 2 21 12 7 15 13 6 22-8 9-4 16 11 19 11 2 15 9 14 20-2 23 14 40 39 45 14 3 19 13 17 29-3 21-14 40-30 61h172c-4-25-3-47 8-69 27-55 38-126 31-212C439 137 387 66 315 66Z" />
              <g clipPath="url(#portrait-clip)" className="portrait-mesh">
                <path d="M160 148c83 25 166 32 268 10M145 190c97 23 192 30 302 12M143 232c102 22 205 27 305 13M151 273c98 17 201 25 293 18M169 314c86 13 179 20 263 18M190 355c79 10 161 17 230 19M214 396c70 9 138 17 193 21" />
                <path d="M190 72c-9 112 4 222 29 340M238 63c-3 124 8 247 26 371M286 61c4 130 14 257 24 390M334 70c12 123 20 250 20 383M382 96c20 111 27 226 18 347" />
              </g>
              <path className="portrait-contour" d="M315 66c-85 0-151 58-163 143-7 47 7 76 27 96 10 10 10 17-3 27-11 8-11 14 2 21 12 7 15 13 6 22-8 9-4 16 11 19 11 2 15 9 14 20-2 23 14 40 39 45 14 3 19 13 17 29-3 21-14 40-30 61" />
              <path className="portrait-detail" d="M232 256c13-8 26-9 40-3m-24 13c8 2 16 2 23 0m-20 65c10 6 21 6 31 1" />
              <circle className="portrait-point" cx="230" cy="276" r="4" />
              <circle className="portrait-point" cx="174" cy="306" r="4" />
              <circle className="portrait-point" cx="212" cy="374" r="4" />
              <path className="scan-line" d="M105 214h340" />
            </svg>
            <div className="portrait-caption">
              <span className="caption-orb">✳</span>
              <span><strong>Yüzünüze özel</strong><small>3B simülasyon önizlemesi</small></span>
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
            <div><h3>Fotoğraflarını ekle</h3><p>Önden ve iki 45° açıdan çekilmiş fotoğrafları yükle.</p></div>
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
              En iyi sonuç için doğal ışıkta, göz hizasında ve nötr ifadeyle çekilmiş fotoğraflar kullanın.
              Ön ve iki 45° görünüm gereklidir.
            </p>
          </div>
          <span className="required-note"><i /> Zorunlu görünüm</span>
        </div>

        {USE_MOCK && (
          <p className="mock-notice">
            <span aria-hidden="true">ⓘ</span>
            Örnek mod açık: Arayüzü fotoğraf seçmeden deneyebilirsiniz; örnek model gerçek kişiye ait değildir.
          </p>
        )}

        <div className="upload-layout">
          <div className="upload-main">
            <div className="slots">
              {SLOTS.map((s) => (
                <label key={s.id} className={`slot ${files[s.id] ? 'filled' : ''}`}>
                  <span className="slot-card-heading">
                    <span className="slot-number">{s.number}</span>
                    <span className="slot-heading-copy">
                      <span className="slot-title">{s.label}</span>
                      <span className="slot-caption">{s.caption}</span>
                    </span>
                    <span className={`slot-tag ${s.required ? 'required' : ''}`}>
                      {s.required ? 'Gerekli' : 'İsteğe bağlı'}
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
              <label className={`slot video-slot ${video ? 'filled' : ''}`}>
                <span className="slot-card-heading">
                  <span className="slot-number">06</span>
                  <span className="slot-heading-copy">
                    <span className="slot-title">Kısa video</span>
                    <span className="slot-caption">3–5 sn başınızı yavaşça çevirin</span>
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
              <span className="submit-caption">Devam ederek fotoğrafların işlenmesini başlatırsınız.</span>
            </div>
          </div>

          <aside className="upload-guide">
            <div className="guide-card">
              <span className="guide-icon" aria-hidden="true">✦</span>
              <p className="eyebrow">KÜÇÜK BİR İPUCU</p>
              <h3>Fotoğraflar nasıl çekilmeli?</h3>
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
                <strong>Fotoğraflarınız size ait</strong>
                <p>Yüklenen dosyalar iş tamamlanınca sunucudan silinir. Fotoğraflarınızı herkese açık paylaşmayız.</p>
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

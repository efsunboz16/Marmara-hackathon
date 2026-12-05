// Yükleme + ilerleme + kronometre (ARCHITECTURE F1, F2, F4). Sahip: Frontend (Üye3).
// TODO(Üye3): tarayıcıda MediaPipe poz rehberi, otomatik yuva atama, sürükle-bırak, canlı saat.
import { useEffect, useRef, useState } from 'react'
import { checkPhoto, createJob, pollJob, STAGES, USE_MOCK } from '../api'

const SLOTS = [
  { id: 'front', label: 'Ön görünüm', caption: 'Kameraya doğrudan bakın', number: '01', required: true },
  { id: 'right90', label: 'Sağ profil', caption: 'Yüzünüzün sağ tarafı görünsün', number: '02', required: true },
  { id: 'left90', label: 'Sol profil', caption: 'Yüzünüzün sol tarafı görünsün', number: '03', required: true },
  { id: 'right45', label: 'Sağ 45°', caption: 'Sağ yanağınız görünsün', number: '04', required: false },
  { id: 'left45', label: 'Sol 45°', caption: 'Sol yanağınız görünsün', number: '05', required: false },
]

const PROFILE_PATH = `
  M 310 52
  C 238 50 182 100 161 164
  C 154 184 152 198 157 211
  C 159 218 168 222 171 226
  C 171 230 163 232 154 237
  C 151 239 152 243 160 245
  C 169 247 174 248 175 251
  C 174 255 166 257 162 261
  C 161 264 168 268 178 270
  C 181 271 183 276 181 281
  C 177 291 177 300 180 309
  C 184 320 194 325 205 330
  C 212 333 215 340 216 350
  C 217 374 230 392 253 403
  C 272 412 284 419 283 436
  C 282 465 263 491 245 518
  L 442 518
  C 421 483 405 451 405 423
  C 405 395 415 357 418 311
  C 425 218 418 135 385 87
  C 368 63 340 52 310 52 Z
`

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
          <p className="eyebrow"><span /> TIBBİ ESTETİK · 3B ÖNİZLEME</p>
          <h1>
            Hoş geldiniz.
            <span>Yeni bir açıdan</span>
            kendinizi keşfedin.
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
            <span className="hero-note">Ön görünüm + sağ/sol profil · 45° görünümler isteğe bağlı</span>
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
              <span><i /> DİJİTAL YÜZ ÖNİZLEMESİ</span>
              <span>01 / 03</span>
            </div>
            <svg className="portrait-art" viewBox="0 0 520 520" role="img" aria-labelledby="portrait-title">
              <title id="portrait-title">İnsan başının sağa bakan 3B profil silüeti</title>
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
                  <path d={PROFILE_PATH} />
                </clipPath>
              </defs>
              <circle cx="286" cy="260" r="205" fill="#e9eee7" />
              <circle cx="286" cy="260" r="174" fill="none" stroke="#b7c8bb" strokeDasharray="2 8" />
              <path className="portrait-shadow" d={PROFILE_PATH} />
              <path className="portrait-fill" d={PROFILE_PATH} />
              <g clipPath="url(#portrait-clip)" className="portrait-mesh">
                <path d="M166 168c60-27 145-33 233-13M161 211c72 14 163 17 254 3M177 306c65 17 148 18 237 5M211 380c63 14 128 15 196 6" />
                <path d="M235 78c-23 110-22 228 8 358M310 52c-4 126 7 258 26 380M372 78c28 101 37 210 29 327" />
              </g>
              <path className="portrait-contour" d={PROFILE_PATH} />
              <path className="portrait-ear" d="M242 225c-18-14-35-5-37 14-2 17 7 32 22 34 14 1 24-10 24-24 0-10-3-18-9-24Zm-15 4c-9 8-10 20-2 29m5-18c7 1 10 6 9 12" />
              <path className="portrait-detail" d="M176 202c8-6 18-7 27-3m-20 7c5 3 10 3 15 1m-39 29c4-3 9-3 14-1m-14 13c6-2 12-1 17 2m-16 7c5 3 11 4 17 2m-8 19c4 2 8 3 12 2" />
              <circle className="portrait-point" cx="179" cy="232" r="3.5" />
              <circle className="portrait-point" cx="158" cy="239" r="3.5" />
              <circle className="portrait-point" cx="184" cy="305" r="3.5" />
              <path className="scan-line" d="M118 218h302" />
            </svg>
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
            <div><h3>Fotoğraflarını ekle</h3><p>Ön görünümle birlikte sağ ve sol profil fotoğrafını yükle.</p></div>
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
              Ön görünüm, sağ profil ve sol profil gereklidir; 45° görünümler isteğe bağlıdır.
            </p>
          </div>
          <span className="required-note"><i /> Gerekli çekim açıları</span>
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

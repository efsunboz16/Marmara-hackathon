// Yükleme + ilerleme + kronometre (ARCHITECTURE F1, F2, F4). Sahip: Frontend (Üye3).
// TODO(Üye3): tarayıcıda MediaPipe poz rehberi, otomatik yuva atama, sürükle-bırak, canlı saat.
import { useEffect, useRef, useState } from 'react'
import { checkPhoto, createJob, pollJob, STAGES, USE_MOCK } from '../api'

const SLOTS = [
  { id: 'front', label: 'Ön', required: true },
  { id: 'right45', label: 'Sağ 45° (sağ yanağınız görünür)', required: true },
  { id: 'left45', label: 'Sol 45° (sol yanağınız görünür)', required: true },
  { id: 'right90', label: 'Sağ profil', required: false },
  { id: 'left90', label: 'Sol profil', required: false },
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
    <section className="upload">
      <h2>Fotoğrafları yükleyin</h2>
      <p className="hint">
        Telefonu göz hizasında tutun, nötr ifade, gözlük yok. Ön ve iki 45° fotoğraf zorunlu.
        {USE_MOCK && <strong> Mock mod: fotoğraf seçmeden “Oluştur”a basabilirsiniz.</strong>}
      </p>
      <div className="slots">
        {SLOTS.map((s) => (
          <label key={s.id} className={`slot ${files[s.id] ? 'filled' : ''}`}>
            <span className="slot-title">
              {s.label} {s.required ? '' : <em>(isteğe bağlı)</em>}
            </span>
            <input type="file" accept="image/jpeg,image/png,image/heic" disabled={!!job}
              onChange={(e) => e.target.files[0] && pick(s.id, e.target.files[0])} />
            {files[s.id] && <span className="ok">✓ seçildi</span>}
            {checks[s.id]?.warnings?.map((w) => (
              <span key={w.code} className={`warn ${w.severity}`}>{w.message}</span>
            ))}
          </label>
        ))}
        <label className={`slot ${video ? 'filled' : ''}`}>
          <span className="slot-title">Video <em>(isteğe bağlı, 3-5 sn baş çevirme)</em></span>
          <input type="file" accept="video/mp4,video/quicktime" disabled={!!job}
            onChange={(e) => setVideo(e.target.files[0] ?? null)} />
        </label>
      </div>

      <button className="primary" disabled={!canSubmit} onClick={submit}>
        {job ? 'Oluşturuluyor…' : '3B modeli oluştur'}
      </button>
      {error && <p className="error">{error}</p>}

      {job && (
        <div className="progress">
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
  )
}

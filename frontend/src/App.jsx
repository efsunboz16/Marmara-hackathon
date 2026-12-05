// Akış: Yükle → (kronometre) → Düzenle. Sahip: Frontend (Üye3).
import { useEffect, useState } from 'react'
import { deleteJob, getHealth, USE_MOCK } from './api'
import Editor from './pages/Editor'
import Upload from './pages/Upload'
import './App.css'

function App() {
  const [health, setHealth] = useState(null)
  const [done, setDone] = useState(null) // {job, elapsedS, photos}

  // "Yeni kişi": dokulu kafa yüz verisi; sunucudan hemen silinir (backend ayrıca en geç JOB_TTL_HOURS sonra siler).
  const newPerson = () => {
    const id = done?.job?.job_id
    if (id) deleteJob(id).catch(() => {}) // silinemese de süre dolunca backend siler
    setDone(null)
  }

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth({ status: 'down' }))
  }, [])

  return (
    <div className="app">
      <header className="site-header">
        <a className="brand-lockup" href="#welcome" aria-label="Pro Sicht ana sayfa">
          <span className="brand-mark" aria-hidden="true">P</span>
          <span className="brand-copy">
            <strong>PRO SICHT</strong>
            <small>Dijital estetik planlama</small>
          </span>
        </a>
        <div className="header-status">
          <span className="privacy-pill">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <rect x="4.25" y="8.5" width="11.5" height="8" rx="2" />
              <path d="M6.75 8.5V6a3.25 3.25 0 0 1 6.5 0v2.5" />
            </svg>
            Gizlilik önceliğimiz
          </span>
          <span
            className={`health ${health?.status === 'ok' && health.pipeline_mode !== 'mock' ? 'ok' : 'down'}`}
            title={health?.pipeline_mode === 'mock' ? 'ÖRNEK KAFA MODU: backend PIPELINE_MODE=real değil' : undefined}
          >
            <span className="health-dot" />
            {USE_MOCK ? 'Örnek önizleme' : health == null ? 'Bağlanıyor…' : health.status !== 'ok'
              ? 'Sistem çevrimdışı' : health.pipeline_mode === 'mock' ? 'ÖRNEK KAFA MODU'
                : `Sistem hazır${health.gpu ? ' · GPU' : ''}${health.pipeline_mode === 'real' ? ' · gerçek hat' : ''}`}
          </span>
        </div>
      </header>
      {done ? (
        <Editor job={done.job} elapsedS={done.elapsedS} photos={done.photos} onBack={newPerson} />
      ) : (
        <Upload onDone={(job, elapsedS, photos) => setDone({ job, elapsedS, photos })} />
      )}
    </div>
  )
}

export default App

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
    <div className={`app ${done ? 'app-editor' : ''}`}>
      <header className="site-header">
        <nav className="nav-group" aria-label="Sayfa bölümleri">
          {!done && (
            <>
              <a className="pill current" href="#upload">Yükle</a>
              <a className="pill" href="#adimlar">Nasıl çalışır</a>
              <a className="pill" href="#araclar">Araçlar</a>
            </>
          )}
        </nav>
        <a className="pill brand" href="#welcome" aria-label="Pro Sicht ana sayfa">
          <svg className="brand-mark" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 2.5c.3 2.2.2 3.6-.2 5 2.4 1.3 4.2 2.6 5.2 4.6l4.6 6.1c.4.6 0 1.3-.7 1.3H11.4c-.2 1.1.1 1.9-.6 2.9" />
            <path className="brand-plan" d="M6.9 7.6 16 18.1" />
          </svg>
          Pro Sicht
        </a>
        <div className="nav-group end">
          <span
            className={`pill health ${health?.status === 'ok' && health.pipeline_mode !== 'mock' ? 'ok' : 'down'}`}
            title={health?.pipeline_mode === 'mock' ? 'ÖRNEK KAFA MODU: backend PIPELINE_MODE=real değil' : undefined}
          >
            {USE_MOCK ? 'Örnek önizleme' : health == null ? 'Bağlanıyor…' : health.status !== 'ok'
              ? 'Sunucuya ulaşılamıyor' : health.pipeline_mode === 'mock' ? 'Örnek kafa modu'
                : `Hazır${health.gpu ? ', GPU açık' : ''}`}
          </span>
          {!done && <a className="pill outline" href="#rehber">Çekim rehberi</a>}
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

// Akış: Yükle → (kronometre) → Düzenle. Sahip: Frontend (Üye3).
import { useEffect, useState } from 'react'
import { getHealth, USE_MOCK } from './api'
import Editor from './pages/Editor'
import Upload from './pages/Upload'
import './App.css'

function App() {
  const [health, setHealth] = useState(null)
  const [done, setDone] = useState(null) // {job, elapsedS, photos}

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth({ status: 'down' }))
  }, [])

  return (
    <div className="app">
      <header>
        <h1>Pro Sicht · Burun simülasyonu</h1>
        <span className={`health ${health?.status === 'ok' && health.pipeline_mode !== 'mock' ? 'ok' : 'down'}`}>
          {USE_MOCK ? 'mock mod' : health == null ? 'bağlanıyor…' : health.status !== 'ok' ? 'sunucuya ulaşılamadı'
            : health.pipeline_mode === 'mock' ? 'ÖRNEK KAFA MODU: backend PIPELINE_MODE=real değil'
              : `sunucu hazır${health.gpu ? ' · GPU' : ''}${health.pipeline_mode === 'real' ? ' · gerçek hat' : ''}`}
        </span>
      </header>
      {done ? (
        <Editor job={done.job} elapsedS={done.elapsedS} photos={done.photos} onBack={() => setDone(null)} />
      ) : (
        <Upload onDone={(job, elapsedS, photos) => setDone({ job, elapsedS, photos })} />
      )}
    </div>
  )
}

export default App

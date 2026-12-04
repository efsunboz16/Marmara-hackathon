import { useEffect, useState } from 'react'
import { API_URL, getHealth } from './api'
import './App.css'

function App() {
  const [status, setStatus] = useState('kontrol ediliyor...')

  useEffect(() => {
    getHealth()
      .then((data) => setStatus(data.status === 'ok' ? '✅ bağlı' : '❌ beklenmeyen cevap'))
      .catch(() => setStatus('❌ bağlanamadı (backend çalışıyor mu?)'))
  }, [])

  return (
    <main className="app">
      <h1>Marmara Hackathon</h1>
      <p>Proje iskeleti. Konu belli olunca bu sayfa değiştirilecek.</p>
      <p className="status">
        Backend bağlantısı: <strong>{status}</strong>
      </p>
      <p className="hint">API adresi: {API_URL}</p>
    </main>
  )
}

export default App

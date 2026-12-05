# Marmara Bölgesi Yapay Zeka Hackathonu

> ⚠️ **Bu iskelet konu açıklanmadan ÖNCE hazırlandı. Kesin kullanılacağı anlamına gelmez.**
> Konu belli olunca `/mimari-kurulu` çalıştırın ve şunu karar verin:
> - Konu bir **web uygulaması / demo** istiyorsa (girdi → AI → sonuç ekranı) → bu iskeleti kullanın, üzerine ekleyin.
> - Konu **saf model yarışması** (veri seti + doğruluk skoru), **mobil uygulama**, **belirli bir platform** (bot vb.) ya da
>   daha hızlı bir yol (ör. sadece Streamlit) gerektiriyorsa → iskeleti kullanmayın; `backend/` ve `frontend/` silinebilir.
> - Veritabanı (Supabase vb.) iskelette **yok**; yalnızca konu veri saklamayı gerektirirse eklenecek.
>
> Karar verilince bu uyarıyı silin ve aşağıyı projeye göre güncelleyin.

İskelet: **FastAPI** backend + **React (Vite)** frontend. Frontend açılınca backend'in `/health` adresini çağırıp bağlantı durumunu gösterir.

## Gereksinimler
- Python 3.11+
- Node.js 20+

## Kurulum (ilk sefer)

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy env.example .env               # Mac/Linux: cp env.example .env  → sonra .env'i doldur
```

> PowerShell "running scripts is disabled" hatası verirse bir kez şunu çalıştırın:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### Frontend
```powershell
cd frontend
npm install
```
`frontend/.env` isteğe bağlı; backend `localhost:8000` dışında çalışıyorsa `env.example`'ı `.env` olarak kopyalayın.

## Çalıştırma (iki ayrı terminal)

| | Komut | Adres |
|---|---|---|
| Backend | `cd backend` → `.\.venv\Scripts\Activate.ps1` → `uvicorn main:app --reload` | http://localhost:8000 (API dokümanı: http://localhost:8000/docs) |
| Frontend | `cd frontend` → `npm run dev` | http://localhost:5173 |

Sayfada **"Backend bağlantısı: ✅ bağlı"** görüyorsanız kurulum tamam.

## Test
- Backend: `cd backend` → `pytest`
- Frontend: `npm run build` (derleme kontrolü) ve `npm run lint`

## Klasör yapısı
```
backend/
  main.py            FastAPI uygulaması (CORS ayarlı, /health)
  requirements.txt   Python bağımlılıkları
  env.example        .env şablonu (anahtar isimleri)
  tests/             pytest testleri
frontend/
  src/App.jsx        Ana sayfa
  src/api.js         Backend çağrıları (API adresi burada)
  env.example        frontend .env şablonu (isteğe bağlı)
```

## Kurallar (özet)
- Gizli anahtarlar yalnızca `.env` dosyasında; `.env` repoya gitmez.
- Frontend'e **asla** API anahtarı koymayın (`VITE_` değişkenleri tarayıcıda görünür). LLM çağrıları backend'den yapılır.
- Detaylı kurallar: [AGENTS.md](AGENTS.md)

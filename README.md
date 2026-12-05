# Marmara Bölgesi Yapay Zeka Hackathonu

Proje: fotoğraftan 3D burun simülasyonu (Pro Sicht). Mimari ve API sözleşmesi: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**FastAPI** backend + **React (Vite)** frontend. Veritabanı yok (yüz verisi internete çıkmaz).

## Gereksinimler
- Python 3.11+ (3.12 ile test edildi)
- Node.js 20+
- NVIDIA GPU ve CUDA 13 destekli güncel sürücü (RTX 5060 Laptop, sürücü 582.05 ile test edildi). `requirements.txt` torch'u PyTorch'un cu130 indeksinden kurar (~3 GB, ilk kurulum 15 dk'ya kadar sürebilir).

## Kurulum (ilk sefer)

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy env.example .env               # Mac/Linux: cp env.example .env  → sonra .env'i doldur
powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1
```

Model dosyaları `backend/models/` altına gider ve git'e girmez:
- `models/mediapipe/face_landmarker.task`: betik indirir.
- `models/flame/`: `flame2023_Open.pkl`, `FLAME_masks.pkl`, `mediapipe_landmark_embedding.npz`. Kayıt gerektirir, betik indirmez. [flame.is.tue.mpg.de](https://flame.is.tue.mpg.de) → Downloads'tan indirip zip içeriklerini bu klasöre koyun ya da takımdan elden alın. Hugging Face vb. resmi olmayan kopyaları kullanmayın.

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
  scripts/           download_models.ps1 (model indirme ve kontrol)
  models/            FLAME, MediaPipe ağırlıkları (git dışı)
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

# Efsun ilerleme notu

## Son güncelleme
2026-12-05 11:04

## Biten işler
- PR #1 (`chore/iskelet`, FastAPI + React/Vite iskeleti) incelendi ve doğrulandı: backend `pytest` 2/2 geçti, frontend `npm run build` ve `npm run lint` hatasız.
- `backend/requirements.txt` sürümleri sabitlendi (PR #2, merge edildi): fastapi 0.165.1, uvicorn 0.55.0, python-dotenv 1.2.4, anthropic 2.17.0, openai 3.65.0, pytest 9.2.0, httpx 0.29.0.
- Merge edilmiş `chore/iskelet` ve `fix/requirements-pin` branch'leri silindi; repoda yalnızca `main` var.

## Yarım kalan iş
- Yok. Hackathon konusu henüz açıklanmadı; iskelet hazır ve çalışıyor.

## Sıradaki 3 iş
1. Konu açıklanınca `/mimari-kurulu <konu>` çalıştır; iskeletin kullanılıp kullanılmayacağına karar ver (AGENTS.md "İskelet notu").
2. AGENTS.md'de "Proje", "Amaç" ve "API sözleşmesi" bölümlerini doldur (architect agent).
3. AI/model tarafı: hangi sağlayıcının (Anthropic / OpenAI) kullanılacağını seç, anahtarı `backend/.env`'e koy.

## Bilinen hatalar / garip davranışlar
- `pytest` çalışırken FastAPI/opentelemetry kaynaklı bir DeprecationWarning çıkıyor; zararsız.
- `pip install` ağ zaman aşımı / boş indirme yüzünden hash uyuşmazlığı verirse `--no-cache-dir --timeout 120` ile tekrar dene.
- Yalnızca doğrudan bağımlılıklar sabit; alt bağımlılıklar (pydantic, starlette vb.) serbest.

## Başkalarından beklenenler / başkalarına söylenecekler
- **Üye2 (Backend):** `backend/requirements.txt` sürümleri sabitlendi (PR #2). Yeni paket eklerken sürümüyle (`==`) yaz.
- **Herkes:** Çapraz inceleme kuralı: Claude'un yazdığı branch merge öncesi Codex ile incelenmeli (PR #1 ve #2 bu adım olmadan merge edildi).

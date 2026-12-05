# Proje: <henüz belli değil>

## Amaç
<henüz belli değil — 1-2 cümle: ne yapıyoruz, demo'da ne gösterilecek>

## Teknoloji
- Backend: FastAPI (Python)
- Frontend: React + Vite
- DB: Şimdilik yok. Konu veri saklamayı gerektirirse Supabase (hesap hazır tutulacak).

## İskelet notu (konu açıklanınca değerlendir, sonra bu bölümü sil)
`backend/` ve `frontend/` konu açıklanmadan ÖNCE hazırlanmış boş, çalışan bir iskelettir. Kesin kullanılacağı anlamına GELMEZ.
- Mimari tasarlanırken (mimari kurulu dahil) iskelet bir seçenek olarak değerlendirilir, zorunlu kabul edilmez.
- Konu web demosu (girdi → AI → sonuç ekranı) istiyorsa iskeletin üzerine kurulur.
- Saf model yarışması, mobil uygulama, belirli bir platform veya daha hızlı bir yol (ör. Streamlit) gerekiyorsa iskelet kullanılmaz ve silinebilir.

## Klasör yapısı
- `backend/`: FastAPI. `main.py` (CORS ayarlı, `/health`), `requirements.txt`, `env.example`, `tests/`
- `frontend/`: React + Vite. `src/App.jsx` (ana sayfa), `src/api.js` (tüm backend çağrıları, API adresi)
- Kurulum ve çalıştırma adımları: `README.md`

## Kurallar
- Hackathon: basit, çalışan, demo'su güçlü çözüm > mükemmel mimari.
- Bir dosyayı değiştirmeden önce oku.
- Gizli anahtarlar sadece .env'de; asla koda gömme.
- Kütüphane kullanırken güncel API için context7 aracını kullan.
- Yeni bir bağımlılık eklediğinde requirements.txt / package.json'a da yaz.
- Commit mesajları: feat: / fix: / docs: / refactor:

## Komutlar
- Backend çalıştır: `.\.venv\Scripts\Activate.ps1` sonra `uvicorn main:app --reload` (backend klasöründe; port 8000)
- Frontend çalıştır: `npm run dev` (frontend klasöründe; port 5173)
- Test: `pytest` (backend), `npm run build` ve `npm run lint` (frontend; henüz test framework'ü yok)
- `.env` şablonları `env.example` adındadır (noktasız; `.claude/settings.json` `.env.*` dosyalarını engellediği için).

## Ekip / sahiplik
- Efsun: AI / model
- Üye2: Backend
- Üye3: Frontend
- Üye4: Entegrasyon + sunum

## API sözleşmesi
<architect agent tarafından doldurulacak>

## Öğrenilen dersler
<AI aracı aynı hatayı iki kez yaparsa kural buraya eklenir>

## Hackathon ritmi
- Uzun bir oturuma başlamadan önce: `devir yukle` skill'i
- Molaya/uykuya giderken veya bağlam dolunca: `devir kaydet` skill'i → bağlamı temizle
- Takvim: başlangıç 5 Aralık 13:30, bitiş/teslim 6 Aralık 13:30 (24 saat).
- 6 Aralık saat 07:30'dan sonra yeni özellik yok; sadece hata düzeltme ve cila.
- Son 6 saat (07:30–13:30): sunum hazırlığı (Claude'da pitch-coach ajanı) → `demo-kontrol` skill'i → prova.
- API sözleşmesi değişirse: AGENTS.md'yi güncelle ve `docs/progress/` notuna "Başkalarına söylenecekler" olarak yaz.

## Çoklu AI ajan çalışma kuralları
Bu repoda hem Claude Code hem Codex kullanılıyor. İkisi de bu dosyayı okur.
- Proje kuralları, API sözleşmesi ve ekip bilgisi YALNIZCA bu dosyada tutulur. Değişiklik gerekiyorsa burayı güncelle.
- Dosya sahipliği: Her kişi yalnızca kendi modül klasöründe değişiklik yapar (bkz. "Ekip / sahiplik"). Başkasının klasöründe değişiklik gerekiyorsa kod yazma; `docs/progress/<isim>.md` içinde "Başkalarına söylenecekler" bölümüne not düş.
- İlerleme notları: Uzun bir oturuma başlamadan önce `docs/progress/` klasörünü ve `docs/ARCHITECTURE.md` dosyasını oku. Oturum sonunda kendi notunu güncelle.
- Gizli bilgiler: `.env` dosyalarını okuma, yazdırma veya commit'leme. `git push --force` ve `git reset --hard` kullanma.
- Çapraz inceleme: Bir branch main'e merge edilmeden önce, onu yazan araçtan FARKLI olan AI aracıyla incelenir (Claude'un yazdığını Codex, Codex'in yazdığını Claude inceler).
- Skill'ler iki yerde tutulur: `.claude/skills/` (Claude) ve `.agents/skills/` (Codex). Birini değiştirirsen diğerini de güncelle.

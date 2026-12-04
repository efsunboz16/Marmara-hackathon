# Proje: <henüz belli değil>

## Amaç
<henüz belli değil — 1-2 cümle: ne yapıyoruz, demo'da ne gösterilecek>

## Teknoloji
- Backend: FastAPI (Python)
- Frontend: React + Vite
- DB: Supabase

## Klasör yapısı
<proje başladıkça güncellenecek>

## Kurallar
- Hackathon: basit, çalışan, demo'su güçlü çözüm > mükemmel mimari.
- Bir dosyayı değiştirmeden önce oku.
- Gizli anahtarlar sadece .env'de; asla koda gömme.
- Kütüphane kullanırken güncel API için context7 aracını kullan.
- Yeni bir bağımlılık eklediğinde requirements.txt / package.json'a da yaz.
- Commit mesajları: feat: / fix: / docs: / refactor:

## Komutlar
- Backend çalıştır: `uvicorn main:app --reload` (backend klasöründe)
- Frontend çalıştır: `npm run dev` (frontend klasöründe)
- Test: `pytest` (backend), `npm test` (frontend)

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
- Saat 18'den sonra yeni özellik yok; sadece hata düzeltme ve cila.
- Son 6 saat: sunum hazırlığı (Claude'da pitch-coach ajanı) → `demo-kontrol` skill'i → prova.
- API sözleşmesi değişirse: AGENTS.md'yi güncelle ve `docs/progress/` notuna "Başkalarına söylenecekler" olarak yaz.

## Çoklu AI ajan çalışma kuralları
Bu repoda hem Claude Code hem Codex kullanılıyor. İkisi de bu dosyayı okur.
- Proje kuralları, API sözleşmesi ve ekip bilgisi YALNIZCA bu dosyada tutulur. Değişiklik gerekiyorsa burayı güncelle.
- Dosya sahipliği: Her kişi yalnızca kendi modül klasöründe değişiklik yapar (bkz. "Ekip / sahiplik"). Başkasının klasöründe değişiklik gerekiyorsa kod yazma; `docs/progress/<isim>.md` içinde "Başkalarına söylenecekler" bölümüne not düş.
- İlerleme notları: Uzun bir oturuma başlamadan önce `docs/progress/` klasörünü ve `docs/ARCHITECTURE.md` dosyasını oku. Oturum sonunda kendi notunu güncelle.
- Gizli bilgiler: `.env` dosyalarını okuma, yazdırma veya commit'leme. `git push --force` ve `git reset --hard` kullanma.
- Çapraz inceleme: Bir branch main'e merge edilmeden önce, onu yazan araçtan FARKLI olan AI aracıyla incelenir (Claude'un yazdığını Codex, Codex'in yazdığını Claude inceler).
- Skill'ler iki yerde tutulur: `.claude/skills/` (Claude) ve `.agents/skills/` (Codex). Birini değiştirirsen diğerini de güncelle.

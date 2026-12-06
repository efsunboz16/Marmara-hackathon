# Proje: Fotoğraftan 3D Burun Simülasyonu (Pro Sicht, Marmara Hackathonu)

## Amaç
Telefonla çekilmiş 3 fotoğraftan (ön, sağ ~45°, sol ~45°; isteğe bağlı profil ve video) yerel GPU'da ~30 sn içinde kişiye benzeyen, dokulu bir 3D kafa (FLAME 2023 Open + kişiye özgü burun) üretiyoruz; burnu 12 araçla mm/derece cinsinden değiştirip 6 standart görünümde öncesi/sonrası (yan yana + perde) gösteriyor, düzenlenmemiş GLB + değişiklik JSON'u dışa aktarıyoruz. Demo: yükle → kronometre → dokulu kafa → araçlar → karşılaştırma → teslim paketi. Mimari kararın tamamı: `docs/ARCHITECTURE.md`.

## Teknoloji
- Backend: FastAPI (Python)
- Frontend: React + Vite
- DB: Yok. Supabase kullanılmaz (yüz verisi internete çıkamaz). Tam yığın: `docs/ARCHITECTURE.md` §5.2.

## İskelet notu
Karar (5 Aralık, mimari hakemi): `backend/` (FastAPI) ve `frontend/` (React + Vite) iskeleti **kullanılıyor**. Ürün web demosu. Ürün içinde LLM yok; `anthropic` ve `openai` bağımlılıkları kaldırılabilir. Supabase kullanılmaz (yüz verisi internete çıkamaz).

## Klasör yapısı
Ayrıntı ve sahiplik: `docs/ARCHITECTURE.md` §13.1.
- `backend/`: FastAPI. `main.py` (rotalar), `jobs.py` (iş kuyruğu), `quality.py` (fotoğraf uyarıları), `video.py`, `david.py`, `texture/`, `export/` → Üye2
- `backend/pipeline/`: FLAME fit, profil hizalama, burun inceltme, ölçek, `meta.json`/`report.json`; `pipeline/assets/tool_regions.json` → Efsun
- `backend/models/` (FLAME, DAViD, MediaPipe ağırlıkları) ve `backend/data/` (yüklemeler, çıktılar; kişisel veri) git'e girmez
- `frontend/src/`: `api.js` (tüm backend çağrıları, `VITE_USE_MOCK`), `pages/Upload.jsx`, `App.jsx` → Üye2; `pages/Editor.jsx`, `viewer/` → Üye4 (`viewer/overlay.js` → Efsun); `tools/` (noseTools, measure, history + Vitest), `features/` (fark haritası, pafta, dışa aktarma) → Üye4
- `shared/mock/`: gerçek yüz içermeyen mock GLB ve JSON'lar (herkes bunlarla bağımsız başlar)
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
- Test: `pytest` (backend), `npm test` (Vitest), `npm run build` ve `npm run lint` (frontend)
- Backend'siz frontend: `frontend/.env` içine `VITE_USE_MOCK=1`. Gerçek AI hattı: `PIPELINE_MODE=real` (varsayılan `mock`).
- Mock kafa üret: `backend\.venv\Scripts\python.exe shared\mock\make_mock.py`
- `.env` şablonları `env.example` adındadır (noktasız; `.claude/settings.json` `.env.*` dosyalarını engellediği için).

## Ekip / sahiplik
Görev dağılımı, saat saat işler ve "bitti" ölçütleri: `docs/GOREVLER.md`.
- Efsun: AI / model (`backend/pipeline/`, `shared/mock/` üreticisi)
- Muharrem (Üye2): Backend + demo makinesi
- Ramazan (Üye3): AI kotası bitti (5 Aralık); test, prova, sunum desteği. Frontend işleri dağıtıldı: `api.js` + `pages/Upload.jsx` → Muharrem, `pages/Editor.jsx` + `viewer/` → Talha, `viewer/overlay.js` → Efsun (`docs/GOREVLER.md` §6)
- Talha (Üye4): Araçlar + entegrasyon + sunum (`tools/`, `features/`, README)

## API sözleşmesi
Tam sözleşme, JSON örnekleri ve şemalar: `docs/ARCHITECTURE.md` §12. Değişiklik önce oraya ve `shared/mock/` dosyalarına yazılır.
- Birimler: GLB metre; tüm JSON'lar mm ve derece. Kafa çerçevesi: +X kişinin solu, +Y yukarı, +Z ileri (Frankfort). `right45`/`right90` = kişinin **sağ** tarafı görünür.
- `GET /health` → `{status, gpu, models_loaded, version, pipeline_mode, headpose}` (`headpose`: WHENet kurulu mu; açısız yüklemede yüzsüz fotoğrafların pozu için)
- `POST /api/check-photo` (multipart `file`; isteğe bağlı `slot`: `front`, `right45`, `left45`, `right90`, `left90`) → `{slot, ok, face_found, kind: face|silhouette, detected_slot: front|right45|left45|right90|left90|top|bottom|back|null, yaw_deg, pitch_deg, roll_deg, blur, brightness, face_ratio, neutral, warnings[{code, severity, message}]}`. `slot` yoksa açıyı sunucu bulur (işin yuva atamasıyla aynı eşikler) ve fotoğraf engellenmez; varsa ön/45° yuvada yüz yoksa `block`.
- `POST /api/jobs` (multipart: açısız `photos` (tekrarlı, 1-24; açıyı sunucu bulur, `backend/views.py`) ve/veya yuvalar `front`, `right45`, `left45`, `right90`, `left90`; `photos` ve `video` yoksa `front`/`right45`/`left45` zorunlu; isteğe bağlı `video`, `known_ipd_mm`, `subject_label`) → 202 `{job_id, status, created_at}`. Hiçbir fotoğrafta yüz yoksa iş `NO_FACE` (`field: "photos"`) ile biter. `video` (`backend/video.py`): fotoğrafların kapsamadığı yuvalar videodan doldurulur (tam set varsa video çözülmez, `VIDEO_UNUSED`); yalnız video gelirse her 15° yaw dilimine bir kare (`VIDEO_FRAMES`, `views_used[].file` = `"video 2.8 sn"`); videoda yüz yoksa ve fotoğraf da yoksa `NO_FACE` (`field: "video"`).
- `GET /api/jobs/{id}` (500 ms yoklama) → `{job_id, status: queued|running|done|error, stage, progress, level: refined|flame|fallback, timings{..., total_s}, warnings[], slots_used, views_used[{name, file, kind: face|silhouette, yaw_deg, pitch_deg, side, slot, used, reason}], result{glb_url, meta_url, report_url, preview_glb_url}, error}`. `run_pipeline` girdisinde atanan yuvalar (ipucu) + `inputs["photos"]: list[Path]` (yuvaya atanmayan fotoğraflar; hiçbiri iki kez girmez). İş bitince `views_used[].view/used` hattın sonucundan.
- `GET /api/jobs/{id}/model.glb` (düzenlenmemiş, gömülü doku), `/meta.json` (landmark'lar, `glb_to_topo`, ayna çiftleri, 12 aracın köşe/ağırlık/yön/pivot/probe tanımı, görünümler, girdi kameraları, ölçümler), `/report.json` (benzerlik karnesi), `/model_obj.zip`
- `POST /api/jobs/{id}/export` (`{changes, pafta_pdf_base64}`) → `{zip_url, files[]}`; `GET /api/jobs/{id}/export.zip`
- `DELETE /api/jobs/{id}` → `{deleted: true}`
- Hata gövdesi: `{"error": {"code", "message", "field"}}`. Kodlar: `NO_FACE`, `MISSING_FILE`, `BAD_REQUEST`, `BAD_FILE_TYPE`, `FILE_TOO_LARGE`, `JOB_NOT_FOUND`, `JOB_NOT_READY`, `PIPELINE_FAILED`, `BUSY`.
- Dışa aktarılan `changes.json`: `schema: "prosicht.changes/1"`, `model{file, sha256, job_id, level}`, `final[{tool, label, value, unit, range, measured}]`, `history[{seq, tool, from, to, t}]`, `measurements{before, after}`.
- Python iç sözleşmesi (Efsun ↔ Üye2): `run_pipeline(inputs, out_dir, options, on_stage, david, bake_texture) -> {level, glb, meta, report, timings, warnings}`.
- JS iç sözleşmesi (`tools/` ↔ `Editor.jsx`/`viewer/`, ikisi de Üye4): `applyTools(basePositions, meta, values)`, `measureProbe(positions, meta, toolId)`, `scatterToGlb(...)`, `measurements(positions, meta)`.

## Öğrenilen dersler
<AI aracı aynı hatayı iki kez yaparsa kural buraya eklenir>
- Windows yolunu (`C:\...\fits\talha`) Python ya da JS string'ine yazarken ham string (`r"..."`) kullan ya da `/` ile yaz. Normal string'de `\f`, `\t`, `\n` kontrol karakterine dönüşür ve yol sessizce bozulur (iki kez oldu: `docs/progress/talha.md`). Yazdıktan sonra `grep` ile kontrol et.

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

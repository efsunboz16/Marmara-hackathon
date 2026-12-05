# Görev dağılımı: 4 kişi paralel (5 Aralık 13:30 → 6 Aralık 13:30)

Kaynak: `docs/ARCHITECTURE.md`. Mimari kararlar orada; bu belge yalnızca **kim, neyi, hangi sırayla** yapacağını söyler.
Roller onaylı (5 Aralık): Efsun AI, Muharrem backend, Talha araçlar + entegrasyon + sunum.
**Değişiklik (5 Aralık ~23:15, jüri güncellemesi):** Hız artık belirleyici değil; fotoğraflar her açıdan (arka, üst, alt, rastgele) gelebilir. Yeni görevler **§9**'da; önce onlar.
**Değişiklik (5 Aralık ~17:45):** Ramazan'ın AI aracı kotası bitti; frontend işleri Muharrem, Talha ve Efsun'a dağıtıldı (§6). Ramazan AI gerektirmeyen işlere geçti (§6.4).

## 0. Neden aynı anda çalışabiliyoruz

İskelet (`feat/iskelet`) uçtan uca **çalışıyor**. Gerçek model yokken bile `fotoğraf yükle → iş → model → 12 araç → karşılaştırma → teslim` akışı mock verilerle dönüyor. Her kişi kendi parçasının mock'unu gerçeğiyle değiştirir. Başkasını beklemez.

| Sınır | Sözleşme | Mock hâli (şu an çalışan) |
|---|---|---|
| Efsun → Muharrem | `run_pipeline(inputs, out_dir, options, on_stage, david, bake_texture) -> dict` (§13.3) | `PIPELINE_MODE=mock`: `shared/mock` dosyalarını aşama aşama kopyalar |
| Muharrem (backend) → Muharrem (`api.js`) | HTTP API (§12) | `VITE_USE_MOCK=1`: `api.js` iş durumlarını taklit eder |
| Efsun → Talha | `meta.json` şeması (§12.5) | `shared/mock/mock_meta.json`: 12 araç, gerçek köşe/ağırlık |
| Talha (`tools/`) → Talha (`Editor.jsx`) | `applyTools`, `measureProbe`, `scatterToGlb`, `measurements` (§12.9) | Hazır, 107 Vitest testi geçiyor |
| Talha (`viewer/`) → Talha (`features/`), Efsun (`overlay.js`) | `viewer.setPositions / setView / renderView` | Hazır (`viewer/Viewer.js`) |

**Altın kural:** Sözleşme değişecekse önce `shared/mock/` ve `ARCHITECTURE.md §12`, sonra kod. Değişikliği `docs/progress/<isim>.md` → "Başkalarına söylenecekler" bölümüne yazın.

## 1. Çalıştırma (herkes)

```powershell
# Backend (backend klasöründe)
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest                                   # 7 test
uvicorn main:app --reload --host 127.0.0.1   # http://127.0.0.1:8000/docs

# Frontend (frontend klasöründe)
npm install
npm test                                 # 41 test (noseTools, measure, history)
npm run dev                              # http://localhost:5173
# Backend'siz: frontend/.env içine VITE_USE_MOCK=1

# Mock kafayı yeniden üret (shared/mock değişirse)
backend\.venv\Scripts\python.exe shared\mock\make_mock.py
```

## 1.1 Nereden başlanır (kişi başına okunacak ve yazılacak dosyalar)

Herkes önce: bu belgede kendi bölümü + §0 tablosu, `AGENTS.md`, `ARCHITECTURE.md` §12-13. Sonra `git pull` ve `git switch -c feat/<alan>-<iş>`.

| Kişi | Önce oku | Yaz | Bağımsız deneme |
|---|---|---|---|
| **Efsun** | `backend/pipeline/run.py` (sözleşme; gerçek hat `NotImplementedError` satırına), `shared/mock/make_mock.py` (`make_tools` = araç bölgesi üreticisinin taslağı), `shared/mock/mock_meta.json` (hedef çıktı), ARCH §5.3, §8.11, §12.5, §12.8 | `backend/pipeline/` altında `flame.py`, `landmarks.py`, `fit.py`, `tools.py`, `profile.py`, `nose_refine.py`, `scale.py`, `report.py` | `python -m pipeline.run --front a.jpg --right45 b.jpg --left45 c.jpg --out out/ --mode real`; çıkan `meta.json` ile Talha'nın Vitest testleri de geçmeli |
| **Muharrem** | `backend/main.py`, `backend/jobs.py` (iki `TODO(Üye2)`: level 0 düşüşü, GLB geri okuma), `backend/quality.py`, `backend/errors.py`, `backend/tests/test_api.py`, ARCH §8.4, §12, §13.3 | `backend/fallback.py` (level 0), `video.py`, `david.py`, `texture/`, `export/`, `scripts/`, `tests/` | `uvicorn main:app --reload --host 127.0.0.1` → `http://127.0.0.1:8000/docs`; `PIPELINE_MODE=real` şu an hata verdiği için level 0 düşüşü hemen denenebilir |
| **Ramazan** | §6.4 | Kod yazmaz | Tarayıcıda elle test, demo provası, fotoğraf çekimi |
| *Frontend (dağıtıldı)* | `frontend/src/api.js`, `pages/Upload.jsx` → Muharrem; `pages/Editor.jsx`, `viewer/Viewer.js`, `viewer/cameras.js`, `App.css` → Talha; `viewer/overlay.js` → Efsun | §6 tablosu | `frontend/.env` içine `VITE_USE_MOCK=1`, sonra `npm run dev` |
| **Talha** | `frontend/src/tools/noseTools.js`, `tools/noseTools.test.js`, `tools/measure.js`, `tools/history.js`, `features/exportPackage.js`, ARCH §6, §12.7, §12.9 | `features/diffmap.js`, `features/pafta.js`, ölçüm çizgileri, `README.md`, sunum | `npm test` (saf fonksiyonlar); görmek için `VITE_USE_MOCK=1 npm run dev` |

## 2. Dal ve birleştirme düzeni

- Her kişi kendi dalında çalışır: `feat/ai-*` (Efsun), `feat/backend-*` (Muharrem), `feat/tools-*` (Talha). Frontend işi için de kişi kendi önekini kullanır (ör. `feat/backend-upload`, `feat/tools-editor`, `feat/ai-overlay`). Ramazan dal açmaz.
- Main'e birleştirme yalnızca **kontrol noktalarından 30 dk önce** yapılır: K1 17:30, K2 21:30, K3 01:30, K4 04:30. Ara birleştirme yalnızca bir kişiyi bloke eden düzeltmeler içindir.
- PR'ı yazan araçtan farklı araç inceler (Claude ↔ Codex; AGENTS.md).
- Herkes yalnızca kendi klasörüne yazar (§3'teki tablo). Başkasının dosyasında değişiklik gerekiyorsa not düşün.

## 3. Sahiplik

| Kişi | Rol | Yazdığı yerler |
|---|---|---|
| **Efsun** | AI / model | `backend/pipeline/**`, `shared/mock/make_mock.py`, `mock_meta.json`, `mock_head.glb` |
| **Muharrem** | Backend + demo makinesi | `backend/main.py`, `jobs.py`, `quality.py`, `errors.py`, `video.py`, `david.py`, `texture/`, `export/`, `scripts/`, `tests/`, `requirements.txt` |
| **Muharrem** (+frontend) | Yükleme akışı + gerçek backend bağlantısı | `frontend/src/api.js`, `pages/Upload.jsx`, `App.jsx` |
| **Talha** (+frontend) | Düzenleme ekranı + görüntüleyici | `frontend/src/pages/Editor.jsx`, `viewer/Viewer.js`, `viewer/cameras.js`, `App.css`, `index.css`, `package.json` |
| **Efsun** (+frontend) | Örtüşme modu | `frontend/src/viewer/overlay.js` (yeni) |
| **Ramazan** | Test, prova, sunum desteği (kod yok) | — |
| **Talha** | Araçlar + entegrasyon + sunum | `frontend/src/tools/`, `frontend/src/features/`, `shared/mock/mock_report.json`, `mock_changes.json`, `README.md`, sunum |

---

## 4. Efsun: AI hattı (`backend/pipeline/`)

**Başlangıç noktası:** `pipeline/run.py` içinde `run_pipeline` var. Mock dalı çalışıyor; gerçek dal `NotImplementedError` fırlatıyor. API'siz deneme:
`python -m pipeline.run --front a.jpg --right45 b.jpg --left45 c.jpg --out out/ --mode real`

| Saat | İş | Bitti sayılır |
|---|---|---|
| →14:30 (K0) | FLAME 2023 Open'ı torch'ta yükle (`pipeline/flame.py`). Mock kafayı istersen FLAME ortalama kafayla değiştir (aynı şema). | `flame.forward(shape, expr, pose)` 5023 köşe döndürüyor |
| →15:30 | MediaPipe 478 → FLAME eşlemesi (`pipeline/landmarks.py`; lisans kontrolü, gerekirse kendi eşlemen) | 3 fotoğrafta 2B nokta + FLAME köşe eşleşmesi |
| →16:30 | `tool_regions.json` üretici (`pipeline/tools.py`): anchor + jeodezik Wendland ağırlıklar, 6 temel araç. `make_mock.py` içindeki `make_tools` hazır taslak. | Talha'nın Vitest testleri FLAME meta'sıyla da geçiyor |
| →18:00 (K1) | Çok görünümlü fit v0 (yalnız noktalar, solvePnPRansac pozu, burun ağırlığı 0) | Gerçek fotoğraftan FLAME mesh |
| →22:00 (K2) | Tam perspektif + EXIF odak + iris ölçeği + Frankfort çerçevesi; `meta.json` yazıcı; level 1 uçtan uca (Muharrem ile) | `PIPELINE_MODE=real` ile API'den dokulu kafa geliyor |
| →02:00 (K3) | Profil siluet hizalama (DAViD maskesi); video kareleri | `report.json` siluet IoU dolu |
| →05:00 (K4) | Burun inceltme + kabul testi; `report.json` (saklı profil hatası); ablasyon | Kabul/bayrak kararı yazılı |
| →07:30 (K5) | Parametreleri dondur | — |

Teslim ettiği: gerçek `meta.json` (şema §12.5, `glb_to_topo` dahil), `report.json`, `level` alanı.

## 5. Muharrem: Backend + demo makinesi

**Başlangıç noktası:** §12'deki tüm uç noktalar çalışıyor (`main.py`), tek işçili kuyruk (`jobs.py`), içerik imzasıyla dosya doğrulama (`quality.py`), 7 pytest testi.

| Saat | İş | Bitti sayılır |
|---|---|---|
| →14:30 (K0) | Demo makinesinde `pip install -r requirements.txt`; DAViD ONNX gerçek çıkarım testi; MediaPipe ±45/±90 tespit oranı | Sonuçlar `docs/progress/muharrem.md`'de |
| →16:30 | **Level 0 hattı** (`fallback.py`): MediaPipe kanonik ağı + ön foto dokusu → GLB + meta. `jobs.py` içindeki `TODO(Üye2)` noktasına bağla. | `run_pipeline` istisna atınca iş yine GLB ile bitiyor |
| →17:30 | `check-photo`: MediaPipe yaw/pitch/roll, yuva tespiti, blur, yüz oranı (§8.4 tablosu) | Yanlış yuvaya konan foto uyarı veriyor |
| →18:00 (K1) | **Yürüyen iskelet:** gerçek foto → level 0 GLB → tarayıcıda dönüyor | Tarayıcıda gerçek kişi (Ramazan elle doğrular) |
| →22:00 (K2) | Doku pişirme v1 (`texture/`: görünürlük + ağırlıklı ortalama, xatlas UV); GLB yazıcı + geri okuma/`glb_to_topo` testi (`export/`) | Level 1 dokulu |
| →02:00 (K3) | `david.infer`; video kare seçimi (`video.py`); çok bantlı harmanlama; aşama zaman sınırları + level düşüşü; HEIC | Level düşüş testleri pytest'te |
| →05:00 (K4) | Süre profili (<60 sn, hedef 30 sn); ısınma; `scripts/purge_data.ps1` | Kronometre ölçümü yazılı |

Not: `requirements.txt` içindeki `anthropic`/`openai` kaldırıldı. `download_models.ps1` FLAME masks/embedding dosyalarını isteğe bağlı saymalı (şu an yoksa çıkış 1).

## 6. Frontend işleri (Ramazan'dan devredildi)

Mantık: her iş, ona en yakın veriyi üreten kişiye gitti. Muharrem API'yi ve `check-photo` uyarılarını yazıyor → yükleme akışı onda. Talha'nın araçları düzenleme ekranında yaşıyor → görüntüleyici ve düzen onda. Örtüşme modu Efsun'un `input_cameras` çıktısını kullanıyor ve `pipeline/devviz.py` ile aynı hesap → Efsun'da.
**Kesilenler:** mobil düzen (F19) ve tarayıcıda MediaPipe poz rehberi. Yerine `check-photo`'nun yaw uyarısı yeter.

**Başlangıç noktası:** `VITE_USE_MOCK=1 npm run dev` → yükleme, ilerleme + kronometre, görüntüleyici (6 görünüm, tek/yan yana/perde), araç paneli, ölçüm tablosu çalışıyor. **Tarayıcıda henüz kimse görsel kontrol yapmadı**: ilk açan Ramazan olsun (§6.4).

### 6.1 Muharrem: yükleme akışı + backend bağlantısı (`api.js`, `pages/Upload.jsx`, `App.jsx`)

| Saat | İş | Bitti sayılır |
|---|---|---|
| →18:00 (K1) | `VITE_USE_MOCK=0` ile kendi backend'ine bağla; `PIPELINE_MODE=real` ile Efsun'un hattını API'den dene | Gerçek foto → GLB tarayıcıda |
| →22:00 (K2) | Foto önizlemesi (küçük resim), `check-photo` uyarılarını yuvanın altında göster, hata/boş durum metinleri | Yanlış yuva/karanlık foto uyarısı görünüyor |
| →02:00 (K3) | Sürükle-bırak (birden çok dosyayı tek seferde bırakınca yaw'dan otomatik yuva atama); demo sürümü: `npm run build` → FastAPI aynı adresten sunuyor | Tek tıkla demo başlıyor |

### 6.2 Talha: düzenleme ekranı + görüntüleyici (`pages/Editor.jsx`, `viewer/`, stiller)

Talha'nın kendi işlerinden (§7) fark haritası ve pafta zaten görüntüleyiciye bağlı; ikisini birlikte yürütmek daha az çakışma demek.

| Saat | İş | Bitti sayılır |
|---|---|---|
| →18:00 (K1) | Gerçek meta ile Editor'ü aç; araç seçince görünüm geçişi, kaydırıcı köşeleri oynatıyor | 1 araç gerçek kafada çalışıyor |
| →22:00 (K2) | Görüntüleyici cilası: ışık, ten rengi, perde tutamacı (sürüklenebilir dikey çizgi), "Öncesi/Sonrası" etiketleri | 6 görünüm + perde akıcı |
| →05:00 (K4) | Düzen ve tipografi (jüri ekranında okunaklı, büyük kontroller); kamera geçiş animasyonu (Should) | — |

### 6.3 Efsun: örtüşme modu (`viewer/overlay.js`)

| Saat | İş | Bitti sayılır |
|---|---|---|
| →02:00 (K3) | Fotoğraf tarayıcı belleğinden (sunucudan indirilmez); `meta.input_cameras` (kafa çerçevesinde R, t mm; OpenCV kuralı) ile three.js kamerası; model fotoğrafın üstünde yarı saydam | Model 3 fotoğrafta yüze oturuyor (devviz ile aynı görüntü) |

### 6.4 Ramazan: AI gerektirmeyen işler

| Saat | İş |
|---|---|
| Hemen | Tarayıcıda elle test: `VITE_USE_MOCK=1 npm run dev`, akışı baştan sona dene; bozuk görünen her şeyi ekran görüntüsüyle `docs/progress/ramazan.md`'ye yaz (kod düzeltmesi ilgili kişiye) |
| K2 sonrası | Gerçek hatla test: 4 kişinin fotoğrafları + farklı ışık/açıdan yeni çekimler (zor durum seti: gözlük izi, sakal, karanlık) |
| 05:00→ | Talha ile slayt ve demo senaryosu, test üretimi provası, ekran kaydı; jüri soru listesi |

Not: `api.js` dışındaki hiçbir dosya `fetch` çağırmaz. Görüntüleyici API'si (`setPositions`, `setView`, `renderView`) değişirse Efsun ve Talha birbirine haber verir.

## 7. Talha: Araçlar, ölçüm, teslim paketi, sunum

**Başlangıç noktası:** `tools/noseTools.js` (translate/rotate/symmetrize), `measure.js`, `history.js`, `features/exportPackage.js` ve 41 test hazır.

| Saat | İş | Bitti sayılır |
|---|---|---|
| →14:30 (K0) | Geliştirme seti çekimi (4 kişi: 3 foto + 2 profil + video, **repo dışı**); cetvel ölçümleri; rol onayı | Set Efsun'da |
| →16:30 | 12 aracın yön/ağırlık/aralıklarını klinik açıdan gözden geçir; ters üçgen/kendi içine geçme kontrolü (uç değerlerde) | Uç değer testleri Vitest'te |
| →18:00 (K1) | `measure.js`: ölçüm tanımlarını literatürle doğrula; profil görünümünde ölçüm çizgileri (görüntüleyici artık sende, §6.2) | Ölçümler sağ profilde çiziliyor |
| →22:00 (K2) | `changes.json` §12.7'ye tam uyum (geri alma kayıtları, `measured`); gerçek meta ile testler | Teslim zip'i açılıyor, JSON doğru |
| →02:00 (K3) | `features/diffmap.js` (fark haritası, köşe rengi + lejant); `features/pafta.js` (jsPDF, 6 görünüm × öncesi/sonrası, `viewer.renderView`) | Zip'te pafta PDF var |
| →05:00 (K4) | Benzerlik karnesi paneli (`report.json`); oran tabanlı gölgeleme (Should); README lisans tablosu | — |
| 05:00→ | Slaytlar (pitch-coach), demo senaryosu, test üretimi provası, demo kaydı | K6 provası < 3 dk/kişi |

## 8. Ortak kontrol noktaları

| Kod | Saat | Herkesin göstereceği |
|---|---|---|
| K0 | 14:30 | Roller onaylı; herkes iskeleti kendi makinesinde çalıştırdı; GPU testleri yazılı |
| K1 | 18:00 | Gerçek foto → level 0 GLB → görüntüleyici → 1 araç köşeleri oynatıyor |
| K2 | 22:00 | Level 1 (FLAME + doku); 6 temel araç; 6 görünüm; yan yana + perde; GLB + changes.json indirme; süre ölçüldü |
| K3 | 02:00 | Tüm Must özellikler; level düşüşleri test edildi |
| K4 | 05:00 | Burun inceltme kararı; < 60 sn; 12 araç; fark haritası; pafta |
| K5 | 07:30 | **Özellik dondurma** |
| K6 | 10:30 | Tam prova (3 kişi, ekran kaydı) |
| K7 | 12:30 | Kod dondurma, `git tag` |

Ayrıntılı saat saat plan: `ARCHITECTURE.md §14.2`. Kesme kriterleri: `§14.3`.

## 9. Jüri güncellemesi (5 Aralık ~23:15): rastgele açılar, çok fotoğraf, en gerçekçi model

**Yeni kural:** Hız belirleyici değil. Fotoğraflar her açıdan gelebilir: ön, yan, arka, üst, alt. Test verisinde açılar
rastgele olabilir. Hedef, gerçeğe en yakın kafa.
**Ne değişiyor:** Model eğitmiyoruz. Hat her kişi için FLAME'i fotoğraflara oturtuyor (optimizasyon). Yeni hat
1. kaç fotoğraf gelirse hepsini alacak,
2. her birinin açısını kendisi bulacak,
3. hepsini birlikte kullanacak.

Daha uzun ve daha doğru fit artık serbest.
**Başlamadan:** herkes güncel main'i çeker (`git checkout main; git pull`), kendi dalını main'den açar.

| # | Görev | Kim | Öncelik | Bitti ölçütü |
|---|---|---|---|---|
| 1 | **API'de N fotoğraf:** `POST /api/jobs` `photos` alanını alır (tekrarlı, 1-24 dosya, açı bilinmiyor). Eski yuvalar çalışmaya devam eder. Taslak sözleşme §9.1. | Muharrem (sözleşme Efsun ile) | P0 | `photos` ile iş açılıyor; eski 3 yuva testi geçiyor |
| 2 | **Açı tespiti (check-photo):** yüz görünüyorsa yaw/pitch/roll; görünmüyorsa (arka/üst) `face_found: false`, `kind: "silhouette"`. | Muharrem | P0 | Arka fotoğraf `NO_FACE` hatası vermiyor, `silhouette` dönüyor |
| 3 | **Her açıda kamera pozu:** yüz görünen fotoğrafta yüz noktalarıyla; görünmeyende kişi siluetini modele hizalayarak poz araması (`profile.py`'deki ±90° aramasının her açıya genellenmesi). | **Efsun** | P0 | Bilinen açılı sentetik görünümlerde poz hatası < 5°; gerçek 5 fotoğraf karışık sırada verilince eski yuvaları buluyor |
| 4 | **N görünümlü fit:** yüz noktası olan bütün görünümler + bütün siluetler birlikte, daha uzun optimizasyon. Burun inceltme ve saç kabuğu da bütün görünümleri kullanır. | **Efsun** | P0 | Saklı görünüm hatası 5 fotoğraflı hattan kötü değil; fotoğraf eklendikçe düşüyor |
| 5 | **Tüm kafa inceltme:** burun inceltmenin bütün kafaya (arka, üst, çene siluetleri) genişletilmesi, kabul testiyle. | **Efsun** | P1 | Saklı görünüm siluet IoU artıyor, ters üçgen 0 |
| 6 | **Doku N görünümden:** her açıda görünürlük ve açı ağırlıklı karışım; arka/üst fotoğraf saç dokusunu gerçek veriyle doldurur. | Muharrem | P0 | Arka fotoğraf gelince kafa arkası tahmin değil fotoğraf |
| 7 | **Yükleme ekranı:** çoklu dosya + sürükle-bırak, her fotoğrafta bulunan açı etiketi, "kapsama yeterli mi" göstergesi (ön/yan/arka/üst). | Muharrem | P0 | 15 fotoğraf tek seferde yükleniyor, açılar etikette |
| 8 | **Video:** karelerden farklı açıları otomatik seçmek (N görünüm gelince neredeyse bedava). | Muharrem | P2 | Videodan ≥ 8 farklı açı seçiliyor |
| 9 | **Doğruluk ölçümü (gerçeğe en yakın kanıtı):** her görünüm sırayla dışarıda bırakılır, model kurulur, o görünümde siluet IoU ve yüz noktası hatası ölçülür. `report.json`'da görünüm başına. | **Efsun** | P0 | `python -m pipeline.heldout` N görünümde çalışıyor; tablo `efsun-sayilar.md`'de |
| 10 | **Sağlamlık testi:** rastgele açı alt kümeleri (önsüz, yalnız arka + yan, 2 fotoğraf, ters çevrilmiş, bulanık). Hat çökmüyor, uygun level'a düşüyor. Sentetik testlerde rastgele kameralar. | Ramazan (Efsun destek) | P0 | 20 rastgele alt küme, 0 çökme, sonuç tablosu `ramazan.md`'de |
| 11 | **Yeni veri seti (İLK İŞ):** 4 kişiden çok açılı çekim, protokol §9.2. Olmadan 3-5, 9, 10 ölçülemez. | Ramazan + herkes (kendi fotoğrafını) | **P0** | 4 kişi × 15+ fotoğraf Efsun'un makinesinde (repo DIŞI) |
| 12 | **Editör:** örtüşme modu bütün giriş kameralarını listeler; görünümlere isteğe bağlı arka/üst; karnede görünüm başına hata. | Talha | P1 | 15 fotoğraflı işte her fotoğrafla örtüşme |
| 13 | **Sunum:** "rastgele açıya dayanıklı + saklı görünümle doğrulanmış" anlatısı, ablasyon tablosu. | Talha + Ramazan | P1 | Slaytta N fotoğraf → hata eğrisi |

**Sıra:** 11 ve 1 hemen; her şey onlara bağlı. Sonra paralel: Efsun 3 → 4 → 9 → 5, Muharrem 1 → 2 → 7 → 6, Ramazan 11 → 10, Talha 12 → 13.
**Eski açık işler sürüyor:** Muharrem: `model_obj.zip` 404, 12 araç incelemesi, gözler, ense ve çene altı. Talha: gölgeleme, kaynak doğrulama. Ramazan: gerçek hat provası.
**Dondurma:** K5 (07:30) saati takımca yeniden konuşulacak. O ana kadar P0'lar biter, P1'ler yetişirse girer.

### 9.1 Taslak sözleşme (kesinleşince AGENTS.md + ARCHITECTURE §12 + `shared/mock`)
- `POST /api/jobs`: multipart `photos` (aynı alan adı tekrarlanır, 1-24 dosya). Eski `front`/`right45`/`left45`/`right90`/`left90` da kabul edilir; ikisi birlikte gelirse hepsi kullanılır, yuva adı açı ipucu olur. En az bir fotoğrafta yüz bulunmalı (yoksa `NO_FACE`).
- `POST /api/check-photo`: `slot` isteğe bağlı. Yanıta `face_found: bool`, `kind: "face" | "silhouette"` eklenir; `detected_slot` en yakın adlandırılmış açı (`front`, `right45`, …, `back`, `top`, `bottom`) olur.
- `run_pipeline(inputs, ...)`: `inputs["photos"]: list[Path]` (sırasız, açısız); eski yuva anahtarları ipucu olarak kalır. Görünüm adları `p00`, `p01`, …; eski yuvadan gelenler kendi adını korur.
- İş durumu ve `meta.json`: `views_used: [{name, file, yaw_deg, pitch_deg, kind, used, reason}]`. `meta.input_cameras` bütün kullanılan görünümleri içerir; örtüşme modu bunu kullanır.
- `report.json`: `heldout: [{view, file, sil_iou, lmk_err_px, ...}]` + `heldout_summary` (görev 9; kesin biçim ARCHITECTURE §12.8, seçenekle açılır).

### 9.2 Çekim protokolü (görev 11)
- **Kişi:** her kişi 15+ fotoğraf, telefon dikey, 1-1,5 m, yüz ifadesi nötr, gözlük yok (ayrı bir sette gözlüklü 3 fotoğraf).
- **Aynı oturum:** aynı ışık, saç aynı.
- **Açılar (kişinin etrafında dönerek):**
  - ön, sağ/sol 20°, 45°, 70°, 90°;
  - sağ/sol 135° (arka çapraz), arka;
  - üst: başın üstünden ~45° aşağı bakarak, önden ve arkadan;
  - alt: çene altından ~30° yukarı bakarak;
  - 3 rastgele açı.
- **Video:** 1 tur, yavaş, isteğe bağlı.
- **Dosya adı:** `<kişi>_<yaklaşık açı>.jpeg` (ör. `talha_arka.jpeg`, `talha_ust_on.jpeg`). Açı yalnız değerlendirme için; hat kullanmaz.
- **Gizlilik:** fotoğraflar yalnız Efsun'un makinesine, USB ya da yerel ağ ile gelir. Repo'ya, sohbete, buluta girmez (yüz verisi kuralı).


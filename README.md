# Fotoğraftan 3D Burun Simülasyonu (Pro Sicht, Marmara Bölgesi Yapay Zeka Hackathonu)

Telefonla çekilmiş 3 fotoğraftan (ön, sağ ~45°, sol ~45°; isteğe bağlı ±90° profiller) kişiye özgü, **dokulu** bir 3D kafa üretir. Burnu 12 araçla **mm/derece** cinsinden düzenler, öncesi/sonrası karşılaştırır ve teslim paketi indirir.

- **Akış:** fotoğraf yükleme → poz/kalite kontrolü → FLAME kafa şablonunu çok görünümlü fotoğraflara oturtma → profil siluetine hizalama → burun inceltme → iris çapıyla mm ölçeği → fotoğraflardan doku → GLB.
- **Düzenleme ekranı:**
  - 6 standart görünüm, tek / yan yana / perde karşılaştırması.
  - 12 burun aracı (değer geometriden ölçülür, uç değerde yüzey katlanırsa durur).
  - Ölçüm çizgileri, fark haritası, fotoğrafla örtüşme, benzerlik karnesi.
- **Teslim paketi:** düzenlenmemiş GLB + `changes.json` + PDF pafta.

Ayrıntılı mimari, API sözleşmesi ve kararlar: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Görev dağılımı: [docs/GOREVLER.md](docs/GOREVLER.md).

**FastAPI** backend + **React (Vite) + three.js** frontend. Veritabanı yok; yüz verisi internete çıkmaz (aşağıda "Kişisel veri").

## Gereksinimler
- Python 3.11+ (3.12 ile test edildi)
- Node.js 20+
- NVIDIA GPU ve CUDA 13 destekli güncel sürücü (RTX 5060 Laptop, sürücü 582.05 ile test edildi). `requirements.txt` torch'u PyTorch'un cu130 indeksinden kurar (~3 GB, ilk kurulum 15 dk'ya kadar sürebilir).
  - Not: FLAME hattı varsayılan olarak **CPU'da** çalışır; bu küçük problemde GPU daha yavaş ölçüldü. GPU için `FLAME_DEVICE=cuda`.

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
- **`models/mediapipe/`:** `face_landmarker.task`, `canonical_face_model.obj`, `selfie_segmenter.tflite`. Betik indirir.
- **`models/flame/`:** `flame2023_Open.pkl`, `mediapipe_landmark_embedding.npz` ve `FLAME_masks.pkl` (üçü de gerekli).
  - **`FLAME_masks.pkl` (FLAME Vertex Masks) eksikse hat çalışır ama doku ve saç sessizce düşer:** düz ten rengi, kel kafa; uyarılar `TEXTURE_FAILED`, `HAIR_FAILED`. Doku yüz çekirdeği, saç kabuğu ve siluet pozu bu maskeleri kullanır.
  - Kayıt gerektirir, betik indirmez: [flame.is.tue.mpg.de](https://flame.is.tue.mpg.de) → Downloads'tan indirip zip içeriklerini bu klasöre koyun ya da takımdan elden alın.
  - Hugging Face vb. resmi olmayan kopyaları kullanmayın.
- **`models/whenet/whenet.tflite`** (5 MB, betik indirir): yüzü görünmeyen fotoğraflarda baş pozu. Kaynak: [nxp/whenet-imx](https://huggingface.co/nxp/whenet-imx/resolve/main/assets/quantized_tflite_model/whenet.tflite).
  - **Toplu (etiketsiz) yüklemede fiilen gerekli.** Yoksa hat çalışır ama 90° profil fotoğrafları "profil" değil "siluet" sayılır: profil hizalaması ve burun profili ölçümü yapılmaz, açı yanlış bulunabilir (Talha'nın sol profili −126°). Uyarı çıkmaz. Etiketli yüklemede (ön, sağ 45, …) gerekmez.
- **`models/face_parsing/model.onnx`** (isteğe bağlı, ~340 MB, betik indirir): dokuda kulak piksellerini bulan yüz ayrıştırıcı. Kaynak: [jonathandinu/face-parsing](https://huggingface.co/jonathandinu/face-parsing). Yoksa hat çalışır; kulak çevresinde hayalet kulak izi kalabilir. **Ticari olmayan lisans** (aşağıda).
- **Doku için `xatlas` paketi şart** (`requirements.txt` içinde). Eksikse doku sessizce düz renge düşer (`TEXTURE_FAILED` uyarısı). Kontrol: `python -c "import xatlas"`.

> PowerShell "running scripts is disabled" hatası verirse bir kez şunu çalıştırın:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### Frontend
```powershell
cd frontend
npm install
```
`frontend/.env` isteğe bağlı; backend `localhost:8000` dışında çalışıyorsa `env.example`'ı `.env` olarak kopyalayın.

## Çalıştırma

> ⚠️ **Gerçek hat için `PIPELINE_MODE=real` şart.** Varsayılan `mock`: backend fotoğraflara bakmaz, örnek kafa döndürür. Test üretiminde unutulursa Kişi 1'in modeli çıkmamış sayılır.

### Geliştirme (iki ayrı terminal)

| | Komut | Adres |
|---|---|---|
| Backend | `cd backend` → `.\.venv\Scripts\Activate.ps1` → `$env:PIPELINE_MODE="real"; uvicorn main:app --host 127.0.0.1` | http://127.0.0.1:8000 (API dokümanı: /docs) |
| Frontend | `cd frontend` → `npm run dev` | http://localhost:5173 |

- **Backend'siz arayüz denemesi:** `frontend/.env` içine `VITE_USE_MOCK=1`, sonra `npm run dev`. Örnek kafa (`shared/mock`) açılır.
- **Demo sürümü (tek adres):** `cd frontend` → `npm run build`. `frontend/dist` varsa backend arayüzü aynı adresten (`/`) sunar, CORS gerekmez.
- Gerçek hatta açılışta ısınma (FLAME, MediaPipe, segmenter yüklenir) ilk işi ~5 sn kısaltır. Sunucuyu test üretiminden önce açık tutun.

## Test
- **Backend:** `cd backend` → `pytest`.
- **Frontend:** `cd frontend`.
  - `npm test`: araç, ölçüm, `changes.json`, fark haritası, pafta ve karne testleri; mock ve FLAME ortalama kafada.
  - `npm run lint`, `npm run build`.
- **Gerçek kafalarda** (kişisel veri, repo dışı): `TEST_FITS_DIR=<klasör> npm test`. Klasördeki her alt klasör (`meta.json` + `model.glb`) ayrı test kafası olur.
- **Araç keskinliği raporu:** `npm run keskinlik` (gerçek kafalar için `TEST_FITS_DIR` ile). Her aracın uç değerde yüzeyi ne kadar kırdığını yazar; hedef ≤ 12°.

## Donanım (brief: sunumda beyan edilir)

| | |
|---|---|
| Demo / test üretimi makinesi | Muharrem'in dizüstü bilgisayarı: NVIDIA GeForce RTX 5060 Laptop GPU 8 GB (sürücü 582.05), 32 GB RAM (31 GB kullanılabilir) |
| İşlemci, işletim sistemi | AMD Ryzen 9 8940HX, Windows 11 Pro |
| Hattın çalıştığı birim | CPU (FLAME fit, profil, burun inceltme), doku pişirme CPU. GPU'da fit denendi ve daha yavaş çıktı: 9 fotoğrafta CPU 73 sn, GPU 105 sn (küçük problem, GPU ek yükü baskın; 6 Aralık) |
| Ölçülen süre (yüklemeden düzenlenebilir modele) | **Test günü (6 Aralık, gizli set, ekran kaydından): Kişi 1 35,9 sn, Kişi 3 71,3 sn.** Kişi 2 53,4 sn: ekip üyesinin verisi (8 fotoğraf + video), gizli set değil. Geliştirmede, açık sunucuda API üzerinden (6 Aralık 11:30): 3 fotoğraf ~28 sn, 5 fotoğraf ~41 sn, 9 fotoğraf ~76 sn. En uzun adım doku pişirme: 5 fotoğrafta ~24 sn, 9 fotoğrafta ~33 sn (yüz ayrıştırmalı kulak dokusundan beri; 5 Aralık'ta 12,5-13 sn idi). Sunucu işleri sırayla yapar: aynı anda başka iş çalışıyorsa bekleyen iş süreye eklenir. |

## Kısa mimari

```
Tarayıcı (React + three.js)                         Backend (FastAPI, tek işçili kuyruk)
 Yükleme + kalite uyarıları  ── foto (multipart) ──▶  check-photo (MediaPipe yaw/pitch/blur)
                                                      jobs: quality → fit → profile → nose_refine
                                                            → scale → texture → export
 Düzenleme: 12 araç, ölçüm,   ◀── GLB + meta.json ──  model.glb (düzenlenmemiş, doku gömülü)
 fark haritası, örtüşme, karne     + report.json     meta.json (araç bölgeleri, kameralar, ölçek)
 Teslim: changes.json + pafta ──▶ export.zip          hata olursa level 0 yedeği (MediaPipe ağı)
```

- **Hat (`backend/pipeline/`):**
  - MediaPipe yüz noktaları ve poz.
  - FLAME 2023 Open şablonunun çok görünümlü perspektif fit'i.
  - ±90° fotoğraflarda kişi maskesiyle profil siluet hizalama.
  - FLAME uzayı dışında burun inceltme; kabul testiyle, reddedilirse inceltmesiz kafa.
  - İris çapıyla (11,7 mm) metrik ölçek ve Frankfort hizası.
- **Doku (`backend/texture/bake.py`):** xatlas UV atlası, görünürlük ve açı ağırlıklı çok görünümlü izdüşüm, pozlama eşitleme, görünmeyen yerlerde harmonik dolgu.
- **Burun araçları (`frontend/src/tools/noseTools.js`):**
  - Sabit topolojide jeodezik ağırlıklı deformasyon (öteleme, döndürme, simetrileme).
  - Her aracın geometriden ölçülen bir probe'u var: "X mm uygula → X mm ölç" birim testli.
  - Uç değerde ters üçgen oluşursa son geçerli değerde durur.
- **Yedek (level 0, `backend/fallback.py`):** ana hat hata verirse yalnız ön fotoğraftan MediaPipe kanonik yüz ağı ve doku; iş yine GLB ile biter.

## Modeller ve lisanslar

Ürünün kullanım hakkı Pro Sicht'e ait olduğundan çekirdek yığında **ticari kullanıma kapalı (NC) parça yoktur**. Kullanılan her model ve veri dosyası:

| Model / veri | Hattaki görevi | Lisans | Ticari kullanım |
|---|---|---|---|
| **FLAME 2023 Open** (MPI-IS) | Kafa şablonu, şekil uzayı | CC-BY-4.0 | ✅ Evet, atıfla (aşağıda) |
| MediaPipe Face Landmarker (`face_landmarker.task`) | 478 yüz noktası, poz, iris | Apache-2.0 | ✅ Evet |
| MediaPipe kanonik yüz modeli (`canonical_face_model.obj`) | Level 0 yedek ağı | Apache-2.0 | ✅ Evet |
| MediaPipe Selfie Segmenter (`selfie_segmenter.tflite`) | Profil fotoğrafında kişi maskesi; doku maskesi | Apache-2.0 | ✅ Evet |
| WHENet baş pozu (`whenet.tflite`, NXP int8 dönüşümü) | Yüzü görünmeyen fotoğrafların (arka, üst) kaba açısı: siluet pozu aramasına başlangıç | Model BSD-3-Clause (Zhou & Gregson 2020, Huawei); NXP dönüşümü MIT | ⚠️ Kod/ağırlık lisansı evet; eğitim verisi araştırma amaçlı (aşağıda) |
| ⚠️ **Yüz ayrıştırma** (`jonathandinu/face-parsing`, SegFormer-B5, CelebAMask-HQ ile eğitilmiş; ONNX) | Dokuda kulak piksellerini bulur; fotoğraftaki kulak kafa derisine basılmaz (isteğe bağlı) | **Yalnız ticari olmayan araştırma ve eğitim** (model kartı; SegFormer kodu ve CelebAMask-HQ koşullarıyla uyumlu) | ❌ **Hayır** (aşağıda) |
| ⚠️ **MediaPipe→FLAME nokta eşlemesi** (`mediapipe_landmark_embedding.npz`, FLAME sitesi) | MediaPipe noktalarının FLAME yüzeyine eşlenmesi (fit) | **Dosyada lisans belirtilmemiş** | ⚠️ **Belirsiz** |
| **Karşılama yüz görseli** (`frontend/public/images/digital-face-preview.png`) | 3B yüz önizlemesi | Kullanıcı tarafından sağlanan ek; özgün kaynağı/lisansı belirtilmemiş | ⚠️ Kullanım izni doğrulanmalı |

- **⚠️ Belirsiz lisans:** `mediapipe_landmark_embedding.npz` FLAME sitesinden indiriliyor ama sayfasında ya da dosyada lisans metni yok (ARCHITECTURE §10, §19).
  - Geliştirmede kullanılıyor ve burada işaretleniyor.
  - Ticari kullanım için yazılı izin alınmalı ya da kendi eşlememizle değiştirilmeli (B planı, ARCHITECTURE §9).
- **WHENet eğitim verisi:** model 300W-LP ve CMU Panoptic ile eğitilmiş; NXP model sayfası 300W-LP'yi "yalnız ticari olmayan araştırma" verisi diye belirtiyor ([nxp/whenet-imx](https://huggingface.co/nxp/whenet-imx), [WHENet](https://github.com/Ascend-Research/HeadPoseEstimation-WHENet)).
  - Ağırlıkların lisansı (BSD-3-Clause / MIT) ticari kullanıma izin veriyor; eğitim verisinin koşulunun ağırlıklara geçip geçmediği ticari kullanımdan önce hukuken netleştirilmeli.
  - Model yoksa hat düşmez ama etiketsiz yüklemede profil hizalaması kaybolur (yukarıda, `models/whenet/`).
- **⚠️ Yüz ayrıştırma (ticari değil):** model kartı kullanımı "ticari olmayan araştırma ve eğitim amaçlı" diye sınırlıyor ([jonathandinu/face-parsing](https://huggingface.co/jonathandinu/face-parsing)). Hackathon demosu bu kapsamda; brief ticari olmayanların burada işaretlenmesini istiyor.
  - Bileşen isteğe bağlı: model dosyası yoksa doku eski kulak arkası dolgusuyla üretilir, çekirdek hat aynen çalışır (ARCHITECTURE §10).
  - Ticari kullanımda kaldırılmalı ya da ticari lisanslı bir ayrıştırıcıyla değiştirilmeli.
- **FLAME atfı:** T. Li, T. Bolkart, M. J. Black, H. Li, J. Romero. "Learning a model of facial shape and expression from 4D scans." ACM Transactions on Graphics (SIGGRAPH Asia), 2017. Model: https://flame.is.tue.mpg.de. Repodaki örnek kafa (`shared/mock/flame_mean_*`) FLAME ortalamasından türetilmiştir; ayrıntı [shared/mock/FLAME_ATTRIBUTION.md](shared/mock/FLAME_ATTRIBUTION.md).
- **Doku fotoğraflardan gelir;** FLAME doku uzayı (BFM tabanlı, NC) kullanılmaz.

**Değerlendirilip kullanılmayanlar** (çoğu NC lisans yüzünden; ARCHITECTURE §10):
- FLAME doku uzayı (NC)
- Pixel3DMM (CC-BY-NC)
- MICA (MPI, NC)
- InsightFace `buffalo_l` ağırlıkları (NC)
- nvdiffrast (NVIDIA, ticari değil)
- VGGT orijinal ağırlıkları (NC)
- metrical-tracker gömme dosyası (NC)
- DAViD (MIT; planlandı, hatta henüz bağlı değil)

### Yazılım kütüphaneleri

Sürüm ve lisanslar kurulu paketlerin kendi kayıtlarından (`pip` metadata, `node_modules/*/package.json`) alınmıştır.

| Kütüphane | Sürüm | Lisans |
|---|---|---|
| PyTorch | 2.14.1+cu130 | BSD tarzı; paket kaydı: Apache-2.0 / BSD-2 / BSD-3 / MIT bileşimi |
| NumPy | 2.5.5 | BSD-3-Clause (+ 0BSD, MIT, Zlib, CC0 bileşenleri) |
| SciPy | 1.18.1 | BSD |
| MediaPipe (Python) | 1.3.0 | Apache-2.0 |
| OpenCV (contrib) | 5.1.0.95 | Apache-2.0 |
| trimesh | 5.2.2 | MIT |
| xatlas | 0.0.11 | MIT |
| onnxruntime-gpu | 1.32.0 | MIT |
| ai-edge-litert (LiteRT; WHENet çalıştırıcısı) | 2.4.1 (`requirements.txt`) | Apache-2.0 |
| FastAPI | 0.165.1 | MIT |
| Uvicorn | 0.55.0 | BSD-3-Clause |
| python-multipart | 0.0.34 | Apache-2.0 |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| Pillow | 13.0.0 | MIT-CMU |
| three.js | 0.187.0 | MIT |
| React, React DOM | 19.3.1 | MIT |
| jsPDF | 4.2.1 | MIT |
| Vite, Vitest, @vitejs/plugin-react, oxlint (geliştirme) | 8.4 / 5.1 / 6.3 / 1.96 | MIT |

## Kişisel veri

Brief gereği yüz fotoğrafları yalnız bu etkinlik içindir; paylaşılmaz, internete yüklenmez ve etkinlik sonunda silinir.

- **Fotoğraflar:**
  - Sunucuda yalnız iş süresince `backend/data/uploads/<iş>` klasöründe durur; iş bitince silinir (`jobs.py`).
  - Tarayıcıda örtüşme modu için bellekte tutulur; sunucuya ayrıca gönderilmez.
- **Üretilen modeller** (dokulu kafa da yüz verisidir): `backend/data/outputs/<iş>` klasöründe durur ve şu durumlarda silinir:
  - Arayüzde "Yeni kişi"ye basınca (`DELETE /api/jobs/{id}`).
  - İş bittikten en geç 6 saat sonra (`JOB_TTL_HOURS`; `0` = süresiz).
  - Backend her açıldığında önceki çalışmadan kalan iş klasörleri silinir (`PURGE_ON_START=0` ile kapatılır, elle inceleme için).
  - Etkinlik sonunda: backend'i durdurup `backend` klasöründe `powershell -ExecutionPolicy Bypass -File scripts\purge_data.ps1` (yüklemeler, kafalar, teslim paketleri; modeller ve kod kalır).
  - **Demo için:** önceden hazırlanmış iş, backend'in son açılışından sonra ve 6 saat içinde üretilmeli ya da `.env`'de `JOB_TTL_HOURS=0`.
- **Git:**
  - `.gitignore`, `*.jpg`, `*.png`, `*.heic`, `*.mp4`, `*.mov`, `*.glb` (örnek kafalar hariç), `data/` ve `backend/outputs/` dosyalarını dışlar.
  - Gerçek kişi modeli ve fotoğrafı repoya girmez; geliştirme seti repo dışında tutulur.
- **Bulut servisi ve veritabanı yok.** Ücretli/kapalı 3D üretim API'si kullanılmaz (brief kuralı).

## Klasör yapısı
```
backend/
  main.py            FastAPI uygulaması (uç noktalar §12, demo sürümünde arayüzü de sunar)
  jobs.py            Tek işçili iş kuyruğu, level 0'a düşüş, çıktı doğrulama
  quality.py         check-photo: poz, bulanıklık, ışık, yuva tespiti
  fallback.py        Level 0 yedek hattı
  pipeline/          FLAME fit, profil, burun inceltme, ölçek, araç bölgeleri (Efsun)
  texture/           Doku pişirme (Muharrem)
  scripts/           download_models.ps1, tool_sharpness.py
  models/            FLAME, MediaPipe ağırlıkları (git dışı)
  tests/             pytest testleri
frontend/
  src/api.js         Tüm backend çağrıları (mock modu dahil)
  src/pages/         Upload.jsx (yükleme), Editor.jsx (düzenleme)
  src/viewer/        Viewer.js (three.js), cameras.js (6 görünüm), overlay.js (fotoğrafla örtüşme)
  src/tools/         noseTools.js (12 araç), measure.js (ölçümler), history.js (geri al)
  src/features/      exportPackage.js (changes.json), pafta.js, diffmap.js, measureOverlay.js, scorecard.js
  scripts/           keskinlik.mjs (araç keskinliği raporu)
shared/mock/         Örnek kafalar (sentetik + FLAME ortalaması; kişisel veri yok)
docs/                ARCHITECTURE.md, GOREVLER.md, progress/ (kişi başı ilerleme notları)
```

## Kurallar (özet)
- Gizli anahtarlar yalnızca `.env` dosyasında; `.env` repoya gitmez.
- Frontend'e **asla** gizli anahtar koymayın (`VITE_` değişkenleri tarayıcıda görünür).
- Detaylı kurallar: [AGENTS.md](AGENTS.md)

# Efsun ilerleme notu

## Son güncelleme
2026-12-05 21:16, main `4c773c5` (PR #43 birleşti)

## Biten işler
- Demo makinesi (RTX 5050 Laptop, 8 GB) kuruldu: torch 2.14.1+cu130 CUDA ✓, onnxruntime-gpu 1.32 (CUDA + TensorRT) ✓, mediapipe 1.3.0 ✓. MediaPipe `face_landmarker.task` indirildi.
- FLAME 2023 Open yüklendi: 5023 köşe, 300 şekil + 100 ifade, LBS GPU'da çalışıyor (`pipeline/flame.py`, chumpy gerektirmez).
- `pipeline/landmarks.py`: EXIF döndürme + 35 mm odak (GPS okunmaz), MediaPipe 478 nokta, yaw/pitch/roll, iris çapı, burun/kontur ağırlıkları, MediaPipe→FLAME (105 nokta) okuyucu.
- `pipeline/fit.py`: çok görünümlü perspektif fit (burun dışı çıpalarla RANSAC PnP → yalnız poz, burun 0 → poz + şekil, burun ×3; Huber). Sentetik test: ön yüz hatası 4,7 → 0,36 mm, izdüşüm ~1,2 px.
- `pipeline/tools.py`: 12 araç bölgesi (jeodezik Dijkstra + Wendland, seyrek ağda yarıçap kendini büyütüyor) + landmark bulucu (dış profil içbükeyliği). Mock üreticisi artık bunu kullanıyor (tek kaynak); 41 Vitest testi geçiyor.
- `pipeline/assets/landmarks.json`: FLAME şablon landmark'ları + Frankfort (tragion, orbitale), çizimle doğrulandı. FLAME çerçevesi Frankfort'a zaten çok yakın.
- `pipeline/scale.py` (iris 11,7 mm + Frankfort), `pipeline/output.py` (GLB geri okuma testi + meta + report), `pipeline/real.py` (gerçek hat: `PIPELINE_MODE=real`).

- **Profil siluet hizalama (K3, dal `feat/ai-profil`):** `pipeline/profile.py`. ±90° fotoğrafta kişi maskesi (MediaPipe selfie segmenter; DAViD gelince onunla değişir) → yüzün en öndeki kenarı (piksel altı) ↔ modelin orta hat profili (`assets/profile_chain.json`, 52 köşe, alın → çene). Başlangıç: 3 burun ucu adayı × 9 baş eğikliği toplu poz araması; sonra şekil + tüm kameralar nokta + siluet kaybıyla birlikte. Ağırlık: burun 1, dudak 0,6, alın/çene 0,25 (saç ve sakal). Kabul testi: 45°/ön nokta hatası ×1,25'ten fazla kötüleşirse ya da siluet hatası > 3 mm ise eski fit kalır.
  - Geliştirme seti (4 kişi, 8 profil): 8/8 kabul, profil hatası 0,53–0,74 mm, bantta IoU 0,99. Profil kameraları `input_cameras`'a giriyor (örtüşme 90°'de de çalışır). Süre kişi başı ~9–11 sn (profil ~6 sn).
  - **Saklı profil testi** (`python -m pipeline.heldout`): fit'te hiç kullanılmayan profilde siluet hatası profilsiz 1,67 mm → öteki profille 0,95 mm (−%43, 8/8 iyileşme). Profil hizalaması genelliyor; fotoğrafa uydurma değil.

- **Burun inceltme (K4, dal `feat/ai-burun-inceltme`):** `pipeline/nose_refine.py`. FLAME fit'inin üstüne yalnız burun bölgesinde (7,5 mm jeodezik, ~120 köşe) serbest ofset; kameralar sabit. Kayıplar: profil siluet + burun noktaları + Laplacian + simetri + ters üçgen. Kabul testi işte her seferinde; reddedilirse inceltmesiz kafa (level `flame`) birebir geri gelir (doğrulandı). Süre ~2,5 sn; toplam 13-16 sn.
  - **Saklı profil (K4 kararı):** burun penceresi (nasion-subnasale) hatası profil hizalamalı fit'te 0,60 mm → inceltmeyle 0,52 mm (−%13); 4/4 kişi, 8/8 yön iyileşti. Bayrak açık (`NOSE_REFINE_DEFAULT = True`).
  - **Sunum ablasyonu** (saklı profil, burun penceresi / tüm zincir, mm): profilsiz 0,71 / 1,67 → + profil 0,60 / 0,95 → + burun inceltme 0,52 / 0,93.
  - Denenip bırakılanlar: bölge 22 mm (0,53 mm, 3/4); Laplacian 0,5 (2 kişide araç uçlarında 1-2 ters üçgen) → 5,0'da 0.
  - Dürüst not: kazanç mutlak olarak küçük (~0,1 mm); FLAME + profil zaten yarım mm'nin altında. DAViD normalleri gelince (c) kaybı eklenebilir.

- **Araç keskinliği + kanat oluğu (dal `feat/ai-arac-yumusak`, Talha + Muharrem istekleri):**
  - Kök hata: `tools.edge_graph` her iç kenarı iki kez ekliyordu, jeodezik uzaklıklar 2× çıkıyordu (bütün araç bölgeleri tasarlananın yarısıydı). Düzeltildi. Burun inceltme bölgesi birebir aynı kalsın diye yarıçap 15 → 7,5 mm.
  - Bölgeler en büyük yer değiştirmenin ~5-8 katı (Muharrem'in ilkesi); tip_projection ve radix plato (çekirdek + düşüş), eğrilik düzeltme plato 9 + 14 mm.
  - `npm run keskinlik` en kötü değer 40-77° → 12-21°; gerçek kafalarda ters üçgen 0, inceltme 4/4 kabul. Hâlâ hedef üstü (≤ 12°): nasal_length +5, supratip_break +2, tip_projection ±4 (15-18°), dorsal_hump −4 (Muharrem'in şeridi, 14°).
  - **Kanat oluğu:** `alar_crease_l/r` artık alar-fasiyal oluğun en derin noktası (içbükeylikle bulunuyor; FLAME v1604/2740). Eski nokta kanadın en yan dış yüzeyiydi, `alar_lateral_l/r` adıyla meta'da duruyor. Goode oranı 4 kişide 0,44 → 0,545-0,615.

## Yarım kalan iş
- Yarım kod yok; main temiz. Gerçek hat 4 kişide uçtan uca çalışıyor (~10-12 sn, profil 8/8, inceltme 4/4, doku var).
- Talha'nın dokulu + inceltmeli teslim kafası hazır: `C:\Users\efsun\Desktop\data\out\talha_teslim\` (model.glb, meta.json, report.json). **USB ile Talha'ya verilmedi henüz.**
- Araç keskinliği: `npm run keskinlik` 95/144 hedefte (≤ 12°, ≤ 5 kenar). Kalanlar 12-16° bandında: tip_projection ±4, nasal_length +5, supratip_break +2, dorsal_hump −4 (Muharrem'in şeridi). Sırt rampası (kökte 0 → uçta 1) denendi, burun deliği içindeki küçük üçgenlerde kırıldı ya da dudağı 1,3 mm oynattı; bırakıldı. Ayarlar `pipeline/tools.py` `RADII_MM`, `SHAPES_MM`.

## Sıradaki 3 iş
1. Örtüşme modunu ekrana bağlatmak: `viewer/overlay.js` (`Overlay` sınıfı, testli) Editor'de kullanılmıyor. `Editor.jsx` Talha'nın; fotoğrafların tarayıcı belleğinde tutulması Muharrem'in `Upload.jsx`'i. İkisine istek yaz ya da onlarla birlikte bağla.
2. Kalan sert araçlar (yukarıdaki 4): nasal_length için sırt boyunca rampa (nasion 0 → uç 1), supratip_break ve tip_projection için şerit/plato denemesi. Her değişiklikten sonra keskinlik + `extreme_flips` + devset (inceltme kabulü) ölç.
3. Ramazan'a gerçek hatla test ortamı: fotoğraflar ve çalışan makine. `ramazan-demo.md` gerçek hattı "çalışmıyor" diye anlatıyor; pitch için güncel sayılar: ablasyon profilsiz 0,71/1,67 → +profil 0,60/0,95 → +burun 0,52/0,93 mm (saklı profil, burun penceresi/tüm zincir), Goode 0,545-0,615, toplam ~10 sn CPU.

## Bilinen hatalar / garip davranışlar
- Backend venv'inde `xatlas` yoksa doku sessizce düz renge düşüyor (`TEXTURE_FAILED` uyarısı). `pip install -r requirements.txt`.
- Mock kafa (`make_mock.py`, sentetik, FLAME topolojisi değil) keskinlik tablosunda en kötü sütun; gerçek kafalarla karıştırma.
- Kısa mesafeden çekilmiş geliştirme fotoğraflarında `TOO_CLOSE` beklenen; demo ~1 m'den telefoto ile çekilmeli.
- `mediapipe_landmark_embedding.npz` ve `FLAME_masks.pkl` readme'lerinde lisans yazmıyor; geliştirmede kullanılıyor (§19 kararı), README'de işaretlenmeli.

## Başkalarından beklenenler / başkalarına söylenecekler
- **Muharrem + Talha (fotoğraf aktarımı, kullanıcı onayıyla, zaman darlığı):** Talha'nın örtüşme isteği için `Upload.jsx` artık `onDone(job, elapsedS, files)` çağırıyor, `App.jsx` bunu `<Editor photos={…}>` olarak geçiriyor (yalnız 3 satır). Fotoğraflar tarayıcı belleğinde kalır; Editor'de elle seçme yine çalışır.
- **Herkes (fit 300 şekil bileşeni):** `real.py` varsayılan `n_shape` 100 → 300. Saklı profil 0,93/0,53 → 0,83/0,47 mm (tüm zincir / burun penceresi), 45° nokta hatası %10-20 düşük (Talha'nın çift görüntü notuna bizim taraftan katkı). Süre +~1 sn (10-12 sn). Eski davranış: `options["n_shape"] = 100`. Talha: teslim kafası bu ayarla yeniden üretildi (`C:\Users\efsun\Desktop\data\out\talha_teslim\`).
- **Talha (istek):** `viewer/overlay.js` hazır ve testli ama `Editor.jsx`'te kullanılmıyor; örtüşme modu ekranda yok. Bir "Fotoğrafla karşılaştır" düğmesi + `new Overlay(...)` bağlaması gerekiyor (birlikte yapabiliriz).
- **Muharrem (istek):** `Upload.jsx`'te fotoğraf önizlemesi ve sürükle-bırak ile yaw'dan otomatik yuva ataması yok (`TODO(Üye3)` duruyor). Örtüşme için seçilen fotoğraflar tarayıcı belleğinde Editor'e aktarılmalı.
- **Ramazan:** gerçek hat artık çalışıyor; notundaki "FLAME yok, fotoğraf yok" engeli kalktı. Demo metnini gerçek sonuçlarla güncelle (sayılar "Sıradaki 3 iş" 3. maddede).
- **Herkese (meta.json, eklenti):** `landmarks` içine `alar_lateral_l/r` geldi (kanadın en yan noktası). `alar_crease_l/r` artık gerçek oluk noktası; `measure.js` hiç değişmeden doğru Goode veriyor. Mock'lar yeniden üretildi.
- **Talha:** dokulu + inceltmeli teslim kafan hazır: `level: refined`, `nose_refine_accepted: true`, Goode 0,615. Yüz verisi olduğu için repo/internet yok; USB ile veriyorum. Not: backend venv'inde `xatlas` eksikse doku sessizce düz renge düşüyor (`TEXTURE_FAILED`); `pip install -r requirements.txt`.
- **Muharrem:** demo makinesinde `python -c "import xatlas"` çalışıyor mu bak; benim venv'imde eksikti, doku düz renge düşüyordu.
- **Muharrem:** `run_pipeline` gerçek modda `PipelineError(code="NO_FACE", field="front")` fırlatabilir (`pipeline/real.py`); `jobs.py` bunu 422 NO_FACE'e çevirmeli, diğer istisnalarda level 0'a düşmeli. `bake_texture(V_mm, faces, images, fit_result) -> {"uv", "glb_to_topo", "glb_faces", "image"}` taslak imza; netleştirelim. `requirements.txt`'e `matplotlib` gerekmez (mediapipe zaten getiriyor, yalnız make_assets --plot kullanıyor).
- **Talha:** `measure.js` alın-burun açısı tanımını gözden geçir (yukarıda). Araç bölgeleri artık jeodezik; FLAME'de her araç 13-36 köşe oynatıyor. README lisans tablosuna FLAME masks/embedding "lisans belirtilmemiş" satırı.
- **Talha (isteklerin):**
  1. FLAME örnek kafa hazır: `shared/mock/flame_mean_head.glb` + `flame_mean_meta.json` (gerçek hat biçimi, §12.5; kişisel veri yok, CC-BY-4.0 atfı `shared/mock/FLAME_ATTRIBUTION.md`'de, README lisans tablosuna da ekle). Tam simetrik referans kafa; gerçek kişiler asimetrik. Yeniden üretme: `backend\.venv\Scripts\python.exe shared\mock\make_flame_mean.py`.
     - 107 Vitest testinin hepsi bu kafada da geçiyor (dosya adlarını değiştirerek denedim). Kalıcı yapmak için `noseTools.test.js`'i iki meta üzerinde `describe.each` ile koşturabilirsin.
     - Testlerin FLAME'de bulduğu iki hata düzeldi: `dorsal_width` (ve `tip_width`, `alar_flare`) ölçüm çifti artık ayna eşi, yani genişlik değişimi = değer; ayna eşlemesi artık birebir (`assets/mirror_flame.json`, eşin eşi kendisi), eğrilik düzeltme ağırlıkları simetrik.
  2. Gerçek fit çıktısı: `C:\Users\efsun\Desktop\data\out\talha\` (`meta.json` + `model.glb`, dokusuz) elden/USB ile verilecek; repoya girmez.
- **Muharrem:** (1) `scripts/download_models.ps1`'e `mediapipe/selfie_segmenter.tflite` ekle (Apache-2.0, `https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite`); yoksa profil aşaması `PROFILE_FAILED` uyarısıyla atlanır, hat düşmez. (2) Profil aşaması iş süresine ~6 sn ekliyor (toplam ~9–11 sn). (3) `report.json`'a `profile_err_mm`, `profile_accepted` eklendi (ARCHITECTURE §12.8 güncel). (4) Doku hâlâ en büyük boşluk: `bake_texture` gelince profil kameraları da (`input_cameras` right90/left90) dokuya katkı verebilir.
- **Talha:** `report.json`: `silhouette_iou` ve `profile_err_mm` profil başına sözlük; `profile_accepted` bool. "Benzerlik karnesi"nde gösterilebilir (§12.8'deki açıklama). `input_cameras` artık right90/left90 da içerebilir: örtüşme slot seçicisine 90° görünümleri ekleyebilirsin. README lisans tablosu: MediaPipe selfie segmenter (Apache-2.0).
- **Örtüşme modu hazır (`frontend/src/viewer/overlay.js`, dal `feat/ai-overlay`).** Model, giriş fotoğrafının üstünde, fotoğrafı çeken kameranın gözünden; geometri Viewer ile paylaşılıyor (araç değişikliği fotoğrafta anında görünür). Kamera matematiği `devviz` ile birebir (Vitest, < 0,01 px). Tarayıcıda gözle kontrol henüz yapılmadı: bağlanınca Ramazan baksın.
  - **Muharrem (`Upload.jsx`, `App.jsx`):** yüklemede seçilen dosyaları yukarı ver: `onDone(job, elapsedS, photos)` (`photos = { front: File, right45: File, left45: File }`, yükleme slotuna göre), `App` bunu `<Editor photos={photos} …/>` olarak geçsin. Dosyalar yalnız tarayıcı belleğinde kalır, sunucudan indirilmez.
  - **Talha (`Editor.jsx`):** görüntüleme modlarına "Fotoğraf üstü" ekle; slot seçici (ön / sağ 45 / sol 45). Örnek:
    ```js
    import { Overlay, inputCamera, photoForSlot } from '../viewer/overlay'
    // mode === 'photo' iken viewer kutusu yerine boş bir <div ref={ovBox}> göster
    const ov = new Overlay(ovBox.current, viewer.current)          // bir kez
    const { aspectMismatch } = await ov.setPhoto(photoForSlot(photos, job, slot), inputCamera(meta, slot))
    ov.setSource('after')   // ya da 'before'; ov.setOpacity(0..1); ov.setWireframe(true|false); ov.dispose()
    ```
    `photoForSlot` sağ/sol yer değişikliğini (`SWAPPED`, `job.slots_used`) çözüyor. Level 0'da `input_cameras` boş → düğmeyi gizle (`inputCamera` null döner). `aspectMismatch` true ise "fotoğraf bu modele ait görünmüyor" uyarısı.
- **Talha:** `tools.measurements` (Python, meta `measurements_before`) artık senin tanımında: alın-burun = glabella-nasion-rhinion. Mock ve FLAME örnek kafa yeniden üretildi; `noseTools.test.js` içindeki `DEFINITION_CHANGED` istisnasını silebilirsin. Not: FLAME ortalama kafada bu açı 155,8° (referans 115-130°); ortalama kafanın nasion'u sığ.
- **Talha (glabella, PR #25):** glabella artık nasion'ın 12-25 mm üstündeki en çıkık orta hat köşesi (FLAME köşe 3555 → 3495). Alın-burun açısı: FLAME ortalama 155,8° → 149,0°; 4 kişide 143-150°. **Önemli:** açıyı profil fotoğrafının gerçek silüetinde de ölçtüm (aynı tanım, glabella nasion+15 mm): foto ortalaması ~149°, model ~146°. Yani model yanlış değil; bu kişilerde burun kökü gerçekten sığ (alın, nasion'dan yalnız 0-2 mm önde). 115-130° bandında herkes turuncu görünecek: bant başka bir ölçüm yöntemine (sert doku ya da nasion-uç teğeti) ait olabilir, kaynağını bir kez daha kontrol et. Mock ve FLAME örnek kafa yeniden üretildi.
- **Talha (gerçek GLB):** `C:\Users\efsun\Desktop\data\out\talha_teslim\` içinde yalnız `model.glb` + `meta.json` + `report.json` (profil hizalamalı, yeni glabella; 5023 köşe = `glb_to_topo`; dokusuz). USB ile `C:\pro-sicht-dev\fits\talha\` klasörüne. Aynı fit'in `out\talha\` klasöründeki `overlay_*.jpg` dosyaları yüz fotoğrafı içerir: onları kopyalama.
- **Muharrem (perspektif deneyi):** gerçek hat (level flame) perspektifi zaten modelliyor: EXIF odak + iris ölçeğiyle perspektif kamera, FLAME 3 görünüme birlikte uyuyor. %8'lik yakın çekim genişlemesi level 0'ın (MediaPipe önseli) sorunu. Gerçek hatta 43 cm ile telefoto karşılaştırmasını `efsun_honor_*` setiyle ben ölçebilirim. Not: `feat/backend-level0` dalındaki son commit'in (772a65f) PR'ı yok, main'e girmedi.
- **Talha:** burun inceltme açık: gerçek işlerde `level: "refined"` gelir; `report.nose_profile_err_mm` dolu (`flame_only`, `refined`, `view: "right90+left90"`, `held_out: false`) ve `nose_refine_accepted: true`. Benzerlik karnesinde gösterilebilir. Yeni teslim dosyaları (incelmiş) `C:\Users\efsun\Desktop\data\out\talha_teslim\` içinde; öncekinin yerine bunları ver. Araç uçlarında ters üçgen 4 kişide 0.
- **Muharrem:** `nose_refine` aşaması artık ~2,5 sn sürüyor (toplam 13-16 sn). Yeni uyarı kodları: `NOSE_REFINE_REJECTED` (info), `NOSE_REFINE_FAILED` (warn); hat düşmez. `options["nose_refine"] = False` ile kapatılır.
- **Muharrem (süre, demo makinesi):** (1) `main.py` açılışında (lifespan) `from pipeline.real import warmup; warmup()` çağır: FLAME, MediaPipe ve segmenter yüklenir, PyTorch ısınır (~4-5 sn, bir kez). İlk iş bende 16,5 → 11,0 sn. (2) Profil başlangıç araması hızlandı (seyrek kontur): profil 7,2 → 4,8 sn (4 iş parçacığında 10,2 → 5,5 sn). Toplam bende 13-16 → 10-12 sn. (3) Hat bilerek CPU'da: GPU bu küçük problemde daha yavaş (ölçüm: CPU 13,5 sn, CUDA 19,8 sn ısınmış). Senin makinende 35-45 sn ölçtüysen yeniden ölç (`python -m pipeline.devset`); hâlâ 30 sn'nin üstündeyse işlemci modelini ve `torch.get_num_threads()` değerini yaz, birlikte bakalım.
- **Muharrem (level 0, Talha'nın gerçek fit testleriyle bulundu):** `TEST_FITS_DIR=<level0 çıktıları> npm test` → 6 test kalıyor: (a) `fallback.measurements` alın-burun açısı hâlâ pronasale ile (rhinion olmalı; Talha da yazdı), (b) `tip_rotation` (uç kalkıklığı) 4 kişinin 4'ünde burun-dudak açısını ARTIRMIYOR: `fallback.make_tools` içinde yön ya da pivot ters olabilir. Level 0 yedek yol; demo öncesi düzelirse iyi olur.
- **Talha (eğrilik düzeltme):** ağırlık artık plato: burun noktalarına jeodezik ≤ 9 mm tam 1, sonraki 6 mm'de 0'a iner (`tools.DEV_CORE_MM/DEV_FALL_MM`). 4 kişide %100'de çekirdek asimetrisi → 0,00 mm; bölge ortalaması −%59…−%66 (önce −%19), ters üçgen 0. Kalan ortalama geçiş kuşağından; 0,2 mm hedefi için `asymmetry` probe'unu ağırlıklı ortalama (Σw·a/Σw) yapmayı öneririm (JS + Python birlikte). Mock ve FLAME örnek kafa yeniden üretildi; `make_mock.py` artık `mock_changes.json`'a gerçek sha256 yazıyor (senin testin bozulmaz).
- **Herkes:** mock kafa yeniden üretildi (aynı şema, landmark'lar biraz değişti).
- **Talha:** `tip_rotation:15` katlanması düzeldi (`RADII_MM`: tip_rotation 12→36, columella_show 6→12, nasal_length 14→20 mm; bölgeler burun maskesinde kalıyor). `noseTools.test.js` içindeki `KNOWN_FOLDS` satırını testin kendi notuna uyarak sildim. Python'da aynı ölçüt: `pipeline.tools.extreme_flips` (mock, FLAME şablonu ve 4 kişide 0 ters üçgen).

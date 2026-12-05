# Muharrem ilerleme notu

## Son güncelleme
2026-12-05 22:45 (görev listesi: 12 araç Muharrem'e geri döndü, saç Efsun'a)

## Biten işler
- K0: demo makinesinde (RTX 5060 Laptop) `pip install -r requirements.txt` + GPU testleri: torch cu130, onnxruntime-gpu `CUDAExecutionProvider`, MediaPipe Face Landmarker, trimesh GLB geri okuma (PR #9).
- **Level 0 hattı** (`backend/fallback.py`, branch `feat/backend-level0`):
  - Ön fotoğraf → MediaPipe 478 nokta → kanonik yüz modeline benzerlik hizalaması → iris (11.7 mm) ölçeği → ön foto izdüşüm dokusu (JPEG) → `model.glb` + `meta.json` (§12.5, 12 araç) + `report.json`.
  - Göz/ağız boşlukları kapatılıyor; ayna eşlemesi kanonik modelden.
  - Sentetik noktalarla ~40 ms (MediaPipe tespiti hariç).
  - Talha'nın `applyTools` / `measureProbe` / `measurements` fonksiyonları level 0 meta'sıyla denendi: 12 aracın hepsi uç değerlerde NaN'sız, ölçülen değişim kaydırıcı değeriyle birebir.
- `jobs.py`: ana hat hata verirse level 0 çalışıyor (uyarı `PIPELINE_FALLBACK`); level 0 da yüz bulamazsa iş `NO_FACE` ile bitiyor.
- `jobs.py`: yayından önce `verify_output`: GLB geri okunuyor, köşe sayısı `glb_to_topo` ile, `glb_to_topo` `n_vertices` ile tutarlı mı, araç var mı. Tutmazsa level 0'a düşer.
- `/health` `models_loaded`: level 0 model dosyaları var mı.
- `download_models.ps1`: `canonical_face_model.obj` indiriyor; FLAME masks/embedding artık isteğe bağlı (uyarı, çıkış 0).
- pytest: 15 test (8 yeni, gerçek yüz yok).

## Geliştirme seti ölçümleri (4 kişi × 5 açı, 3024×4032, `backend/data/devset/`, git dışı)
- **MediaPipe tespit: 13/20.** Ön 4/4, 45° 8/8, **90° 1/8** (yalnız bir sol profil, yaw −72°). MediaPipe profili bulamıyor → 90° yuvası için `check-photo` ve fit MediaPipe'a güvenemez; siluet (DAViD maskesi) yolu gerekli.
- **Yaw (dönüşüm matrisinden):** ön −1..+1°; `45_sag` +39..+49°; `45_sol` −35..−53°. Burun görüntüde `sag`'da sağa, `sol`'da sola kayıyor (±0.40..0.49) → dosya etiketindeki `sag` = **kişinin sağı görünür** = sözleşmedeki `right45`. Etiketler tutarlı.
- **Level 0 (4 ön foto):** kişi başı 0.13-0.15 sn (model yüklendikten sonra), GLB 155-214 KB, ölçek 4/4 iris. İç kantus 30.9-33.9 mm, dış kantus 84.5-87.5 mm, burun uzunluğu 47.6-49.4 mm (yetişkin normlarında). Nasofrontal ~140° (norm üstü: tek önden fotoğrafta derinlik zayıf, MediaPipe kökü sığ veriyor). Burun ölçümleri kişiler arasında çok benzer → level 0 burun şekli büyük ölçüde MediaPipe önselinden geliyor; kişiye özgü burun FLAME + profil hattıyla gelecek.

## Perspektif deneyi (Efsun, aynı kişi, 3 ön foto)
- iPhone 13 1x ~43 cm / iPhone 13 "2x" (dijital kırpma) ~96 cm / Honor 600 Pro 3.5x telefoto (80 mm eşd.) ~89 cm. Mesafe EXIF f35 + iris ile.
- 2B alar genişliği / yüz genişliği (234-454): **0.346 / 0.319 / 0.319** → 43 cm'de burun **%8 geniş**; iki uzak çekim birbirini tutuyor.
- Level 0 alar genişliği: **43.7 / 41.3 / 40.3 mm** (~3 mm fark). Uç çıkıntısı üçünde de ~17 mm: derinlik MediaPipe önselinden, perspektifi görmüyor.
- Diğer ölçüler (burun uzunluğu, nasofrontal, nasolabial, kantuslar) ±1 mm / ±2° içinde.
- Sonuç: yakın çekimde perspektif düzeltmesi şart; düzeltmesiz hat burnu ~3 mm geniş verir. Demo çekimi telefoto ile ~1 m'den.
- `devset/efsun_honor_*` (5 açı, telefoto, EXIF'li). Etiketler kişinin sağına göre düzeltildi (çeken kendi sağına göre adlandırmıştı). `45_sag` yalnız +31°, `90_sag` +62° (tam profil değil).

## Yarım kalan iş
- Level 0 modellerinin görüntüleyicide gözle kontrolü (takım bakacak; Claude görüntü açmıyor).

## Görev listesi (5 Ara 22:45 güncel; 6 Ara 07:30'dan sonra yeni özellik yok)
Değişiklik: Talha'nın AI kotası bitiyor. **Muharrem'in listesinden Talha'ya geçen iş (12 araç) Muharrem'e geri döndü**; Talha'nın kendi işleri Talha'da kalıyor. **Saç Efsun'da.** `bake.py` kilidi kalktı (#52 kapandı).

### Muharrem
1. **Tarayıcı testi** (demo makinesi, `demo/yerel`, #54 dahil): kulak, kafa arkası, ense, çene altı, çift görüntü, burun araçları, "Fotoğrafla karşılaştır", süre.
2. **12 burun aracı tek tek** (Talha'dan geri alındı): gerçek dokulu kafada her aracı uç değerlerde incele: bölge, yön, keskinlik (`npm run keskinlik`, hedef ≤ 12°, > 10° kenar ≤ 5), ölçülen = istenen. Uygulama/ölçüm `tools/noseTools.js`; bölge ve ağırlık değişikliği gerekirse Efsun'a (`pipeline/tools.py` `RADII_MM`, `SHAPES_MM`).
3. **`model_obj.zip` 404** (sözleşmede var).
4. **Süre:** API'de doku 15-18 sn; API iş parçacığında `torch.get_num_threads()`; fit API altında CLI'dan ~1,5× yavaş.
5. **Video:** API `video` alanını saklıyor ama hat kullanmıyor (`real.py` "video ✗", `backend/video.py` yok). En az uçtan uca yükleme denemesi; sonra eksik açıları videodan kare seçerek doldurma.
6. **Gözler kötü görünüyor:** göz küresi dokusu / göz kapağı geçişi (`bake.py`).
7. **Ense / çene altı:** teste göre (ense ortası yanlardan biraz koyu).
8. **Level 0 (yedek yol):** `fallback.measurements` alın-burun açısı rhinion ile; `tip_rotation` 4 kişide burun-dudak açısını artırmıyor (yön/pivot ters olabilir).
9. **PR #58 (Ramazan, karşılama + yükleme ekranı) incelemesi:** `App.jsx` ve `Upload.jsx` (Muharrem'in dosyaları) ile `App.css` değişiyor; main ile çakışma yok. Gerçek hatla bir kez denenmeli.

### Talha (kendi işleri)
- Pafta yeni dokulu kafayla; görüntüleyici yeniden gölgeleme (`ambient`, clamp 0,7-1,3); kaynak doğrulama ve cetvel ölçümleri (`talha.md` "Sıradaki işler"); sunum ve demo senaryosu.

### Efsun
- **Saç:** kişiler kel ya da çok kısa saçlı görünüyor. Hedef: fotoğraftaki saça benzer hacim ve dış çizgi (gerçekçi olması şart değil). FLAME kafatası saç hacmi taşımıyor; profil/ön siluetten saç kabuğu (köşeleri dışa itme ya da ayrı saç ağı). Dokuda (`bake.py`) değişiklik gerekirse Muharrem'le sıralanır.
- Araç bölge/ağırlık değişiklikleri (madde 2'den gelenler).

### Ramazan
- Video ve gerçek hat tarayıcı testi, demo provası, sunum desteği.

## Sıradaki 3 iş
1. Gerçek fotoğrafla level 0 + Ramazan'ın görüntüleyicisinde kontrol (K1).
2. `check-photo`: MediaPipe yaw/pitch/roll, yuva tespiti, blur, yüz oranı (§8.4). Ek: EXIF yoksa uyarı (mesajlaşma uygulaması siler), yaw işareti yuvayla çelişirse "sağ/sol karışmış olabilir", mesafe < 60 cm uyarısı, gülümseme.
3. DAViD ONNX gerçek çıkarım testi; MediaPipe ±45/±90 tespit oranı.

## Bilinen hatalar / garip davranışlar
- MediaPipe ilk yüklemede stderr'e `Failed to register engine: ALREADY_EXISTS` yazıyor; zararsız.
- Level 0 yalnız yüz maskesi: kulak, saç, kafa arkası yok; yanlar ön fotoğraftan gerildiği için 45°'de doku uzar.

## Başkalarından beklenenler / başkalarına söylenecekler
- **Talha (`features/inputViews.js`, tek satır, #74 sonrası):** `overlayViews` dosya adlarını `views_used[].name → file` ile eşliyor. Toplu yüklemede iş durumundaki `name` yükleme adı (`p00`…), hattın görünüm adı `view` alanında (`p01`, `front`…; #68). Editor'de elle fotoğraf seçerken dosya yanlış görünüme düşebilir. Öneri: `.map((v) => [v.view ?? v.name, v.file ?? null])`. Yüklemeden gelen fotoğraflar etkilenmiyor (`photoForSlot` + `slots_used` doğru buluyor).
- **Herkes (WHENet):** `scripts/download_models.ps1` artık `whenet/whenet.tflite`'ı da indiriyor; demo makinesinde model + `ai-edge-litert 2.4.1` kurulu. Talha'nın arka fotoğrafı 175°, profilleri +82°/−83° çıktı.
- **Herkes (API'de N fotoğraf, §9 görev 1; `feat/backend-coklu-foto`):** `POST /api/jobs` artık açısız `photos` alır (tekrarlı, 1-24). Açıyı sunucu bulur (`backend/views.py`): yüz varsa MediaPipe yaw/pitch, yoksa kişi maskesinde ten payından profil yönü. Geliştirme seti 25/25, Talha'nın 10 açılı seti 5/5 doğru yuva; 10 fotoğraf ~2,7 sn. Eski yuvalar aynen çalışır. **Efsun:** `run_pipeline` girdisinde atanan yuvalar (`front`, `right45`, …; senin `classify` için ipucu) + `inputs["photos"]: list[Path]` (yalnız yuvaya atanmayanlar; #64 sonrası çift girmesin diye). İş bitince senin `views_used`'ının `name`/`used` alanları iş durumundaki `views_used[].view/used`'a dosya adıyla (`p00`…) işleniyor. N görünümlü hat bunu kullanabilir; açı ipuçları iş durumunun `views_used` alanında (yaw/pitch/side), istersen `options`'a da koyarım. Not: MediaPipe gerçek 90°'yi 61° ölçebiliyor; profillerde yüz 11/12'de bulunmuyor. **Talha / Ramazan:** iş durumunda `views_used[{name, file, kind, yaw_deg, pitch_deg, side, slot, used, reason}]` (ARCH §12.4). `api.js` `createJob({photos: [File, …]})` hazır; yükleme ekranı (görev 7) bende.
- **Herkes (açı tespiti, §9 görev 2; `feat/backend-aci-tespiti`):** `POST /api/check-photo`'da `slot` artık isteğe bağlı. Yanıta `face_found` ve `kind: face|silhouette` eklendi; `detected_slot` `top`/`bottom`/`back`/`null` da olabilir. Eşikler işin yuva atamasıyla aynı (`views.label`). Yuvasız modda hiçbir fotoğraf engellenmez; arka fotoğraf `back` döner. Geliştirme seti + Talha'nın 10 açısı 35/35 doğru, ~0,2 sn/fotoğraf. Yuvalı eski akış aynen (ön/45° yüzsüz → block). `api.js` `checkPhoto(file)` yuvasız çağrılabilir.
- **Herkes (yükleme ekranı, §9 görev 7; `feat/upload-coklu-foto`):** Yükleme ekranı artık toplu: sürükle-bırak ya da çoklu seçim, 1-24 fotoğraf, her küçük resimde bulunan açı etiketi, kapsama çipleri (ön, sağ/sol 45°, profiller, arka, üst/alt) ve eksik açı uyarısı. En az bir fotoğrafta yüz varsa "Oluştur" açılır. Elle yuva seçmek "Açıları kendim seçeceğim" altında duruyor. **Talha:** Editor'e giden `photos` (yuva → dosya) toplu yüklemede `views_used`'tan kuruluyor (`pages/uploadPhotos.js` `slotFiles`), örtüşme modu aynen çalışır. Gerçek hatta 10 fotoğraf: refined, 41 sn.
- **Herkes (doku, burun; `fix/doku-burun`):** (1) Burun deliği içi artık koyu: görünürlük toleransı (4 mm) deliğin içini kanat kenarından ayıramıyordu, ön fotoğraf içeriye ten basıyordu (alttan görünümde açık delik). Delik içi köşeler FLAME şablonunda açıklık (ambient occlusion) ile bulundu, `texture/nostril_flame.npz` (112 köşe; üretici `scripts/make_nostril.py`). Delik içi parlaklık medyanı 83-144 → 45-55 (burun teni 167-184), 3 kişide tene yakın delik pikseli %4-100 → %0. (2) Burun yanındaki açık yama: ön fotoğrafın yatık gördüğü yerde (ağırlık < 0,05) 45° fotoğraf baskındı ve orada 16-20 birim açıktı. Burunda eşik 0,008 (`NOSE_FRONT_W`): ön gördüğü sürece yalnız ön. Sapan piksel (|fark| > 12) %0,8-2,3 → %0,0-0,1. Süre değişmedi. Denenip bırakılan: yerel ton eşitleme (+4 sn, yalnız bir kişide etkili).
- **Talha (çift görüntü + koyu GLB, 5 Ara gece):** notun doğruydu, ikisi de düzeltildi (`feat/doku-sac`). (1) Yüz çekirdeğinde (FLAME `eye_region` + `nose` + `lips`; kaşlar dahil) yalnız ön fotoğraf, kenarda ~1 cm yumuşak geçiş; çekirdek keskinliği (Laplace std) %18-34 arttı, kenarda yeni dikiş yok (gradyan aynı). `COS_POW` yüz dışında 3 kaldı, pozlama eşitlemesi var. (2) GLB malzemesi PBR `baseColorFactor = 1`, metalik 0 (`pipeline/output.py` `textured_material`, `fallback.py`). Yeni kafayla paftada tekrar bakar mısın?
- **Efsun:** `pipeline/output.py`'ye `textured_material()` ekledim (trimesh varsayılanı 0,4 çarpanlıydı); `write_glb` imzası aynı.
- **Efsun (doku v3 + CPU, ~20:45):** (1) `real.py`'de tek satır: prof kabul edilmişse `bake_texture(..., profile_cams=prof.cams)` (PR #26). Profil kameraları bütün kafada da oturuyor (kafa IoU 0.90-0.93, saç taşması hariç; 45 ile ortak texellerde renk farkı medyan 9-12). (2) Senin notun doğru: #33 sonrası bu makinede CPU 8.8 sn, CUDA 14.5 sn (ısınmış). #35'i geri alan PR: `fix/ai-cpu-varsayilan` (varsayılan cpu, `FLAME_DEVICE=cuda` ile GPU). (3) `main.py` lifespan'da `warmup()` çağrılıyor (yalnız `PIPELINE_MODE=real`). API toplam 21-22 sn, yarısı doku (11-12 sn); sıradaki hız işi bende.
- **Herkes:** doku (`texture/bake.py`) PR #26'da, henüz main'de değil; demo makinesi `demo/yerel` dalından çalışıyor. Merge edilmezse main'den çalışan herkes dokusuz kafa görür.
- **Herkes:** `git pull` sonrası `backend` klasöründe `powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1` (yeni dosya: `models/mediapipe/canonical_face_model.obj`).
- **Ramazan:** level 0'da `level: "fallback"`, uyarı kodları `PIPELINE_FALLBACK`, `FALLBACK_LEVEL0`, `SCALE_UNCERTAIN` (warning). Yeni aşama adı `fallback` (timings'te `fallback_s`, `fallback_detect_s`, `fallback_build_s`). İş `NO_FACE` hatasıyla bitebilir (`error.field = "front"`). `meta.camera.target/distance_mm` mesh'e göre hesaplanıyor; `input_cameras` boş.
- **Talha (K1 tarayıcı testi, gerçek hat + Honor seti, 18:45):** kafa çiziliyor ve dönüyor, ön/sağ profil görünümleri doğru, burun ucu aracı ve ölçüm tablosu çalışıyor, yan yana doğru. (1) Perde geçişi "aşırı keskin" bulundu (tutamaç/yumuşak kenar ya da akıcılık; K2 perde tutamacı maddesiyle birlikte). (2) Dışa aktarmada zip altta bağlantı olarak çıkıyor, ayrıca tıklamak gerekiyor; demoda doğrudan inmesi daha akıcı.
- **Talha:** README lisans tablosuna: MediaPipe `face_landmarker.task` ve `canonical_face_model.obj` (Apache-2.0, google-ai-edge/mediapipe).
- **Efsun + Talha (ARAÇ KESKİNLİĞİ, ~21:00):** tarayıcı testinde "sırt kemeri çok sert/diklik yapıyor, daha oval olmalı". Ölçüm aracı: `backend\scripts\tool_sharpness.py <klasör>` (her aracı min/max'ta noseTools.js ile uygular, burun bölgesinde komşu üçgen açısının en büyük artışı + >10° kırılan kenar sayısı + ölçülen değişim). FLAME ortalama kafada (`..\shared\mock --meta flame_mean_meta.json --glb flame_mean_head.glb`) sert olanlar: dorsal_hump −4 (41.6°, 28 kenar), nasal_length −5 (55.6°, 29), tip_projection ±4 (37-44°, 17-31), radix ±3 (40-42°), columella_show ±3 (31-36°), tip_rotation ±15 (27-28°), alar_base_width −4 (23°, 22), supratip_break +2 (25°). Yumuşak: dorsal_width, alar_flare, deviation_correction. Kök neden: Wendland topu yarıçapı yer değiştirmeye göre küçük (4 mm itme 14 mm'ye sıkışıyor).
  - **dorsal_hump prototipi (ölçüldü, gerçek kafada):** ağırlık = `sin²(π·u)` × yanal × derinlik. `s` = (P−nasion)·eksen/uzunluk, eksen nasion→supratip, `u = (s+0.05)/1.05`. Yanal: |x| ≤ 4 mm → 1, sonra `cos²` ile 0'a; sıfır sınırı kökte 12 mm, supratipte 20 mm (doğrusal, `s`'ye göre; göz bölgesi korunur). Derinlik: sırt çizgisinin 12 mm gerisine kadar 1, 24 mm'de 0. Yön: mevcut `sag_n`. Probe köşesi: |x|<2 içinde en büyük ağırlıklı köşe. Sonuç: −4 mm'de 41.5° → **11.5°**, 32 → **5** kenar; +2'de 26.6° → 6.0°, 0 kenar; göz bölgesi kayması 1.3 → 0.17 mm; ölçülen −3.87 / +1.93 mm. Klinik hedefle uyumlu: kemer alma = kökten uca düz, pürüzsüz sırt çizgisi; aşırı almada sırt estetik çizgileri bozulur (ters-V) → kesit oval kalmalı.
  - **Diğerleri için ilke:** etki bölgesi en büyük yer değiştirmenin ~4-5 katı uzunlukta ve anatomik eksene hizalı (top değil). nasal_length: sırt boyunca nasion'da 0 → uçta 1 rampa (yerel itme değil, germe). tip_projection / tip_rotation: uç lobülü + kolumella 1, sırt boyunca supratipten rhinion'a ve alar tabana doğru rampa. radix: rhinion'a kadar sırt boyunca düşüş, göz bölgesi hariç (yukarıdaki yanal sınır). supratip_break: "basamak değil, ince geçiş bölgesi" → yarıçap 6 → ~10-12 mm. alar_base_width: yanak (alar-fasiyal oluk) tarafına ~10 mm düşüş. Hedef: her araç uçta maks artış ≲ 12°, >10° kenar ≤ 5, ölçülen = değer.
- **Efsun (SÜRE, acil, ~20:30):** API'de efsun_honor (5 foto) toplam **56-57 sn**: fit 6-8, **profil 38-42**, doku 8-9 sn. Hız bonusu <1 dk için 3 sn pay kaldı. Profil aşaması CLI'da 17-34 sn, sunucuda 38-42 sn (aynı makine). İterasyon sayısı / erken durdurma / GPU'ya bakabilir misin? Ben dokuyu kısaltacağım.
- **Efsun (doku v2):** dokuya profil (±90) fotoğraflarını katmak için `bake_texture`'a `prof.cams` (rvec, tvec, focal_px, width, height) ve profil görüntüleri lazım; kulaklar şu an yalnız 45'lerden. İstersen `bake_texture(V_mm, faces, images, res, profile_cams=prof.cams if prof else None, profile_images=profiles)` gibi bir ek argüman; ben karşılarım.
- **Talha (görüntüleyici ışığı):** K2 doku testinde "ten olduğundan koyu" gözlemi. Doku rengi fotoğrafla birebir aynı (yanak RGB doku 147/110/92, foto 153/115/95) → koyuluk görüntüleyicideki ışık/malzemeden. Fotoğraftan pişmiş doku zaten gölge içerdiği için ortam ışığını artır (ör. Hemisphere/Ambient ~1.0+, yönlü ışık zayıf) ya da doku `colorSpace = SRGBColorSpace` olduğundan emin ol (GLTFLoader varsayılanı). Kulakta gri ve sırt kemerinde sert geçiş benim tarafımda (UV dikişi, doku v2'de düzeldi).
- **Efsun (doku, ~19:45):** `texture/bake.py` `bake_texture(V_mm, faces, images, res)` senin çağırdığın imzayla çalışıyor, `main.py` `partial(run_pipeline, bake_texture=...)` ile geçiriyor; `real.py`'de değişiklik gerekmedi. Varsayımlar: (1) `res.rvecs[i]` sırası = `FIT_SLOTS` içinden `images`'ta olanlar (senin `views` kuralın); değiştirirsen haber ver. (2) `res.vertices` ile `V_mm` aynı köşe sırası. (3) Profil (±90) kameraları henüz dokuya girmiyor (`images`'ta yok); eklemek istersen `images`'a `right90/left90` ve `res`'e pozlarını koy, ben ağırlıklarını açarım. Doku şu an 1536 px'e küçültülmüş görüntülerden (yüz ~480 px); tam çözünürlük için `inputs` yollarını da geçirmek yeterli (`images` yanına `paths`), istersen K3'te.
- **Efsun (benzerlik, 19:05):** tarayıcıda "Efsun'a benzemiyor, sabit kafa gibi" gözlemi. Ölçüm (yüz = burun ucundan 90 mm, ölçek dahil hizalı): efsun↔FLAME ortalaması yüzde ort 1.48 mm, efsun↔muharrem 1.46 mm; burun 1.7-2.7 mm. Profil aşaması (segmenter indirildikten sonra) kabul ediliyor, IoU 0.99, profil hatası 0.4-0.65 mm, ama şekli yalnız ~0.5 mm (burunda ~1 mm) değiştiriyor. Görsel benzerliğin asıl eksiği doku (bende, `bake_texture`). **Süre:** profil aşaması bu makinede ~25 sn (notunda ~6 sn); fit 3.7-16.7 sn arası oynuyor. Toplam ~35-45 sn.
- **Efsun:** K1 gerçek hat API'den çalıştı (efsun_honor, level flame, 2.6 sn ısınmış). 12 araç gerçek meta'da uç değerlerde NaN yok, ters üçgen yok, bölge dışı kayma yok, ölçülen fark = aralık. **Tek sorun `deviation_correction`:** ağırlık ortalaması 0.19 (28 köşe, yalnız merkez 1.0) → %100'de asimetri yalnız 3.3 → 2.7 mm (%18 düzeliyor, maks kayma 1.7 mm). Simetrikleştirmede ağırlık sırt boyunca ~1 olmalı, düşüş yalnız sınırda.
- **Efsun:** perspektif deneyi (yukarıda): 43 cm'de alar genişliği %8 / ~3 mm fazla. `devset/efsun_honor_*` telefoto seti EXIF'li (f35=80), yakın/uzak karşılaştırması için `efsun_0_on` (43 cm) ile eşleşiyor.
- **Efsun:** level 0 meta'sı `topology.name = "mediapipe_face_468"`, `frame.aligned_to = "mediapipe_canonical"` (Frankfort değil). `fallback.make_tools` MediaPipe indeksleriyle aynı 12 aracı üretiyor; senin `tools.py` şemanla ayrışırsa söyle.

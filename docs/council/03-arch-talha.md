# Mimari önerisi: Talha (Claude ile)

Girdi: `00-brief.md`, rapor PDF'i, açılış sunumu ve web araştırması. Yaklaşık 10 yaklaşım ailesi lisans, Windows uyumu, 8 GB VRAM ve 1 dakika sınırına göre elendi (bkz. "Araştırma: elenen alternatifler"). Durum: öneri; takımın diğer önerileriyle `judge` agent'ı karşılaştıracak.

`03-arch-muharrem.md` ile omurga aynı: FLAME + MediaPipe + burun inceltme + iris ölçeği + three.js. Bu dosya farkları ve araştırmanın kanıtlarını ekliyor.

## Tek cümlelik fikir ve neden farklı
FLAME 2023 Open'ı 3 fotoğrafa (varsa profil fotoğraflarına ve video karelerine) ortak şekille oturtuyoruz. Burnu **profil siluetleri ve DAViD yüzey normalleriyle** ayrı bir aşamada kişiye göre inceltiyoruz. Dokuyu görünürlük ağırlıklı, çok bantlı harmanlamayla pişiriyoruz. Yığının tamamı yerel çalışıyor ve lisansları ticari kullanıma açık. Kişi 1 için hedef süre 30 saniyenin altı.

Farkı:
1. **Profil sorunu çözülüyor.** MediaPipe tam profilde (yaklaşık 80° üstü yaw) nokta vermiyor. Bu yüzden ±90° fotoğraflar ve videonun profil kareleri **siluetle** hizalanıyor. A3'ün (burun profili) asıl bilgisi bu karelerden geliyor; yalnız noktalara dayanan bir inceltme profilde kullanacak bilgi bulamaz.
2. **Pixel3DMM yerine DAViD.**
   - Pixel3DMM CC BY-NC lisanslı ve görüntü başına yaklaşık 30 sn sürüyor.
   - DAViD MIT lisanslı, ONNX olarak Windows'ta onnxruntime ile çalışıyor; siluet maskesini ve yüzey normalini birlikte veriyor.
   - Yığında ticari kullanıma kapalı parça kalmıyor; ürünün kullanım hakkı Pro Sicht'te olduğu için bu önemli.
3. **Jürinin gözle yaptığı karşılaştırma uygulamada hazır.**
   - "Örtüşme" kaydırıcısı girdi fotoğrafını ve aynı kameradan alınmış render'ı üst üste bindiriyor.
   - Benzerlik paneli siluet IoU ve landmark hatasını gösteriyor.
   - Puanlamanın tamamı jüri gözüyle yapılıyor; kanıtı onlara biz gösteriyoruz.
4. **Test üretimine göre tasarlandı.**
   - Başlıkta canlı saat var (ekran kaydında saatin görünmesi şart); ayrıca kronometre ve aşama süreleri gösteriliyor.
   - Her aşama bir alt seviyeye düşebiliyor; akış her koşulda bir GLB üretiyor (10 dakika kuralı).

## Bileşen diyagramı
```mermaid
flowchart LR
  subgraph FE["Frontend: React + three.js"]
    U["Yükleme: 3 foto + profil + video; tarayıcıda MediaPipe poz rehberi"] --> V["3D görüntüleyici: unlit doku, 6 sabit kamera"]
    V --> O["Örtüşme modu + benzerlik paneli"]
    V --> T["noseTools.js: 12 araç, yumuşak düşüş, anlık"]
    T --> C["Yan yana + perde, ölçüm çizgileri, mm fark haritası"]
    C --> X["Dışa aktarma: GLB + değişiklik JSON + PDF pafta"]
    K["Canlı saat + kronometre"]
  end
  subgraph BE["Backend: FastAPI + PyTorch CUDA, yerel"]
    Q["1. MediaPipe: 478 nokta, poz, kalite"] --> VD["2. Video: açıya göre kare seçimi"]
    VD --> D["3. DAViD ONNX: ön plan maskesi + normal"]
    D --> F["4. FLAME çok görünümlü fit"]
    F --> P["5. Profil hizalama: siluet chamfer"]
    P --> N["6. Burun inceltme: siluet + normal + Laplacian"]
    N --> S["7. İris ile mm ölçeği"]
    S --> TX["8. Doku: UV izdüşüm, renk eşitleme, çok bantlı harmanlama"]
    TX --> G["9. GLB + meta.json + süreler + metrikler"]
  end
  U -- "multipart: fotoğraflar, video" --> Q
  G -- "GLB + meta" --> V
```

## Teknoloji seçimleri, gerekçesi ve lisansları
| Katman | Seçim | Gerekçe | Lisans |
|---|---|---|---|
| Yüz noktaları | MediaPipe Face Landmarker (Python + tarayıcıda `@mediapipe/tasks-vision`) | 478 nokta (iris dahil), 52 blendshape, baş poz matrisi; CPU'da milisaniyeler | Apache-2.0 |
| MediaPipe→FLAME eşlemesi | metrical-tracker `mediapipe_landmark_embedding.npz` (105 nokta) ya da kendi 478 noktalık eşlememiz | Hazır eşleme ilk saatte fit'i başlatır | MPG lisansı (ticari değil). README'de işaretlenir; zaman olursa kendi eşlememizle değiştirilir. |
| Profil noktaları (yedek) | face-alignment (68 nokta, pip, Windows) | Büyük pozlarla eğitilmiş; siluet hizalaması tutmazsa başlangıç verir. 90°'de doğruluğu doğrulanmadı. | BSD-3 |
| Kafa şablonu | FLAME 2023 Open | Sabit topoloji olduğu için burun bölgeleri ve araçlar bir kez tanımlanır; delik oluşmaz (A5) | CC-BY-4.0 (kayıt gerekli) |
| Siluet + normal | DAViD (Microsoft) ONNX, 512², onnxruntime-gpu | İnsan odaklı yumuşak ön plan maskesi ve yüzey normali; Base model yaklaşık 428 MB | MIT |
| Fit ve inceltme | PyTorch (CUDA), Adam | Kayıplar nokta, chamfer ve normal kayıpları; diferansiyellenebilir rasterleştirici yok, bu yüzden Windows'ta nvdiffrast/pytorch3d derleme derdi yok | BSD |
| Görünürlük | NumPy/OpenCV z-buffer (alternatif: Open3D raycasting) | Doku ve normal kaybı için hangi vertex'in göründüğü | BSD / Apache-2.0 / MIT |
| Doku | OpenCV: Laplacian piramidiyle çok bantlı harmanlama, `cv2.inpaint`; UV yoksa xatlas | Dikiş izi olmadan harmanlama (A2) | Apache-2.0 / MIT |
| GLB yazma | trimesh | Gömülü dokulu GLB, tek satır | MIT |
| 3D görüntüleme | three.js (GLTFLoader, GLTFExporter, OrbitControls); isteğe bağlı @react-three/fiber + drei | Vertex deformasyonu tarayıcıda anlık; dışa aktarma hazır | MIT |
| Pafta | jsPDF | 6 görünümlük öncesi/sonrası PDF | MIT |
| API | FastAPI (mevcut iskelet) | Hazır ve test edilmiş | MIT |
| İsteğe bağlı deney | Depth Anything 3 Small/Base | Çok görünümlü derinlik; en fazla 2 saatlik zaman kutusu, yalnız Must maddeleri bittiyse | Apache-2.0 (Small/Base) |
| Ürün içinde LLM | Yok | Konu bilgisayarlı görü + 3D grafik işi; ayrıca yüz fotoğrafı internete yüklenemez | — |

Kullanılmayanların gerekçeleri aşağıda "Araştırma: elenen alternatifler" bölümünde.

## Model / AI pipeline detayı
0. **Isınma:** sunucu açılırken bütün modeller GPU'ya yüklenir ve boş bir çıkarım yapılır. İstek başına model yükleme süresi sıfırdır.
1. **Kontrol ve noktalar (F2):**
   - MediaPipe ile her fotoğrafta yüz var mı bakılır; poz matrisinden yaw, pitch ve roll alınır.
   - Bulanıklık Laplacian varyansıyla, yüzün kadrajdaki oranı ve blendshape'lerle nötr ifade kontrol edilir.
   - **Yanlış kutuya yüklenen fotoğraf** fark edilir ve "sağ ile sol yer değiştirsin mi?" diye sorulur.
   - Uyarılar akışı asla durdurmaz.
2. **Video (varsa):**
   - OpenCV ile yaklaşık 5 fps örneklenir ve her karede MediaPipe çalışır.
   - Hedef açılara (0°, ±20°, ±45°, ±70°) en yakın ve en keskin kareler seçilir.
   - MediaPipe'ın yüz bulamadığı uç kareler, son izlenen pozun yönüne göre **profil adayı** olarak alınır.
3. **DAViD:** seçilen her kare için (3–7 görüntü) ön plan maskesi ve normal haritası çıkarılır.
4. **FLAME çok görünümlü fit:**
   - Değişkenler: ortak şekil β (100–300 bileşen); görünüm başına R, t ve odak (EXIF'ten ya da tahminle); küçük bir ifade ψ.
   - Kayıp: landmark yansıtma hatası, β ve ψ düzenlileştirmesiyle birlikte.
     - Burun noktalarının ağırlığı daha yüksek.
     - Yüz kontur noktaları yalnız görünür tarafta kullanılır.
   - Sıra kaba → ince: önce poz, sonra şekil.
5. **Profil hizalama:**
   - ±90° fotoğraflar ve profil kareleri nokta vermediği için poz ±90° yaw'dan başlatılır; ölçek ve yükseklik ön fit'ten gelir.
   - Ardından yalnız R ve t, siluet chamfer kaybıyla optimize edilir; şekil sabit kalır.
   - Yedek: face-alignment'ın 68 noktası.
6. **Burun inceltme (bayrak arkasında):**
   - FLAME burun maskesi bir kez, deterministik olarak alt bölünür. Topoloji herkes için aynı kalır, araç anchor'ları sabittir.
   - Burun vertex'lerine serbest ofsetler verilir. Kayıplar:
     - (a) Profil ve ±45° siluet chamfer: yansıyan kontur vertex'leri ile DAViD maske konturu arasında, yalnız burun penceresinde.
     - (b) DAViD normaliyle kosinüs uyumu, görünür vertex'lerde.
     - (c) Burun landmark'larının yansıtma hatası.
     - (d) Laplacian düzgünlük ve maske kenarında sıfıra inen ağırlık.
     - (e) Zayıf simetri: eğrilik korunsun diye düşük ağırlıklı.
   - **Kabul testi:** siluet IoU iyileşmezse ofsetler atılır ve 4. adımın çıktısı kullanılır.
7. **Ölçek:**
   - Ön fotoğrafta iki gözün iris çapı ortalanır; çap yaklaşık 11,7 mm kabul edilir ve model mm'ye çevrilir.
   - Tutarlılık kontrolü: gözler arası iç mesafe yaklaşık 31–33 mm civarında değilse uyarı verilir.
8. **Doku:**
   - UV olarak FLAME'inki kullanılır; yoksa xatlas ile üretilir.
   - Her texel'in 3D noktası her görünüme yansıtılır; görünürlük z-buffer ile belirlenir.
   - Ağırlık: cos^k(θ) × maske kenarına uzaklık.
   - Görünüm başına renk eşitlenir: ön fotoğrafın ten bölgesine göre lineer ya da histogram eşleme.
   - Görünümler **çok bantlı harmanlamayla** birleştirilir, dikiş izi kalmaz.
   - **Göz bölgesi yalnız ön fotoğraftan** alınır.
   - Görülmeyen bölgeler ayna dolgusu, `cv2.inpaint` ve ortalama tenle doldurulur.
9. **Çıktı:**
   - GLB: gömülü doku; görüntüleyicide unlit malzeme kullanılır, çünkü fotoğraftaki ışık zaten dokuda var ve ikinci kez gölgelenmemeli.
   - `meta.json`: ölçek, anchor vertex indeksleri, araç bölgeleri ve ağırlıkları, ayna vertex çiftleri, her girdi görünümünün kamera parametreleri (örtüşme modu için), süreler ve benzerlik metrikleri.

**Süre bütçesi (tahmini, 8 GB laptop GPU):**

| Adım | Süre |
|---|---|
| Noktalar + kalite | ~1 sn |
| Video çözme + kare seçimi | ~2–3 sn |
| DAViD, 3–7 kare | ~1–3 sn |
| FLAME fit (~300 iterasyon) | ~3–5 sn |
| Profil hizalama + burun inceltme | ~5–10 sn |
| Doku (1–2K) + GLB | ~4–9 sn |
| **Toplam** | **≈15–30 sn; 1 dakika altı (+20) gerçekçi** |

**Burun araçları (tarayıcıda, `noseTools.js`):**
- Değişiklik **her seferinde temel şekilden** yeniden hesaplanır; birikimli kayma olmaz.
- Formül: `v' = v + w(v) · d · değer`.
  - `w`: anchor'a uzaklığa bağlı yumuşak radyal düşüş (Wendland ya da kosinüs) × burun maskesinin kenar yumuşatması.
  - `d`: burnun yerel koordinat sistemindeki yön (orta düzlem, sırt ekseni).
  - İsteğe bağlı Laplacian düzenleme geçişi daha yumuşatır.
- **Tepedeki yer değiştirme kaydırıcı değerine eşittir.** Bu birim testiyle kanıtlanır (±0,05 mm); jürinin 5. sorusunun cevabı budur.
- Genişlik araçlarında her taraf Δ/2 hareket eder, yani toplam genişlik değişimi Δ olur. Simetrik araçlar ayna vertex çiftleriyle çalışır.
- Dönme araçları (uç kalkıklığı) subnasale'den geçen sol-sağ eksen etrafında döndürür.
- Normaller her değişimde yeniden hesaplanır. Doku UV'ye bağlı olduğu için bozulmaz.
- Değerler aralıklara göre sınırlanır (clamp). Geri alma değişiklik yığınıyla yapılır; sıfırlama orijinal vertex'lere döner.

| Araç | Anchor / bölge | Yöntem | Kamera |
|---|---|---|---|
| Kemer | rhinion çevresi sırt | Sagital düzlemde geriye/öne; tepe noktası profil siluetinde kemerin en çıkık noktası | Profil |
| Uç çıkıklığı | pronasale + kolumella | Burun ekseni boyunca | Profil, alt |
| Uç kalkıklığı | uç bölgesi | Subnasale ekseni etrafında dönme (°) | Profil |
| Uç genişliği | uç yan vertex'leri | ±x, her taraf Δ/2 | Ön, alt |
| Kanat tabanı | sol/sağ kanat tabanı | ±x, her taraf Δ/2 | Ön, alt |
| Sırt genişliği | sırt yan duvarları | ±x | Ön |
| *Ek:* Kök | nasion | Öne/arkaya | Profil |
| *Ek:* Uzunluk | uç | Kök→uç ekseni boyunca | Profil |
| *Ek:* Delikler arası köprü | kolumella | Aşağı/yukarı | Profil, alt |
| *Ek:* Kanat açıklığı | kanat kenarı | Yana açılma | Alt, ön |
| *Ek:* Eğrilik düzeltme | tüm burun | `x' = x + t·(x_ayna − x)`, t: %0–100 | Ön |
| *Ek:* Uç üstü çukurluğu | supratip | Normal yönünde | Profil, çapraz |

## Veri akışı
1. Tarayıcı fotoğrafları seçer; tarayıcıdaki MediaPipe anında poz ve kalite rehberi gösterir. Kronometre başlar, başlıkta canlı saat her zaman görünür.
2. `POST /api/reconstruct` çağrılır (multipart: `front`, `right45`, `left45`; isteğe bağlı `right90`, `left90`, `video`).
3. Backend 9 adımı süreleri ölçerek çalıştırır. Bir adım hata verirse bir alt seviyeye düşer (B planı).
4. Yanıt: `{model_id, glb_url, meta_url, timings, metrics, level, warnings}`.
5. three.js GLB'yi yükler ve orijinal vertex'leri saklar.
   - Kaydırıcılar vertex'leri değiştirir; "öncesi", aynı geometrinin orijinal kopyasıdır ve aynı kamerayla çizilir.
   - Örtüşme modu, tarayıcının bellekte tuttuğu girdi fotoğraflarını `meta.json`'daki kamera parametreleriyle render'ın üstüne bindirir. Fotoğraflar sunucudan geri indirilmez.
6. Dışa aktarma: GLTFExporter ile **düzenlenmemiş** GLB, `changes.json` (araç, değer, birim, sıra) ve PDF pafta.

**Kişisel veri:**
- Fotoğraflar yalnız geçici klasörde tutulur ve istek bitince silinir. Model çıktıları `outputs/` altında kalır ve `DELETE` ile silinir.
- `data/`, `uploads/` ve `outputs/` klasörleri `.gitignore`'a eklenir.
- Hiçbir bulut servisine veya LLM API'sine veri gitmez.

## API taslağı (architect kesinleştirecek; Muharrem'inkiyle uyumlu)
- `POST /api/check-photo` → `{ok, yaw_deg, pitch_deg, blur, face_ratio, neutral, warnings[]}`. Tarayıcıdaki kontrolün sunucu tarafı yedeğidir.
- `POST /api/reconstruct` → `{model_id, glb_url, meta_url, timings:{total_s, stages:{...}}, metrics:{silhouette_iou:{view: x}, landmark_px}, level:"refined"|"flame"|"fallback", warnings[]}`
- `GET /api/models/{id}/model.glb`, `GET /api/models/{id}/meta.json`
- `DELETE /api/models/{id}`
- Süre 30 saniyenin altında olduğu için senkron istek yeterli. Aşama ilerlemesi gerekirse sonradan SSE eklenir.

## B planı (katmanlı; akış her koşulda bir GLB üretir)
| Seviye | Ne | Ne zaman hazır |
|---|---|---|
| 0 | MediaPipe kanonik yüz ağı (468 vertex, UV'li) + ön fotoğraf dokusu | İlk 3–4 saat; frontend ve araçlar bunun ve mock GLB'nin üstünde başlar |
| 1 | FLAME çok görünümlü fit + doku (inceltme kapalı) | ~22:00 |
| 2 | Seviye 1 + profil hizalama + burun inceltme | ~03:00 |

Her aşama bir zaman sınırı ve try/except içinde çalışır; hata ya da zaman aşımında bir alt seviyeye düşülür ve `level` alanı ile bildirilir. Kalite uyarısı akışı durdurmaz.

## Demo senaryosu (3 dk; sunumun tamamı en fazla 5 dk)
1. Başlıkta canlı saat görünür. 3 fotoğraf ve video yüklenir; poz rehberi yanlış kutuya konan fotoğrafı yakalar ("yer değiştir"). Kronometre başlar.
2. Kronometre yaklaşık 0:30'da durur ve dokulu kafa döner. **Örtüşme** kaydırıcısıyla 45° fotoğrafı ve render üst üste biner; benzerlik paneli siluet IoU ve landmark hatasını gösterir. İnceltme öncesi ve sonrası profil yan yana gösterilir.
3. Kemer aracı seçilince kamera kendiliğinden profile döner. −3 mm'ye çekilir; alın-burun açısı canlı değişir; fark haritasında tepe −3,0 mm okunur.
4. Uç kalkıklığı +10° yapılır, burun-dudak açısı norm aralığına girip yeşile döner. Kanat tabanı −2 mm, alttan görünümde gösterilir.
5. Yan yana ve perde: alt görünümde perde çizgisi sürüklenir.
6. Dışa aktarma: GLB, JSON ve 6 görünümlük PDF pafta iner.

## 4 kişilik iş bölümü
| Kişi | Görev | Bağımsız başlamak için |
|---|---|---|
| Efsun (AI) | FLAME çok görünümlü fit, profil hizalama, burun inceltme, ölçek, video kare seçimi | FLAME dosyaları + takımın kendi fotoğrafları (repo dışında) |
| Backend | API, sunucu tarafı kalite kontrolü, DAViD ONNX, doku pişirme, GLB + meta, süre ölçümü, ısınma, otomatik silme, katmanlı B planı | Seviye 0 (MediaPipe kanonik ağı) ile hemen |
| Frontend | Yükleme + tarayıcıda poz rehberi; three.js görüntüleyici; 6 kamera ve kamera geçişi; yan yana + perde; örtüşme modu; canlı saat + kronometre; mobil uyum | Herhangi bir örnek GLB + sahte `meta.json` |
| Entegrasyon + sunum | `noseTools.js` (12 araç + birim testleri), ölçüm çizgileri ve normlar, fark haritası, PDF pafta, benzerlik paneli, README lisans tablosu, slaytlar, test üretimi provası | FLAME nötr kafa GLB'si + anchor listesi |

## Saatlik yol haritası (başlangıç 13:30, kod dondurma 12:30)
| Saat | Kilometre taşı |
|---|---|
| ~16:00 | FLAME kaydı ve indirme; ortamlar (CUDA'lı torch, mediapipe, onnxruntime-gpu, trimesh, opencv; three, tasks-vision, jspdf); mock GLB; API sözleşmesi |
| ~18:00 | **Yürüyen iskelet:** yükle → seviye 0 model → görüntüleyicide döner |
| ~22:00 | Seviye 1 (çok görünümlü fit + doku); 6 temel araç; 6 görünüm; yan yana + perde; dışa aktarma (bütün Must maddeleri) |
| ~03:00 | Profil hizalama + burun inceltme, video, uyarılar, geri al/sıfırla, kronometre + canlı saat |
| ~07:00 | Ekstralar: 6 ek araç, ölçüm, fark haritası, pafta, örtüşme, benzerlik paneli, mobil. **Bundan sonra yeni özellik yok.** |
| 07:00–11:00 | Benzerlik ayarı (en çok puan burada), sağlamlık, hız; ekran kaydıyla test üretimi provası; README ve slaytlar |
| 11:00–12:30 | Sadece hata düzeltme. **12:30: `git tag`** |

**Kesme kriterleri:**
- 03:00'te burun inceltme geliştirme setinde siluet IoU'yu iyileştirmiyorsa bayrak kapatılır ve seviye 1 ile devam edilir.
- 07:00'de süre 60 saniyeyi aşıyorsa sırasıyla iterasyon sayısı, doku çözünürlüğü ve DAViD kare sayısı azaltılır.

**Kesilecekler (zaman yetmezse bu sırayla):** Depth Anything 3 deneyi → pafta → benzerlik paneli → fark haritası → ek araçlar → video → ölçüm çizgileri → burun inceltme.

**Asla kesilmeyecekler:** Kişi 1 akışı, doku, 6 temel araç, yan yana + perde, dışa aktarma, canlı saat.

## En büyük 3 risk
1. **Profil bilgisinin kullanılamaması burnu ortalamaya çeker (A3/A4).** MediaPipe profilde nokta vermiyor.
   - Önlem: siluet tabanlı profil hizalama; yedek olarak face-alignment; video profil kareleri.
   - İlk gün geliştirme setinde MediaPipe'ın hangi açıda koptuğu ölçülür.
   - Sunumda "yalnız FLAME" ve "bizim" profilimiz yan yana gösterilir.
2. **Doku dikiş izi ve renk farkı (A2).**
   - Önlem: görünüm başına renk eşitleme, çok bantlı harmanlama, göz bölgesi yalnız ön fotoğraftan, unlit malzeme.
   - Farklı ışıktaki takım fotoğraflarıyla erken ve sık test.
3. **Gizli sette çökme ya da yavaşlık (0 puan riski).**
   - Önlem: katmanlı B planı, aşama başına zaman sınırı, ısınma.
   - Ekran kaydıyla en az 2 tam prova.
   - Test makinesinde (RTX 5060, Blackwell) CUDA'lı torch ve onnxruntime-gpu ilk saatte doğrulanır. Olmazsa DAViD CPU'da ya da DirectML ile çalışır; fit için 4070'li makine yedek olur.

Diğer riskler:
- FLAME kaydı ve e-posta onayı gecikebilir. Önlem: hemen kaydol, o sırada seviye 0 ile ilerle.
- FLAME 2023 Open'da UV olmayabilir. Önlem: xatlas.

## Nasıl ölçeceğiz
- **Hız:** backend `timings` alanı. Hedef 30 saniyenin altı, sınır 60 saniye; her saat ölçülür.
- **Benzerlik** (takım fotoğraflarıyla; geliştirme seti git'e girmez):
  - Her görünümde render ile DAViD maskesi arasındaki siluet IoU.
  - Landmark yansıtma hatası (piksel).
  - İsteğe bağlı: yüz bölgesinde render ile fotoğraf arasında LPIPS.
  - İnceltme öncesi ve sonrası karşılaştırılır.
- **mm doğruluğu:**
  - Birim testi: tepedeki yer değiştirme = kaydırıcı değeri (±0,05 mm).
  - Ölçek testi: bir takım üyesinin burun genişliği cetvelle ölçülür ve modeldeki değerle karşılaştırılır.
- **Araç kalitesi:** aralık uçlarında ters dönmüş yüz (normal işareti değişimi) ve kendini kesme kontrolü.

## Puan hedefi (tahmini, ölçülmedi)
| Kriter | Hedef | Dayanak |
|---|---|---|
| A. Benzerlik (40) | 28–34 | Kişiye özgü burun (siluet + normal) ve harmanlanmış doku; saç hacmi yok |
| B. Araçlar (30) | 28–30 | 12 araç, birim testli mm |
| C. Karşılaştırma (20) | 18–20 | Bütün maddeler + örtüşme modu |
| D. Sunum (10) | 8–10 | Lisans tablosu, sınırların açıkça söylenmesi, ölçülmüş süreler |
| Bonus | +35 | 1 dk altı +20, video +5, Kişi 2-3 +10 |
| **Toplam** | **~117–129 / 135** | |

## Araştırma: elenen alternatifler
| Yaklaşım | Neden elendi | Lisans |
|---|---|---|
| Sahne başına Gaussian splatting (3DGS, 2DGS, SuGaR, MILo) | 10–110 dakika sürüyor ve onlarca görünüm istiyor; 3 fotoğrafta geometri çöküyor; mesh ve doku çıkarmak ayrıca dakikalar alıyor | Çeşitli |
| İleri beslemeli Gaussian kafa: LAM, FastAvatar (ICLR 2026) | Saniyeler içinde çalışıyor, ama GLB + doku vermiyor ve burun yine FLAME'den geliyor. FastAvatar CUDA 12.4 ve Python 3.10 istiyor. FFAvatar ve Avat3r'ın kodu yayımlanmadı. | LAM, FastAvatar: Apache-2.0 |
| Görselden 3D: TRELLIS.2, Hunyuan3D 2.1 | Ayrıntı uyduruyor (raporun uyarısı); her seferinde farklı topoloji ürettiği için araçlar sabitlenemiyor. TRELLIS.2 24 GB+ VRAM ve Linux istiyor. | TRELLIS.2: MIT. Hunyuan3D 2.1: ticari değil, AB/UK/Kore'de geçersiz |
| VGGT | 5 GB ağırlık, 8 GB VRAM'de sınırda; geniş açılı 3 yüz fotoğrafındaki başarısı belirsiz | Ağırlıklar NC; Commercial sürüm başvuruyla |
| Skullptor (CVPR 2026) | Kalibre kamera istiyor, Linux ve nvdiffrast gerekiyor, eğitilmiş ağırlık dağıtılmıyor | Yalnız araştırma |
| Pixel3DMM (ICLR 2026) | Görüntü başına yaklaşık 30 sn; MICA'ya bağımlı; Linux odaklı | CC BY-NC |
| MICA, DECA, EMOCA, SMIRK | Tek görüntüden regresyon; burun yine şablon uzayında kalıyor | MICA/DECA/EMOCA NC; SMIRK kodu MIT |
| 3DDFA_V2 (profil noktaları için) | Kodu MIT, ama BFM modeli yalnız akademik kullanıma açık | Karışık |
| Fotogrametri (COLMAP, Meshroom) | 16'dan az görünümde başarısız | — |
| nvdiffrast / pytorch3d | Windows'ta derleme riski; siluet ve normal kayıpları onlarsız yazılabiliyor | — |

**Sonuç:** 3 fotoğraf + 1 dakika + GLB/doku + sabit burun bölgeleri + 8 GB + ticari lisans kısıtlarının hepsini birlikte karşılayan tek yol, şablon fit'i ve hedefli burun inceltmesi.

## Doğrulanması gerekenler (henüz test edilmedi)
- FLAME 2023 Open paketinde UV koordinatlarının ve burun maskesinin bulunduğu (yoksa xatlas ve kendi burun bölgemiz).
- metrical-tracker embedding'inin FLAME 2023 Open topolojisiyle uyumlu olduğu.
- MediaPipe'ın hangi yaw açısında nokta vermeyi bıraktığı (geliştirme setinde); face-alignment'ın 90°'deki doğruluğu.
- DAViD'in ±45° ve profilde burun siluetini ne kadar keskin verdiği.
- RTX 5060'ta CUDA'lı torch (CUDA 12.8+ derlemesi) ve onnxruntime-gpu.
  - Python 3.14 için mediapipe 1.3.0, torch 2.15.0 ve onnxruntime-gpu 1.32.0 wheel'larının varlığı 4070'li makinede `pip --dry-run` ile doğrulandı; kurulum yapılmadı.
- Ölçüm çizgisi normlarının kaynak linkleri:
  - Alın-burun açısı 115–130°
  - Burun-dudak açısı erkekte 90–95°, kadında 95–110°
  - Goode oranı 0,55–0,60

## Organizatöre sorulacaklar
1. Gizli test setinde ±90° profil fotoğrafları da olacak mı?
2. Süre ölçümü nereden başlıyor: dosyaların seçilmesi mi, "Oluştur"a basılması mı? Video işleme süreye dahil mi?
3. FLAME UV düzeni NC doku uzayıyla birlikte geliyorsa, yalnız UV koordinatını kullanmak sorun olur mu?

## Kaynaklar
- FLAME: https://flame.is.tue.mpg.de/ · FLAME-Universe: https://github.com/TimoBolkart/FLAME-Universe
- MediaPipe Face Landmarker: https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker
- MediaPipe'ın yarım veya profil yüzle ilgili konuları: https://github.com/google/mediapipe/issues/4187 · https://github.com/google/mediapipe/issues/3510
- metrical-tracker (MediaPipe→FLAME embedding): https://github.com/Zielon/metrical-tracker
- DAViD: https://github.com/microsoft/DAViD
- face-alignment: https://github.com/1adrianb/face-alignment
- Skullptor: https://github.com/ubisoft/ubisoft-laforge-Skullptor · https://arxiv.org/abs/2602.21100
- Pixel3DMM: https://github.com/simongiebenhain/pixel3dmm
- VGGT: https://github.com/facebookresearch/vggt
- LAM: https://github.com/aigc3d/LAM · FastAvatar: https://github.com/TyrionWuYue/FastAvatar · FFAvatar: https://arxiv.org/html/2605.15320
- TRELLIS.2: https://github.com/microsoft/TRELLIS.2 · Hunyuan3D 2.1: https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1
- SuGaR: https://github.com/anttwo/sugar · 2D-SuGaR: https://arxiv.org/html/2605.00569
- Depth Anything 3: https://github.com/ByteDance-Seed/Depth-Anything-3
- 3DDFA_V2: https://github.com/cleardusk/3DDFA_V2
- MICA: https://github.com/Zielon/MICA · SMIRK: https://github.com/georgeretsi/smirk
- 3D simülasyonun klinik değeri: https://pmc.ncbi.nlm.nih.gov/articles/PMC6382239/ · https://pmc.ncbi.nlm.nih.gov/articles/PMC13530028/ · https://pmc.ncbi.nlm.nih.gov/articles/PMC13441132/

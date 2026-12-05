# Mimari önerisi: Efsun (Claude ile)

Girdi: `00-brief.md`. Durum: öneri; takımın diğer önerileriyle `judge` agent'ı karşılaştıracak.
Ayrıntılı rapor ve görsel şemalar: [Uçtan Uca Mimari Raporu](https://claude.ai/artifact/QpGdmJFPhk1ohb817uX314) · literatür ve lisans taraması: [Literatür Taraması ve Mimari](https://claude.ai/artifact/KEysMDQLqLjLsLgY7kEWAD).
`03-arch-muharrem.md` ile omurgası aynı (FLAME 2023 Open + MediaPipe + iris ölçeği); bu öneri onun üstüne konacak katmanları ve yöntem iyileştirmelerini tanımlıyor, yani hibrite uygun.

## Tek cümlelik fikir ve neden farklı
FLAME 2023 Open'ı **şekil sınırı değil koordinat sistemi** olarak kullanıp, telefon fotoğrafının **üç yanıltıcı yanını** (perspektif, dokuya gömülü ışık, görünmeyen taraf) düzelten, burnu **çok açılı kontur + yüzey normalleriyle** kişiye özgü yapan ve araçları **veriden öğrenilmiş anatomik yönler** olarak tarayıcıda anlık çalıştıran bir hat. Kaba ama düzenlenebilir model ~10 sn'de ekranda, tam model ~30 sn'de.

Neden farklı (herkesin kaçıracağı ince sorunlar):
1. **Perspektif burun büyümesi:** 30 cm'den çekilen fotoğrafta burun ~%30 büyük görünür (JAMA Facial Plast Surg 2018, PMC5876805). Zayıf perspektif kullanan takımlar burnu büyük oturtur; biz tam perspektif + odak (EXIF/MoGe-2 FOV) + kamera uzaklığını iris ile birlikte çözüyoruz.
2. **Dokuya gömülü ışık:** Fotoğraftan gelen doku burun sırtındaki parlamayı da taşır; kemer küçültülünce parlama eski yerde kalır, "sonrası" sahte görünür. Biz ışığı SH ile ayırıp görüntüleyicide deforme normallerle yeniden gölgelendiriyoruz.
3. **Görünmeyen taraf:** FLAME'de saç yok (tanınırlık A1 düşer), alttan fotoğraf yok (A4). Silüet güdümlü saç kabuğu + burun altı için AO ve simetrik tamamlama.
4. **Kanıtsız benzerlik:** Profil fotoğrafını dışarıda tutup burun konturu hatasını mm olarak ölçüyoruz; arayüzde "benzerlik aynası" (fotoğraf ↔ aynı kameradan render perdesi).
5. **"Baş dik" tanımı:** Klinik standart Frankfort yatay düzlemi (tragion–infraorbital); standart görünümler ve uç rotasyonu buna göre.
6. **Araçlar:** Genel "tümsek" yerine FLAME'in gerçek burun çeşitliliğinden çıkarılmış ayrıştırılmış yönler: her araç yalnız kendi ölçüsünü değiştirir, diğerleri sabit kalır; otomatik birim testi "1,00 mm uygula → 1,00 mm ölç".

## Bileşen diyagramı

### Uçtan uca
```mermaid
flowchart TB
  subgraph PREP[P - Hazırlık: yarışma başında bir kez]
    P1[FLAME 2023 Open alt bölümlenmiş şablon<br/>maskeler, simetri eşleri, ölçüm köşeleri<br/>MediaPipe→FLAME eşlemesi]
    P2[Veriden öğrenilmiş araç yönleri<br/>+ biharmonik yerellik maskesi]
  end
  subgraph FE1[Tarayıcı - yükleme]
    S0[0 · Kalite kapısı<br/>MediaPipe: poz 0°/±45°, nötr ifade, netlik, ışık]
  end
  subgraph BE[Backend: FastAPI + PyTorch, RTX 5060, modeller önceden yüklü]
    S1[1 · Ön işleme<br/>478 nokta + iris, BiSeNet parse, MoGe-2 normal+FOV,<br/>videodan yaw/netliğe göre 8-12 kare]
    S2[2 · Kamera + ölçek<br/>tam perspektif, PnP, iris+MoGe+FLAME ölçek füzyonu]
    S3[3 · Hızlı FLAME<br/>kapalı formlu poz + kimlik, Frankfort hizası]
    S4[4 · İnce geometri ★<br/>burun konturu + normal, FLAME dışı ofset, saç kabuğu]
    S5[5 · Doku<br/>MRF görünüm seçimi + dikiş düzeltme, SH ışık ayırma, burun altı]
    S6[6 · Araçlar + GLB<br/>12 morph target, birim testi]
    S7[7 · Gaussian katmanı<br/>isteğe bağlı, arka planda]
  end
  subgraph FE2[Tarayıcı - görüntüleyici: React + Three.js]
    S8[8 · Kaydırıcı = mm, SH gölgeleme, 6 kamera,<br/>yan yana + perde, fark haritası, benzerlik aynası, pafta]
  end
  S0 --> S1 --> S2 --> S3 --> S4 --> S5 --> S6
  S5 --> S7
  P1 -.-> S3
  P2 -.-> S6
  S3 -- "GLB v0 ~10 sn" --> S8
  S6 -- "GLB v1 ~30 sn" --> S8
  S7 -. "splat katmanı" .-> S8
  S4 -. "başarısızsa 3'ün mesh'i" .-> S5
```

### Kişiye özgü burun (aşama 4)
```mermaid
flowchart LR
  V1[Ön foto] --> C1[Noktalar + burun maskesi] --> F1[Genişlik, kanat tabanı, orta hat]
  V2[±45° foto] --> C2[Burun konturu, yanağa karşı] --> F2[Sırt çizgisi, uç çıkıklığı]
  V3[±90° profil, varsa] --> C3[Profil konturu, arka plana karşı] --> F3[Kemer, uç rotasyonu, nazal açılar]
  V4[Tüm fotoğraflar] --> C4[MoGe-2 yüzey normalleri] --> F4[Kemer ve uç kubbesinin iç şekli]
  V5[Video kareleri] --> C5[Her açıda kontur + isteğe bağlı VGGT noktaları] --> F5[Burnun görsel gövdesi]
  F1 & F2 & F3 & F4 & F5 --> OPT[Burun ofseti δ<br/>Laplacian düzgünlük, sınırda δ=0, simetri önseli,<br/>görünüm güveniyle ağırlık]
  OPT --> OUT[Kişinin kendi burnu<br/>doğrulama: profil dışarıda, kontur hatası mm]
```

### Doku ve görünüm katmanları
```mermaid
flowchart LR
  A[Üçgen başına en iyi foto<br/>MRF: netlik, açı] --> B[Renk seviyeleme + yerel Poisson] --> C[SH 9 katsayı<br/>albedo = renk / gölge] --> D[Burun altı AO + simetri<br/>kalan: pull-push]
  D --> GLB[GLB: baseColor gölgeli doku<br/>extras: albedo + SH]
  GLB --> R[Görüntüleyici her kare:<br/>geometri + morph → renk = albedo × SH deforme normal<br/>→ isteğe bağlı Gaussian katmanı]
```

### Burun araçları
```mermaid
flowchart LR
  subgraph Hazirlik[Bir kez]
    O1[Binlerce FLAME kafası] --> O2[6 ölçüm: kemer, çıkıklık,<br/>rotasyon, 3 genişlik] --> O3[J·d = e_k, en küçük normlu d<br/>diğer ölçümler sabit] --> O4[Biharmonik yerellik maskesi]
  end
  subgraph Kisi[Kişi başına]
    K1[Kişinin mesh'ine 12 birim alan<br/>yedek: genel biharmonik] --> K2[Birim testi: 1,00 mm uygula, ölç] --> K3[GLB morph target]
  end
  subgraph Tarayici[Tarayıcı her kare]
    T1[Kaydırıcı: influence = mm<br/>derece aracı: pivot dönüş] --> T2[Canlı ölçüm: nasolabial, nasofrontal, Goode, uzunluk] --> T3[Araca göre kamera, yan yana, perde, fark haritası]
  end
  O4 --> K1
  K3 --> T1
```

## Teknoloji seçimleri ve gerekçesi
Donanım: RTX 5060 Laptop 8 GB, Windows. Bu yüzden çekirdek hat derleme gerektiren diferansiyellenebilir rasterleştiricilere (nvdiffrast, PyTorch3D) bağlı değil: sil, normal ve nokta kayıpları köşe izdüşümü + Open3D raycast görünürlüğüyle hesaplanıyor.

| Katman | Seçim | Gerekçe | Lisans |
|---|---|---|---|
| Yüz noktaları, poz, iris | MediaPipe Face Landmarker (tarayıcı + Python) | 478 nokta + iris + blendshape + dönüşüm matrisi; ms | Apache 2.0 |
| Kafa şablonu | FLAME 2023 Open | Sabit topoloji → bölgeler, simetri, ölçüm, araçlar bir kez; metrik | CC-BY-4.0 |
| Yüz parse (burun/ten/saç/gözlük) | BiSeNet face-parsing (~13M) | Burun maskesi → kontur kaybı; gözlük/saç uyarısı | Ağırlık MIT; eğitim verisi CelebAMask-HQ araştırma amaçlı → README'de işaretle |
| Normal + FOV + metrik derinlik | MoGe-2 (vits/vitb-normal) | Ticari lisanslı normal ipucu, küçük model 8 GB'a sığar | MIT |
| Oturtma | PyTorch; kapalı formlu ridge + Gauss-Newton, kısa Adam | Hızlı, deterministik | BSD |
| Görünürlük, doku | Open3D raycast, NumPy, OpenCV; kendi MRF + Poisson | Windows'ta hazır; mvs-texturing araştırma lisanslı + patentli olduğu için kendi sürümümüz | MIT / Apache 2.0 |
| Görüntüleyici | Three.js (GLTFLoader/Exporter, morph target, onBeforeCompile SH shader) | Anlık düzenleme, GLB dışa aktarma | MIT |
| Gaussian katmanı (isteğe bağlı) | gsplat + Spark (three.js) | Mesh'e bağlı foto-gerçekçi görünüm | Apache 2.0 / MIT |
| Kamera/nokta bulutu (isteğe bağlı) | VGGT-1B-Commercial | Video kareleri için; 8 GB'ta kare sayısı sınırlı | Kod ticari; commercial checkpoint form ile |
| 2. aşama (isteğe bağlı) | Pixel3DMM | Piksel başına UV + normal | **CC-BY-NC** (beyan) |
| Kullanılmayan | Skullptor (kalibre kamera, FLAME dışı topoloji), LAM/MeshLAM (tek görüntü, burnu uydurur), FLAME doku uzayı (NC), nvdiffrast (NC + Windows derleme), bulut API'ler (foto kuralı), I-JEPA (genel ön eğitim, ince ayrıntıyı atar) | | |

## Model / AI pipeline detayı
**P · Hazırlık (bir kez, yarışmanın ilk saatlerinde):** FLAME şablonu burun ve yüzde 1-2 kez alt bölümlenir; burun alt bölgeleri (radiks, sırt, supratip, uç/domlar, kolumella, kanatlar), kafa derisi maskesi, x-aynası simetri eşleri, ölçüm köşeleri (glabella, nasion, pronasale, subnasale, labrale superius, alar krease, tragion, orbitale) seçilir. Araç yönleri: binlerce FLAME β örneklenir, her birinde 6 ölçüm hesaplanır, burun bölgesi şekil uzayında J·d = e_k'yi sağlayan en küçük normlu d bulunur (k. ölçüm 1 birim değişir, diğerleri sabit); biharmonik maske ile yerelleştirilir. Varyasyonu yetersiz araç (ör. kemer) genel biharmonik deformasyona düşer.

0. **Kalite kapısı (tarayıcı):** MediaPipe dönüşüm matrisinden yaw/pitch (0° / ±45°, ±15° tolerans), blendshape'lerden gülümseme/göz kırpma, Laplacian varyansı ile bulanıklık, yanak parlaklık oranı ile ışık, yüz kutusu oranı. Teknik olmayan Türkçe mesaj; sunucu aynı kontrolü tekrarlar.
1. **Ön işleme:** EXIF döndürme, uzun kenar 1536 px, 478 nokta + iris, BiSeNet parse, MoGe-2 normal + FOV. Video: MediaPipe VIDEO modu ile her karede yaw; −90°…+90° aralığını ~15° adımla kapsayan en net 8-12 kare.
2. **Kamera ve ölçek:** Odak EXIF'ten (35 mm eşdeğeri), yoksa MoGe-2 FOV. FLAME ortalamasına PnP ile başlangıç pozları. Ölçek: iris çapı (HVID ≈ 11,7 mm; yetişkinlerin %95'i 11,0-12,5 mm) + MoGe-2 metrik derinlik + FLAME önseli ters-varyans ağırlıklı birleştirilir; belirsizlik (± mm) GLB'ye yazılır.
3. **Hızlı FLAME:** Poz ve ifade sabitken FLAME kimlik β'ya göre doğrusal → dönüşümlü çözüm: (a) görünüm başına poz Gauss-Newton, (b) tüm görünümlerin MediaPipe→FLAME noktalarıyla β için tek ridge sistemi. 5-10 tur, saniye altı. Görünüm başına küçük ifade. Baş, Frankfort yatay düzlemine hizalanır. Hızlı doku ile **GLB v0** gönderilir → süre sayacı durur.
4. **İnce geometri:** Odak + pozlar demet ayarlamayla düzeltilir. Alt bölümlenmiş yüzeyde FLAME dışı ofset (yüzde küçük, burunda büyük). Kayıplar: burun kontur (mesh'in örtme konturu köşeleri izdüşürülüp parse maskesinin burun sınırına Chamfer), profil konturu, MoGe normali ile görünür köşe normali uyumu (görünümler arası uyuma göre güven), burun noktaları, video karelerinde kontur ve isteğe bağlı VGGT noktaları. Düzenlileştirme: Laplacian, sınırda δ = 0, simetri önseli. Saç kabuğu: kafa derisi köşeleri her görünümde kafa silüetine (saç dahil) normal yönünde itilir. Kayıp artarsa veya üçgen ters dönerse aşama 3 mesh'i kullanılır.
5. **Doku (2048²):** Üçgen başına MRF görünüm seçimi (veri: n·v, netlik, nötr ifade skoru; düzgünlük: komşu aynı görünüm) → global renk seviyeleme + yerel Poisson. Her görünümde SH (9 katsayı, yanak bölgesinden en küçük kareler) → burun maskesinde albedo = renk / gölge, kenarı yumuşatılmış. Burun altı: geometriden AO + sol-sağ simetrik tamamlama; kalan boşluk pull-push + ortalama ten; kafa derisine saç rengi.
6. **Araçlar + GLB v1:** Öğrenilmiş yönler kişinin mesh'ine uygulanır → 12 birim morph target. Otomatik birim testi her araç için 1,00 mm/1° uygular, ilgili mesafeyi/açıyı ölçer, sapma 0,05 mm'yi aşarsa uyarır. GLB extras: ölçüm köşeleri, SH katsayıları, ölçek belirsizliği, 6 kamera, aşama süreleri. v1 sessizce v0'ın yerini alır.
7. **Gaussian katmanı (isteğe bağlı, arka planda):** Mesh üçgenlerine bağlı Gaussian'lar (GaussianAvatars/FlashAvatar tarzı, UV örneklemeli sabit sayı), başlangıç rengi dokudan, yüzeyden küçük ofset sınırı; .spz olarak gönderilir, araçlar mesh'i deforme ettiğinde Gaussian'lar takip eder. Teslim ve jürinin baktığı model yine GLB.

**Tarayıcıda araçlar:** `morphTargetInfluences[i] = değer_mm` (mm birebir); uç kalkıklığı alar krease yakınından geçen sol-sağ eksen etrafında ağırlıklı dönüş (derece); genişlik araçları her tarafa d/2; eğrilik düzeltme tek asimetrik araç; değerler şartname aralıklarına clamp; geri al = değişiklik yığını, sıfırla = tüm influence 0. Renk: `albedo × SH(deforme normal)` shader'ı (öncesi ve sonrası aynı shader + aynı kamera). Fark haritası: analitik yer değiştirme büyüklüğü (mm), vertex color.

## Veri akışı
Tarayıcı fotoğrafları seçer → MediaPipe (tarayıcı) anlık kalite kapısı → `POST /api/jobs` (multipart: on, sag45, sol45, isteğe bağlı sag90, sol90, video) → `GET /api/jobs/{id}/events` (SSE: aşama ilerlemesi + süreler; `model_v0`, `model_v1`, `splats` olayları) → Three.js önce v0'ı, sonra v1'i yükler → kaydırıcılar morph influence'ları değiştirir → karşılaştırma aynı kamerayla iki çizim (scissor) / perde → dışa aktarma: düzenlenmemiş GLB (influence 0) + `changes.json`.

| Uç | Dönüş |
|---|---|
| `POST /api/check-photo` | `{ok, yaw, blur, warnings[]}` (sunucu tarafı tekrar kontrol) |
| `POST /api/jobs` | `{job_id}` |
| `GET /api/jobs/{id}/events` (SSE) | aşama, süre, model hazır olayları |
| `GET /api/jobs/{id}/model.glb?v=0\|1` | GLB |
| `GET /api/jobs/{id}/splats.spz` | Gaussian katmanı (varsa) |
| `GET /api/jobs/{id}/report` | benzerlik karnesi: kontur hatası mm, nokta hatası px, ölçek belirsizliği |
| `DELETE /api/jobs/{id}` | geçici verileri sil |

`changes.json` örneği:
```json
{
  "subject": "kisi1",
  "model": "kisi1_original.glb",
  "scale_uncertainty_mm": 0.3,
  "head_frame": "frankfort",
  "changes": [
    {"tool": "dorsal_hump", "value": -2.5, "unit": "mm", "range": [-4, 2]},
    {"tool": "tip_rotation", "value": 8, "unit": "deg", "range": [-15, 15]}
  ],
  "measurements_after": {"nasolabial_deg": 101.2, "nasofrontal_deg": 131.0, "goode_ratio": 0.57, "nasal_length_mm": 47.8}
}
```
(Sayılar yer tutucu.) Veri yerelde kalır; iş bitince `DELETE` ile silinir; hiçbir bulut servisine gitmez.

## Demo senaryosu (3 dk)
1. **(0:00-0:30)** Takım üyesinin 3 fotoğrafı yüklenir; biri bilerek bulanık → anında Türkçe uyarı; düzeltilir. Sayaç başlar.
2. **(0:30-0:50)** ~10 sn'de düzenlenebilir model; birkaç saniye sonra tam model yerine geçer. Sayaç değeri ekranda.
3. **(0:50-1:20)** "Benzerlik aynası": ±45° ve profil fotoğrafı ile aynı kameradan render arasında perde; burun konturu hatası "0,8 mm" (ölçülen gerçek değer). "Sadece FLAME" ile "bizim burun" profili yan yana.
4. **(1:20-2:10)** Kemer −2 mm → kamera profile döner, parlama da kayar (SH gölgeleme); "ölçülen: 2,00 mm". Uç kalkıklığı +10° → nasolabial açı canlı değişir. Kanat tabanı −2 mm → alt görünüm.
5. **(2:10-2:40)** Karşılaştırma: yan yana + perde, fark haritası, ölçüm çizgileri, pafta PDF.
6. **(2:40-3:00)** Dışa aktarma GLB + JSON; "perspektif düzeltme" slaytı: aynı yüz 30 cm ve 1,5 m kamerasından.

## 4 kişilik iş bölümü
| Kişi | Görev | Bağımsız başlamak için |
|---|---|---|
| Efsun (AI) | P hazırlık (maskeler, araç yönleri), aşama 2-4 (kamera, ölçek füzyonu, kapalı formlu FLAME, burun konturu + normal, saç kabuğu), benzerlik karnesi | FLAME dosyaları + takım fotoğrafları |
| Backend | Aşama 1 ve 5 (parse, MoGe, MRF doku, SH, burun altı), aşama 6 paketleme, SSE iş akışı, süre ölçümü, B planı | FLAME ortalamasıyla doku ve GLB hattı hemen |
| Frontend | Yükleme + tarayıcı kalite kapısı, Three.js görüntüleyici, 6 kamera, karşılaştırma, SH shader, mobil uyum, benzerlik aynası | Mock GLB (FLAME ortalaması + sahte morph) |
| Entegrasyon + sunum | Araç kaydırıcıları, ölçüm çizgileri, fark haritası, pafta, birim testi, 3 kişilik test betiği, ekran kaydı, slaytlar; vakit kalırsa Gaussian katmanı | Mock GLB + `changes.json` şeması |

**Kilometre taşları:** M0 17:00 ortam (FLAME, MediaPipe, BiSeNet, mock GLB) · M1 21:00 uçtan uca v0 (puan sıfırlanma riski kapanır) · M2 02:00 tüm Must (F1-F12) · M3 07:00 bonuslar (video, ek araçlar, ölçüm, fark, pafta, SH; tam model <60 sn ölçüldü) · 07:30 sonrası yeni özellik yok · M4 10:30 dev setinde toplu test + README + slayt · 11:30 prova · 12:30 kod dondurma.

**Kesilecekler (sırayla):** Gaussian katmanı → VGGT → Pixel3DMM → saç kabuğu → pafta → ek araçlar. Asla kesilmeyecek: Kişi 1 akışı (v0), 6 temel araç, yan yana + perde, dışa aktarma.

## En büyük 3 risk
1. **Kişi 1 modelinin çıkmaması (puan sıfır).** Önlem: iki aşamalı teslim (v0 ~10 sn, v1 ~30 sn); her aşamanın yedek yolu (4 başarısız → 3'ün mesh'i; MRF başarısız → ağırlıklı ortalama; öğrenilmiş araç başarısız → biharmonik); HEIC/MOV/EXIF dönüşümü; tek komutla 3 kişi üreten betik.
2. **Burnun ortalamaya kayması (A3/A4).** Önlem: kontur + normal + profil kayıpları, FLAME dışı ofset; profil fotoğrafını dışarıda tutan doğrulama ile erken ölçüm. Parse maskesi ±45°'de bozulursa güven eşiği ile normal + nokta kayıplarına yaslan.
3. **RTX 5060 + Windows uyumluluğu ve hız.** Önlem: çekirdek hat derleme gerektiren kütüphanesiz (rasterleştirici yok); MoGe-2 küçük model; VGGT ve gsplat isteğe bağlı ve son sırada (Blackwell + Windows'ta CUDA derlemesi riskli). Yavaşsa iterasyon ve doku çözünürlüğü düşer, hedef <3 dk'ya iner; v0 yine ~10 sn.

## Doğrulanması gerekenler
- FLAME 2023 Open paketindeki UV koordinatları ve MediaPipe embedding dosyası (lisansı dahil).
- FLAME β uzayında 6 burun ölçümünün öğrenilebilir varyasyonu (özellikle kemer).
- MoGe-2 normallerinin ±45° burun bölgesinde güvenilirliği; BiSeNet burun maskesinin ±45°'deki kalitesi.
- RTX 5060'ta tam hattın süresi (hedef v0 ~10 sn, v1 ~30 sn).
- Klinik açı referansları: nasolabial ideal erkek 90-95°, kadın 100-105° (PMC6505355); Goode oranı ~0,55.

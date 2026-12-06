# ARCHITECTURE: Fotoğraftan 3D Burun Simülasyonu (Pro Sicht)

Durum: **KESİN KARAR** (hakem, 5 Aralık 2026). Girdi: `docs/council/00-brief.md` + 4 öneri (Muharrem, Efsun, Talha, Ramazan'ın 3 PDF'i).
Bu dosya projenin tek mimari kaynağıdır. API sözleşmesinin özeti `AGENTS.md`'de; ayrıntısı burada (§12).

İçindekiler
1. Karar özeti
2. Puanlama (jüri kriterleri)
3. Seçim: hibrit ve parçaların kaynağı
4. Red-team itirazları ve çözümleri
5. Nihai mimari (diyagram, teknoloji, hat)
6. F1-F19 kapsama tablosu
7. 12 burun aracı: uygulama ayrıntısı
8. Önerilerin hiçbirinin ele almadığı boşluklar
9. Teknik riskler ve B planları
10. Lisanslar
11. Önerilerin çeliştiği noktalar ve kararlar
12. API sözleşmesi ve JSON şemaları
13. İş bölümü (4 kişi) ve mock'larla bağımsız başlangıç
14. Saatlik yol haritası, kontrol noktaları, kesme kriterleri
15. Demo senaryosu ve jüri soruları
16. Bonus fırsatları
17. Ek girdi: komşu alanlar taraması (alınanlar)
18. Araştırma bulguları (doğrulamalar)
19. Yeni girdiler: PR #9 (ortam), PR #10 (açık kaynak), Codex önerisi

---

## 1. Karar özeti

**Fikir ve konumlandırma.** Telefonla çekilmiş 3 fotoğraf (ve varsa video) yerel bir GPU makinesinde ~30 sn içinde **FLAME 2023 Open** sabit topolojili kafa şablonuna çok görünümlü oturtulur. Burun, **profil siluetleri** (±90° fotoğraf veya videonun profil kareleri) ve **DAViD yüzey normalleriyle** ayrı bir aşamada kişiye özgü hale getirilir. Doku fotoğrafların kendisinden, dikişsiz çok bantlı harmanlamayla pişirilir. Ölçek iris çapıyla gerçek mm'ye bağlanır. 12 burun aracı tarayıcıda, sabit topoloji üzerinde önceden hesaplanmış jeodezik ağırlıklarla anlık çalışır ve her kaydırıcının yanında **geometriden ölçülen** değer gösterilir. Çekirdek yığının tamamı ticari kullanıma açık lisanslıdır (Pro Sicht kullanım hakkı açısından önemli). Hiçbir veri internete çıkmaz.

**Kazanan:** Talha'nın önerisi omurga olarak alındı; üstüne Muharrem'in katmanlı B planı, Efsun'un perspektif/ölçek/ölçüm titizliği ve Ramazan'ın iş (job) API'si ile doğrulama disiplini eklendi. **Hibrit.**
Tek cümlelik gerekçe: Talha'nın önerisi, gizli sette en belirleyici bilgi kaynağı olan **profil/video karelerini** ele alan tek öneri; lisansı temiz, Windows'ta derleme gerektirmiyor ve 24 saate sığıyor.

**İskelet kararı:** Mevcut `backend/` (FastAPI) ve `frontend/` (React + Vite) iskeleti **kullanılır**. Ürün bir web demosu (yükle → 3D model → düzenle → karşılaştır → dışa aktar). LLM yok: `anthropic` ve `openai` bağımlılıkları kaldırılabilir. Supabase kullanılmaz (yüz verisi internete çıkamaz).

**İsim-rol eşlemesi belirsiz.** AGENTS.md'de Efsun = AI/model; Üye2/3/4 isimsiz. Muharrem, Talha ve Ramazan'ın hangi rolü aldığı hiçbir belgede yazmıyor. Öneri (ekip ilk 15 dakikada onaylasın): Muharrem = Üye2 Backend (demo/test makinesi RTX 5060 onda), Talha = Üye4 Entegrasyon + araçlar + sunum (12 araç tablosunu ve lisans araştırmasını o yazdı), Ramazan = Üye3 Frontend (3D editör ve iş akışı ekranlarını tasarladı). Eşleme farklıysa yalnız §13'teki isimler değişir; görevler aynı kalır.

---

## 2. Puanlama (brief'teki jüri kriterleriyle)

Puanlar "öneri yazıldığı gibi 24 saatte uygulanırsa beklenen jüri puanı"dır: hem önerinin tavanını hem 24 saatte gerçekleşme riskini içerir. Hiçbiri ölçülmedi; karşılaştırma içindir.

### 2.1 Ana tablo

| Kriter (puan) | Muharrem | Efsun | Talha | Ramazan (3 PDF) |
|---|---|---|---|---|
| A. Benzerlik ve gerçekçilik (40) | 26 | 27 | **29** | 20 |
| B. Burun araçları (30) | 25 | 24 | **27** | 22 |
| C. Karşılaştırma (20) | 16 | 18 | **18** | 14 |
| D. Sunum ve teknik derinlik (10) | 7 | **9** | **9** | 7 |
| **Temel toplam (100)** | 74 | 78 | **83** | 63 |
| Beklenen bonus (en fazla 35) | +25 | +25 | **+30** | +10 |
| **Beklenen toplam (135)** | 99 | 103 | **113** | 73 |
| 24 saatte uygulanabilirlik | Yüksek | Düşük-orta (kapsam çok geniş) | Yüksek | Düşük (nvdiffrast, MICA, iki farklı yaklaşım) |

### 2.2 Kriter başına gerekçe

**A. Benzerlik (40)**
- Muharrem 26: FLAME çok görünümlü fit + yalnız burunda serbest ofset doğru yön. Ama burun inceltmesi yalnız MediaPipe noktaları ve "siluet uyumu"na dayanıyor; MediaPipe'ın profilde nokta vermediği ve ±45°'de burun konturunun yanağa karşı olduğu ele alınmamış. Saç yok (A1).
- Efsun 27: tavanı en yüksek (perspektif düzeltme, kontur + normal, saç kabuğu, MRF doku, SH ışık ayrıştırma). Ama 8-10 bileşenin hepsi 24 saatte bitmez; yarısı kesilince geriye Talha'nınkine yakın bir hat kalır. Risk ayarlı puan bu yüzden düşük.
- Talha 29: profil sorununu açıkça tanımlayıp çözen tek öneri (siluet chamfer ile profil hizalama, video profil kareleri). DAViD tek modelde maske + normal veriyor. Çok bantlı harmanlama A2 için doğru seçim. Saç hacmi yok.
- Ramazan 20: üç PDF iki farklı yaklaşım anlatıyor. İlk ikisi MediaPipe + "ışın uyumu" ile serbest yüzey (tam kafa topolojisi ve burun bölgesi tanımı belirsiz). Üçüncüsü MICA + nvdiffrast; ikisi de ticari değil, nvdiffrast Windows'ta derleme ister. Ölçek sabit IPD = 63 mm (kişiler arası ±3-4 mm, yani ~%6 ölçek hatası).

**B. Burun araçları (30)**
- Muharrem 25: anchor + kosinüs düşüş, 6 temel araç net; ek araçlar ayrıntısız. Öklid mesafesiyle düşüş, kolumelladan üst dudağa taşma riskini açık bırakıyor.
- Efsun 24: veriden öğrenilmiş ayrıştırılmış yönler fikri derin ama FLAME β uzayında kemer gibi ölçülerin yeterli varyasyonu belirsiz (kendisi de "doğrulanmalı" diyor). Yedek biharmonik iyi. Birim testi fikri çok değerli.
- Talha 27: 12 aracın her biri için anchor/yöntem/kamera tablosu, "her seferinde temelden hesapla", birim testi ±0,05 mm, ayna çiftleri. Kusur: eğrilik düzeltme formülü (`x' = x + t·(x_ayna − x)`) t=1'de burnu simetrik değil **aynalanmış** yapar (bkz. §7, düzeltildi).
- Ramazan 22: morph target + Rodrigues dönüşü uygun; deformasyon denetimi (ters üçgen) iyi fikir. Ayrıntı az; ilk iki PDF'te yalnız 6 araç.

**C. Karşılaştırma (20)**
- Hepsi yan yana + perde + 6 görünüm diyor. Talha ve Efsun ayrıca örtüşme modu / benzerlik aynası (fotoğraf ile aynı kameradan render) ekliyor; bu jürinin A puanını gözle verirken işini kolaylaştırır. Ramazan'da ölçüm çizgileri ve pafta yalnız üçüncü PDF'te geçiyor.

**D. Sunum ve teknik derinlik (10)**
- Efsun: perspektif kaynaklı burun büyümesi, Frankfort düzlemi, klinik açı referansları; en güçlü anlatı. Talha: elenen 10 alternatif + lisans tablosu + organizatöre sorular. Muharrem: net ve kısa. Ramazan: veri bölme (fit/doğrulama ayrımı) disiplini çok iyi; ancak lisans tablosunda nvdiffrast'ı BSD-3 olarak yazması yanlış (NVIDIA Source Code License, ticari değil).

**Bonus:** Hız <1 dk (+20) Muharrem, Talha ve hibritte gerçekçi; Ramazan'ın nvdiffrast + 160 iterasyon iddiası (14,3 sn) RTX 5050 üzerinde ölçülmemiş ve Windows derlemesine bağlı. Video (+5): Talha ve Efsun'da hattın parçası; Muharrem'de geç saate bırakılmış. Kişi 2-3 (+10): sağlam yedek seviyeleri olan önerilerde gerçekçi.

### 2.3 İkincil tablo (yenilik / derinlik / uygulanabilirlik / demo / iş değeri, 1-10)

| | Yenilik %25 | Teknik derinlik %25 | Uygulanabilirlik 24 sa %20 | Demo etkisi %20 | İş değeri %10 | Ağırlıklı |
|---|---|---|---|---|---|---|
| Muharrem | 6 | 7 | 9 | 7 | 7 | 7,15 |
| Efsun | 9 | 9 | 5 | 8 | 8 | 7,90 |
| Talha | 7 | 8 | 8 | 8 | 8 | 7,75 |
| Ramazan | 6 | 6 | 5 | 6 | 7 | 5,90 |

Not: Bu genel tabloda Efsun öne çıkıyor çünkü yenilik ve derinlik ağırlığı yüksek. Yarışmayı **brief'teki jüri kriterleri** belirlediği için karar §2.1'e göre verildi; Efsun'un düşük maliyetli derinlik parçaları hibrite alındı (§3).

### 2.4 Güçlü yanlar, zayıf yanlar, riskler

**Muharrem**
- Güçlü: Sade, uygulanabilir, net B planı (MediaPipe yüz ağı + ön foto dokusu ilk 3-4 saatte). Diferansiyellenebilir rasterleştirici yok. Kesilecekler listesi doğru sırada.
- Zayıf: Profilde nokta yok sorunu ele alınmamış; video geç; ölçüm/fark/pafta ayrıntısız; senkron API'de ilerleme göstergesi yok.
- Risk: Burun "FLAME ortalaması + biraz nokta uyumu" olarak kalır → A3/A4 düşük.

**Efsun**
- Güçlü: Gizli sorunları en iyi gören öneri (perspektif, dokuya gömülü ışık, görünmeyen taraf, Frankfort, kanıtlanabilir benzerlik). Birim testi, benzerlik karnesi, kilometre taşları.
- Zayıf: Kapsam 24 saatin çok üstünde (BiSeNet + MoGe-2 + MRF + Poisson + SH + saç kabuğu + öğrenilmiş yönler + Gaussian + VGGT). İki aşamalı v0/v1 teslimi ve SSE ek karmaşıklık. BiSeNet ağırlıkları araştırma amaçlı veriyle eğitilmiş.
- Risk: Her şey yarım kalır; entegrasyon gecenin sonuna sıkışır.

**Talha**
- Güçlü: Profil siluet hizalama + video profil kareleri; DAViD (MIT) ile Pixel3DMM'nin (NC) yerine geçmesi; katmanlı B planı (level alanı); canlı saat; örtüşme modu; 12 araç tablosu; elenen alternatifler; süre bütçesi.
- Zayıf: ±45°'de burun konturu yanağa karşı olduğu için DAViD ön plan maskesi orada burun konturu vermez (öneri bunu "±45° siluet chamfer" diye yazıyor; maske dış sınırı burnu yalnız uç noktada içerir). Eğrilik formülü hatalı. metrical-tracker embedding'i NC. GLB köşe sırası/UV dikişi sorunu yok sayılmış.
- Risk: Profil karesi yoksa (yalnız 3 foto) burun yine noktalara yaslanır. Hibritte bu durum için normal kaybı ve ±45° burun penceresi kenar kaybı var (§5.3).

**Ramazan**
- Güçlü: İş API'si (202 + iş kimliği + durum), hata dalları (A-E), deformasyon denetimi, veri bölme ve saklı profil ile doğrulama, "benzerlik ve hız yalnız gerçek ölçümle raporlanır" ilkesi, "tek değişkeni aç" deney disiplini.
- Zayıf: Üç PDF tutarsız (MediaPipe+OpenCV çekirdeği ile FLAME+MICA+nvdiffrast ayrı yaklaşımlar; RTX 4060 ve RTX 5050 farklı donanımlar). MICA ve InsightFace buffalo_l ağırlıkları ticari değil; nvdiffrast ticari değil ve Windows derlemesi gerekir. IPD 63 mm sabiti. Gaussian PLY katmanı jürinin baktığı GLB'ye puan katmaz.
- Risk: "Yerel rekonstrüksiyon ve GLB/PLY kodu depoda var" ifadesi: brief'e göre **çekirdek akış yarışma süresince yazılmalı**. Önceden yazılmış kod çekirdekte kullanılamaz; yalnız fikir/referans olarak bakılabilir.

---

## 3. Seçim: hibrit ve her parçanın kaynağı

| Parça | Kaynak | Not |
|---|---|---|
| Omurga: FLAME 2023 Open + MediaPipe + çok görünümlü fit, rasterleştiricisiz | Muharrem, Talha, Efsun (ortak) | |
| Profil hizalama siluet chamfer ile; videodan profil kareleri | **Talha** | Gizli sette video veriliyor; A3'ün ana kaynağı |
| DAViD ONNX: ön plan maskesi + yüzey normali | **Talha** | MoGe-2 / Pixel3DMM yerine |
| Burun inceltme: serbest ofset + Laplacian + sınırda sıfır + kabul testi | Muharrem + Talha | Kabul testi Talha'dan |
| Tam perspektif kamera, EXIF odak, perspektif burun büyümesi gerekçesi | **Efsun** | |
| Poz başlangıcı MediaPipe dönüşüm matrisinden | Efsun (kapalı form fikri) + hakem | |
| Frankfort'a hizalanmış kafa çerçevesi | **Efsun** | FLAME şablonundaki tragion/orbitale köşelerinden |
| İris ölçeği + tutarlılık kontrolü + belirsizlik alanı | Muharrem, Talha, Efsun | IPD sabiti (Ramazan) reddedildi |
| Doku: görünürlük ağırlığı, renk eşitleme, çok bantlı harmanlama, göz bölgesi yalnız ön foto | Talha + Muharrem | MRF/Poisson (Efsun) kesildi |
| Unlit malzeme + isteğe bağlı oran tabanlı yeniden gölgeleme | Talha + hakem (Efsun'un SH fikrinin ucuz sürümü) | §8.9 |
| Katmanlı B planı (level 0/1/2) + aşama zaman sınırı | Muharrem + Talha | |
| İş API'si: `POST /api/jobs` → 202, `GET /api/jobs/{id}` yoklama | **Ramazan** | SSE (Efsun) yerine |
| Hata dalları ve deformasyon denetimi | **Ramazan** | |
| Saklı profil ile doğrulama, fit/doğrulama ayrımı | **Ramazan** + Efsun | §8.1 |
| 12 araç tablosu, temelden yeniden hesaplama, birim testi | Talha + Efsun | Eğrilik formülü düzeltildi |
| Jeodezik, önceden hesaplanmış araç ağırlıkları | Hakem | Öklid düşüşün dudağa taşmasını önler |
| Canlı saat + kronometre + aşama süreleri | Talha | Test üretimi ekran kaydı için |
| Benzerlik karnesi + örtüşme modu | Efsun + Talha | |
| Otomatik yuva atama (yanlış kutu tespiti) | Talha | Test üretiminde zaman kazandırır |

**Bilerek dışarıda bırakılanlar:** Gaussian katmanı (Efsun, Ramazan), VGGT, Pixel3DMM, MICA, InsightFace, nvdiffrast/PyTorch3D, MoGe-2, BiSeNet (çekirdekte), veriden öğrenilmiş araç yönleri, MRF görünüm seçimi, Poisson, v0/v1 iki aşamalı teslim (yalnız 05:00'te süre >60 sn çıkarsa açılır), Depth Anything 3.

---

## 4. Red-team itirazları ve çözümleri

`04-red-team.md` yazılmadı; itirazları hakem kendisi çıkardı.

| # | İtiraz | Çözüm |
|---|---|---|
| R1 | "FLAME burnu ortalamaya çeker." | Burun bölgesinde FLAME uzayı dışı serbest ofset; profil siluet + normal + nokta kayıpları; kabul testi (saklı profilde hata düşmezse ofset atılır). Sunumda "yalnız FLAME" ve "bizim" profili yan yana. |
| R2 | "Gizli sette profil fotoğrafı olmayabilir." | Gizli sette **video verileceği** brief'te yazıyor; videonun uç kareleri profil siluetini verir. Video da yoksa: ±45° burun penceresinde kenar kaybı + DAViD normali + noktalar (§5.3). Uyarı: arayüz "profil fotoğrafı eklerseniz burun profili daha doğru olur" der. |
| R3 | "MediaPipe profilde nokta vermez; profil karesi hizalanamaz." | Profil karelerinde şekil sabit tutulup yalnız R, t siluet chamfer ile çözülür; başlangıç yaw = ±90° ve ön fit'in ölçeği. Video karelerinde komşu karelerin pozundan başlatılır. |
| R4 | "±45° fotoğrafta burun konturu arka plana değil yanağa karşı; maske yetmez." | ±45° için siluet kaybı **kullanılmaz**; burun penceresinde DAViD normal haritasının süreksizliğinden (normal açısı farkı > eşik) çıkarılan kenar ile mesh'in örtme konturu arasında zayıf ağırlıklı chamfer + normal kaybı. Kenar güvenilmezse (az piksel) kayıp kapanır. |
| R5 | "mm değeri kurgu; ölçek yanlışsa her şey yanlış." | İki ayrı iddia ayrılır: (1) **Model içi doğruluk**: kaydırıcı 2 mm ise model koordinatlarında tam 2 mm (birim testi ±0,05 mm + arayüzde geometriden ölçülen değer). (2) **Gerçek kişiye ölçek**: iris (±%5-6), tutarlılık kontrolleri, isteğe bağlı elle girilen bilinen ölçü ve cetvelle doğrulama (§8.2). |
| R6 | "RTX 5060 (Blackwell) + Windows'ta CUDA çalışmaz." | Çekirdekte derleme gerektiren paket yok. PyTorch cu130 tekerleği RTX 5060'ta çalıştı (PR #9); olmazsa **tüm hat CPU'da** çalışır (5023 köşe, 300 iterasyon CPU'da saniyeler; DAViD ONNX CPU'da kare başına ~1 sn). Bütçe CPU'da da <60 sn hedefli. |
| R7 | "Doku dikişleri ve renk farkı görünür (A2)." | Görünüm başına kanal kazancı eşitleme, çok bantlı harmanlama, kenar uzaklığı ağırlığı, UV ada kenarı dolgusu (padding), göz bölgesi tek görünümden. §8.3. |
| R8 | "Kişi 1 modeli 10 dk'da çıkmazsa sıfır puan." | Level 2 → 1 → 0 düşüşü, aşama başına zaman sınırı, toplam 120 sn tavan, ısınmış sunucu, iki tam ekran kaydı provası, uyarılar akışı asla durdurmaz. |
| R9 | "Lisans: ürün Pro Sicht'in; NC parça sorun." | Çekirdek yığında NC parça yok (§10). MediaPipe→FLAME eşlemesinin lisansı belirsizse kendi eşlememiz üretilir. |
| R10 | "GLB'ye yazınca köşe sırası değişir, araç indeksleri kayar." | UV dikişlerinde köşeler bölünür; `meta.json` içinde `glb_to_topo` eşlemesi zorunlu, deformasyon topoloji köşelerinde hesaplanıp GLB köşelerine dağıtılır. Testi var (§8.6). |
| R11 | "Unlit malzemede önden genişlik/kemer değişimi görünmez." | Doku köşelerle birlikte hareket ettiği için kanat çizgileri yer değiştirir; ayrıca isteğe bağlı oran tabanlı yeniden gölgeleme (§8.9) ve fark haritası. |
| R12 | "Önceden yazılmış kod kuralı ihlal eder." | Ramazan'ın önceden yazdığı kod çekirdeğe alınmaz; tüm çekirdek bu 24 saatte yazılır, git geçmişi bunu kanıtlar. |
| R13 | "Fotoğraf internete gider." | Tüm hesap yerel; bulut/LLM yok; fotoğraflar iş bitince silinir; örtüşme modu fotoğrafı tarayıcı belleğinden kullanır; `data/` gitignore'da. |
| R14 | "Sağ/sol karışır." | Sözleşmede tanım: `right45` = kişinin **sağ yanağı** görünür (kamera kişinin sağında). Sunucu yaw işaretinden yanlış yuvayı tespit edip uyarır ve otomatik düzeltir. |

---

## 5. Nihai mimari

### 5.1 Sistem diyagramı

```mermaid
flowchart LR
  subgraph FE["Frontend: React + Vite + three.js (tarayıcı)"]
    UP["Yükleme: 3 yuva + profil + video<br/>tarayıcıda MediaPipe poz rehberi<br/>otomatik yuva atama"]
    CLK["Canlı saat + kronometre + aşama süreleri"]
    VW["Görüntüleyici: unlit doku, 6 sabit kamera,<br/>OrbitControls"]
    TL["noseTools.js: 12 araç, temelden hesap,<br/>ölçülen değer göstergesi, geri al/sıfırla"]
    CMP["Karşılaştırma: yan yana + perde,<br/>ölçüm çizgileri, fark haritası, örtüşme"]
    EXP["Dışa aktarma: original.glb + changes.json<br/>+ pafta PDF/PNG"]
    UP --> VW --> TL --> CMP --> EXP
  end
  subgraph BE["Backend: FastAPI, tek GPU işçisi, yerel"]
    API["/api/check-photo, /api/jobs"]
    Q["0. Kalite + noktalar<br/>MediaPipe 478 + poz matrisi"]
    V["1. Video kare seçimi<br/>yaw + netlik"]
    D["2. DAViD ONNX<br/>maske + normal"]
    F["3. FLAME çok görünümlü fit<br/>tam perspektif"]
    P["4. Profil hizalama<br/>siluet chamfer"]
    N["5. Burun inceltme<br/>ofset + kabul testi"]
    S["6. Ölçek: iris<br/>Frankfort hizası"]
    T["7. Doku pişirme<br/>çok bantlı harmanlama"]
    G["8. GLB + meta.json + report.json"]
    API --> Q --> V --> D --> F --> P --> N --> S --> T --> G
  end
  subgraph AS["Hazır varlıklar (bir kez, ilk saatler)"]
    FL["FLAME 2023 Open + UV"]
    MP["MediaPipe → FLAME eşlemesi"]
    TR["tool_regions.json<br/>12 araç: köşe, jeodezik ağırlık, yön"]
    MI["Ayna köşe çiftleri, ölçüm köşeleri"]
  end
  UP -- "multipart" --> API
  G -- "GLB + meta" --> VW
  FL -.-> F
  MP -.-> F
  TR -.-> G
  MI -.-> G
  F -. "hata: level 0" .-> L0["Level 0: MediaPipe yüz ağı<br/>+ ön foto dokusu"]
  N -. "kabul testi başarısız: level 1" .-> S
  L0 -.-> G
```

### 5.2 Teknoloji yığını ve gerekçe

| Katman | Seçim | Gerekçe | Lisans |
|---|---|---|---|
| Yüz noktaları, poz, iris, ifade | MediaPipe Face Landmarker (Python `mediapipe`, tarayıcıda `@mediapipe/tasks-vision`) | 478 nokta + iris + 52 blendshape + dönüşüm matrisi; ms düzeyinde | Apache-2.0 |
| Kafa şablonu | FLAME 2023 Open (5023 köşe) | Sabit topoloji: araç bölgeleri, ayna çiftleri ve ölçüm köşeleri bir kez tanımlanır; metrik | CC-BY-4.0 (kayıt + atıf) |
| Maske + yüzey normali | DAViD (Microsoft) ONNX, `onnxruntime-gpu` (yedek: CPU) | Tek modelde yumuşak ön plan maskesi + normal + göreli derinlik | MIT (kod + model) |
| Fit ve inceltme | PyTorch `2.14.1+cu130` (RTX 5060'ta denendi, PR #9; yedek CPU), Adam; yavaş kalırsa Gauss-Newton (§19.3) | Nokta, chamfer ve normal kayıpları rasterleştiricisiz yazılır → Windows'ta derleme yok | BSD-3 |
| Görünürlük | NumPy z-buffer (üçgen rasterleştirme, `cv2.fillConvexPoly` ile) veya Open3D raycast | Doku ve normal kaybı için görünür köşe/texel | Apache-2.0 / MIT |
| Doku | OpenCV + NumPy: Laplacian piramidi, `cv2.inpaint` | Çok bantlı harmanlama, dikişsiz | Apache-2.0 |
| GLB | `trimesh` (`process=False`) | Gömülü dokulu GLB; köşe sırası korunur | MIT |
| Video çözme | OpenCV (`opencv-contrib-python`, mediapipe ile gelir; `opencv-python` ayrıca kurulmaz; FFmpeg gömülü); yedek `av` (PyAV) | MOV/MP4, HEVC | Apache-2.0 / BSD (FFmpeg LGPL) |
| HEIC | `pillow-heif` | iPhone fotoğrafları | BSD-3 (libheif LGPL) |
| API | FastAPI + uvicorn (mevcut iskelet) | Hazır | MIT / BSD |
| 3D görüntüleyici | three.js (vanilla, React bileşeni içinde): GLTFLoader, OrbitControls, `setScissor` | Çoklu görünüm, perde, ekran dışı pafta çizimi için en az soyutlama; R3F kullanılmaz | MIT |
| Pafta | jsPDF | 6 görünüm × öncesi/sonrası tek sayfa | MIT |
| Birim testi (frontend) | Vitest | `noseTools.js` için "1,00 mm uygula → 1,00 mm ölç" | MIT |
| Ürün içinde LLM | Yok | Konu görüntü + 3D; yüz verisi dışarı çıkamaz | — |

Python sürümü: mevcut `backend/.venv` ilk saatte `import mediapipe, torch, onnxruntime` ile denenir; tekerlek eksikse Python 3.12 ile yeni venv kurulur. Sürümler `requirements.txt`'e `==` ile yazılır.

### 5.3 AI hattı ayrıntısı

Sunucu açılışında tüm modeller yüklenir ve boş bir iş çalıştırılır (ısınma). İşler tek işçi kuyruğunda sırayla çalışır.

**Aşama 0: Kalite ve noktalar (~0,5 sn).** EXIF döndürme, HEIC çözme, uzun kenar 1536 px. MediaPipe: 478 nokta, `facial_transformation_matrixes` → yaw/pitch/roll, blendshape → ifade. Kalite kontrolleri §8.4. Yaw işaretinden yuva doğrulama; ters ise yuvalar değiştirilir ve uyarı yazılır.

**Aşama 1: Video (varsa, ~2-4 sn).** 480p'de ~6 fps örnekle, her karede MediaPipe (VIDEO modu) yaw. Hedef açılar 0°, ±20°, ±45°, ±70° için en net kare (Laplacian varyansı). MediaPipe'ın kaybettiği uç kareler: son izlenen yaw yönüne göre ±90° **profil adayı**. Seçilen kareler tam çözünürlükte yeniden okunur. Toplam görünüm 3-9.

**Aşama 2: DAViD (~0,5 sn GPU / ~3 sn CPU).** Her görünüm için yüz kutusu çevresinden kırpılmış 384² girdide ön plan maskesi ve kamera uzayında normal haritası.

**Aşama 3: FLAME çok görünümlü fit (~2-4 sn).**
- Değişkenler: ortak şekil β (ilk 100-300 bileşen), görünüm başına R, t, ortak odak f, görünüm başına küçük ifade ψ ve çene pozu.
- Kamera: tam perspektif. f = EXIF'teki 35 mm eşdeğeri odaktan; EXIF yoksa 26 mm eşdeğeri önsel ve fit içinde zayıf düzenlileştirmeyle serbest.
- Başlangıç: MediaPipe dönüşüm matrisinden R; t, FLAME ortalamasıyla `cv2.solvePnPRansac`. **Poz yalnız burundan bağımsız çıpalarla çözülür** (göz köşeleri, alın, elmacık, çene; burun noktaları hariç). Böylece burun hatası hem kamerayı hem burnu aynı anda kaydırmaz (Codex önerisi, §19.3).
- Kayıp: MediaPipe→FLAME eşlemeli noktaların izdüşüm hatası (Huber, §17 #3) + β, ψ düzenlileştirme. Sıra: 100 iterasyon **yalnız poz, burun noktaları ağırlık 0**; sonra 200 iterasyon poz + şekil, burun noktaları ×3 (yüz konturu noktaları yalnız görünür tarafta).

**Aşama 4: Profil hizalama (~1-2 sn).** ±90° fotoğraflar ve video profil kareleri: şekil sabit, yalnız R, t optimize edilir. Kayıp: mesh örtme konturunun (komşu yüzlerin n·v işaret değiştirdiği kenarlar) izdüşümü ile DAViD maske sınırı arasında çift yönlü chamfer; burun-alın-dudak penceresi ×5 ağırlık; omuz/boyun hariç (çene seviyesinin altı kırpılır).

**Aşama 5: Burun inceltme (~3-6 sn, bayrakla açılır/kapanır).**
- Değişken: burun bölgesi köşelerine serbest 3D ofset δ (~250-400 köşe). Bölge, hazır `FLAME_masks.pkl`'den değil, şablonda pronasale'den jeodezik yarıçapla kendimiz seçilir (§18.1). Bölge kenarında δ yumuşak ağırlıkla 0'a iner.
- Kayıplar: (a) profil karelerinde burun penceresi siluet chamfer; (b) ±45° burun penceresinde normal süreksizliği kenarına zayıf chamfer (R4); (c) görünür köşelerde DAViD normali ile mesh normali arasında 1 − cos; (d) burun noktalarının izdüşüm hatası; (e) Laplacian düzgünlük; (f) zayıf simetri (eğriliği silmemek için düşük ağırlık); (g) ters üçgen cezası.
- **Kabul testi:** saklı tutulan görünümde (§8.1) burun konturu hatası düşmüyorsa veya ters üçgen varsa δ atılır, level 1 kullanılır.
- **Uygulama (`pipeline/nose_refine.py`, 5 Aralık):** bölge burun noktalarından 7,5 mm jeodezik (~120 köşe; önce edge_graph 2× hatasıyla "15 mm" yazıyordu), kayıplar (a) profil siluet, (d) nokta, (e) Laplacian (λ=5), (f) simetri, (g) ters üçgen; (b) ve (c) DAViD gelince. İşteki kabul testi: ters üçgen yok, nokta hatası ≤ ×1,1, profil burun penceresi hatası artmıyor, kayma ≤ 4 mm, 12 aracın uç değerlerinde ters üçgen yok. Saklı profil (4 kişi, 8 yön): burun penceresi 0,60 → 0,52 mm, 8/8 iyileşme → K4 ölçütü sağlandı, bayrak açık.

**Aşama 6: Ölçek ve hizalama (~0,1 sn).** İris çapı (§8.2) ile metrik ölçek; FLAME şablonundaki tragion ve orbitale köşelerinden Frankfort düzlemi; orta sagital düzlem X=0. Model bu çerçeveye taşınır.

**Aşama 7: Doku (~3-6 sn).** FLAME UV (2048²). §8.3.

**Aşama 8: Çıktı (~0,5 sn).** `model.glb` (metre, gömülü sRGB doku, düzenlenmemiş), `meta.json` (§12.5), `report.json` (benzerlik karnesi). İstek sonunda yüklenen fotoğraflar silinir.

### 5.4 Süre bütçesi (tahmini; ilk ölçüm K2'de)

| Aşama | GPU hedefi | CPU yedeği | Zaman sınırı (aşılırsa) |
|---|---|---|---|
| 0 Kalite + noktalar | 0,5 sn | 1 sn | 10 sn → iş hatası (yüz yok) |
| 1 Video | 3 sn | 5 sn | 20 sn → video atlanır |
| 2 DAViD | 0,5 sn | 3-6 sn | 20 sn → normal/siluet kayıpları kapanır |
| 3 FLAME fit | 3 sn | 8 sn | 30 sn → level 0 |
| 4 Profil hizalama | 1,5 sn | 3 sn | 10 sn → profil kareleri atlanır |
| 5 Burun inceltme | 5 sn | 12 sn | 20 sn → level 1 |
| 6 Ölçek | 0,1 sn | 0,1 sn | — |
| 7 Doku | 4 sn | 6 sn | 30 sn → tek görünüm ağırlıklı ortalama |
| 8 GLB | 0,5 sn | 0,5 sn | — |
| Tarayıcıda GLB yükleme | 0,5 sn | 0,5 sn | — |
| **Toplam** | **~18 sn** | **~40 sn** | Tavan 120 sn |

Süre tanımı (organizatöre sorulacak; varsayım): "Oluştur" düğmesine basıştan, düzenlenebilir modelin ilk karesinin ekrana gelmesine kadar. Kronometre bunu ölçer.

---

## 6. F1-F19 kapsama tablosu

"Öneriler" sütunu, dört önerinin o maddeyi nasıl karşıladığını özetler (M = Muharrem, E = Efsun, T = Talha, R = Ramazan). "Hibrit" sütunu nihai durumdur.

| Kod | Gereksinim | Öneriler | Hibrit | Bileşen | Eksik / yapılacak |
|---|---|---|---|---|---|
| F1 | 3 zorunlu fotoğraf yükleme | Hepsi var | **Var** | `Upload.jsx`, `POST /api/jobs` | Sürükle-bırak çoklu dosya + otomatik yuva atama; HEIC desteği |
| F2 | Uygunsuz fotoğrafta anlaşılır uyarı | M, E, T var; R kısmen | **Var** | Tarayıcı MediaPipe + `POST /api/check-photo` | Eşik ve mesaj tablosu hiçbir öneride yoktu → §8.4 |
| F3 | Kişiye özgü 3D kafa, kendi burnu | Hepsi iddia ediyor; kanıt yalnız E, T, R'de | **Var** | Aşama 3-5 | Ölçüm ve kanıt yöntemi §8.1; saç hacmi yok (sınır olarak söylenir) |
| F4 | Fotoğraflardan ten dokusu | Hepsi var | **Var** | Aşama 7 | Dikiş, renk, UV dolgusu, burun altı ayrıntısı §8.3 |
| F5 | Döndürme, yakınlaştırma | Hepsi var | **Var** | OrbitControls (dokunma dahil) | Yakınlaştırma sınırı (min/max mesafe) |
| F6 | 6 temel araç, değer görünür | Hepsi var | **Var** | `noseTools.js` + `tool_regions.json` | Değerin yanında "ölçülen" değer |
| F7 | Araç seçilince referans görünüm | Hepsi var | **Var** | `cameras.js` tween (0,4 sn) | Araç başına görünüm §7 |
| F8 | Öncesi/sonrası yan yana | Hepsi var | **Var** | Tek renderer, iki `setScissor` görüntü alanı, aynı kamera | Etiketler her zaman görünür |
| F9 | Perde | Hepsi var | **Var** | `setScissor` ile bölme, sürüklenebilir tutamak | Dokunmatik sürükleme |
| F10 | 6 standart görünüm tek tık | Hepsi var | **Var** | `cameras.js` | Açı tanımları §12.6; "alt" görünüm için yükseklik −65° |
| F11 | Sıfırla ve geri al | Hepsi var | **Var** | Değişiklik yığını | Yinele (redo) bonus |
| F12 | GLB/OBJ + doku + değişiklik JSON | Hepsi var; şema yalnız E'de | **Var** | `GET /api/jobs/{id}/model.glb`, `changes.json` | JSON şeması §12.7; OBJ+MTL+PNG ek seçenek; teslim zip'i |
| F13 | Video ile model | E, T, R hatta; M geç | **Var** | Aşama 1 | HEVC/MOV çözme riski §9 |
| F14 | 6 ek araç | T, R ayrıntılı; M, E yüzeysel | **Var** | `noseTools.js` | Eğrilik formülü düzeltildi; kök aracının yorumu §7 |
| F15 | Ölçüm çizgileri | M, E, T var | **Var** | `measure.js` (orta hat profil eğrisi) | Ölçüm tanımları §8.7 |
| F16 | mm fark haritası | Hepsi var | **Var** | Köşe rengi, ıraksak renk ölçeği | İşaretli (içe/dışa) gösterim + lejant |
| F17 | 6 görünüm pafta PNG/PDF | M, E, T var | **Var** | Ekran dışı çizim + jsPDF | Kişi adı yerine "Kişi 1", tarih, araç değerleri tablosu |
| F18 | Yüklemeden modele süre | T (canlı saat), E, M kısmen | **Var** | Kronometre + `timings` | Canlı saat başlıkta (ekran kaydı için) |
| F19 | Mobil uyumlu arayüz | M, T var | **Kısmen** | CSS ızgara, dokunmatik kontroller | Kesilecekler listesinde; yalnız düzen + büyük kaydırıcılar |

Özet: Must maddelerinin (F1-F12) tamamı K3 (02:00) kontrol noktasına kadar bitmelidir. Nice maddelerinden F13 ve F18 hattın parçası olduğu için Must gibi ele alınır.

---

## 7. 12 burun aracı: uygulama ayrıntısı

### 7.1 Ortak çatı

- **Topoloji sabittir.** Araç bölgeleri bir kez, FLAME şablonu üzerinde tanımlanır (`tool_regions.json`, Efsun üretir). Kişi başına değişen yalnız köşe konumlarıdır.
- **Ağırlıklar jeodeziktir.** Şablonun kenar grafiğinde Dijkstra ile anchor'a jeodezik uzaklık; `w = wendland(d / r)` (C2 sürekli, r'de sıfır) × burun bölgesi kenar yumuşatması (bölge §18.1'deki gibi kendimiz seçilir). Öklid düşüş kullanılmaz: kolumelladan üst dudağa, kanattan yanağa sızar.
- **Üç deformasyon tipi** (tarayıcıda genel kod):
  - `translate`: `v' = v + w_i · değer · d_i`. `d_i` köşe başına birim yön (backend kişinin geometrisine göre hesaplar).
  - `rotate`: `v' = p + R(a, w_i · değer) · (v − p)`; p pivot, a eksen.
  - `symmetrize`: `v' = v + w_i · (değer/100) · ((v + M(v_ayna))/2 − v)`; M orta sagital düzleme göre yansıtma.
- **Uygulama sırası sabittir ve her değişimde temelden hesaplanır:** symmetrize → tüm translate'ler toplanır → rotate'ler. Birikimli kayma yoktur.
- **Değer = tepe yer değiştirmesi.** Her araçta "probe" (ölçüm) tanımı vardır; w = 1 olan köşede ölçülen nicelik kaydırıcı değerine eşittir. Arayüzde kaydırıcının yanında **geometriden ölçülen** değer gösterilir (kaydırıcının yankısı değil).
- **Simetri:** yanal araçlarda `d_i = (sign(x_i) · 0,5, 0, 0)`, yani her taraf Δ/2, toplam genişlik değişimi Δ. Ayna çiftleri `meta.mirror` ile.
- **Araçlar arası bağlantı (6 Ara):** bir araç burnun fiziksel olarak bağlı başka bir kısmını da oynatır. (1) Aracın kendi alanında: uç çıkıklığı ve kalkıklığında supratip %50 izler; supratip çukurunda uç %20, kolumellada uç %40; uç daraltma ucu 0,25 mm/mm öne; kanat tabanı lobülü ~%50 taşır. Kemer → uç: sırt 1 mm inince uç lobülü 0,40 mm geri (sponsorun referans videosu: kemer −1,4…−7,35 mm boyunca uç / sırt tepesi oranı sabit; sırt profili tepesi kök→uç ekseninde ~0,35); kök ve dudak sabit. Klinik dayanak: septal açı ucun destek yapılarından; sırtla iner. (2) Tek kural, isteğe bağlı `coupled` alanıyla: ucu kanat tabanına Δd yaklaştıran her araç her kanadı 0,33·Δd dışa açar (kanat boyu sabit; uç çıkıklığı, kalkıklığı, uzunluk, uç genişliği, kolumella, supratip). `coupled = {vertices, vectors}` aracın tipinden bağımsız `v' = v + değer · vektör` ekler. Kök ve sırt genişliği (kemik) ve kanadı kendisi tanımlayanlar (kanat tabanı, açıklığı, eğrilik) bağlanmaz. Kaynak: `pipeline/tools.py` `COUPLING`; ölçümler `docs/progress/muharrem.md`.
- **Sınırlama:** değerler brief aralığına clamp. Her değişimden sonra ters dönmüş üçgen kontrolü (yüz normali işaret değişimi); varsa son geçerli değerde kalınır ve küçük bir uyarı gösterilir (Ramazan'ın D dalı).
- **Normaller** her değişimde yeniden hesaplanır, ama `computeVertexNormals` **kullanılmaz**: UV dikişinde bölünmüş köşelerde kırık üretir. Normal topo (FLAME) yüzleri üzerinden topo köşelerine biriktirilir, normalize edilir ve `n[g] = topoN[glb_to_topo[g]]` ile GLB köşelerine dağıtılır (§18.4). UV değişmez, doku bozulmaz.
- **Yerel burun çerçevesi** (backend hesaplar, `meta.nose_frame`): X = kafa çerçevesinin X'i (kişinin solu); sırt ekseni s = normalize(pronasale − nasion); sagital normal n_s = normalize(X × s) yönü öne bakacak şekilde.

### 7.2 Araç tablosu

| # | Araç (id) | Seviye | Tip | Bölge / anchor | Yön ve formül | Probe (birim testi) | Kamera | Durum |
|---|---|---|---|---|---|---|---|---|
| 1 | Burun sırtı kemeri (`dorsal_hump`) | Temel | translate | Sırtın orta üçte biri; tepe = nasion-pronasale doğrusuna en uzak orta hat köşesi (rhinion çevresi) | d = n_s (sagital normal); w sırt boyunca kosinüs penceresi × yanal düşüş (orta hatta 1, yan duvar altında 0) | Tepe köşesinin sırta dik (n_s) mutlak inişi = değer (6 Ara: uç da oynadığı için kök-uç doğrusuna uzaklık yerine) | Sağ profil | Var; kemersiz burunda tepe "rhinion" anchor'ına düşer |
| 2 | Uç çıkıklığı (`tip_projection`) | Temel | translate | Uç lobülü (domlar, infratip, kolumella üstü); kanat tabanı w=0 | d = +Z (Frankfort'a göre öne) | Pronasale Z değişimi = değer | Sağ profil, alt | Var |
| 3 | Uç kalkıklığı (`tip_rotation`) | Temel | rotate | Uç lobülü + kolumella; sırtın alt üçte birinde azalan w | Eksen = X, pivot = orta hatta alar-yüz birleşim noktası (alar crease alt noktalarının ortası, subnasale seviyesi) | Pivot→pronasale vektörünün sagital düzlemdeki açı değişimi = değer (°); nasolabial açı ayrıca canlı gösterilir | Sağ profil | Var |
| 4 | Uç genişliği (`tip_width`) | Temel | translate | Domlar (uç tanımlayıcı noktalar) çevresi | d = (sign(x)·0,5, 0, 0) | Sol-sağ dom köşeleri arası X mesafesi değişimi = değer | Ön, alt | Var |
| 5 | Kanat tabanı genişliği (`alar_base_width`) | Temel | translate | Alar crease alt noktaları; düşüş yanağa 5-8 mm uzanır | d = (sign(x)·0,5, 0, 0) | Sol-sağ alar crease köşeleri arası mesafe değişimi = değer | Ön, alt | Var |
| 6 | Burun sırtı genişliği (`dorsal_width`) | Temel | translate | Sırt yan duvarları, üst ve orta üçte bir; orta hat w≈0, sırt estetik çizgilerinde w=1 | d = (sign(x)·0,5, 0, 0) | Orta sırt seviyesinde sol-sağ sırt çizgisi köşeleri arası mesafe = değer | Ön | Var |
| 7 | Burun kökü (`radix`) | Ek | translate | Nasion çevresi; glabella ve iç kantus w→0 | d = +Z | Nasion Z değişimi = değer | Sağ profil | Var. Brief "gözler arası başlangıç yüksekliği" diyor: kök **çıkıklığı** (öne/geri) olarak yorumlandı; jüri sorarsa söylenir |
| 8 | Burun uzunluğu (`nasal_length`) | Ek | translate | Uç lobülü + alt sırt; nasion w=0 | d = s (sırt ekseni) | Nasion-pronasale mesafe değişimi = değer | Sağ profil | Var |
| 9 | Delikler arası köprü (`columella_show`) | Ek | translate | Kolumella alt kenarı; burun delikleri iç kenarı azalan | d = −Y (aşağı) | Kolumella en alt köşesinin Y değişimi = −değer | Sağ profil, alt | Var |
| 10 | Kanat açıklığı (`alar_flare`) | Ek | translate | Kanat kenarının en dış noktası (alar rim); kanat tabanı w düşük | d = (sign(x)·0,5, 0, 0) | En geniş kanat noktaları arası mesafe değişimi = değer | Alt, ön | Var |
| 11 | Eğrilik düzeltme (`deviation_correction`) | Ek | symmetrize | Tüm burun; maske kenarında 0 | **Düzeltilmiş formül:** ayna çiftinin ortalamasına doğru (Talha'daki `x + t(x_ayna − x)` burnu aynalar, simetrik yapmaz) | %100'de burun köşelerinin X-ayna asimetrisi ≈ 0 | Ön | Var; simetri düzlemi yüz noktalarından (glabella, filtrum, çene, göz ortası), burundan değil |
| 12 | Uç üstü çukurluğu (`supratip_break`) | Ek | translate | Supratip: uç tanımlayıcı noktanın 4-8 mm üstü, orta hat | d = yüzey normali (şablon normaliyle sabitlenmiş) | Supratip köşesinin normal yönünde yer değiştirmesi = değer | Sağ profil, sağ 45° | Var |

**Eksik kalanlar ve dürüst sınırlar:**
- Araçlar geometrik deformasyondur, kıkırdak/kemik modeli değildir. "Anatomik olarak makul" kısıtı ağırlık şekli ve aralık sınırıyla sağlanır, biyomekanik simülasyon yoktur.
- Uç kalkıklığında w'nin sırta doğru azalması, aralık uçlarında (±15°) supratipte hafif kıvrım yapabilir; aralık uçlarında görsel kontrol (K3) zorunlu.
- Kanat tabanı ile kanat açıklığı bölgeleri örtüşür; ikisi aynı anda uçlarda kullanılırsa toplam etki görsel kontrol ister.
- Veriden öğrenilmiş ayrıştırılmış yönler (Efsun) bu sürümde yok; bir araç diğer ölçüyü de biraz değiştirebilir (ör. uzunluk aracı çıkıklığı artırır). Sunumda sınır olarak söylenir.

### 7.3 Doğrulama

- `frontend/src/tools/noseTools.test.js` (Vitest): her araç için +1, −1, min, max değerlerinde probe hatası < 0,05 mm / 0,1°; ters üçgen yok; w=0 bölgesinde köşe hareketi 0.
- Mock (FLAME ortalama kafa) + takımın 2 gerçek fit'i üzerinde çalıştırılır. Gerçek fit'ler repoya girmez; test yalnız yerelde koşar (`TEST_FITS_DIR` ortam değişkeni).

---

## 8. Önerilerin hiçbirinin (tam olarak) ele almadığı boşluklar

### 8.1 Kişiye özgü burun doğruluğu: nasıl ölçülür ve kanıtlanır

Jüri otomatik ölçüm yapmıyor ama "ortalama burun değil" iddiasını kanıtlamamız gerekiyor (jüri sorusu 4). Plan:

1. **Geliştirme seti (ilk 1 saat, yerel, git dışında):** 4 takım üyesinden her biri için ön, ±45°, ±90° fotoğraf ve 8 sn video, aynı telefonla. `C:\pro-sicht-dev\` gibi repo dışı bir klasörde durur.
2. **Fit/doğrulama ayrımı (Ramazan'ın disiplini):** fit yalnız zorunlu 3 fotoğraf (+ video) ile yapılır. ±90° fotoğraflardan biri **saklı** tutulur ve yalnız ölçüm için kullanılır. Aynı fotoğraf hem fit hem kanıt için kullanılmaz.
3. **Metrikler (`report.json`, arayüzde "Benzerlik karnesi"):**
   - Burun profil kontur hatası (mm): saklı profilde, burun penceresinde (nasion-subnasale arası), render konturu ile DAViD maske konturu arasında çift yönlü ortalama chamfer. Piksel → mm: `mm/px = Z_burun / f_px`.
   - Siluet IoU (görünüm başına).
   - Nokta izdüşüm hatası (piksel, gözlerarası mesafeye normalize).
4. **Ablasyon (sunum slaytı):** aynı kişide (a) FLAME ortalaması, (b) yalnız nokta fit'i, (c) + profil, (d) + normal. Her biri için profil kontur hatası. Beklenen: (a) > (b) > (c) ≥ (d). Bu tablo jüri sorusu 4'ün cevabıdır.
5. **Fiziksel doğrulama (15 dk):** her takım üyesinde cetvel/kumpasla kanat tabanı genişliği ve nasion-uç uzunluğu ölçülür, modeldeki değerle karşılaştırılır (hedef ±2 mm). Ölçek doğrulamasının da kanıtı.
6. **Örtüşme modu:** girdi fotoğrafı ile aynı kameradan çizilmiş render üst üste, opaklık kaydırıcılı. Jüri burnu gözle karşılaştırır.

Kesme kriteri: K4'te (05:00) burun inceltmesi geliştirme setinin en az 3/4 kişisinde saklı profil hatasını düşürmüyorsa bayrak kapatılır (level 1).

### 8.2 Ölçek kalibrasyonu

- **Birincil:** MediaPipe iris noktaları (her gözde 5) → iris çapı piksel. Yalnız ön fotoğraf ve ±45°'de kameraya yakın göz kullanılır (eğik göz elips olur). Görünür iris çapı (HVID) ≈ 11,7 mm, SS ≈ 0,5-0,6 mm (Martin & Holden 1982: 11,64 ± 0,49; yetişkinlerin büyük kısmı 11,0-12,5 mm; etnik fark ~%2; bkz. §18) → tek ölçümde ~±%5-6 belirsizlik.
- **Derinlik:** iris ölçeği yalnız göz derinliğinde geçerlidir; tam perspektif fit ile kamera-göz uzaklığı birlikte çözülür. Zayıf perspektif kullanılmaz (Efsun'un uyarısı: 30 cm'den çekimde burun ~%30 büyük görünür).
- **Tutarlılık kontrolleri** (uyarı verir, durdurmaz): iç kantuslar arası 26-38 mm, dış kantuslar arası 80-105 mm, FLAME fit'inin kendi metrik ölçeği ile iris ölçeği farkı < %10. Fark büyükse iki ölçeğin ters-varyans ağırlıklı ortalaması alınır.
- **İsteğe bağlı elle ölçü:** yükleme ekranında "bilinen ölçü (isteğe bağlı): göz bebekleri arası mm" alanı. Girilirse iris ölçeğinin önüne geçer.
- **Belirsizlik** `meta.scale.uncertainty_pct` olarak yazılır ve arayüzde gösterilir ("ölçek ±%5-6").
- Ramazan'ın sabit IPD = 63 mm kabulü reddedildi: kişiler arası standart sapma ~3,5 mm, yani ~%6 sistematik hata.

### 8.3 Doku dikişleri

1. **Texel → görünüm ağırlığı:** `w = max(0, n·v)^4 × maske kenar uzaklığı (8-20 px rampa) × netlik × (göz/ağız bölgesi ise yalnız ön fotoğraf = 1, diğerleri 0)`.
2. **Görünürlük:** z-buffer, %1 derinlik toleransı; kendini örten kanat/yanak bölgeleri.
3. **Renk eşitleme:** ön fotoğraf referans; her görünüm için örtüşen görünür ten texel'lerinde kanal başına kazanç + ofset (en küçük kareler, aykırı %10 atılır).
4. **Çok bantlı harmanlama:** 5 seviyeli Laplacian piramidi, ağırlıklar Gauss piramidinde.
5. **UV adası kenarı dolgusu:** atlas ada sınırlarından dışarı 16 px dilatasyon (mipmap'te siyah dikiş çizgisini önler). Önerilerin hiçbirinde yoktu.
6. **Burun altı ve kapalı bölgeler:** burun altı ±45° ve alt yüzden kısmen görünür; görünmeyen texel'ler önce X-ayna eşinden (simetrik tamamlama), sonra `cv2.inpaint` (Telea), en son ortalama ten rengi.
7. **Parlama:** örtüşen görünümlerde parlaklığı medyandan çok yüksek olan (speküler) örnek düşük ağırlık alır.
8. **Arka kafa ve saç:** kafa derisi texel'leri ±45° görünümlerdeki saç renginden; arka kafa ortalama saç rengi + hafif gürültü. Saç hacmi yok (§8.10).
9. **Doğrulama:** UV atlası PNG olarak kaydedilir; K2'den sonra her saat 4 kişide görsel kontrol.

### 8.4 Fotoğraf kalite uyarıları (F2)

Tarayıcıda anında (MediaPipe tasks-vision) + sunucuda tekrar. Uyarılar akışı **durdurmaz**; yalnız "yüz bulunamadı" o yuvayı engeller.

| Kod | Kontrol | Eşik (ilk değer; K2'de ayarlanır) | Mesaj (kullanıcıya) |
|---|---|---|---|
| `NO_FACE` | Yüz bulunamadı | — | "Bu fotoğrafta yüz bulamadık. Yüzünüz kadrajın ortasında ve açıkta olsun." (engeller) |
| `MULTI_FACE` | Birden çok yüz | ≥2 | "Fotoğrafta birden fazla kişi var. Yalnız sizin yüzünüzün olduğu bir fotoğraf seçin." |
| `WRONG_ANGLE` | Yaw hedeften sapma | ön \|yaw\|>12°; çapraz 30°-60° dışı | "Bu fotoğraf {yuva} için fazla düz/fazla yan. Başınızı biraz daha {sağa/sola} çevirin." |
| `SWAPPED` | Sağ/sol yer değiştirmiş | yaw işareti ters | "Sağ ve sol fotoğraflar yer değiştirmiş görünüyor; düzelttik." |
| `TILT` | Pitch veya roll | \|pitch\|>15° veya \|roll\|>12° | "Başınızı dik tutun; çene ne yukarı ne aşağı." |
| `BLUR` | Yüz kırpıntısında Laplacian varyansı (256 px'e ölçekli) | < 60 | "Fotoğraf bulanık. Telefonu sabit tutup yeniden çekin." |
| `DARK` / `BRIGHT` | Yüz bölgesi ortalama parlaklık; patlamış piksel oranı | < 70 / > 200; patlamış > %5 | "Işık yetersiz / çok parlak. Yüzünüze eşit ışık gelecek bir yerde çekin." |
| `UNEVEN_LIGHT` | Sol/sağ yanak parlaklık oranı (yalnız ön) | > 1,6 | "Yüzünüzün bir tarafı karanlık. Işığa karşıdan bakın." |
| `SMALL_FACE` | Yüz kutusu yüksekliği / görüntü yüksekliği | < 0,35 | "Yüzünüz küçük görünüyor. Biraz yaklaşın (ama 50 cm'den yakın değil)." |
| `TOO_CLOSE` | İris çapı piksel / görüntü genişliği (perspektif) | yüz kutusu > %95 | "Çok yakından çekilmiş; burun olduğundan büyük görünebilir. Bir adım geri çekilin." |
| `EXPRESSION` | Blendshape: gülümseme > 0,4, göz kırpma > 0,5, ağız açık > 0,2 | | "Nötr ifadeyle, gözler açık ve ağız kapalı çekin." |
| `LOW_RES` | Kısa kenar | < 720 px | "Fotoğraf çözünürlüğü düşük." |
| `GLASSES` | Otomatik tespit yok (BiSeNet çekirdekte değil) | — | Yükleme ekranında kalıcı not: "Gözlüğünüzü çıkarın, alnınız açık olsun." |
| `PROFILE_MISSING` | Profil fotoğrafı ve video yok | — | "Profil fotoğrafı veya kısa video eklerseniz burun profili daha doğru çıkar." (bilgi) |

Ayrıca: dosya tipi (jpg, png, heic, mp4, mov), boyut (foto ≤ 25 MB, video ≤ 200 MB), EXIF döndürme.

### 8.5 Dışa aktarma formatı

- **Teslim paketi (kişi başına):** `kisi1_original.glb` (düzenlenmemiş, gömülü doku, metre), `kisi1_changes.json` (§12.7), `kisi1_pafta.pdf`. İsteğe bağlı: `kisi1_edited.glb` (GLTFExporter ile), `kisi1_original_obj.zip` (OBJ + MTL + PNG, trimesh).
- `original.glb` **sunucudaki dosyanın kendisidir** (tarayıcıda yeniden dışa aktarılmaz); böylece "düzenlenmemiş" garanti edilir ve SHA-256'sı `changes.json`'a yazılır.
- Birimler: GLB metre (glTF standardı), JSON'lar mm ve derece.
- `POST /api/jobs/{id}/export` changes.json ve pafta PDF'ini sunucuya da kaydeder ve tek zip döndürür; test üretiminde hackathon sitesine yüklemeyi hızlandırır.

### 8.6 GLB köşe sırası ve UV dikişleri

FLAME UV'sinde dikişler var; glTF köşe başına tek UV tuttuğu için dikişteki köşeler bölünür, GLB köşe sayısı 5023'ten büyük olur. Çözüm: `meta.topology.glb_to_topo` (GLB köşesi → FLAME köşesi). Araçlar topoloji köşelerinde hesaplanır, GLB köşelerine bu eşlemeyle kopyalanır; bölünmüş köşeler aynı konumu alır, dikiş açılmaz. Frontend `mergeVertices` veya benzeri bir işlem **çağırmaz**. Backend testi: GLB'yi geri okuyup eşlemenin konumları birebir verdiğini doğrular.

### 8.7 Ölçüm çizgisi tanımları (F15)

Orta hat profil eğrisi: X≈0 düzlemine en yakın köşe zinciri (şablonda önceden seçilmiş).
- **Alın-burun açısı (nasofrontal):** glabella-nasion doğrusu ile nasion-rhinion (sırt teğeti) arasındaki açı. Referans 115-130°.
- **Burun-dudak açısı (nasolabial):** kolumella teğeti (subnasale→kolumella noktası) ile subnasale→labrale superius arasındaki açı. Estetik ideal erkek 90-95°, kadın 100-105° (Zojaji 2019 Tablo 1 / Kalantar-Hormozi 2013). Türk nüfus bandı: K 98,9 ± 10,0°, E 97,9 ± 8,8° (Uzun & Özdemir, BJORL 2014, n = 59 K / 56 E).
- **Alın-burun açısı (nasofrontal) bantları:** estetik ideal E 120-130°, K 115-125° (aynı kaynak). Türk nüfus bandı: K 133,2 ± 8,9°, E 123,9 ± 13,2° (BJORL 2014).
- **Uç çıkıklığı (Goode oranı):** alar crease → pronasale (Frankfort'a paralel) / nasion → pronasale. Referans 0,55-0,60, "literatürde yaygın referans" diye etiketlenir (birincil kaynak doğrulanmadı, §18). Cinsiyet ayrımı yok.
- **Burun uzunluğu ölçüm çizgisi:** nasion → subnasale (n-sn) olarak tanımlanır. Goode paydası (nasion → pronasale) ondan ayrıdır. Not: "Burun uzunluğu" **aracı** (#8) brief'teki "kökten uca" tanımına uyar ve nasion → pronasale ile ölçülür; ölçüm çizgisi ile aracın ölçtüğü şey arayüzde farklı adlandırılır ("burun boyu (n-sn)" ve "kök-uç uzunluğu").
- **Burun uzunluğu:** nasion → pronasale, mm.
Görüntü: profil görünümünde 3D çizgi + etiket; değer referans aralıktaysa yeşil, değilse turuncu. Klinik tavsiye değildir; arayüzde "bilgi amaçlı" notu.

### 8.8 Fallback (katmanlı)

| Level | İçerik | Ne zaman |
|---|---|---|
| 2 `refined` | FLAME fit + profil + burun inceltme + doku | Normal yol |
| 1 `flame` | FLAME fit + doku, inceltme yok | İnceltme kabul testi başarısız / zaman aşımı / bayrak kapalı |
| 0 `fallback` | MediaPipe kanonik yüz ağı (468 köşe, UV'li) + ön fotoğraf dokusu; araç bölgeleri MediaPipe indeksleriyle ayrı `tool_regions_mp.json` | FLAME fit hata/zaman aşımı. Puan kaybı büyük ama "model çıktı" şartını korur |

Ek yedekler: GPU yoksa CPU; DAViD yoksa siluet/normal kayıpları kapanır; video çözülemezse video atlanır; doku harmanlama hata verirse ağırlıklı ortalama. **Demo yedeği:** takım üyesinin önceden üretilmiş modeli `backend/data/outputs/demo/` altında (git dışı, kişisel veri); canlı demo çökerse "Örnek modeli aç" düğmesi.

### 8.9 Işık: unlit + oran tabanlı yeniden gölgeleme (Should)

Fotoğraftaki ışık dokuda olduğu için malzeme unlit (`MeshBasicMaterial`), `renderer.toneMapping = NoToneMapping`, doku `SRGBColorSpace`. Sorun: kemer küçültülünce parlama eski yerinde kalır. Ucuz çözüm: shader'da `renk = doku × clamp((n_yeni·l + a) / (n_eski·l + a), 0,7, 1,3)`; `n_eski` orijinal normal (ek attribute), l sabit ön-üst ışık. Düzenlenmemiş modelde oran = 1, yani görüntü birebir fotoğraf dokusu. Efsun'un SH ayrıştırmasının 1 saatlik sürümü. K5'e kadar bitmezse kesilir.

### 8.10 Saç, kulak, arka kafa

FLAME'de saç hacmi yok; A1 (tanınırlık) bundan etkilenir. Çekirdek: saç rengi kafa derisine dokuyla boyanır. Should: "saç kabuğu": kafa derisi köşeleri, ön ve ±45° görünümlerde DAViD ön plan maskesine (saç dahil, çene altı hariç) normal yönünde, ≥ 0 ve düzgün bir skaler ofsetle itilir (aynı chamfer altyapısı, ~2 saat). Kesme kriteri §14.

### 8.11 Koordinat ve yuva tanımları

- Kafa çerçevesi (glTF ile uyumlu, sağ el): **+X kişinin solu, +Y yukarı, +Z kişinin baktığı yön**. Frankfort düzlemi XZ'ye paralel; orta sagital düzlem X=0; orijin iki tragion'un orta noktası.
- `right45` / `right90`: kişinin **sağ** tarafı görünür (kamera kişinin sağında, −X tarafında). Görünüm azimutu θ: kamera konumu = hedef + D·(−sin θ·cos φ, sin φ, cos θ·cos φ). Ön θ=0; sağ çapraz θ=+45; sağ profil θ=+90; sol θ negatif; alt θ=0, φ=−65°.
- Standart görünümlerde dikey FOV 15° (klinik fotoğraftaki uzun odak etkisine yakın, perspektif bozulmasını azaltır); D başı çerçeveye sığdıracak şekilde sabit. Öncesi ve sonrası aynı kamera nesnesiyle çizilir.

### 8.12 Kişisel veri yaşam döngüsü

- Yüklenen dosyalar `backend/data/uploads/{job_id}/`; iş bitince silinir. Çıktılar `backend/data/outputs/{job_id}/`; `DELETE /api/jobs/{id}` ile (arayüzde "Yeni kişi"), en geç `JOB_TTL_HOURS` (varsayılan 6) sonra ve backend açılışında (önceki çalışmadan kalanlar; `PURGE_ON_START=0` ile kapanır) silinir; etkinlik sonunda tümü `backend/scripts/purge_data.ps1` ile.
- `backend/data/` `.gitignore`'a eklenmeli (Üye2; bu belge yalnız karar verir).
- Mock GLB gerçek yüz içermez: FLAME ortalama kafa + düz ten rengi + dama doku.
- Log'larda dosya adı ve EXIF (konum!) yazılmaz; EXIF yalnız odak için okunur, GPS alanları hiç okunmaz.

### 8.13 Test üretimi prosedürü (12:30-13:00)

1. Sunucu 12:15'te açık ve ısınmış; tarayıcı yükleme ekranında; başlıkta canlı saat; ekran kaydı (OBS veya Xbox Game Bar) tüm ekranı ve Windows saatini kapsar.
2. Kişi başına: dosyaları tek seferde sürükle-bırak → otomatik yuva atama → "Oluştur" → model → 2 araç hızlı dene → "Teslim paketi" indir. Hedef kişi başına < 3 dk.
3. Bir kişide hata olursa: aynı dosyalarla tekrar; yine olursa level 0 zorlayan "Güvenli mod" düğmesi.
4. 12:55'te üç zip ve ekran kaydı hazır; 13:00'te yükleme.

---

## 9. Teknik riskler ve B planları

| # | Risk | Olasılık / etki | Azaltma | B planı | Kontrol zamanı |
|---|---|---|---|---|---|
| 1 | RTX 5060 (Blackwell, sm_120) için PyTorch CUDA tekerleği çalışmaz | **Kapandı** (PR #9: cu130 çalışıyor) / orta | Temiz kurulumda `torch.cuda.is_available()` tekrar denenir | Tüm hat CPU'da (bütçe ~40 sn); DAViD CPU veya `onnxruntime-directml` | K0 14:30 |
| 2 | `onnxruntime-gpu` CUDA/cuDNN DLL uyumsuzluğu | Orta / düşük | Önce CPU provider ile çalıştır, sonra GPU | CPU provider (DAViD 384² kare başına ~0,5-1 sn) | K0 |
| 3 | FLAME kaydı/indirmesi gecikir | Düşük-orta / yüksek | 13:30'da kayıt; o sırada level 0 ile ilerle | Level 0 hattı + MediaPipe kanonik ağıyla tüm frontend | K0 |
| 4 | FLAME 2023 Open paketinde UV yok | **Gerçekleşti** (PR #9: pakette UV yok) / yüksek | — | **Ana yol artık `xatlas` ile kendi UV'miz (MIT)**; `vmapping` doğrudan `glb_to_topo` olur (§18.4). photometric_optimization'daki `head_template_mesh.obj` UV'si FLAME 2020 türevi, lisansı belirsiz: kullanılmaz (§19.2) | K0 |
| 5 | MediaPipe→FLAME eşlemesinin lisansı belirsiz/NC | Orta / orta | FLAME indirme sayfasındaki lisans okunur | Kendi eşlememiz: MediaPipe kanonik yüz modelini FLAME ortalamasına ICP + 20 elle seçilmiş nokta ile hizala, her MediaPipe noktası için en yakın üçgen + barisentrik (1 saat, Efsun) | K1 |
| 6 | Burun inceltmesi burnu bozar veya iyileştirmez | Orta / yüksek | Kabul testi, ters üçgen cezası, Laplacian | Level 1 (bayrak kapalı) | K4 05:00 |
| 7 | Profil karesi hizalaması yanlış yerel minimuma düşer | Orta / orta | Videoda komşu karenin pozundan başlat; birden fazla yaw başlangıcı (±80, ±90, ±100) dene, en düşük kayıp | Profil kareleri atlanır | K3 |
| 8 | Video (HEVC/MOV) OpenCV ile açılmaz | Orta / düşük | Geliştirme setinde iPhone + Android videosuyla test | PyAV; o da olmazsa video atlanır, uyarı | K3 |
| 9 | Doku dikişi / renk farkı | Orta / yüksek (A2) | §8.3 | Tek görünüm baskın ağırlık (ön foto yüz, çapraz yanlar) | Her saat K2 sonrası |
| 10 | Süre > 60 sn | Düşük / orta (bonus) | Isınma, iterasyon sayısı, doku 1024², DAViD kare sayısı ≤ 5 | Efsun'un v0/v1 fikri: level 1 hazır olunca model gönderilir, inceltilmiş model sonra değiştirilir (sözleşmede `preview_glb_url` alanı ayrılmış) | K4 |
| 11 | Gizli sette zor kişi (sakal, uzun saç, koyu ten, gözlük izi) | Orta / orta | Geliştirme setini çeşitlendir; eşikleri koyu tende test et | Uyarı + akış devam | K5 |
| 12 | Araçlar aralık ucunda kıvrım/ters üçgen | Orta / orta (B) | Vitest + 2 gerçek fit'te uç değer görsel kontrol | Aralık içinde güvenli sınıra clamp + uyarı | K3 |
| 13 | GLB köşe eşlemesi hatası → dikiş açılır | Düşük / yüksek | §8.6 testi | Dikişsiz tek UV (xatlas'sız) yerine köşe başına doku rengi; son çare | K2 |
| 14 | Demo makinesi çöker / ağ yok | Düşük / yüksek | Her şey yerel; ikinci makinede kurulum provası (Ramazan'ın önerisi) | İkinci makine + önceden üretilmiş modeller | 10:30 |
| 15 | Entegrasyon gecenin sonuna kalır | Orta / yüksek | Sözleşme ve mock'lar 14:30'da sabit; K1'de uçtan uca level 0 | Kesme listesi §14.4 | K1, K2 |

---

## 10. Lisanslar

Ürün kullanım hakkı Pro Sicht'e ait olduğu için **çekirdek yığında ticari kullanıma kapalı (NC) parça yoktur**. NC olanlar ya hiç kullanılmaz ya da isteğe bağlıdır ve README'de işaretlenir.

| Bileşen | Lisans | Ticari kullanım | Durum | Not |
|---|---|---|---|---|
| MediaPipe Face Landmarker (kod + model) | Apache-2.0 | Evet | **Çekirdek** | |
| FLAME 2023 Open | CC-BY-4.0 | Evet (atıf) | **Çekirdek** | FLAME sitesinde doğrulandı. Önceki FLAME sürümleri akademik/NC: **kullanılmaz** |
| FLAME doku uzayı (texture space) | Ayrı doku lisansı (BFM tabanlı, NC) | Hayır | **Kullanılmaz** | Doku fotoğraflardan gelir |
| FLAME köşe maskeleri, MediaPipe gömme dosyası | Sayfada açık lisans yazmıyor | Belirsiz | Kullanılabilir, README'de işaretli | Belirsizlik kalırsa kendi maskelerimiz/eşlememiz (§9 #5) |
| metrical-tracker MediaPipe gömme dosyası | MPG lisansı (NC) | Hayır | **Kullanılmaz** | Talha'nın ilk saat önerisiydi |
| DAViD (kod + ONNX modeller) | MIT | Evet | **Çekirdek** | Repo sayfasında doğrulandı; eğitim verisi SynthHuman CDLA-2.0 |
| PyTorch | BSD-3 | Evet | Çekirdek | |
| ONNX Runtime | MIT | Evet | Çekirdek | |
| OpenCV | Apache-2.0 | Evet | Çekirdek | Gömülü FFmpeg LGPL |
| trimesh, Open3D, NumPy, FastAPI, three.js, React, jsPDF, Vitest | MIT / BSD | Evet | Çekirdek | |
| xatlas | MIT | Evet | Yedek | |
| PyAV, pillow-heif | BSD (FFmpeg/libheif LGPL) | Evet (dinamik bağlama) | Yedek | |
| Pixel3DMM | CC-BY-NC | Hayır | **Kullanılmaz** | |
| MICA | MPI lisansı, NC | Hayır | **Kullanılmaz** | Ramazan PDF 3 |
| InsightFace `buffalo_l` ağırlıkları | Yalnız ticari olmayan araştırma | Hayır | **Kullanılmaz** | Kod MIT ama ağırlıklar NC |
| nvdiffrast | NVIDIA Source Code License (ticari değil; ticari için NVIDIA ile lisans) | Hayır | **Kullanılmaz** | Ramazan PDF'inde "BSD-3" yazması hatalı; ayrıca Windows'ta derleme |
| PyTorch3D | BSD-3 | Evet | Kullanılmaz | Windows derleme riski, gerek yok |
| rembg / U²-Net | MIT / Apache-2.0 | Evet | Gerekirse DAViD yedeği | |
| BiSeNet face-parsing | Kod MIT; ağırlıklar CelebAMask-HQ (araştırma amaçlı veri) ile eğitilmiş | Gri | Kullanılmaz (çekirdekte) | |
| face-alignment | Kod BSD-3; eğitim verileri araştırma amaçlı | Gri | Kullanılmaz | |
| VGGT | Orijinal ağırlıklar NC; Commercial sürüm başvuruyla | — | Kullanılmaz | |
| MoGe-2 | Kod MIT | Evet (ağırlık lisansı doğrulanmadı) | Kullanılmaz | DAViD yerine geçebilir |

README'de lisans tablosu Üye4'ün işidir (K5'e kadar). Doğrulanmadan bırakılan maddeler: FLAME maske/gömme dosyalarının lisansı, MoGe-2 ağırlık lisansı.

---

## 11. Önerilerin çeliştiği noktalar ve kararlar

| # | Konu | Seçenekler | Karar | Gerekçe |
|---|---|---|---|---|
| 1 | Diferansiyellenebilir rasterleştirici | Yok (M, E, T) / nvdiffrast (R) | **Yok** | NC lisans + Windows derleme; kontur/normal kayıpları rasterleştiricisiz yazılabiliyor |
| 2 | Kimlik başlangıcı | FLAME ortalaması + PnP (M, T) / kapalı form (E) / MICA (R) | **Ortalama + MediaPipe poz matrisi + PnP** | MICA NC; kapalı form ek iş, Adam 300 iterasyon zaten saniyeler |
| 3 | Ölçek | İris 11,7 mm (M, E, T) / IPD 63 mm (R) / ölçülen dış kantus (R) / füzyon (E) | **İris + tutarlılık + isteğe bağlı elle ölçü** | §8.2 |
| 4 | Normal ipucu | DAViD (T) / MoGe-2 (E) / Pixel3DMM (M) | **DAViD** | MIT, tek modelde maske + normal, ONNX, Windows |
| 5 | Segmentasyon | DAViD (T) / BiSeNet (E) / rembg (R) | **DAViD** | Ek model yok; BiSeNet ağırlıkları gri lisans |
| 6 | API akışı | Senkron (M, T) / SSE (E) / iş + yoklama (R) | **İş + yoklama (500 ms)** | İlerleme ve aşama süreleri gösterilir; SSE'den basit; senkron isteğin zaman aşımı riski yok |
| 7 | Araç uygulaması | Tarayıcıda alan deformasyonu (M, T) / GLB morph target (E, R) / öğrenilmiş yönler (E) | **Tarayıcıda deformasyon, ağırlıklar `meta.json`'da** | Frontend mock ile bağımsız; GLB "düzenlenmemiş" kalır; birim testi JS'te |
| 8 | Işık | Unlit (T) / SH ayrıştırma (E) | **Unlit + oran tabanlı yeniden gölgeleme (Should)** | §8.9 |
| 9 | Teslim aşaması | Tek model (M, T, R) / v0 + v1 (E) | **Tek model**; v1 > 60 sn olursa v0 açılır | Karmaşıklık; bütçe ~18 sn |
| 10 | Gaussian katmanı | Var (E, R) / yok (M, T) | **Yok** | Jüri GLB'ye bakıyor; 24 saatte ek risk |
| 11 | Saç | Yok (M, T, R) / saç kabuğu (E) | **Should, 04:00 kesme kriterli** | A1'e katkı, maliyet ~2 saat |
| 12 | Uç kalkıklığı pivotu | Subnasale ekseni (M, T, R) / alar crease yakını (E) | **Orta hatta alar-yüz birleşimi, subnasale seviyesi** | Klinik rotasyon merkezine daha yakın; subnasale pivotu kolumellayı ezer |
| 13 | Eğrilik formülü | `x + t(x_ayna − x)` (T) | **Ayna çifti ortalamasına doğru** | T'nin formülü %100'de burnu aynalar |
| 14 | Baş hizası | Nokta tabanlı (M, T) / Frankfort (E) | **Frankfort** (FLAME tragion + orbitale köşelerinden) | Klinik standart, maliyeti düşük |
| 15 | Görüntüleyici | Vanilla three.js (M, T) / R3F (T isteğe bağlı, R) | **Vanilla three.js** | Scissor, ekran dışı pafta ve köşe düzenlemesinde doğrudan kontrol |
| 16 | MediaPipe→FLAME eşlemesi | metrical-tracker (T, NC) / FLAME sayfası (M, E) / kendi | **FLAME sayfasındaki; lisans belirsizse kendi** | §9 #5 |
| 17 | Doku birleştirme | Ağırlıklı ortalama + inpaint (M) / çok bantlı (T, R) / MRF + Poisson (E) | **Çok bantlı + renk eşitleme** | A2 için yeterli, MRF'den çok daha ucuz |
| 18 | Önceden yazılmış kod (R) | Kullan / kullanma | **Çekirdekte kullanılmaz** | Brief: çekirdek akış yarışmada yazılır |
| 19 | Hedef donanım | RTX 5060 (M, E) / 4070 (T yedek) / 4060, 5050 (R) | **Test üretimi RTX 5060 makinesinde** (brief'te Muharrem'in) | Brief'teki takım bağlamı |

---

## 12. API sözleşmesi (ilk taslak, v1)

Taban adres: `http://localhost:8000`. Tüm JSON alanları `snake_case`. Hata gövdesi her yerde aynı:
```json
{ "error": { "code": "NO_FACE", "message": "Ön fotoğrafta yüz bulamadık.", "field": "front" } }
```

### 12.1 Uç noktalar

| Method | Path | İstek | Yanıt | Sahip |
|---|---|---|---|---|
| GET | `/health` | — | `{"status":"ok","gpu":true,"models_loaded":true,"version":"0.1.0","pipeline_mode":"real","headpose":true}` | Üye2 |
| POST | `/api/check-photo` | multipart: `file`; isteğe bağlı `slot` (`front`, `right45`, `left45`, `right90`, `left90`) | §12.2 | Üye2 |
| POST | `/api/jobs` | multipart: `photos` (tekrarlı, 1-24, açısız) ve/veya `front`, `right45`, `left45`, `right90`, `left90`; `photos` ve `video` yoksa `front`, `right45`, `left45` zorunlu; `video` (eksik açılar ya da yalnız video: 15° dilimlerden kareler, `backend/video.py`), `known_ipd_mm`, `subject_label` (isteğe bağlı) | 202 + §12.3 | Üye2 |
| GET | `/api/jobs/{job_id}` | — | §12.4 (500 ms aralıkla yoklanır) | Üye2 |
| GET | `/api/jobs/{job_id}/model.glb` | — | `model/gltf-binary`, düzenlenmemiş | Üye2 |
| GET | `/api/jobs/{job_id}/meta.json` | — | §12.5 | Üye2 (içerik Efsun) |
| GET | `/api/jobs/{job_id}/report.json` | — | §12.8 | Üye2 (içerik Efsun) |
| GET | `/api/jobs/{job_id}/model_obj.zip` | — | OBJ + MTL + PNG (isteğe bağlı) | Üye2 |
| POST | `/api/jobs/{job_id}/export` | JSON: `{"changes": <changes.json>, "pafta_pdf_base64": "..."}` | `{"zip_url":"/api/jobs/{id}/export.zip","files":["kisi1_original.glb","kisi1_changes.json","kisi1_pafta.pdf"]}` | Üye2 |
| GET | `/api/jobs/{job_id}/export.zip` | — | zip | Üye2 |
| DELETE | `/api/jobs/{job_id}` | — | `{"deleted":true}` | Üye2 |

Hata kodları ve HTTP durumları: `NO_FACE` 422, `MISSING_FILE` 422, `BAD_FILE_TYPE` 415, `FILE_TOO_LARGE` 413, `JOB_NOT_FOUND` 404, `JOB_NOT_READY` 409, `PIPELINE_FAILED` 500, `BUSY` 429 (kuyruk dolu). `DELETE` başarılıysa 200 + `{deleted: true}`.

İşletim kuralları (Codex önerisinden, §19.3):
- Sunucu yalnız `127.0.0.1`'e bağlanır; ağdan erişilmez.
- Demo sürümünde `vite build` çıktısı FastAPI'den aynı adresten sunulur (`StaticFiles`); tek süreç, CORS gerekmez. Geliştirmede Vite ve FastAPI ayrı kalır.
- Çıktılar önce `{job_id}/.tmp/` altına yazılır; GLB geri okunup `glb_to_topo` testi geçince klasör atomik olarak yeniden adlandırılır. Yarım dosya hiçbir zaman `done` olarak görünmez.
- Her iş bir iptal bayrağı taşır; işçi her aşama sınırında kontrol eder. `DELETE` gelen işin geç gelen sonucu yayımlanmaz.
- Loglarda dosya adı, EXIF ve yüz noktası yazılmaz (§8.12).

### 12.2 `POST /api/check-photo` yanıtı

```json
{
  "slot": "right45",
  "ok": true,
  "face_found": true,
  "kind": "face",
  "detected_slot": "right45",
  "yaw_deg": 43.8,
  "pitch_deg": -3.1,
  "roll_deg": 1.2,
  "blur": 142.5,
  "brightness": 128.0,
  "face_ratio": 0.52,
  "neutral": true,
  "warnings": [
    { "code": "UNEVEN_LIGHT", "severity": "warn", "message": "Yüzünüzün bir tarafı karanlık. Işığa karşıdan bakın." }
  ]
}
```
`severity`: `info` | `warn` | `block`. Yalnız `block` olan yuva "Oluştur"u engeller.
**Yuvasız kullanım (§9.1, açısız yükleme):** `slot` gönderilmezse `slot: null` döner ve açıyı sunucu bulur. `detected_slot` en yakın adlandırılmış açıdır: `front`, `right45`, `left45`, `right90`, `left90`, `top` (pitch > 25°, üstten), `bottom` (pitch < −25°, çene altı), `back` (yüz yok, baş bandında ten az: arka/üst) ya da `null` (yüz yok, yön çıkarılamadı). Eşikler `POST /api/jobs`'taki yuva atamasıyla aynıdır (`backend/views.py`: ön |yaw| ≤ 20°, 45'ler 20-58°, profil ≥ 58°), yani etiket işin seçeceği yuvayı gösterir. Yüz bulunamazsa `face_found: false`, `kind: "silhouette"`; profil yönü kişi maskesinde ten payından çıkar. Yuvasız modda hiçbir fotoğraf `block` almaz: yüzsüz fotoğraf `NO_FACE` `info` (profil/arka) ya da `warn` (açı belirsiz) olur. Açı uyarıları (`WRONG_ANGLE`, `SWAPPED`) yalnız yuva verilince; `top`/`bottom` fotoğrafına `TILT` verilmez. Geliştirme seti + Talha'nın 10 açısı: 35/35 doğru etiket, ~0,2 sn/fotoğraf.

### 12.3 `POST /api/jobs` yanıtı (202)

```json
{ "job_id": "j_20261205_181203_a1b2", "status": "queued", "created_at": "2026-12-05T18:12:03+03:00" }
```

### 12.4 `GET /api/jobs/{job_id}` yanıtı

```json
{
  "job_id": "j_20261205_181203_a1b2",
  "status": "running",
  "stage": "nose_refine",
  "progress": 0.62,
  "level": null,
  "timings": {
    "quality_s": 0.41, "video_s": 2.8, "david_s": 0.52, "fit_s": 2.9,
    "profile_s": 1.3, "nose_refine_s": null, "scale_s": null, "texture_s": null,
    "export_s": null, "total_s": 7.9
  },
  "warnings": [
    { "code": "SWAPPED", "severity": "info", "message": "Sağ ve sol fotoğraflar yer değiştirmiş görünüyor; düzelttik." }
  ],
  "slots_used": { "front": "front", "right45": "left45", "left45": "right45", "video_frames": 6, "profile_frames": 2 },
  "views_used": [
    { "name": "p00", "file": "IMG_2415.jpg", "kind": "face", "yaw_deg": 1.5, "pitch_deg": 0.1, "side": null,
      "slot": "front", "used": true, "reason": null },
    { "name": "p07", "file": "IMG_2440.jpg", "kind": "silhouette", "yaw_deg": null, "pitch_deg": null, "side": "left",
      "slot": "left90", "used": true, "reason": null },
    { "name": "p08", "file": "IMG_2539.jpg", "kind": "silhouette", "yaw_deg": null, "pitch_deg": null, "side": null,
      "slot": null, "used": false, "reason": "Yüz görünmüyor (arka/üst); çok açılı hat gelince kullanılacak." }
  ],
  "result": null,
  "error": null
}
```
`views_used` (§9.1, `backend/views.py`): yalnız `photos` ile gelen işlerde dolu, yoksa `[]`. Yüz bulunan fotoğrafta MediaPipe açısı (`kind: "face"`); bulunmayanda kişi maskesinde baş bandının iki yarısındaki ten payından profil yönü (`kind: "silhouette"`, `side: "right"|"left"|null`; `right` = kişinin sağ yanı görünür). Bugünkü hat için her yuvaya hedef açıya en yakın fotoğraf atanır (ön |yaw| ≤ 20°, 45'ler 20-58°, profiller ≥ 58° ya da siluet; |pitch| > 25° üst/alt fotoğrafı yuvaya girmez); elle verilen yuva önceliklidir. Ön yoksa en düz yüzlü fotoğraf ön sayılır (`FRONT_GUESSED`; pitch kuralının tek istisnası: önce dik olmayanlar, yoksa dik olan); 45° yoksa `VIEW_MISSING` uyarısı; yüzsüz fotoğraf varken WHENet (`models/whenet/whenet.tflite` + `ai-edge-litert`) kurulu değilse `HEADPOSE_MISSING` (poz önselsiz bulunur, profil/arka hizası kayabilir). Hatta atanan fotoğraflar yuva adıyla (ipucu), kalanlar `inputs["photos"]` ile gider; hiçbir fotoğraf iki kez girmez. N görünümlü hat (`pipeline/views.classify`) hepsini yeniden sınıflandırır; iş bitince `view` (hattaki görünüm adı) ve `used` hattın sonucundan güncellenir (report `views_used` ile dosya adına göre eşleşir). `file` istemcinin dosya adıdır (yalnız bellekte; diske `p00`… yazılır). Toplam en fazla 300 MB (`FILE_TOO_LARGE`, `field: "photos"`); açılamayan fotoğraf atlanır (`reason`), MediaPipe/model hatası işi `PIPELINE_FAILED` yapar. Geliştirme seti: 25/25 + Talha'nın 10 açılı seti 5/5 doğru yuva. **Video** (`backend/video.py`, görev 8): kareler sırayla çözülür, saniyede 4 kare 1024 px'te MediaPipe ile ölçülür, bulanık kare (en keskinin yarısından az Laplace varyansı) seçilmez. Fotoğraf/yuva varsa yalnız eksik yuvalara en yakın açılı kare (tam sette video çözülmez: `VIDEO_UNUSED`, info); yalnız video gelirse her 15° yaw dilimine bir kare. Kareler `pNN` olarak eklenir, `file` = `"video 2.8 sn"`; uyarı `VIDEO_FRAMES` (info). Ölçüm (6 Ara, 4K 6,4 sn video): 10 açı (−57…+72°), refined, profil + burun inceltme kabul, toplam 54,5 sn.
`status`: `queued` | `running` | `done` | `error`. `stage` sırası: `quality`, `video`, `david`, `fit`, `profile`, `nose_refine`, `scale`, `texture`, `export`.
`done` olunca:
```json
"level": "refined",
"result": {
  "glb_url": "/api/jobs/j_20261205_181203_a1b2/model.glb",
  "meta_url": "/api/jobs/j_20261205_181203_a1b2/meta.json",
  "report_url": "/api/jobs/j_20261205_181203_a1b2/report.json",
  "preview_glb_url": null
}
```
`level`: `refined` | `flame` | `fallback`. `preview_glb_url` yalnız v0/v1 modu açılırsa dolar (§9 #10).

### 12.5 `meta.json` şeması

Uzunluklar mm, açılar derece, koordinatlar kafa çerçevesinde (§8.11). Köşe dizileri JSON sayı dizisi (5023 köşe için boyut sorun değil).

```json
{
  "schema": "prosicht.meta/1",
  "job_id": "j_20261205_181203_a1b2",
  "level": "refined",
  "units": { "glb": "m", "meta": "mm" },
  "frame": { "axes": "+X kişinin solu, +Y yukarı, +Z ileri", "aligned_to": "frankfort", "origin": "tragion_mid" },
  "scale": { "method": "iris", "iris_mm": 11.7, "uncertainty_pct": 5.5,
             "checks": { "intercanthal_mm": 31.8, "outer_canthal_mm": 92.4, "flame_vs_iris_pct": 3.1 } },
  "topology": { "name": "flame2023_open", "n_vertices": 5023, "glb_to_topo": [0, 1, 2, 2, 3] },
  "mirror": [0, 1, 2],
  "landmarks": {
    "nasion":     { "v": 3560, "pos": [0.0, 32.1, 88.4] },
    "rhinion":    { "v": 3520, "pos": [0.0, 15.0, 101.2] },
    "pronasale":  { "v": 3526, "pos": [0.0, -8.4, 112.0] },
    "subnasale":  { "v": 3534, "pos": [0.0, -18.9, 96.3] },
    "alar_crease_l": { "v": 2750, "pos": [17.2, -14.0, 88.0] },
    "alar_crease_r": { "v": 1610, "pos": [-17.1, -14.1, 88.2] },
    "alar_lateral_l": { "v": 2754, "pos": [16.9, -12.0, 96.0] },
    "alar_lateral_r": { "v": 1614, "pos": [-16.8, -12.0, 96.0] },
    "glabella":   { "v": 3555, "pos": [0.0, 45.0, 90.0] },
    "labrale_superius": { "v": 3547, "pos": [0.0, -30.0, 95.0] }
  },
  "nose_frame": { "x": [1, 0, 0], "dorsum": [0.0, -0.88, 0.47], "sagittal_normal": [0.0, 0.47, 0.88] },
  "midline_chain": [3555, 3560, 3520, 3526, 3534, 3547],
  "tools": [
    {
      "id": "dorsal_hump", "label": "Burun sırtı kemeri", "level": "temel",
      "unit": "mm", "min": -4, "max": 2, "step": 0.1, "view": "right90",
      "type": "translate",
      "vertices": [3520, 3521, 3519],
      "weights":  [1.0, 0.82, 0.40],
      "directions": [[0.0, 0.47, 0.88], [0.0, 0.47, 0.88], [0.05, 0.46, 0.88]],
      "pivot": null, "axis": null,
      "probe": { "kind": "point_line_distance", "vertex": 3520, "line": ["nasion", "pronasale"] }
    },
    {
      "id": "tip_rotation", "label": "Burun ucu kalkıklığı", "level": "temel",
      "unit": "deg", "min": -15, "max": 15, "step": 0.5, "view": "right90",
      "type": "rotate",
      "vertices": [3526, 3527], "weights": [1.0, 0.9],
      "directions": null,
      "pivot": [0.0, -18.0, 86.0], "axis": [1, 0, 0],
      "probe": { "kind": "angle_about_pivot", "vertex": 3526 }
    }
  ],
  "views": {
    "front":   { "azimuth_deg": 0,   "elevation_deg": 0 },
    "right45": { "azimuth_deg": 45,  "elevation_deg": 0 },
    "right90": { "azimuth_deg": 90,  "elevation_deg": 0 },
    "left45":  { "azimuth_deg": -45, "elevation_deg": 0 },
    "left90":  { "azimuth_deg": -90, "elevation_deg": 0 },
    "bottom":  { "azimuth_deg": 0,   "elevation_deg": -65 }
  },
  "camera": { "fov_deg": 15, "target": [0.0, 0.0, 60.0], "distance_mm": 900 },
  "input_cameras": [
    { "slot": "front", "width": 1536, "height": 2048, "fx": 1720.0, "fy": 1720.0, "cx": 768.0, "cy": 1024.0,
      "R": [[1,0,0],[0,1,0],[0,0,1]], "t": [0.0, 0.0, 420.0] }
  ],
  "measurements_before": { "nasofrontal_deg": 128.4, "nasolabial_deg": 97.2, "goode_ratio": 0.58, "nasal_length_mm": 46.9 },
  "timings": { "total_s": 18.2 }
}
```
Sayılar yer tutucudur. `probe.kind` değerleri: `displacement_along` (`vertex`, `direction`), `point_line_distance`, `pair_distance` (`vertices: [i, j]`), `angle_about_pivot`, `asymmetry` (eğrilik), `axis_length` (`from`, `to`).
`coupled` (her araçta; `null` ya da `{vertices, vectors, rule, per_unit_tip_base_mm}`): bağlı bölge, değer başına yer değiştirme (mm/birim), aracın tipinden bağımsız eklenir (§6 "Araçlar arası bağlantı"). Ölçüm köşesine dokunmaz.
`input_cameras`: örtüşme modu için (fotoğraf tarayıcı belleğinden gelir, sunucudan indirilmez).

### 12.6 Standart görünümler

`meta.views` + `meta.camera`. Frontend kamera konumunu §8.11 formülüyle hesaplar; öncesi ve sonrası aynı `PerspectiveCamera` nesnesiyle çizilir.

### 12.7 `changes.json` şeması (dışa aktarılan)

```json
{
  "schema": "prosicht.changes/1",
  "subject": "kisi1",
  "created_at": "2026-12-06T12:41:10+03:00",
  "model": { "file": "kisi1_original.glb", "sha256": "9f2c...", "job_id": "j_20261206_123901_c3d4", "level": "refined" },
  "units": { "length": "mm", "angle": "deg", "model": "m" },
  "frame": "+X kişinin solu, +Y yukarı, +Z ileri; Frankfort",
  "scale": { "method": "iris", "uncertainty_pct": 5.5 },
  "final": [
    { "tool": "dorsal_hump",  "label": "Burun sırtı kemeri", "value": -2.0, "unit": "mm",  "range": [-4, 2],   "measured": -2.00 },
    { "tool": "tip_rotation", "label": "Burun ucu kalkıklığı", "value": 10.0, "unit": "deg", "range": [-15, 15], "measured": 10.0 },
    { "tool": "alar_base_width", "label": "Kanat tabanı genişliği", "value": -2.0, "unit": "mm", "range": [-4, 2], "measured": -2.00 }
  ],
  "history": [
    { "seq": 1, "tool": "dorsal_hump", "from": 0.0, "to": -2.0, "t": "2026-12-06T12:40:01+03:00" },
    { "seq": 2, "tool": "tip_rotation", "from": 0.0, "to": 10.0, "t": "2026-12-06T12:40:20+03:00" },
    { "seq": 3, "tool": "alar_base_width", "from": 0.0, "to": -2.0, "t": "2026-12-06T12:40:41+03:00" }
  ],
  "measurements": {
    "before": { "nasofrontal_deg": 128.4, "nasolabial_deg": 97.2, "goode_ratio": 0.58, "nasal_length_mm": 46.9 },
    "after":  { "nasofrontal_deg": 131.0, "nasolabial_deg": 106.8, "goode_ratio": 0.57, "nasal_length_mm": 45.8 }
  },
  "max_displacement_mm": 2.6,
  "app_version": "0.1.0"
}
```
Kurallar: `final` yalnız değeri 0 olmayan araçları içerir (değişiklik yoksa boş dizi). `history` geri alınanları da içerir (geri alma bir kayıttır: `from`/`to` ters). `measured` geometriden ölçülen değerdir.

### 12.8 `report.json` (benzerlik karnesi)

```json
{
  "level": "refined",
  "landmark_err_px": { "front": 2.1, "right45": 2.8, "left45": 2.6 },
  "silhouette_iou": { "right90": 0.962, "left90": 0.958 },
  "profile_err_mm": { "right90": 0.6, "left90": 0.7 },
  "profile_accepted": true,
  "nose_profile_err_mm": { "flame_only": 2.4, "refined": 1.1, "view": "right90", "held_out": true },
  "scale_uncertainty_pct": 5.5,
  "nose_refine_accepted": true,
  "hair_shell": { "applied": true, "max_mm": 31.1, "mean_mm": 16.0, "observed": 318, "observed_median_mm": 34.2,
                  "views": [{ "view": "front", "n": 172, "median_mm": 34.2 }], "time_s": 0.15 }
}
```
`silhouette_iou`: model silueti ile kişi maskesinin IoU'su, profil zincirinin satır bandında ve kulak önünde (saç/boyun hariç). `profile_err_mm`: görüntü profili (maskenin en öndeki kenarı) ile modelin orta hat profili arasındaki ortalama uzaklık, fit'e giren profilde (saklı değil). `profile_accepted: false` ise profil hizalaması kabul testini geçmedi ve model profilsiz fit'tir (uyarı `PROFILE_REJECTED`); profil fotoğrafı yoksa bu üç alan `null`.
`nose_profile_err_mm` işte (her yüklemede): fit'e giren profillerin burun penceresinde (nasion-subnasale) siluet hatası, inceltmeden önce (`flame_only`) ve sonra (`refined`); `view: "right90+left90"`, `held_out: false`. İnceltme reddedilirse uyarı `NOSE_REFINE_REJECTED` (çalışmazsa `NOSE_REFINE_FAILED`), `refined` = `flame_only`, level `flame`. Saklı profil sayıları geliştirme setinde `python -m pipeline.heldout` ile ölçülür (sunumdaki ablasyon).
`heldout`, `heldout_summary` (eklenti, görev 9; yalnız `options["heldout"]` ya da `PIPELINE_HELDOUT=1` ile, fotoğraf başına bir dokusuz hat daha: 10 fotoğrafta ~7 dk; 4'ten az fotoğrafta boş liste): hattın kullandığı her fotoğraf için kafa o fotoğraf olmadan kurulur ve o fotoğrafta ölçülür. `heldout: [{view, file, kind, n_fit, level, sil_iou, sil_iou_neck, edge_err_px, pose_yaw, lmk_err_px?, lmk_err_pct?}]` ya da `{view, file, error}`. `sil_iou`: kafa silueti IoU'su, çene ucunun ve omuz/yaka çizgisinin üstü; poz yüz görünen fotoğrafta yüz noktalarının PnP pozundan (±5°), öbürlerinde WHENet önseliyle siluetten. `lmk_err_px`: yüz noktası izdüşüm hatası (yalnız |yaw| ≤ 50°), `lmk_err_pct` görüntü köşegeninin %'si. `heldout_summary: {views, sil_iou_mean, sil_iou_min, lmk_err_px_mean, lmk_err_pct_mean}`. `timings.heldout_s`.
`head_refine` (eklenti, görev 5; varsayılan kapalı, `options["headrefine"]` ya da `PIPELINE_HEADREFINE=1`): saç kabuğundan sonra kafanın dış çizgisine normal yönünde düzgün kaydırma (`pipeline/headrefine.py`; burun, göz, dudak, kulak sabit). `{applied, reason, iou_before, iou_after, max_mm, mean_mm, flipped, views, time_s}`; alan yoksa `null`.
`silhouette_fit` (eklenti, görev 4): bütün görünümlerin kişi maskesi şekil fit'inde (`pipeline/silfit.py`: kafa hiçbir maskenin dışına taşmaz, yüz kenarı maske kenarında; profil zinciri ve kontur korunur). `{accepted, reason, lmk_worsen, chain_px, edge_px: [önce, sonra], out_px: [önce, sonra], views}`; reddedilirse uyarı `SILFIT_REJECTED`, giriş fit'i aynen kalır. Üstten/alttan yüz fotoğrafları (|eğim| > 30°) şekil fit'ine ve saç kabuğuna girmez, kamerası PnP ile bulunur (`views_used[].pose = "pnp"`).
`views_used` (eklenti, görev 3): her giriş fotoğrafı `{name, file, kind: face|profile|silhouette, yaw_deg, pitch_deg, source: mediapipe|whenet|hint, hint, used, (siluet görünümünde) pose_yaw_deg, pose_elev_deg, silhouette_iou, edge_err_px}`. `extra_views`: siluet pozlu görünüm sayısı ve süresi. Görünüm adları eski yuvalar ya da `p01`, `p02`, …; `meta.input_cameras` bunların hepsini içerir.
`hair_shell` (isteğe bağlı, eklenti): saç kabuğu (`pipeline/hair.py`). FLAME kafatası saç taşımaz; kafa derisi köşeleri kişi maskelerine (her giriş fotoğrafı) göre normal yönünde dışa itilir, görsel kabukla (her kamerada maskenin içinde) sınırlanır. Yüz, burun, kulak, boyun köşeleri oynamaz; araç bölgeleri ve ölçümler değişmez. `applied: false` ise `reason` (kel/kısa saç ya da hata, uyarı `HAIR_FAILED`). `options["hair"] = False` ile kapanır.
`held_out` = ölçülen görünüm fit'e girmedi. Gizli sette saklı görünüm yoksa `held_out: false` ve arayüz bunu "fit görünümünde ölçüldü" diye yazar.

### 12.9 Frontend modülleri arası sözleşme (JS)

```js
// frontend/src/tools/noseTools.js
export function applyTools(basePositions /* Float32Array, topo köşeleri, mm */, meta, values /* {tool_id: number} */)
  // → Float32Array (yeni konumlar, mm). Saf fonksiyon, her çağrıda temelden hesaplar.
export function measureProbe(positions, meta, toolId) // → number (mm veya derece)
export function scatterToGlb(topoPositions, meta, glbPositionAttr) // glb_to_topo ile kopyalar, mm → m
// frontend/src/tools/measure.js
export function measurements(positions, meta) // → {nasofrontal_deg, nasolabial_deg, goode_ratio, nasal_length_mm}
```

---

## 13. İş bölümü ve mock'larla bağımsız başlangıç

### 13.1 Klasör yapısı ve sahiplik

```
backend/
  main.py              # rotalar (Üye2)
  jobs.py              # tek işçili kuyruk, durum, süreler (Üye2)
  quality.py           # F2 kontrolleri (Üye2)
  video.py             # video kare seçimi (Üye2)
  david.py             # DAViD ONNX sarmalayıcı: infer(img) -> (mask, normals) (Üye2)
  texture/             # doku pişirme, renk eşitleme, çok bantlı harmanlama (Üye2)
  export/              # GLB (trimesh), OBJ, zip (Üye2)
  pipeline/            # Efsun: run.py, fit.py, profile.py, nose_refine.py, scale.py, report.py
  pipeline/assets/     # Efsun: tool_regions.json, mirror.json, landmarks.json, mp2flame (lisansa göre)
  models/              # FLAME pkl, DAViD onnx, mediapipe .task  (gitignore; scripts/download_models.ps1)
  data/                # uploads/, outputs/  (gitignore; kişisel veri)
  scripts/             # download_models.ps1, purge_data.ps1, run_devset.py
  tests/
frontend/src/
  api.js               # tüm backend çağrıları + VITE_USE_MOCK (Üye3)
  App.jsx, pages/Upload.jsx, pages/Editor.jsx   (Üye3)
  viewer/              # Viewer.js, cameras.js, compare.js (yan yana + perde), overlay.js (Üye3)
  tools/               # noseTools.js, measure.js, history.js, *.test.js (Üye4)
  features/            # diffmap.js, pafta.js, exportPackage.js, relight.js (Üye4)
shared/mock/           # mock_head.glb, mock_meta.json (Efsun); mock_report.json, mock_changes.json (Üye4)
```
Başkasının klasöründe değişiklik gerekiyorsa AGENTS.md kuralı geçerli: `docs/progress/<isim>.md` içine not.

### 13.2 Roller

| Rol | Kişi (onaylı) | Sorumluluk | Bağımsız başlamak için gereken | Teslim ettiği arayüz |
|---|---|---|---|---|
| AI / model | **Efsun** | FLAME yükleme, MediaPipe→FLAME eşlemesi, çok görünümlü fit, profil hizalama, burun inceltme, ölçek, Frankfort çerçevesi, `tool_regions.json` üretici, kişi başına araç yönleri ve pivotlar, `meta.json` + `report.json`, geliştirme seti ölçümleri ve ablasyon | FLAME dosyaları + geliştirme seti (repo dışı). API'ye ihtiyaç yok: `python -m pipeline.run --front a.jpg --right45 b.jpg --left45 c.jpg --out out/` CLI'ı; `--right90` ve `--left90` profilleri isteğe bağlıdır. DAViD hazır değilse `david.infer` yerine sıfır döndüren taslak | `run_pipeline(inputs, out_dir, options, on_stage) -> dict` (§13.3); `shared/mock/mock_head.glb` + `mock_meta.json` (14:30'a kadar) |
| Backend | **Muharrem** (Üye2; demo makinesi onda) | API, iş kuyruğu, `check-photo`, video kare seçimi, DAViD ONNX, doku pişirme, GLB/OBJ/zip, aşama zaman sınırları ve level düşüşü, ısınma, veri silme, ortam ve model indirme betiği | `run_pipeline` taslağı: 3 sn bekleyip `shared/mock` dosyalarını döndürür ve `on_stage` çağırır. Level 0 hattını kendisi yazar (FLAME'e bağımlı değil) | §12 uç noktaları; `david.infer`; `bake_texture(mesh, uv, views, cams) -> png` |
| Frontend | **Ramazan** (Üye3) | Yükleme ekranı + tarayıcıda poz rehberi + otomatik yuva atama, ilerleme ve kronometre + canlı saat, three.js görüntüleyici, 6 kamera ve araç seçiminde geçiş, yan yana + perde, örtüşme modu, düzen, mobil | `VITE_USE_MOCK=1`: `api.js` sahte iş durumlarını 500 ms aralıkla ilerletir ve `shared/mock` dosyalarını döndürür. Backend beklenmez | Görüntüleyici API'si: `setPositions(topoPositions)`, `setView(id)`, `renderView(id, which) -> canvas` (pafta için) |
| Entegrasyon + araçlar + sunum | **Talha** (Üye4) | `noseTools.js` (12 araç) + Vitest, `measure.js` + ölçüm çizgileri, fark haritası, geri al/sıfırla geçmişi, `changes.json`, pafta, teslim paketi, oran tabanlı gölgeleme, benzerlik karnesi paneli; README (lisans tablosu), slaytlar, test üretimi provası, demo kaydı | `mock_meta.json` (FLAME ortalaması üzerinde 12 araç bölgesi). Arayüz olmadan saf fonksiyon + test | §12.9 fonksiyonları |

Not: Efsun ve Üye2 en yoğun iki rol. 02:00'den sonra Üye3, Üye2'ye doku/hata düzeltmede yardım eder.

### 13.3 Python iç sözleşmesi (Efsun ↔ Üye2)

```python
# backend/pipeline/run.py  (Efsun)
def run_pipeline(
    inputs: dict[str, "Path | list[np.ndarray]"],   # front/right45/left45; right90/left90 ve video_frames isteğe bağlı
    out_dir: Path,
    options: dict,            # {"known_ipd_mm": float|None, "nose_refine": bool, "time_budget_s": float}
    on_stage: Callable[[str, float], None],         # (stage_adı, progress 0-1)
    david: Callable,          # Üye2'nin david.infer'i (test için taslak verilebilir)
    bake_texture: Callable,   # Üye2'nin doku fonksiyonu
) -> dict:
    # dönüş: {"level": "refined|flame|fallback", "glb": Path, "meta": Path, "report": Path,
    #         "timings": {"fit_s": ..., ...}, "warnings": [{"code","severity","message"}]}
```
Kural: `run_pipeline` istisna fırlatırsa `jobs.py` level 0'ı çalıştırır. Hiçbir koşulda iş GLB'siz bitmez (yüz yoksa hariç).

### 13.4 Mock dosyaları (14:30'a kadar)

- `shared/mock/mock_head.glb`: FLAME ortalama kafa, düz ten rengi + 8×8 dama doku (gerçek yüz yok). FLAME gelmeden önce geçici olarak MediaPipe kanonik yüz ağı.
- `shared/mock/mock_meta.json`: §12.5 şemasının tamamı, ortalama kafada 12 aracın gerçek köşe/ağırlık listesiyle (ilk sürümde 6 temel araç yeterli).
- `shared/mock/mock_report.json`, `shared/mock/mock_changes.json`: §12.7-12.8 örnekleri.
- Sözleşme değişirse: önce mock dosyası ve bu belge güncellenir, sonra AGENTS.md ve `docs/progress/` notu.

---

## 14. Saatlik yol haritası (5 Aralık 13:30 → 6 Aralık 13:30)

### 14.1 Kontrol noktaları

| Kod | Saat | Geçme şartı (hepsi) |
|---|---|---|
| K0 | 14:30 | Roller onaylı; demo makinesinde `torch.cuda` + `onnxruntime` + `mediapipe` denendi (sonuç yazıldı); FLAME indirildi veya kayıt beklemede; mock dosyaları `shared/mock`'ta; geliştirme seti çekildi (repo dışı) |
| K1 | 18:00 | **Yürüyen iskelet:** gerçek fotoğraf yükle → `POST /api/jobs` → level 0 GLB → görüntüleyicide döner → 1 araç kaydırıcısı köşeleri oynatır |
| K2 | 22:00 | Level 1 uçtan uca (FLAME fit + doku); 6 temel araç; 6 görünüm; araçla kamera geçişi; yan yana + perde; `original.glb` + `changes.json` indirme; toplam süre ölçüldü |
| K3 | 02:00 | Tüm Must (F1-F12) bitti; F2 uyarı tablosu; video kare seçimi; profil hizalama; ölçek; level düşüşleri test edildi |
| K4 | 05:00 | Burun inceltme karar (kabul/bayrak kapalı); süre < 60 sn; 6 ek araç; ölçüm çizgileri; fark haritası; pafta |
| K5 | 07:30 | **Özellik dondurma.** Bundan sonra yalnız hata düzeltme, ayar, cila, sunum |
| K6 | 10:30 | Tam prova: 3 kişi, ekran kaydıyla, saat görünür, kişi başı < 3 dk; ikinci makinede temiz kurulum |
| K7 | 12:00 | Sürüm adayı; 12:15 sunucu ısınmış; **12:30 kod dondurma, `git tag`** |

### 14.2 Saat saat plan

| Saat | Efsun (AI) | Üye2 (Backend) | Üye3 (Frontend) | Üye4 (Entegrasyon + sunum) |
|---|---|---|---|---|
| 13:30-14:30 | Brief + bu belge (15 dk, herkes). FLAME kaydı/indirme; FLAME'i torch'ta yükle; mock GLB + mock meta | Demo makinesinde ortam (PR #9 ile yapıldı): torch cu130, onnxruntime-gpu, mediapipe, trimesh, opencv; model indirme betiği | three.js, jsPDF, vitest kur; `api.js` mock modu; boş Upload/Editor sayfaları | Geliştirme seti çekimi (4 kişi: 3 foto + 2 profil + video; repo dışı); cetvel ölçümleri; rol onayı |
| 14:30-15:30 | MediaPipe→FLAME eşlemesi (lisans kontrolü; gerekirse kendi eşleme) | FastAPI: `jobs` kuyruğu, durum, dosya servis; `run_pipeline` taslağı | GLTFLoader + OrbitControls + 6 kamera (`cameras.js`) | `noseTools.js` iskeleti: `applyTools`, `measureProbe`, translate tipi + Vitest |
| 15:30-16:30 | `tool_regions.json` üretici: anchor köşeleri, jeodezik ağırlık, 6 temel araç | Level 0 hattı: MediaPipe kanonik ağı + ön foto dokusu → GLB | Upload: 3 yuva + isteğe bağlı profil/video, tarayıcıda MediaPipe poz rehberi | Araç 1-3 (kemer, çıkıklık, kalkıklık: rotate tipi) + probe testleri |
| 16:30-17:30 | Çok görünümlü FLAME fit (yalnız noktalar), geliştirme setinde | `check-photo` + `quality.py` (§8.4 tablosu) | Yan yana + perde (`setScissor`) | Araç 4-6 + `history.js` (geri al/sıfırla); araç seçiminde `setView` çağrısı |
| 17:30-18:00 | **K1 entegrasyonu (herkes)** | | | |
| 18:00-19:00 | Tam perspektif + EXIF odak + iris ölçeği | Doku pişirme v1: görünürlük + ağırlıklı ortalama, FLAME UV | İş durumu yoklama + ilerleme çubuğu + kronometre + canlı saat | `changes.json` üretimi + indirme; `scatterToGlb` |
| 19:00-20:00 | Frankfort çerçevesi; kişi başına araç yön/pivotları; `meta.json` yazıcı | GLB yazıcı (`glb_to_topo`) + geri okuma testi | Görünüm düğmeleri, etiketler, araç paneli düzeni | `measure.js` (4 ölçüm) + profil görünümünde çizgiler |
| 20:00-21:00 | Yemek (30 dk). Efsun + Üye2: level 1 entegrasyonu | (Efsun ile) | Gerçek `meta.json` ile görüntüleyici | Araçları gerçek fit üzerinde dene |
| 21:00-22:00 | **K2 entegrasyonu (herkes)**; süre ölçümü; ilk görsel inceleme | | | |
| 22:00-23:00 | Profil hizalama (siluet chamfer; DAViD taslağıyla başla) | DAViD ONNX entegrasyonu (`david.infer`); renk eşitleme | Fark haritası altyapısı (köşe rengi) Üye4 ile | Araç 7-9 (kök, uzunluk, kolumella) |
| 23:00-00:00 | Video karelerinden profil kullanımı | Video kare seçimi (`video.py`); çok bantlı harmanlama | Örtüşme modu (`input_cameras`) | Araç 10-12 (kanat açıklığı, eğrilik [düzeltilmiş], supratip); ters üçgen kontrolü |
| 00:00-01:00 | Burun inceltme: nokta + profil siluet kayıpları | UV dolgusu, burun altı ayna dolgusu, inpaint; HEIC; SWAPPED otomatik düzeltme | Pafta: ekran dışı 6 görünüm × 2 + jsPDF | Fark haritası lejantı; `POST /export` + teslim zip'i |
| 01:00-02:00 | Burun inceltme: normal kaybı + kabul testi | Aşama zaman sınırları, level düşüşü testleri | Hata/boş durum metinleri; büyük kontroller | **Uyku 01:00-03:00** |
| 02:00 | **K3** | | | |
| 02:00-03:00 | `report.json`: saklı profil hatası, IoU, nokta hatası | Süre profili; iterasyon/çözünürlük ayarı | Mobil düzen (F19, temel) | (uyku) |
| 03:00-04:00 | Ablasyon tablosu (4 kişi × 4 varyant) | Saç kabuğu (Should; K3 yeşilse) | **Uyku 03:00-05:00** | Oran tabanlı gölgeleme (Should); 12 aracın uç değer görsel kontrolü |
| 04:00-05:00 | Kayıp ağırlıklarını geliştirme setinde ayarla | Saç kabuğu devam | (uyku) | Benzerlik karnesi paneli |
| 05:00 | **K4** kararları (§14.3) | | | |
| 05:00-06:00 | Zor durumlar: sakal, gözlük izi, karanlık foto | 4 kişi × farklı ışık sağlamlık testi | Üye2'ye doku/hata desteği | README: kurulum, donanım, modeller, lisans tablosu |
| 06:00-07:30 | Son ayar; varsayılan parametreleri dondur | Isınma, temiz başlatma, `purge_data.ps1` | Arayüz cilası | Slayt taslağı (pitch-coach), demo senaryosu provası |
| 07:30 | **K5: özellik dondurma** | | | |
| 07:30-09:30 | **Uyku** | Hata düzeltme | Hata düzeltme | Test üretimi provası #1 (ekran kaydı, saat görünür) |
| 09:30-10:30 | Jüri soruları için ölçüm sayıları | **Uyku 08:30-10:00**; sonra ikinci makinede temiz kurulum | Demo kaydı (2-3 dk) Üye4 ile | Demo kaydı, slaytlar |
| 10:30 | **K6: tam prova** (3 kişi, kişi başı < 3 dk) | | | |
| 10:30-12:00 | Yalnız hata düzeltme | Yalnız hata düzeltme | Yalnız hata düzeltme | Sunum provası ×2, jüri soru-cevap |
| 12:00-12:30 | K7: sürüm adayı, 12:15 ısınma, **12:30 tag** | | | |
| 12:30-13:00 | **Test üretimi** (§8.13) | | | |
| 13:00-13:30 | Ekran kaydı + dosyalar hackathon.prosicht.com'a (takım kodu) | | | |

### 14.3 Kesme kriterleri

| Zaman | Koşul | Karar |
|---|---|---|
| K0 14:30 | CUDA çalışmıyor | CPU yoluna geç, GPU'yu yalnız arka planda dene (en fazla 1 saat) |
| 15:30 | FLAME indirilemedi | Efsun fit'i MediaPipe kanonik ağıyla yazmaya başlar; FLAME gelince şablon değişir (köşe indeksleri dosyadan) |
| K1 18:00 | Yürüyen iskelet yok | Herkes yeni özelliği bırakıp entegrasyona |
| K2 22:00 | FLAME fit nokta hatası gözlerarası mesafenin > %5'i veya doku bozuk | Level 0 demo yolu olarak korunur; Efsun yalnız fit'e odaklanır; inceltme 00:00'a kadar beklemeye |
| K3 02:00 | Video çözülemiyor | Video yalnız kare seçimi olmadan "isteğe bağlı" kalır; +5 bonus riske girer |
| K3 02:00 | Profil hizalama kararsız | Profil kareleri kapalı; inceltme yalnız nokta + normal |
| K4 05:00 | İnceltme 4 kişinin en az 3'ünde saklı profil hatasını düşürmüyor | `nose_refine=false` varsayılan (level 1) |
| K4 05:00 | Toplam süre > 60 sn | İterasyon −%40, doku 1024², DAViD ≤ 5 kare; hâlâ fazlaysa v0/v1 (`preview_glb_url`) |
| K4 05:00 | Saç kabuğu bitmedi veya yüzü bozuyor | Kes |
| K5 07:30 | Bitmemiş her şey | Aşağıdaki listeye göre kes |

### 14.4 Kesilecekler listesi (ilk atılan en üstte)

1. Mobil uyum (F19) ayrıntısı
2. OBJ dışa aktarma, `edited.glb`
3. Saç kabuğu
4. Oran tabanlı gölgeleme
5. Benzerlik karnesi paneli (`report.json` kalır, sunumda slayt olarak gösterilir)
6. Örtüşme modu
7. Pafta (F17)
8. Fark haritası (F16)
9. 6 ek araçtan uzunluk, kök, eğrilik dışındakiler
10. Ölçüm çizgileri (F15)
11. Video (F13)
12. Burun inceltme (level 1'e düş)

**Asla kesilmeyecekler:** Kişi 1 akışı (her koşulda GLB), fotoğraf dokusu, 6 temel araç + mm/derece göstergesi, araçla kamera geçişi, 6 görünüm, yan yana + perde, geri al/sıfırla, `original.glb` + `changes.json`, temel F2 uyarıları, kronometre + canlı saat.

---

## 15. Demo senaryosu ve jüri soruları

### 15.1 Demo (3 dk; sunumun tamamı en fazla 5 dk)

Demo, onay vermiş bir takım üyesinin yüzüyle yapılır (gönüllü/gizli set yüzü portföyde gösterilemez). Yedek: aynı kişinin önceden üretilmiş modeli.

| Zaman | Ne gösterilir | Hangi puanı hedefler |
|---|---|---|
| 0:00-0:25 | Başlıkta canlı saat. 3 foto + video tek seferde sürüklenir; sistem yuvalara otomatik yerleştirir ve bilerek ters konmuş sağ/sol fotoğrafı "düzelttik" diye bildirir; bilerek bulanık bir fotoğrafta Türkçe uyarı | F1, F2 |
| 0:25-0:50 | "Oluştur" → ilerleme çubuğu aşama adlarıyla, kronometre ~20 sn'de durur, aşama süreleri görünür | F18, hız bonusu |
| 0:50-1:20 | Dokulu kafa döner; 6 görünüm düğmesi. **Örtüşme modu:** profil karesi ile render üst üste; "yalnız FLAME" ve "bizim" profil yan yana; karnede burun profil hatası (gerçek ölçülen değer) | A1-A5, D |
| 1:20-2:10 | Kemer aracı → kamera kendiliğinden profile döner; −2,0 mm → "ölçülen: 2,00 mm"; alın-burun açısı canlı değişir. Uç kalkıklığı +10° → burun-dudak açısı referans aralığa girip yeşile döner. Kanat tabanı −2 mm → kamera alta döner | B, F6, F7, F15 |
| 2:10-2:40 | Yan yana, sonra perde alt görünümde sürüklenir; fark haritası (tepe −2,0 mm); geri al, sıfırla | C, F8-F11, F16 |
| 2:40-3:00 | "Teslim paketi": `original.glb` + `changes.json` + pafta PDF açılır. Son cümle: "Her şey bu dizüstünde, internete hiçbir fotoğraf gitmedi; yığının tamamı ticari kullanıma açık lisanslı." | F12, F17, D |

### 15.2 Jüri sorularına hazır cevaplar

1. **Hangi modeli hangi adımda kullandınız?** Noktalar, poz ve iris: MediaPipe Face Landmarker. Kafa şablonu: FLAME 2023 Open. Maske ve yüzey normali: DAViD. Fit, profil hizalama ve burun inceltme: kendi PyTorch optimizasyonumuz. Doku: kendi çok bantlı harmanlamamız. Araçlar: kendi tarayıcı deformasyon motorumuz.
2. **Neden bu model, başka ne denediniz?** 3 fotoğraf + 1 dk + GLB/doku + sabit burun bölgesi + 8 GB + ticari lisans kısıtlarını birlikte karşılayan tek yol şablon fit'i + hedefli burun inceltmesi. Elenenler ve nedenleri: Gaussian splatting (dakikalar, mesh yok), görselden 3D (TRELLIS, Hunyuan: ayrıntı uyduruyor, topoloji sabit değil), MICA/DECA (NC, burun ortalamada), nvdiffrast (NC + Windows derlemesi), Pixel3DMM (NC, yavaş). Ablasyon tablosu slaytta.
3. **Hazır modelin üstüne ne eklediniz?** Çok görünümlü tam perspektif fit, profil siluet hizalama (MediaPipe profilde çalışmadığı için), FLAME uzayı dışında burun inceltme ve kabul testi, iris ölçeği, Frankfort hizası, dikişsiz doku, 12 araçlı jeodezik deformasyon motoru ve birim testleri, benzerlik karnesi.
4. **Burnun ortalama değil kişinin kendisi olmasını nasıl sağladınız?** Burun köşeleri FLAME'in istatistiksel uzayından çıkıp profil siluetine ve yüzey normallerine serbestçe oturuyor. Kanıt: fit'e girmeyen saklı profilde burun konturu hatası, FLAME ortalaması {x} mm → bizim {y} mm (geliştirme setinde ölçülen gerçek değerler sunumdan önce yazılır).
5. **Kaydırıcıdaki mm değerinin doğru uygulandığını nasıl kontrol ettiniz?** Her aracın tanımlı bir ölçüm noktası var; 12 araç × 4 değer otomatik testte < 0,05 mm hata. Arayüzdeki "ölçülen" değer kaydırıcıdan değil geometriden hesaplanıyor. Gerçek kişiye ölçek iris çapıyla (±%5-6) ve cetvelle ölçülen burun genişliğiyle doğrulandı.
6. **Nerede yetersiz kaldınız?** Saç hacmi yok (kafa derisine boyalı); burun altı yalnız kısmen görünür, simetrik tamamlanıyor; araçlar geometrik, doku/kıkırdak biyomekaniği yok; ölçek iris varsayımına bağlı (±%5-6). Daha fazla sürede: veriden öğrenilmiş ayrıştırılmış araç yönleri, ışık ayrıştırma, saç modeli, alt görünüm fotoğrafı.
7. **En çok süre hangi adımda, hangi donanım?** RTX 5060 Laptop 8 GB, 31 GB RAM, Windows. En uzun adımlar burun inceltme ve doku (~5 sn civarı); aşama süreleri her işte ekranda ve `timings` alanında (ölçülen değerler sunumdan önce yazılır).
8. **Lisanslar ve yüz fotoğraflarını nasıl korudunuz?** Çekirdek yığın Apache-2.0 / CC-BY-4.0 / MIT / BSD; NC model yok. Fotoğraflar yalnız bu makinede, iş bitince siliniyor; hiçbir bulut servisine veya LLM'e gitmiyor; repoda yüz verisi yok; etkinlik sonunda `purge_data.ps1` ile tüm çıktılar silinir.

---

## 16. Bonus fırsatları ve demoyu güçlendiren iyileştirmeler

| Fırsat | Değer | Nasıl | Durum |
|---|---|---|---|
| Hız < 1 dk | +20 | ~18 sn GPU / ~40 sn CPU bütçesi; ısınma; tek işçi | Çekirdek |
| Video | +5 | Kare seçimi + profil kareleri; ayrıca A3'e katkı | Çekirdek (K3) |
| Kişi 2 ve 3 | +5 + 5 | Aynı hat, kişi başı < 3 dk; level düşüşleri; test prosedürü §8.13 | Çekirdek |
| F14 ek araçlar | B'nin 6 puanı | §7 | K4 |
| F15-F17 | C puanı | §8.7, fark haritası, pafta | K4 |
| F18 | C/D + hız kanıtı | Kronometre + aşama süreleri + canlı saat | Çekirdek |
| F19 | Küçük | Temel düzen | Kesilebilir |
| Otomatik yuva atama | Test üretiminde zaman | Yaw işaretinden | K3 |
| Örtüşme modu + benzerlik karnesi | A'yı jürinin gözünde kanıtlar | `input_cameras` + `report.json` | Should |
| Ablasyon slaytı | D | §8.1 | 03:00-04:00 |
| "Perspektif burun büyümesi" slaytı | D (derinlik) | Aynı mesh 30 cm ve 1,5 m kameradan render | Sunum |
| Lisans tablosu README'de | D (lisans beyanı açıkça puanlanıyor) | §10 | K5 |
| Sınırları açıkça söylemek | D | §15.2 soru 6 | Sunum |

### Organizatöre sorulacaklar (ilk saatte, Üye4)

1. Gizli sette ±90° profil fotoğrafı olacak mı? Video her kişi için var mı?
2. Süre ölçümü nereden başlıyor: dosya seçimi mi, "Oluştur" mu? Video işleme dahil mi?
3. "Sağ çapraz" kişinin sağı mı, fotoğrafı çekenin sağı mı?
4. Test üretiminde dosyalar hangi formatta (HEIC, MOV) gelecek?

---

## 17. Ek girdi: komşu alanlar taraması (Efsun, `01-sota-efsun-komsu-alanlar.md`)

Hakem kararından sonra eklenen 5. belge bir mimari önerisi değil. Beş komşu alanı tarıyor: klinik rinoplasti, antropometri, GP şekil modelleri, telefon verisi, değerlendirme. Toplam 10 katkı fikri içeriyor. Omurga değişmiyor. Her fikir aşağıda mevcut mimariyle karşılaştırıldı ve öncelik sırasına yerleştirildi.

### 17.1 Fikir fikir karar

| # | Fikir | Mimaride durum | Karar | Nereye | Sahip | Ne zaman |
|---|---|---|---|---|---|---|
| 1 | Fotoğrafla karşılaştır modu | **Var**: örtüşme modu (§8.1 madde 6) | Genişletilir. Opaklık kaydırıcısına iki mod eklenir: **perde** ve **kenar bindirme** (render'ın Canny kenarları fotoğrafın üstüne). Varsayılan görünüm profil karesi olur. | §8.1, §15 demo 0:50 | Üye3 | 23:00-00:00 (aynı saat) |
| 2 | EXIF ve biçim kontrolü, yedek odak | **Var**: EXIF odak, 26 mm önsel (§5.3) | Değişmez. Tarama MoGe-2 FOV'u yedek olarak öneriyor, ama MoGe-2 §3'te çıkarıldı; 26 mm önsel ve fit içinde serbest odak yeterli. Ek olarak **ilk saat kontrol listesi** (17.2) K0'a eklenir. | §5.3, §14 K0 | Efsun + Üye4 | 13:30-14:30 |
| 3 | Telefonun yüz bükmesine karşı robust kayıp ve görünüm başına 2D artık | **Yok** | **Alınır (Must, ucuz).** Nokta ve kontur kayıplarında L2 yerine Huber (δ ≈ 2 px, gözlerarası mesafeye normalize). Her görünüm için 4 parametreli benzerlik dönüşümü (s, θ, tx, ty) optimize edilir; |s−1|, θ ve t'ye güçlü önsel konur. Kalite kontrolüne `OFF_CENTER` uyarısı eklenir: yüz merkezi kadraj merkezinden >%25 uzaksa "Yüzünüzü kadrajın ortasına alın". | §5.3 kayıplar, §8.4 | Efsun (kayıp), Üye2 (uyarı) | 18:00-19:00 |
| 4 | Türk nüfus normu bantları ve hazır ayar | **Kısmen**: nasolabial referansı tek aralık (§8.7) | **Alınır (Should).** Ölçüm çizgilerinde iki bant gösterilir: "Türk nüfusu ort. ± SS" ve "estetik ideal". Cinsiyet seçilebilir. Değerler `frontend/src/tools/norms.json` sabitinde tutulur. "Tipik Türk erkek rinoplastisi" hazır ayarı: uç kalkıklığı +10°, uç çıkıklığı +1 mm. Kaynak doğrulaması 17.3'te. | §8.7, F15 | Üye4 | K4 sonrası (04:00-06:00) |
| 5 | Cerrahi eşlik önerisi | **Yok** | **Alınır (Nice, "gösterge").** Burun sırtı kemeri ≤ −2 mm olunca bilgi balonu çıkar: "Gerçek ameliyatta bu kadar kemer alımı sırtı açar; genellikle sırt daraltılır. Sırt genişliği aracını deneyin." Araçlar birbirine **bağlanmaz**, çünkü şartname her aracın yalnız kendi bölgesini değiştirmesini istiyor. Kemik taban/interkantal eşiği kaynakta yok; sadece gösterge olarak sunulur. | §7, F15 | Üye4 | **Yapıldı (6 Ara):** `features/companions.js`, 3 öneri (kemer → uç çıkıklığı, kemer → sırt genişliği, uç geri alma → kanat açıklığı), kaynaklı; düğme hedef aracı açar, değeri kullanıcı seçer. Literatürde mm başına katsayı yok, katsayılı bağ yok. **Değişti (6 Ara, kullanıcı kararı):** "şartname her aracın yalnız kendi bölgesini değiştirmesini istiyor" ifadesi brief'te yok (brief kuralı: kaydırıcı değeri = ölçülen, o korunuyor); sponsorun referans uygulaması kemerde ucu otomatik bağlıyor. Araçlar artık fiziksel bağlarıyla oynuyor (§6 "Araçlar arası bağlantı"). Öneri balonlarından `hump_tip` ve `deproject_flare` artık otomatik etkiyle örtüşüyor (Talha'ya not). |
| 6 | Gaussian süreç (GP) burun önseli | **Yok**: inceltme serbest ofset + Laplacian (§5.3) | **Deneysel, bayrak arkasında (`NOSE_PRIOR=gp`). Varsayılan Laplacian kalır.** GP'nin faydası (az parametre, kararlı yakınsama, belirsizlik) gerçek. Ama 24 saatte inceltme aşamasının yeniden yazılması riskli. Koşul: Laplacian sürümü K3'te (02:00) çalışıyor olmalı. GP 02:00-04:00 arasında denenir. K4'te (05:00) saklı profil hatasını Laplacian'a göre düşürmüyorsa kapatılır. Fizibilite araştırması 17.3'te. | §5.3 aşama 4, §9 | Efsun | 02:00-05:00 |
| 7 | Güven haritası | **Kısmen**: yalnız ölçek belirsizliği var | **Alınır, iki katmanlı.** (a) **Kapsama tabanlı (Must, ucuz, GP'den bağımsız):** her köşe için kaç görünümde göründüğü ve en iyi görünüş açısının kosinüsü `meta.vertex_confidence` (0-1) olarak yazılır. Arayüzde açılır kapanır renk katmanı olur. Burun altı düşük çıkar ve bu dürüstçe gösterilir. ~~(b) GP sonsal kovaryansından ±mm~~ **Kaldırıldı (§18.1):** rasterleştiricisiz Jacobian'lar güvenilir değil, kapalı form pratik değil. | §8.1, §12.5 `meta.json` | Efsun (hesap), Üye3 (katman) | 03:00-05:00 |
| 8 | Deri kalınlığı önseli ve bilgi katmanı | **Yok** | **Kısmen alınır.** Araç düşüş yarıçapı bölgeye göre ölçeklenir: sellion ×1,3, uç ×1,1, rhinion/kolumella ×0,8. Bu `tool_regions.json` hazırlanırken bir kez uygulanır, çalışma zamanına maliyeti yok. Bilgi katmanı Nice. Kalınlık sayıları 17.3'te doğrulanır. | §7.1, `tool_regions.json` | Efsun | Araç bölgeleri yazılırken |
| 9 | HEIC yardımcı görüntüleri (derinlik, ten/gözlük matte) | **Kısmen**: HEIC çözme var | **Yalnız geliştirme setinde HEIC Portre varsa.** Varsa derinlik burun penceresinde zayıf metrik kısıt olur. Yoksa sessizce atlanır. Kesinlik ilk saat kontrolünden sonra. `pillow-heif` ile okunabilirliği 17.3'te. | §5.3 aşama 0 | Üye2 | K1 kararı |
| 10 | Video karelerine dokuda düşük öncelik | **Kısmen**: ağırlıklı harmanlama var | **Alınır (bir satır).** Video karesinden gelen texel ağırlığı ×0,3. Sadece fotoğrafın görmediği bölgede (yanak arkası, kulak) etkin olur. | §8.3 doku | Üye2 | 23:00-00:00 |

### 17.2 İlk saat kontrol listesi (K0'a eklenir; sonuçlar yalnız metin olarak `docs/progress/` notuna)
- [ ] Geliştirme setindeki dosyaların biçimi (JPEG/HEIC). EXIF'te odak var mı? HEIC ise yardımcı görüntü (derinlik, matte) var mı?
- [ ] Yüzler kadraj merkezinde mi? Kenarda bükülme belirtisi var mı?
- [ ] Video çözünürlüğü ve kare hızı. Baş dönüş açısı ±90°'ye ulaşıyor mu? (Ulaşmıyorsa R2 B planı devreye girer.)

### 17.3 Doğrulama bekleyenler (araştırma ajanları, bkz. §18)
- GP önselinin FLAME 2023 Open ile uygulanabilirliği ve süresi
- Türk norm değerleri ve deri kalınlığı sayılarının kaynak doğrulaması
- `pillow-heif` ile HEIC derinlik ve matte okunabilirliği

### 17.4 Sunuma katkısı
- D kriteri (alan bilgisi): "Ölçümlerimiz Türk nüfusu normlarıyla karşılaştırılıyor" ve "Modelimiz burun altını görmediği yerde emin olmadığını gösteriyor" (güven haritası).
- Jüri sorusu 3'e ek cevap, ancak GP K4'ü geçerse kullanılır: "FLAME'i tıbbi görüntülemede kullanılan Gaussian süreç modeliyle buruna özel genişlettik."
- "Simülasyon sonuç garantisi değildir" notu: VECTRA çalışmasında gerçek sonuçta uç, simülasyondan daha çıkık çıkmış. Bu kanıta dayanarak arayüzde gösterilir.

---

## 18. Araştırma bulguları (5 Aralık, 4 araştırma ajanı)

Dört ajan, mimaride doğrulanmamış kalan noktaları araştırdı. Bu bölüm yalnız sonuçları ve mimariye etkisini yazar. "Doğrulanamadı" yazan her madde ilk saatte gerçek makinede ya da dosyada denenir; sonuç `docs/progress/` notuna yazılır.

### 18.1 FLAME 2023 Open ve GP burun önseli
| Konu | Bulgu | Durum | Mimariye etkisi |
|---|---|---|---|
| Lisans | [Open Model License](https://flame.is.tue.mpg.de/modellicense.html): yalnız FLAME 2023 Open için CC-BY-4.0, ticari dahil. Atıf + lisans linki + değişiklik notu gerekir. | Doğrulandı | Değişmez. README'ye atıf metni eklenir (Üye4). |
| Köşe/bileşen sayısı | 5023 köşe, 9976 yüz, `shapedirs` 300 şekil + 100 ifade | **Doğrulandı (PR #9, dosyadan)** | Değişmez. |
| UV ve doku | 2023 Open paketinde **UV yok**. Doku modeli ayrı paket ve [ayrı lisans](https://flame.is.tue.mpg.de/texturelicense.html) | **Doğrulandı (PR #9)** | xatlas ana yol (§9 #4). |
| `FLAME_masks.pkl`, landmark embedding | Resmi FLAME sitesinden indirildi (PR #9), ama readme'lerinde **lisans yazmıyor**. Hugging Face yansılarının lisansı belirsiz. | Kısmen (kaynak resmi, lisans yok) | **Değişti:** burun maskesine güvenilmez. Burun köşeleri şablonda pronasale'den jeodezik yarıçapla seçilir (~10 dk, Efsun). MediaPipe→FLAME eşlemesi §9 #5 B planındaki gibi elle yapılır; burun için ~10 nokta yeterli. Hazır embedding ancak lisansı açıkça CC-BY ise kullanılır. Yansılardan indirilmez. |
| GP önseli fizibilitesi | Burun ~250-400 köşe; 3N ≈ 750-1200 boyutlu `eigh` 1 saniyenin altında. Hazır Python GPMM yok, Scalismo Scala. NumPy ile ~40 satır. Risk: çekirdek uzunluk ölçeği ve genliğin ayarı. | Tahmin | §17 #6 kararı değişmez: 2 saatlik zaman kutusu, bayrak arkasında. Sıra: PCA alt uzayı + jeodezik çekirdek, simetri en son. |
| GP sonsal kovaryansı | Rasterleştirici yok, Jacobian'lar güvenilir değil, pratik değil | Değerlendirme | **Değişti:** §17 #7(b) kaldırıldı. Güven haritası yalnız kapsama tabanlı. |
| Jeodezik mesafe | `potpourri3d` MIT, ama 1.4.0 için Windows wheel doğrulanamadı. `scipy.sparse.csgraph.dijkstra` ek bağımlılık istemez ve 5023 köşede anlık. | Kısmen | Değişmez. §7.1 zaten Dijkstra diyor. potpourri3d isteğe bağlı. |

### 18.2 Çalışma ortamı: RTX 5060 (sm_120) + Windows
| Bileşen | Bulgu | Durum | Karar / komut |
|---|---|---|---|
| Python | `backend/.venv` = 3.12.10. pillow-heif 3.11+ istiyor. | Doğrulandı (makinede) | 3.12 kalır. |
| PyTorch | **Makinede doğrulandı (PR #9):** `torch==2.14.1+cu130` RTX 5060 Laptop'ta (sürücü 582.05) CUDA görüyor | Doğrulandı | `requirements.txt`'te `--extra-index-url https://download.pytorch.org/whl/cu130` ile sabit. Araştırmadaki cu128 önerisinin yerini aldı. |
| onnxruntime-gpu | **Makinede doğrulandı (PR #9):** `onnxruntime-gpu==1.32.0` (CUDA 13) `CUDAExecutionProvider` ile çalıştı; torch çıktısıyla maks. fark 3e-7 | Doğrulandı | 1.32.0 sabit. Yedek sırası aynı: DirectML → CPU. `onnxruntime` ve `onnxruntime-gpu` aynı venv'e birlikte kurulmaz. DAViD'in kendisiyle gerçek çıkarım hâlâ denenmeli (§18.5 #2). |
| DAViD | [microsoft/DAViD](https://github.com/microsoft/DAViD), MIT. ONNX'ler: foreground, depth, normal (ViT-B ve ViT-L, `_384`) ve `multi-task-model-vitl16_384` | Doğrulandı (dosya adları) | Önce **ViT-B foreground + normal** (daha küçük, hızlı); bellek elverirse multi-task ViT-L. Girdi boyutu (dosya adında 384, kodda `roi_size=512`) ve normal ekseni/işareti **doğrulanmalı**: K0'da sentetik küre ya da yüz fotoğrafıyla işaret testi (Efsun). Modeller `backend/models/`'a indirilir; git dışı. |
| MediaPipe | `mediapipe` 1.3.0 (3 Aralık 2026), Windows x64, Python 3.9-3.14 | Doğrulandı (PyPI) | İris noktaları 468-477; ±90°'de tespit düşer. Bu §5.3 aşama 1 varsayımıyla uyumlu (profil adayı yaw takibinden). Tasks API davranışı K0'da denenir. |
| pillow-heif | 1.9.0. Derinlik `im.info["depth_images"]`. Matte okuma "beta", doğrulanamadı. Eski libheif'te heap taşması açığı var. | Kısmen | `pillow-heif==1.9.*` sabitlenir. Matte'e güvenilmez; §17 #9 yalnız derinlik için, o da HEIC Portre varsa. |
| Süre bütçesi (~18 sn GPU) | Benchmark bulunamadı. MediaPipe ve DAViD birkaç saniyeyi geçmez; bütçeyi fit belirler. | Doğrulanamadı | Her aşama `time.perf_counter()` ile ölçülür ve `timings`'e yazılır (zaten API'de var). |

### 18.3 Klinik ve antropometrik sayılar
Sunumda söylenecek sayılar bunlardır. "Doğrulanamadı" olanlar jüriye söylenmeden önce makaleden bir kez daha okunur (Üye4, sunum hazırlığında).

| Ölçüm | Değer | n | Kaynak | Durum |
|---|---|---|---|---|
| Nasofrontal, genç Türk | K 133,16 ± 8,88°; E 123,85 ± 13,23° | 59 K / 56 E | [BJORL 2014](https://scielo.br/j/bjorl/a/mLHSJNXFW6KzdPT3SFhgScG/?lang=en) | Doğrulandı |
| Nasolabial, genç Türk | K 98,91 ± 10,01°; E 97,91 ± 8,78° (cinsiyet farkı anlamsız) | aynı | aynı | Doğrulandı |
| Burun ucu / alar eğim | K 77,91 / 80,89°; E 82,16 / 85,98° | aynı | aynı | Doğrulandı |
| Türk erkek, ayrı çalışma | Nasofrontal 134,96°, nasolabial 90,32°, burun uzunluğu 56,92 mm, alar genişlik 23,14 mm | 108 E | [Uzun 2006](https://avesis.omu.edu.tr/yayin/13b01360-a59b-4404-8f17-1c254778588b/the-average-values-of-the-nasal-anthropometric-measurements-in-108-young-turkish-males) | Doğrulandı. BJORL 2014 ile çelişir; bant olarak BJORL 2014 kullanılır (iki cinsiyet + SS var). |
| Estetik ideal, nasolabial | E 90-95°, **K 100-105°** | – | [Zojaji 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6505355) | **Düzeltildi** (eski metin "K 95-110°" diyordu; §8.7 güncellendi) |
| Estetik ideal, nasofrontal | E 120-130°, K 115-125° | – | aynı | Doğrulandı; §8.7'ye eklendi |
| Goode oranı | 0,55-0,60 | – | Birincil kaynak bulunamadı | Doğrulanamadı; "literatürde yaygın referans" etiketiyle |
| Deri kalınlığı (BT) | sellion 6,7 ± 1,7; rhinion 2,1 ± 0,7; supratip 4,8 ± 1,0; uç 3,1 ± 0,6; kolumella 2,6 ± 0,4 mm | 190 | [JAMA FPS 2019](https://iro.uiowa.edu/esploro/outputs/journalArticle/Assessing-Nasal-Soft-Tissue-Envelope-Thickness-for/9984697725102771) | Doğrulandı (özet) |
| İris çapı (HVID) | 11,64 ± 0,49 mm; etnik fark ~0,26 mm | 50 göz | [Martin & Holden 1982 (tez içinde)](https://wiredspace.wits.ac.za/bitstreams/5d7bc863-8a82-4553-8651-abcf250ccff3/download) | **Düzeltildi:** ölçek belirsizliği ±%4 → **±%5-6** (§8.2 ve JSON örnekleri güncellendi). Türk verisi yok. |
| Kemer azaltma | 4,4 ± 1,4 mm | 113 | [PMC10521777](https://pmc.ncbi.nlm.nih.gov/articles/PMC10521777) | Doğrulandı. Koruyucu teknik (subdorsal şerit); sunumda belirtilir. |
| Türk erkek rinoplastisi | Nasolabial 87,6 ± 14,0° → 98,5 ± 9,7°; Goode 0,56 → 0,60 | 28 E | [Braz J ORL 2018](https://www.redalyc.org/journal/3924/392456394005/html) | Doğrulandı. Hazır ayar (+10° uç kalkıklığı) buna dayanır; sunumda "n = 28, geniş yayılım" denir. |
| VECTRA simülasyonu ve gerçek | Gerçekte uç daha çıkık; rotasyon farkı anlamsız | 40 | [Persing 2018](https://www.springermedizin.de/three-dimensional-imaging-in-rhinoplasty-a-comparison-of-the-sim/15781524) | Yön doğrulandı, mm farkı doğrulanamadı |
| Burun uzunluğu tanımı | n-sn (ölçüm çizgisi) ve n-prn (Goode paydası ve #8 aracı) ayrı | – | Farkas birincil tanımı açılamadı | §8.7'de ayrıldı |

Deri kalınlığı önseli (§17 #8) bu sayılarla uyumlu: sellion en kalın, rhinion en ince. Çarpanlar (×1,3 / ×1,1 / ×0,8) sezgisel; ölçülmüş bir ilişki değildir, sunumda öyle söylenmez.

### 18.4 GLB, three.js ve dışa aktarma
| Konu | Bulgu | Karar |
|---|---|---|
| GLB yazımı | trimesh `process=False` köşeleri olduğu gibi yazar; dikişte kendisi bölmez | Hazırlıkta her yüz köşesi için `(topo_v, uv_idx)` çiftleri `np.unique` ile tekilleştirilir → GLB köşe sırası; `glb_to_topo = topo_v[unique]`. xatlas kullanılırsa `vmapping` doğrudan `glb_to_topo` olur. **Birim testi (Üye2):** GLB geri okunur, `np.allclose(glb.vertices, topo.vertices[glb_to_topo])`. |
| Unlit malzeme | trimesh `KHR_materials_unlit` yazmaz | Frontend'de `MeshBasicMaterial` (zaten §8.9). GLB'ye eklenti yalnız gerekirse pygltflib ile yamanır. |
| OBJ + MTL + doku | trimesh `TextureVisuals` ile yanına `.mtl` ve PNG yazar; OBJ'de `vt` ayrı olduğu için dikiş sorunu yok | `/model_obj.zip` için yeterli; çıktı K2'de bir kez elle açılıp kontrol edilir. |
| GLTFLoader | Accessor sırasını korur. Draco/meshopt sırayı değiştirebilir. | **Draco ve meshopt kullanılmaz.** Interleaved gelirse `attr.data.needsUpdate`. |
| Anlık deformasyon | 5-10k köşe 60 fps'te sorun değil | Yalnız etkilenen köşeler döngüye alınır (seyrek ağırlık); karede tek `needsUpdate`; baz konumlar `Float32Array`'de önbellekte; `computeBoundingSphere` sürükleme bitince. |
| Normaller | `computeVertexNormals` dikişte kırık üretir | §7.1 güncellendi: topo üzerinden hesapla, `glb_to_topo` ile dağıt. Oran tabanlı gölgeleme (§8.9) `n_eski`/`n_yeni`'yi böyle alır. |
| Dışa aktarma | Düzenlenmemiş GLB backend'deki dosyanın aynısıdır. Düzenlenmiş GLB `GLTFExporter().parseAsync(mesh, {binary: true})` ile alınır. | Brief'in istediği "düzenlenmemiş model" yeniden dışa aktarılmaz; sha256 `changes.json`'daki ile aynı kalır. |
| Perde | Tek renderer, iki mesh (layers 1/2), `setScissorTest` + `setScissor` | Üye3 bu deseni kullanır. |
| Ağırlık boyutu | 12 araç × 5023 × float32 ≈ 240 KB yoğun; seyrek (indeks + float16) ~30-60 KB | `meta.json` içinde seyrek; sorun değil. |
| Pafta | Ayrı ekran dışı renderer (800×800, `setPixelRatio(1)`), her görünümde `render` → hemen `toDataURL`. Tuzaklar: JPEG'de şeffaf arka plan siyah çıkar (`scene.background` ver); bitince `dispose()` + `forceContextLoss()`. | jsPDF A4 yatay, 6 sütun × 2 satır. |

### 18.5 İlk saatte denenecekler (K0'a eklenir, sonuçlar `docs/progress/`'e)
1. ~~`torch.cuda.get_arch_list()` içinde `sm_120` var mı?~~ **Yapıldı (PR #9):** torch 2.14.1+cu130 CUDA görüyor.
2. DAViD ViT-B normal modelinde gerçek çıkarım. ONNX Runtime CUDA sağlayıcısı küçük bir modelde çalıştı (PR #9, 1.32.0); **DAViD'in kendisi hâlâ denenmeli.** (Üye2)
3. DAViD girdi boyutu ve normal ekseni/işareti (sentetik küre testi). (Efsun)
4. ~~FLAME 2023 Open paketinin içeriği~~ **Yapıldı (PR #9):** 5023 köşe, 9976 yüz, 300 + 100 bileşen, UV yok; maske ve embedding resmi siteden indirildi, lisans metni yok (§19.1).
5. MediaPipe 1.3.0 Tasks API: ±45° ve ±90°'de tespit oranı (geliştirme setinde). Yükleme ve tek görüntü süresi doğrulandı: 0,05 sn / 4 ms (PR #9, sentetik görüntü). (Efsun)
6. `potpourri3d` Windows wheel'i var mı? Yoksa Dijkstra'da kalınır. libigl (`pip install libigl`) de alternatif (§19.2). (Efsun, 2 dk)

---

## 19. Yeni girdiler: PR #9, PR #10 ve Codex önerisi (5 Aralık)

Hakem kararından sonra üç girdi geldi. Omurga değişmedi: FLAME 2023 Open, 12 araç, iris ölçeği, iş API'si aynen kalıyor. Bu bölüm, her girdiden neyin alındığını ve neyin neden alınmadığını yazar.

### 19.1 PR #9 (Muharrem): backend GPU ortamı ve model indirme betiği
Bu PR, mimarideki en büyük belirsizlikleri gerçek makinede kapattı.

| Bulgu | Mimariye etkisi |
|---|---|
| torch 2.14.1+cu130 ve onnxruntime-gpu 1.32.0 (CUDA 13) RTX 5060'ta çalışıyor | §5.2, §9 #1 ve §18.2 güncellendi. Risk #1 kapandı. |
| trimesh ile FLAME ortalama kafası GLB'ye yazılıp okununca 5023 köşe aynı sırada | §18.4'teki `glb_to_topo` yaklaşımı doğrulandı (UV dikişi yokken). xatlas UV'si gelince dikişte bölünen köşeler için birim testi yine şart. |
| FLAME 2023 Open: 5023 / 9976, 300 + 100 bileşen, **UV yok** | §9 #4 gerçekleşti: xatlas ana yol. Doku pişirme (Üye2) xatlas UV'sini bekler; o gelene kadar mock UV ile çalışılır. |
| `FLAME_masks.pkl` ve `mediapipe_landmark_embedding.npz` resmi siteden indirildi, lisans metni yok | **Karar (Efsun):** geliştirmede hız için kullanılabilir. Brief, ticari olmayan ya da lisansı belirsiz parçaya README'de işaretlemek şartıyla izin veriyor. Burun bölgesi yine kendimiz seçilir (§18.1, 10 dk). Kendi MediaPipe→FLAME eşlememiz (§9 #5) B planı olarak kalır; K3'e kadar lisans netleşmezse README'de "lisans belirtilmemiş" diye işaretlenir. |
| `requirements.txt` cu130 indeksini `--extra-index-url` ile ekliyor | Kabul. Not: `+cu130` yerel sürüm etiketi PyPI'da olmadığı için yanlış paket inme riski düşük. |
| `opencv-python` ayrıca kurulmamalı, mediapipe `opencv-contrib-python` getiriyor | §5.2'deki "`opencv-python`" ifadesi yerine `opencv-contrib-python` kullanılır. |
| `download_models.ps1` maske ve embedding'i **zorunlu** sayıyor (eksikse çıkış kodu 1) | Küçük uyumsuzluk: mimaride bunlar isteğe bağlı. Üye2'ye not: eksikse uyarı verip devam etsin (`docs/progress/` notu). |
| `anthropic` ve `openai` hâlâ `requirements.txt`'te | Ürün içinde LLM yok (§5.2); kaldırılabilir, acil değil. |

### 19.2 PR #10 (Efsun): açık kaynak taraması
Taramadaki parçalar aşağıdaki gibi değerlendirildi. Kural (brief): kütüphane ve varlık doğrudan kullanılabilir, başka projenin uçtan uca hattı kopyalanmaz, alınan her fonksiyon README'de kaynak gösterilir.

| Parça | Lisans | Karar | Neden / nerede |
|---|---|---|---|
| **flame-head-tracker** (MediaPipe → FLAME oturtma, FOV optimizasyonu) | MIT | **Alınır, okuma + fonksiyon düzeyinde** | §5.3 aşama 3'ün en hızlı başlangıcı. Nokta eşlemesi ve FOV kodu okunur; DECA/MICA bağımlılıkları kullanılmaz. Efsun, 13:30-15:00. |
| **MediaPipe `canonical_face_model.obj`** (468 köşe + UV) | Apache-2.0 | **Alınır: Level 0'ın temeli** | Level 0 "MediaPipe yüz ağı + ön foto dokusu" zaten mimaride; bu dosya ona UV'yi hazır verir. Codrops rehberindeki tuzak: UV'leri 468 köşe sırasına göre yeniden dizmek. Üye2 (level 0), Üye3 (mock). |
| **libigl** çekirdek modülü (`cotmatrix`, `harmonic`, `heat_geodesic`) | MPL2 (çekirdek) | **İsteğe bağlı** | Araç ağırlıkları Dijkstra + Wendland ile yeterli (§7.1). libigl, düşüşte kıvrım görülürse biharmonik ağırlık için ve GP denemesinde jeodezik için yedek. `igl.copyleft` (GPL) **kullanılmaz**. |
| RealDenseFace: Adam yerine Gauss-Newton | Makale | **Yedek optimizasyon** | Aşama 3 K2'de 3 sn bütçeyi aşarsa poz + şekil için Gauss-Newton/Levenberg-Marquardt (`scipy.optimize.least_squares`). |
| photometric_optimization `head_template_mesh.obj` UV'si | Repo MIT, ama UV FLAME 2020 türevi | **Kullanılmaz** | FLAME 2020 ve doku uzayı ticari değil (§10); 2023 Open ile topoloji aynı olsa da UV'nin lisansı belirsiz. xatlas. |
| face-parsing.PyTorch (`79999_iter.pth`) | Kod MIT, ağırlık CelebAMask-HQ (araştırma verisi) | **Kullanılmaz (çekirdekte)** | §10'da gri lisans olarak elenmişti; maskeyi DAViD veriyor. Gözlük/saç maskesi gerekirse yalnız geliştirmede denenebilir. |
| MoGe-2 | Kod MIT, ağırlık doğrulanmadı | **Kullanılmaz** | §3'te elendi; normal DAViD'den. |
| three.js morph target ile araç | MIT | **Kullanılmaz** | §11 #7 kararı: araçlar tarayıcıda `meta.json` ağırlıklarıyla deformasyon; GLB düzenlenmemiş kalır. |
| video-head-tracker (SH ışık + kamera iç parametresi) | Kontrol edilmeli | Yalnız okuma | §8.9 oran tabanlı gölgeleme için referans; kod alınmaz. |
| Spark + gsplat (Gaussian) | MIT / Apache-2.0 | **Kullanılmaz** | §11 #10: Gaussian katmanı yok. |
| DECA, MICA, Pixel3DMM, VHAP | Ticari değil | **Kullanılmaz** | §10. VHAP'in maske editörü yalnız fikir. |
| RhinOnBlender, OrtogOnBlender, imec NOSE | Yayın / ürün | **Sunuma girer** | "Önceki çalışmalar ve farkımız" slaytı (Üye4): onlar 26-40 fotoğraf ya da "ortalama Kafkas burnu"; biz 3 fotoğraf + kişiye özgü burun + Türk normları. |

README'ye "Kullanılan açık kaynak parçalar" tablosu eklenir: repo, lisans, alınan fonksiyon (Üye4, K5'e kadar; §10'daki lisans tablosuyla birleştirilir).

### 19.3 Codex önerisi (`03-arch-codex.md`): aşamalı yerel rekonstrüksiyon
Codex'in önerisi FLAME'siz, CPU öncelikli, 6 araçlı ve morph target tabanlı bir hat öneriyor. Bunlar seçilen mimariyle çelişiyor ve alınmadı:
- **FLAME'siz kanonik yüz ağı:** kafa bütünlüğü (A5) ve 6 görünümde profil (A3) zayıf kalır; Level 0 zaten bu yolu yedek olarak tutuyor.
- **Yalnız 6 araç:** B'nin 6 puanlık ek araç kısmı kaybedilir.
- **"Ölçülmemişse mm iddiası yok":** brief kaydırıcıların mm/derece olmasını şart koşuyor. Bizde iris ölçeği ±%5-6 belirsizlikle gösteriliyor; bu daha dürüst bir orta yol.
- **DA3-Small ve Gaussian PLY eklentileri:** §11 #10 ve §3'teki kararlarla aynı gerekçeyle dışarıda.

Ama öneri, mimarinin zayıf kaldığı **işletim ve güvenilirlik** tarafında somut katkılar içeriyor. Bunlar alındı:

| Katkı | Nereye | Sahip |
|---|---|---|
| Kamera pozunu burundan bağımsız çıpalarla (`solvePnPRansac`) çözmek; burun noktaları ilk poz aşamasında ağırlık 0 | §5.3 aşama 3 (güncellendi) | Efsun |
| Sunucu yalnız `127.0.0.1`; demoda Vite çıktısı FastAPI'den aynı adresten (tek süreç, CORS yok) | §12.1 işletim kuralları | Üye2 |
| Atomik yayın: geçici klasöre yaz, GLB'yi geri oku ve test et, sonra yeniden adlandır | §12.1 | Üye2 |
| İptal bayrağı: işçi her aşama sınırında kontrol eder; silinmiş işin geç sonucu yayımlanmaz | §12.1 | Üye2 |
| HTTP durum kodları (422 / 413 / 415 / 404 / 409 / 429) | §12.1 | Üye2 |
| Sert hata ile yumuşak uyarının ayrılması: kullanılabilir bir seti boş bırakmamak | §8.4 zaten böyle (yalnız `NO_FACE` engeller); korunur | Üye2 |
| Geri alma geçmişine her fare hareketi değil, kaydırıcı bırakıldığında (commit) kayıt eklenir | §7.1 / `history.js` | Üye4 |
| Doku kapsama maskesi: her texel için gözlendi / gözlenmedi; büyük gözlenmemiş alan kişiye ait gibi gösterilmez | §8.3 doku + §17 #7 güven haritası (aynı veri) | Üye2 + Efsun |
| Saklı profil hatasını yalnız ortalama değil **medyan ve P90** ile raporlamak | §8.1 benzerlik karnesi, `report.json` | Efsun |
| Önceden hazırlanmış model canlı üretim gibi sunulmaz; süre iddiası kesintisiz kayıttan | §15 demo kuralı | Üye4 |
| Model ağırlıkları için SHA-256 envanteri (dosya, sürüm, lisans, özet) | README lisans tablosu | Üye4 |

### 19.4 Bu turdan sonra açık kalan kararlar
1. **FLAME maske/embedding kullanımı:** Önerilen yukarıda (geliştirmede kullan, README'de işaretle). Efsun onaylar.
2. **FLAME klasörü:** PR #9 ile `backend/models/flame/` netleşti. `.gitignore`'daki eski `backend/assets/flame/` satırı artık gereksiz ama zararsız.
3. **Roller:** Muharrem backend'i fiilen üstlendi (PR #9). Ramazan ve Talha'nın rolleri hâlâ onay bekliyor.

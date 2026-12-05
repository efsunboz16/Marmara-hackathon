# Komşu alanlar taraması: denenmemiş yöntemler ve katkılar (Efsun, Claude ile)

Girdi: `00-brief.md`, `03-arch-efsun.md`. Durum: araştırma notu; `judge` ve mimari önerileri için ek girdi.
Canlı doküman (şemalarla): [Komşu Alanlar Taraması](https://claude.ai/artifact/7K1TcAV8yYSWCkdCK7oguy).

## Özet
Konunun beş komşu alanı (klinik rinoplasti, antropometri, tıbbi şekil modelleme, telefon fotoğrafçılığı, belirsizlik/değerlendirme) tarandı; hackathon takımlarının büyük ihtimalle bakmayacağı on katkı bulundu. En değerli beşi:

1. **Gaussian süreç burun önseli:** FLAME'i tıbbi görüntülemedeki GPMM yöntemiyle buruna özel genişletmek; daha kararlı burun inceltme ve bedavaya köşe başına ±mm belirsizlik.
2. **Jüri için "fotoğrafla karşılaştır" modu:** jürinin zaten yapacağı göz karşılaştırmasını tek tıkla, piksel hizalı yaptırmak.
3. **Telefonun gizli yüz bükmesi:** geniş açılı ön kameralarda yazılım yüzü bükebilir; robust kayıp ve görünüm başına küçük 2D düzeltme ile korunmak.
4. **Türk nüfus normları:** ölçüm çizgilerinde Batılı idealin yanında Türk kadın/erkek ortalamaları (ör. nasolabial ~98°).
5. **Klinik alan bilgisi:** bölgeye göre 3 kat değişen deri kalınlığı (rhinion 2,1 mm, sellion 6,7 mm) ve kemer azaltmanın sırtı açması; araçları "cerrahın diliyle" konuşturmak.

**Hemen yapılacak:** ilk saatte geliştirme setinin dosya biçimi, EXIF ve videosu kontrol edilsin (aşağıdaki liste). GP önseli, Laplacian sürümü yedekte tutularak 02:00'deki zorunlular aşamasına alınsın.

## Değerlendirme: katkı ve efor
On fikrin dokuzu düşük eforlu; 1 ve 6 en yüksek katkıyı veren ikisi. Konumlar nitel bölge yerleşimidir.

```mermaid
quadrantChart
  title Katkı × efor (numaralar karar tablosuyla aynı)
  x-axis Düşük efor --> Yüksek efor
  y-axis Düşük katkı --> Yüksek katkı
  quadrant-1 Planla
  quadrant-2 Hemen yap
  quadrant-3 Vakit kalırsa
  quadrant-4 Yapma
  "1 Foto karşılaştırma": [0.12, 0.92]
  "9 HEIC ekleri (varsa)": [0.15, 0.82]
  "7 Güven haritası": [0.35, 0.72]
  "5 Cerrahi eşlik": [0.38, 0.64]
  "2 EXIF + yedek odak": [0.10, 0.62]
  "4 Türk normları": [0.30, 0.58]
  "3 Robust kayıp": [0.20, 0.56]
  "8 Deri kalınlığı": [0.42, 0.55]
  "6 GP burun önseli": [0.62, 0.88]
  "10 Videoya dokuda düşük öncelik": [0.15, 0.35]
```

Sağ alt köşede (yüksek efor, düşük katkı) hiçbir fikir kalmadı; elenenler (difüzyon doku tamamlama, I-JEPA, 2D Gaussian fotometri) önceki notlarda elendi.

## Klinik rinoplasti ve yumuşak doku
Cerrahi literatürün üç bulgusu araçları "kaydırıcı oynatma"dan "cerrahın diliyle konuşan simülasyon"a taşıyabilir.

### 1. Deri kalınlığı bölgeden bölgeye değişir
| Bölge | Ortalama yumuşak doku kalınlığı (BT) |
|---|---|
| Sellion / nasion | 6,7 mm |
| Supratip | 4,8 mm |
| Uç | 3,1 mm |
| Kolumella | 2,6 mm |
| Rhinion | 2,1 mm (en ince) |

Kaynak: [JAMA Facial Plastic Surgery 2019](https://iro.uiowa.edu/esploro/outputs/journalArticle/Assessing-Nasal-Soft-Tissue-Envelope-Thickness-for/9984697725102771). Derinin nasion'da en kalın, rhinion'da ince, uçta yeniden kalın olduğu başka bir çalışmada da bulunmuş ([PMC6908396](https://pmc.ncbi.nlm.nih.gov/articles/PMC6908396)); deri yaşla rhinion, supratip ve uçta kalınlaşıyor ([PRS 2022](https://pubmed.ncbi.nlm.nih.gov/35994354/)).

*Katkı:* Kaydırıcı = deri yüzeyindeki mm kuralı bozulmaz. Ama araç bölgelerine bir **deri kalınlığı önseli** eklenir: (a) düşüş yarıçapı kalın deride daha geniş, ince deride daha keskin; (b) arayüzde isteğe bağlı "deri kalınlığı" katmanı ve "supratip kalın deride değişiklik daha az öngörülebilir" bilgisi. Efor düşük, jürinin D kriterinde alan bilgisi olarak güçlü.

### 2. Kemer azaltma sırtı "açar"
Kemer alındığında sırtta açık çatı oluşur ve genellikle osteotomi ile kapatılır ([PMC4956876](https://pmc.ncbi.nlm.nih.gov/articles/PMC4956876)); kapatılmayan açık çatı geniş ve düz bir kemik kubbe bırakır ([PMC7209896](https://pmc.ncbi.nlm.nih.gov/articles/PMC7209896)). Kemik taban genişliğinin alar tabanın ya da interkantal mesafenin %70-80'i olması hedeflenir ([PMC10901595](https://pmc.ncbi.nlm.nih.gov/articles/PMC10901595)).

*Katkı:* Şartname her aracın yalnız kendi bölgesini değiştirmesini istediği için otomatik bağlama yok. Bunun yerine **"cerrahi eşlik önerisi"**: kemer belirgin azaltılınca "Gerçek ameliyatta bu kadar kemer alımı sırtı açar; genellikle sırt daraltılır. Sırt genişliği aracını deneyin." bilgisi. Kemik taban genişliği interkantal mesafenin %80'ini aşarsa ölçüm çizgisi uyarır. Eşik kaynakta yok; "gösterge" olarak sunulmalı, kesin cerrahi kural olarak değil.

### 3. Gerçekçi aralıklar ölçülmüş
- Koruyucu rinoplasti yapılan 113 hastada kemer ortalama 4,4 mm alçaltılmış ([PMC10521777](https://pmc.ncbi.nlm.nih.gov/articles/PMC10521777)); şartnamedeki −4 mm alt sınırıyla örtüşüyor.
- 28 Türk erkek hastada nasolabial açı ameliyattan önce 87,6°, sonra 98,5°; Goode oranı 0,56'dan 0,60'a çıkmış ([Braz J ORL 2018](https://www.redalyc.org/journal/3924/392456394005/html)). Demo için "tipik Türk erkek rinoplastisi" hazır ayarı: uç kalkıklığı ~+10°, uç çıkıklığı hafif artış.
- VECTRA çalışmasında gerçek sonuçta uç simülasyondan daha çıkık çıkmış, uç rotasyonunda fark yok ([Springer](https://www.springermedizin.de/three-dimensional-imaging-in-rhinoplasty-a-comparison-of-the-sim/15781524)); arayüzdeki "simülasyon sonuç garantisi değildir" notu bu kanıta dayanır.

## Antropometri ve popülasyon
| Ölçüm | Genç Türk kadın (n=59) | Genç Türk erkek (n=56) |
|---|---|---|
| Nasofrontal açı | 133,16° ± 8,88 | 123,85° ± 13,23 |
| Nasolabial açı | 98,91° ± 10,01 | 97,91° ± 8,78 |
| Burun ucu açısı | 77,91° ± 9,80 | 82,16° ± 9,98 |
| Alar eğim açısı | 80,89° ± 8,33 | 85,98° ± 8,72 |

Kaynak: [Braz J Otorhinolaryngol 2014](https://doaj.org/article/960bd69389b54983af95a1d195504aa0). Türklerin burun uzunluğu, genişliği ve yüksekliği Kazaklardan büyük, nasofrontal ve nasolabial açıları daha küçük bulunmuş ([DergiPark](https://dergipark.org.tr/tr/download/article-file/3930044)). Orta Doğu burnunda deri genellikle normal ile kalın arasında ([PMC6239157](https://pmc.ncbi.nlm.nih.gov/articles/PMC6239157)). Estetik ideal: nasolabial açı erkekte 90-95°, kadında 100-105° ([PMC6505355](https://pmc.ncbi.nlm.nih.gov/articles/PMC6505355)).

*Katkı:* Ölçüm çizgilerinde iki bant, **"Türk nüfus ortalaması ± SS"** ve **"estetik ideal"**, cinsiyete göre seçilebilir; "tipik Türk erkek rinoplastisi" hazır ayarı; sunumda "ölçümlerimiz Türk nüfusu normlarıyla karşılaştırılır" cümlesi. Efor düşük (JSON sabiti + bant çizimi).

## Şekil modelleme: Gaussian süreç morfolojik modelleri
**Bulgu.** PCA tabanlı modeller (FLAME dahil) şekli eğitim örneklerinin doğrusal kapsamıyla sınırlar; GPMM ise şekil değişimini herhangi bir Gaussian süreçle tanımlar ve çekirdeğin Karhunen-Loève açılımının önde gelen bileşenleriyle temsil eder ([Lüthi ve ark.](https://ar5iv.arxiv.org/html/1603.07254)). Öğrenilmiş bir model spline benzeri bir modelle birleştirilerek, eğitim verisinin açıklayamadığı şekilleri de açıklayabilecek kadar esnek hale getirilebilir ([TPAMI 2017](https://shapemodelling.cs.unibas.ch/gravis-literature/publications/2017/2017_GP-MMs_Luethi.pdf)). Jeodezik mesafeli çekirdek deliklerin ve kıvrımlı bölgelerin çevresinde daha gerçekçi deformasyon veriyor ([Jousse ve ark.](https://export.arxiv.org/pdf/2112.11853)); Basel ekibi yüzlerin neredeyse ayna simetrik olmasını çekirdeğe ekliyor ([Gerig ve ark.](https://arxiv.org/pdf/1709.08398.pdf)).

**Projeye uyarlama**
1. Burun bölgesi için çekirdek: k = k_FLAME (burun köşelerinde FLAME PCA kovaryansı) + k_jeo (jeodezik kare-üstel, burun deliklerinin etrafında doğru davranır) + k_ayna (sol-sağ simetrik bileşen).
2. Hazırlık adımında bu çekirdeğin özayrışımı bir kez hesaplanır; önde gelen 50-100 baz fonksiyonu saklanır.
3. Aşama 4'te binlerce serbest köşe ofseti yerine bu katsayılar optimize edilir; önsel N(0, I). Daha az parametre, daha hızlı ve kararlı yakınsama, sınırda kendiliğinden sönme.
4. Kontur ve nokta kayıpları doğrusallaştırılınca problem Gauss-Gauss olur; sonsal kovaryans kapalı formda gelir → her köşe için mm cinsinden belirsizlik ("güven haritası").

*Neden değerli:* Jüri sorusu 3'e somut cevap: "FLAME'i, tıbbi görüntülemede kullanılan Gaussian süreç modeliyle buruna özel olarak genişlettik." Efor orta: çekirdek ve özayrışım NumPy ile (Scalismo Scala olduğu için kullanılmaz).

## Hesaplamalı fotoğrafçılık ve telefon verisi
### 1. HEIC içinde gömülü derinlik ve maskeler (fırsat)
iPhone Portre modu fotoğrafları derinlik haritası içerir, standart iPhone fotoğrafları içermez ([heic testleri](https://docs.rs/crate/heic/0.1.5/source/tests/depth_map.rs)). HEIF yardımcı görüntü türleri arasında portre matte, **ten matte** ve **gözlük matte** de var ([heic kaynağı](https://docs.rs/crate/heic/0.1.6/source/src/auxiliary.rs)); libheif ile çıkarılabilir.

*Katkı:* Dosya HEIC ise yardımcı görüntüler okunur; derinlik varsa burun bölgesine metrik kısıt, ten/gözlük matte varsa BiSeNet'e ek maske. Yoksa sessizce atlanır. Gizli setin biçimi bilinmediği için fırsat, temel değil.

### 2. Telefonun yüz düzeltme bükmesi (gizli risk)
Geniş açılı ön kameralar yüzleri uzatır, ezer ve eğer; Google'ın yöntemi yüz bölgelerinde stereografik izdüşüme yerel uyan bir bükme ağı oluşturuyor ([SIGGRAPH 2019](https://research.google/pubs/pub48423/)). Lens bozulması bundan ayrı bir sorun ve kalibrasyonla düzeltiliyor ([Lai ve ark.](https://arxiv.org/pdf/2111.09950)).

*Katkı:* Kamera uygulaması bu düzeltmeyi kendiliğinden uyguladıysa fotoğraf fiziksel perspektif izdüşümü değildir ve çok görüşlü oturtmayı sessizce bozar. Önlemler: (a) yüz kadraj merkezinde değilse uyar; (b) nokta ve kontur kayıplarında Huber/robust kayıp; (c) görünüm başına küçük 2D artık düzeltme (benzerlik dönüşümü).

### 3. EXIF kaybolabilir
Fotoğraflar mesajlaşma uygulamasından ya da ekran görüntüsü olarak geldiyse EXIF silinmiş olur. Yedek: MoGe-2 FOV, sonra demet ayarlamada odak serbest.

### 4. Video: geometri için evet, doku için dikkat
Baş dönerken kamera sabit → tüm karelerde iç parametreler aynı. Ama video kareleri sıkıştırılmış ve genelde düşük çözünürlüklü; MRF doku seçiminde düşük öncelik, yalnız fotoğrafın görmediği bölgeler (yanak arkası, kulak) için.

## Değerlendirme ve iletişim
### 1. Güven haritası
3DMM'lerde köşe başına belirsizlik mm cinsinden gösterilebiliyor ve belirsiz bölgede kararı ertelemek için kullanılıyor ([arXiv 2610.24646](https://arxiv.org/pdf/2610.24646)); çok görüşlü rekonstrüksiyonda belirsizlik perdeleme ve dar baz yüzünden güvenilmez bölgeleri işaret ediyor ([arXiv 2610.19173](https://arxiv.org/pdf/2610.19173)).

*Katkı:* GP sonsalından burunda köşe başına ±mm belirsizlik; açılır kapanır renk katmanı. Sunumda "Burnun altını hiçbir fotoğraf görmediği için modelimiz orada emin değil ve bunu gösteriyor" cümlesi D kriterindeki "sınırların açıkça söylenmesi" maddesini karşılar.

### 2. Jüri için "fotoğrafla karşılaştır" modu
Model her girdi fotoğrafının kestirilen kamerasından render edilip fotoğrafla perde, saydam bindirme ve kenar bindirme olarak gösterilir. Jüri aynı karşılaştırmayı zaten yapacak; tek tıkla ve piksel hizalı olunca iyi oturan modelin farkı net görünür. Efor düşük.

### 3. Yalnız noktalarla bile güçlü sonuç alınabilir
Bir patent başvurusu, yoğun ve doğru 2D noktaların yüz modeli oturtmada tek başına yeterli olduğunu, parametrik görünüm modeli ya da diferansiyellenebilir render gerekmediğini savunuyor ([US 12450859](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12450859)). Bu, kapalı formlu nokta oturtmasıyla başlayıp rasterleştiriciye bağlı olmama kararını (RTX 5060 + Windows) destekliyor; burun için nokta yoğunluğunu artırmak en ucuz kalite kaldıracı.

## Karar tablosu
| # | Fikir | Alan | Katkı (kriter) | Efor | Risk | Karar |
|---|---|---|---|---|---|---|
| 1 | Jüri için "fotoğrafla karşılaştır" modu | Değerlendirme | Yüksek (A, D) | Düşük | Düşük | Hemen (M2) |
| 2 | EXIF ve dosya biçimi kontrolü + yedek odak | Telefon verisi | Orta (A, sağlamlık) | Düşük | Düşük | Hemen (M0) |
| 3 | Telefon bükmesine karşı robust kayıp + 2D artık | Telefon verisi | Orta (A3, A4) | Düşük | Düşük | Hemen (M1) |
| 4 | Türk nüfus normu bantları + hazır ayar | Antropometri | Orta (C, D) | Düşük | Düşük | M3 |
| 5 | Cerrahi eşlik önerileri (açık çatı, kemik taban oranı) | Klinik | Orta (B, D) | Düşük | Orta (eşik kaynakta yok) | M3, "gösterge" olarak |
| 6 | GP burun önseli (FLAME + jeodezik + ayna çekirdeği) | Şekil modelleme | Yüksek (A3, A4, hız) | Orta | Orta | M2, Laplacian sürümü yedek |
| 7 | GP sonsalından güven haritası | Değerlendirme | Orta (D) | Düşük (6 varsa) | Düşük | M3 |
| 8 | Deri kalınlığı önseli + bilgi katmanı | Klinik | Orta (B, D) | Düşük | Düşük | M3 |
| 9 | HEIC yardımcı görüntüleri (derinlik, ten, gözlük) | Telefon verisi | Yüksek ama yalnız varsa | Düşük | Yüksek (gizli sette olmayabilir) | Dev setinde HEIC varsa |
| 10 | Video karelerine dokuda düşük öncelik | Telefon verisi | Düşük-orta (A2) | Düşük | Düşük | MRF veri teriminde bir ağırlık |

### İlk saat kontrol listesi
- [ ] Geliştirme setindeki dosyaların biçimi (JPEG/HEIC), EXIF'te odak var mı, HEIC ise yardımcı görüntü var mı?
- [ ] Yüzler kadraj merkezinde mi, kenarda bükülme belirtisi var mı?
- [ ] Video çözünürlüğü ve kare hızı; baş dönüş açısı ±90°'ye ulaşıyor mu?

Not: Yüz fotoğrafları bu klasöre ve repoya konmaz; kontrol sonuçları yalnız metin olarak yazılır.

# Brief: Fotoğraftan 3D Burun Simülasyonu (Pro Sicht)

Kaynak: "Yarışma Konusu ve Beklentiler Raporu" (Pro Sicht, 13 sayfa PDF). Bu dosya o raporun özetidir; tereddütte PDF esastır.

## Görev
Telefonla çekilmiş 3 fotoğraftan (ön, sağ ~45°, sol ~45°) **kişinin kendisi gibi görünen, dokulu, gerçekçi bir 3D kafa** üret. Burnun tanımlı bölgelerini **kaydırıcılarla mm/derece cinsinden** değiştir. Öncesi/sonrası **6 standart görünümde yan yana ve kaydırmalı (perde)** göster. Beklenen: çalışan, demoya hazır MVP.

## Girdi
| Girdi | Durum |
|---|---|
| Ön fotoğraf (nötr ifade) | Zorunlu |
| Sağ çapraz ~45°, sol çapraz ~45° | Zorunlu |
| Sağ/sol profil ±90° | İsteğe bağlı (burun profilini netleştirir) |
| Kısa video 5-10 sn (baş sağdan sola döner) | İsteğe bağlı, **+5 bonus** |

Çekim koşulları: telefon kamerası, iyi ve eşit ışık, nötr ifade, alın açık, gözlüksüz, yüz kadrajın büyük kısmında. Koşul sağlanmazsa uygulama uyarmalı.

## Beklenen çıktı
1. Dokulu, her açıdan döndürülebilen 3D kafa; **burun kişiye özgü** (ortalama burun kabul edilmez).
2. En az 6 temel burun aracı (kaydırıcı, mm/derece).
3. Öncesi/sonrası: standart görünümlerde yan yana + kaydırmalı.
4. Dışa aktarma: **düzenlenmemiş** model dokusuyla (GLB ya da OBJ + doku) + değişikliklerin JSON listesi.

**Kabul edilmez:** 2D görüntü, fotoğraf üzerinde rötuş, dokusuz (gri) mesh → A kriteri 0 puan.

## Fonksiyonel gereksinimler
| Kod | Gereksinim | Öncelik |
|---|---|---|
| F1 | 3 zorunlu fotoğraf yükleme | Must |
| F2 | Eksik/uygunsuz fotoğrafta anlaşılır uyarı | Must |
| F3 | Kişiye özgü 3D kafa; burun kişinin kendi burnu | Must |
| F4 | Fotoğraflardan ten dokusu | Must |
| F5 | Fare/dokunmayla döndürme, yakınlaştırma | Must |
| F6 | 6 temel araç, değer mm/derece görünür | Must |
| F7 | Araç seçilince kamera aracın referans görünümüne geçer | Must |
| F8 | Öncesi/sonrası yan yana | Must |
| F9 | Öncesi/sonrası kaydırmalı (perde) | Must |
| F10 | 6 standart görünüm tek tıkla (ön, ±45°, ±90°, alt) | Must |
| F11 | Sıfırla ve geri al | Must |
| F12 | Dışa aktarma (GLB/OBJ+doku) + değişiklik JSON'u | Must |
| F13 | Video ile model üretimi | Nice |
| F14 | 6 ek burun aracı | Nice |
| F15 | Ölçüm çizgileri (alın-burun açısı, burun-dudak açısı, uç çıkıklığı, burun uzunluğu) | Nice |
| F16 | Öncesi/sonrası mm fark haritası (renkli) | Nice |
| F17 | 6 görünüm öncesi/sonrası tek sayfa PNG/PDF pafta | Nice |
| F18 | Yüklemeden modele geçen sürenin ekranda gösterilmesi | Nice |
| F19 | Mobil uyumlu arayüz | Nice |

## Burun araçları
| Araç | Ne değişir | Referans görünüm | Birim, aralık | Seviye |
|---|---|---|---|---|
| Burun sırtı kemeri | Yandan görünen kemer azalır/artar | Profil | mm, −4/+2 | Temel |
| Burun ucu çıkıklığı | Uç öne çıkar/geri gider | Profil, alt | mm, ±4 | Temel |
| Burun ucu kalkıklığı | Uç yukarı/aşağı; burun-dudak açısı değişir | Profil | derece, ±15 | Temel |
| Burun ucu genişliği | Uç incelir/genişler | Ön, alt | mm, −3/+1 | Temel |
| Kanat tabanı genişliği | Kanatların yüze birleştiği genişlik | Ön, alt | mm, −4/+2 | Temel |
| Burun sırtı genişliği | Önden sırt çizgisi genişliği | Ön | mm, ±2 | Temel |
| Burun kökü | Gözler arası başlangıç yüksekliği | Profil | mm, ±3 | Ek |
| Burun uzunluğu | Kökten uca uzunluk | Profil | mm, ±5 | Ek |
| Delikler arası köprü | Kolumellanın yandan görünürlüğü | Profil, alt | mm, ±3 | Ek |
| Kanat açıklığı | Deliklerin dışa açılması | Alt, ön | mm, ±2 | Ek |
| Eğrilik düzeltme | Eğri burnu orta çizgiye getirir | Ön | %, 0-100 | Ek |
| Uç üstü çukurluğu | Ucun hemen üstündeki çukurluk | Profil, çapraz | mm, ±2 | Ek |

**Davranış kuralları:** değişiklik kenara doğru yumuşakça azalır (basamak, yırtılma, delik yok); kaydırıcı değeri modelde gerçekten o kadar mm/derece değiştirir; simetrik araçlar iki tarafı eşit etkiler (eğrilik hariç); aralık sonunda bile anatomik olarak makul burun, doku bozulmaz.

**Standart görünümler:** ön 0°, sağ çapraz +45°, sağ profil +90°, sol çapraz −45°, sol profil −90°, alt. Model yüz noktalarına göre dik ve karşıya bakacak şekilde hizalanır; kameralar sabit; öncesi ve sonrası aynı kamerayla çizilir.

## Arayüz beklentileri
- Yükleme: 3 etiketli alan + örnek poz çizimi; isteğe bağlı profil ve video; teknik olmayan dilde uyarı; ilerleme göstergesi ve geçen süre.
- Düzenleme: ortada dokulu model (sürükle döndür, tekerlek yakınlaştır); yanda araç paneli (etiketli kaydırıcı + anlık değer); görünüm düğmeleri, sıfırla, geri al.
- Karşılaştırma: yan yana (aynı kamera), perde; ek olarak ölçüm çizgileri, fark haritası, pafta.
- Tasarım: sade, model en büyük alanda, öncesi/sonrası her zaman etiketli, anlamlı boş/hata metinleri, hekim ve hasta için büyük kontroller.

## Raporun önerdiği teknik yaklaşım (öneri, zorunlu değil)
Yüz noktaları ve poz kontrolü → az görüntüden geometri → sabit topolojili kafa şablonuna oturtma → burnu fotoğraflara göre ince ayar → fotoğrafları UV'ye izdüşürüp harmanlama → araçlarla burun deformasyonu, aynı kamerayla karşılaştırma.
Önerilen bileşenler: MediaPipe Face Landmarker (Apache 2.0); VGGT, Skullptor; FLAME 2023 Open (CC-BY-4.0, hazır doku verisi NC); Three.js/Babylon.js/model-viewer; FastAPI + PyTorch (1 dk altı için GPU önerilir).
**Uyarı (raporda):** tek görüntüden şablon tahmini burnu ortalamaya çeker; genel görselden 3D üreten modeller ayrıntı uydurur.

## Puanlama (100 temel + en fazla 35 bonus; tamamı jüri gözüyle, otomatik ölçüm yok)
| Kriter | Puan | Jüri neye bakar |
|---|---|---|
| A. Benzerlik ve gerçekçilik | 40 | A1 tanınırlık, A2 ten dokusu (dikiş izi yok), A3 burun profil uyumu, A4 burun ön/alt uyumu, A5 model bütünlüğü. Gizli setteki Kişi 1 için. 0-4 seviye. |
| B. Burun araçları | 30 | 6 temel araç: çalışıyor mu, birim tutarlı mı, geçiş yumuşak mı, simetrik ve anatomik mi (24). Ek araçlar (6). |
| C. Karşılaştırma | 20 | 6 görünüm, yan yana + perde, araca göre görünüm geçişi, ölçüm çizgileri, fark haritası, pafta |
| D. Sunum ve teknik derinlik | 10 | Netlik, gerekçe, lisans beyanı, sınırları açıkça söylemek, demo akıcılığı |

Bonuslar: hız (Kişi 1, yüklemeden düzenlenebilir modele) <5 dk +5, <3 dk +10, **<1 dk +20**; video +5; Kişi 2 ve 3 için ayrı ayrı +5 (10 dk içinde, benzerlik en az "kabul edilebilir").
**Kişi 1'in modeli 10 dakikada çıkmazsa takım puan alamaz.**

## Takvim
- Başlangıç: 5 Aralık 13:30
- **Kod dondurma: 6 Aralık 12:30** (sürüm etiketlenir, test üretimi bu sürümle)
- Test üretimi 12:30-13:00: gizli setteki 3 kişinin fotoğraf ve videoları verilir; **saatin göründüğü ekran kaydı** alınır; kişi başı en fazla 10 dk
- 13:00: ekran kaydı ve dosyalar hackathon.prosicht.com'a (takım kodu ile) yüklenir
- 13:30-16:00: sunum, takım başı en fazla 5 dk

## Teslim edilecekler
GitHub repo linki (açık ya da jüriye erişim); README (kurulum, donanım, modeller ve lisansları, kısa mimari); üretilen her dokulu model (GLB/OBJ+doku) + değişiklik JSON'u; test üretimi ekran kaydı; canlı demo (+2-3 dk demo kaydı önerilir); 5-7 slayt (PDF/PPTX).

## Kurallar
- Hazır açık modeller serbest; her modelin lisansı sunumda belirtilir; ticari olmayanlar README'de işaretlenir.
- **Ücretli, kapalı 3D üretim/rekonstrüksiyon API'leri yasak.** Kodlama asistanları serbest.
- Hazır şablon/kütüphane serbest; çekirdek akış yarışma süresince yazılmış olmalı.
- Donanım takımındır, sunumda beyan edilir.
- **Yüz fotoğrafları kişisel veridir:** yalnız bu etkinlik için kullanılır, paylaşılmaz, **internete yüklenmez**, etkinlik sonunda silinir. Gönüllülerin fotoğrafları ve yüzlerinden üretilen 3D modeller portföyde gösterilemez.
- Kullanım hakkı: geliştirilen projelerin kullanım hakkı Pro Sicht'e aittir; takım da portföyünde gösterebilir.

## Jürinin sorabileceği sorular
1. Hangi modeli hangi adımda kullandınız? 2. Neden bu model, başka ne denediniz? 3. Hazır modelin üstüne ne eklediniz? 4. Burnun ortalama değil kişinin kendi burnu olmasını nasıl sağladınız? 5. Kaydırıcıdaki mm değerinin modelde doğru uygulandığını nasıl kontrol ettiniz? 6. Nerede yetersiz kaldınız, daha fazla sürede neyi geliştirirdiniz? 7. En çok süre hangi adımda, hangi donanım? 8. Lisanslar neler, yüz fotoğraflarını nasıl korudunuz?

## Takım bağlamı
- Stack tercihi: FastAPI (Python) + React/Vite; repoda çalışan iskelet var.
- Donanım: RTX 5060 Laptop GPU 8 GB, 31 GB RAM (Muharrem'in bilgisayarı).
- Colab ve Kaggle kullanılabiliyor, ama geliştirme/gizli set fotoğrafları oraya yüklenemez; test üretimi yerelde.

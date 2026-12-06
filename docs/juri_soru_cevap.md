# Jüri soru-cevap (sunum sonrası)

Kaynak: yarışma raporunun "Jüri Bunları Sorabilir" listesi. Sayılar repodan (`docs/progress/efsun-sayilar.md`, `README.md`, ilerleme notları; 6 Aralık sabahı; süreler 6 Aralık 11:30'da açık sunucuda API üzerinden yeniden ölçüldü).
Her cevap 1-2 cümle. Bilmediğimizi uydurmuyoruz.

## 1. Hangi modeli hangi adımda kullandınız?
- **Açı ve yüz noktaları:** MediaPipe Face Landmarker (478 nokta, iris). Yüz görünmeyen fotoğrafta (arka, üst): WHENet baş pozu ve siluet.
- **Kişi maskesi:** MediaPipe Selfie Segmenter. Profil hizalamada ve dokuda kullanılıyor.
- **3D şekil:** FLAME 2023 Open kafa şablonu (300 şekil bileşeni). Şablon bütün fotoğraflara birlikte oturtuluyor, sonra ±90° profil siluetine hizalanıyor, sonra burun inceltiliyor.
- **Doku:** xatlas UV atlası. Fotoğraflar UV'ye izdüşürülüp görünürlük ve açı ağırlığıyla harmanlanıyor. Kulak maskesi face-parsing (SegFormer) ile, isteğe bağlı.
- **Araçlar ve görüntüleyici:** tarayıcıda three.js.

## 2. Bu modeli neden seçtiniz? Başka hangi yolu denediniz?
- Sabit topolojili şablon seçtik. Bu sayede burun bölgeleri bir kez tanımlanıyor ve 12 araç her kafada çalışıyor.
- Tek görüntüden şablon tahmini burnu ortalamaya çeker. Bu yüzden çok görünüm, profil siluet hizalama ve burun inceltme ekledik.
- **Denenip kapatılanlar:**
  - Bütün kafa inceltme: saklı testte iyileştirmedi, bayrağı kapalı.
  - GPU'da fit: bu küçük problemde CPU daha hızlı çıktı (9 fotoğraf: CPU 73 sn, GPU 105 sn).
  - Yerel ton eşitleme: +4 sn sürüyordu, yalnız bir kişide işe yaradı.
- **Kuralımız:** saklı fotoğrafta iyileşmeyen adım varsayılan olarak kapalı kalır.

## 3. Hazır modelin üstüne kendiniz ne eklediniz?
- **Kişiye göre optimizasyon:** çok görünümlü fit, profil siluet hizalama, FLAME uzayının dışında burun inceltme. Her adımın kabul testi var; reddedilirse bir önceki kafaya dönülüyor.
- **Doku pişirme:** N görünüm, burun deliği içi, tek görünümden kulak.
- **Saç kabuğu.**
- **12 aracın tanımı:** bölge, ağırlık ve probe.
- **Araçlar arası anatomik bağlar:** kemer → uç, uç → kanatlar, kanat tabanı → lobül (sponsorun referans uygulamasıyla karşılaştırıldı).
- **Arayüz:** ölçüm çizgileri, fark haritası, pafta, fotoğrafla örtüşme, karne, cerrahi eşlik önerileri.
- **Eğitim:** ağ eğitmedik; test sırasında kişiye özel eğitim de yok.

## 4. Burnun ortalama değil, kişinin kendi burnu olmasını nasıl sağladınız?
- Profil fotoğrafının siluetine hizalama ve burun inceltme yapıyoruz.
- Kanıt, modelin görmediği profil fotoğrafında ölçüldü (4 kişi × 2 yön). Burun penceresi hatası:
  - yalnız fit: 0,82 mm,
  - profil hizalamayla: 0,51 mm,
  - burun inceltmeyle: **0,47 mm**.
- Burun inceltme 4 kişinin 4'ünde iyileştirdi.
- Saklı görünüm testi (3 kişi, 26 fotoğraf): kafa siluet IoU'su ortalama **0,955**.

## 5. Kaydırıcıdaki mm değerinin modelde doğru uygulandığını nasıl kontrol ettiniz?
- Her aracın geometriden ölçen bir probu var. "X mm uygula → X mm ölç" testi (Vitest) üç tür kafada geçiyor: mock, FLAME ortalaması, gerçek fit'ler.
- Ekrandaki ölçüm tablosu aynı probu okuyor.
- 12 araç × uç değerler × 4 kişi: 0 ters üçgen.
- Uç değerde yüzey katlanırsa araç son geçerli değerde duruyor.
- **Ölçek:** iris çapı 11,7 mm varsayımı, belirsizlik ~%5. Mutlak mm bu kadar belirsiz; araçların uyguladığı farklar ise tam.

## 6. Çözümünüz nerede yetersiz kaldı? Daha fazla süreniz olsa neyi geliştirirdiniz?
- **Eksikler:**
  - Kulak kökünde ince ten şeridi var, ense bulanık.
  - Saç hacmi kaba: kafa tepesi yan görünümde 2 cm'ye kadar sapabiliyor.
  - Ölçek iris varsayımından geliyor ve 3B tarayıcıyla doğrulanmadı.
  - Yüzün görünmediği fotoğrafın açısını yükleme ekranı ten rengine bakarak buluyor; koyu saçta arka fotoğrafı profil sanabiliyor. Brief'teki girdiler (ön, ±45°, ±90°, video) arka fotoğraf içermiyor; düzeltmesi WHENet'e bakmak.
- **Daha fazla süre olsa:**
  - ayrı saç ağı yapar, kulağı fotoğrafa oturturduk;
  - 3B tarayıcıyla doğrulama ve daha geniş bir gönüllü seti;
  - doku pişirmeyi GPU'ya taşırdık.

## 7. En çok süre hangi adımda harcanıyor? Hangi donanımı kullandınız?
- **En uzun adım doku pişirme:** 5 fotoğrafta ~24 sn, 9 fotoğrafta ~33 sn. Toplam sürenin yaklaşık yarısı.
- **Donanım:** AMD Ryzen 9 8940HX, 32 GB RAM, RTX 5060 Laptop 8 GB.
  - Hat CPU'da çalışıyor, bu problemde daha hızlı ölçüldü.
  - Yalnız kulak ayrıştırıcı GPU'da.
- **Toplam süre:**
  - 3 fotoğraf ~28 sn,
  - 5 fotoğraf ~41 sn,
  - 9 fotoğraf ~76 sn,
  - yalnız video ~55 sn (eski ölçüm).
  - Test günü süresi: ekran kaydından.

## 8. Kullandığınız modellerin lisansları neler? Yüz fotoğraflarını nasıl korudunuz?
- **Lisanslar:**
  - FLAME 2023 Open: CC-BY-4.0.
  - MediaPipe: Apache-2.0.
  - WHENet: BSD-3 / MIT; eğitim verisi araştırma amaçlı.
  - MediaPipe→FLAME eşlemesi: lisans belirtilmemiş, belirsiz.
  - face-parsing: ticari değil, isteğe bağlı. Onsuz da çalışıyor.
  - Kütüphaneler: MIT / BSD / Apache.
- **Kişisel veri:**
  - Her şey yerelde; bulut ve internet yok.
  - Fotoğraflar iş bitince siliniyor.
  - Dokulu kafa "Yeni kişi"de ya da en geç 6 saatte siliniyor.
  - Etkinlik sonunda `purge_data.ps1` ile hepsi siliniyor.
  - Repoya hiçbir yüz verisi girmedi.

## Olası ek sorular
- **"Video nasıl kullanılıyor?"** Fotoğraflarda eksik kalan açılar (örneğin profiller) videodaki en keskin kareyle tamamlanıyor. Yalnız videoyla da çalışıyor (15°'lik dilimlerden 8+ kare). Fotoğraf seti tamsa video kullanılmıyor.
- **"Fotoğraf açılarını kullanıcı mı seçiyor?"** Hayır; 1-24 fotoğraf açısız yükleniyor, açıyı sistem buluyor. Sağlamlık testi: 59 senaryo, 0 çökme.
- **"Burun boyu normlara göre kısa değil mi?"** Bizim nasion noktamız alın-burun arasındaki en derin nokta (anatomide sellion). Normların nasion'u daha yukarıda. Bu yüzden burun boyunu mutlak değer olarak değil, değişim (öncesi → sonrası) olarak gösteriyoruz.
- **"Araçlar birbirini etkiliyor mu?"** Evet, anatomik olarak bağlı olanlar. Kemer indirilince uç, değerin ~%40'ı kadar geri gelir: septal açı ucu taşır, sponsorun referans uygulaması da böyle. Uç geri gelince kanatlar açılır, çünkü kanat boyu sabit. Kanat tabanı daralınca lobül yarı oranda izler. Kaydırıcıdaki değer yine ölçülen değer; otomatik eşlik ekranda mm olarak yazıyor. Kök ve sırt genişliği bağımsız.

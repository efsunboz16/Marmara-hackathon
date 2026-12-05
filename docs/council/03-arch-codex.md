# Mimari önerisi — Aşamalı yerel 3B rekonstrüksiyon

**Tek cümlelik fikir:** Üç görünümden CPU'da güvenilir, izlenebilir bir temel GLB üret; GPU derinliği ve Gaussian görünümü gibi deneyleri bu çıktıyı bekletmeyen, ayrı ölçülen eklentiler olarak tut.

**Durum:** Öneri. Bu belge mevcut uygulamanın tamamlandığını veya süre/kalite hedeflerinin ölçüldüğünü iddia etmez.

## 1. Karar özeti

Ürünün ana yolu, tek bilgisayarda ve ağ bağlantısı olmadan çalışan **yerel CPU rekonstrüksiyonu + düzenlenebilir GLB** olmalıdır. Kamera pozu, yüzey, doku ve burun düzenleme verisi tek bir yerel Python işçisinde üretilir. FastAPI iş durumunu yönetir; React/Three.js GLB'yi düzenler ve aynı kamerayla önce/sonra karşılaştırır.

GPU derinlik modelleri ana işin parçası olmaz. CPU sürümü tamamlanıp bağımsız profil ölçümünde karşılaştırma yapıldıktan sonra, DA3-Small ayrı ve kapatılabilir bir iyileştirme işi olarak denenebilir. Gaussian PLY de GLB hazır olduktan sonra isteğe bağlı görsel çıktı olarak üretilir.

Bu mimari, FLAME/MICA, 12 araç, sabit IPD varsayımı ve diferansiyellenebilir GPU optimizasyonunu çekirdek gereksinim yapmaz. Bu bileşenler farklı varlık erişimi, lisans, kurulum ve ölçüm gerektirir; mevcut 24 saatlik yerel demo için temel çıktıyı güçlendirmeden teslim riskini artırır.

## 2. Sistem görünümü

```mermaid
flowchart LR
    U[Tarayıcı: React ve Three.js] -->|multipart yükleme| A[FastAPI: localhost API]
    A --> J[İş yöneticisi ve durum makinesi]
    J -->|tekil kuyruk| W[Sıcak Python model işçisi]

    W --> V[Girdi normalizasyonu ve kalite kapısı]
    V --> P[MediaPipe noktaları ve OpenCV kamera pozu]
    P --> G[Sağlam çoklu görünüm yüzey uyumu]
    G --> S[Yüzey güveni ve katlanma denetimi]
    S --> T[Görünürlük ağırlıklı fotoğraf UV dokusu]
    T --> E[GLB, metadata ve isteğe bağlı Gaussian PLY]
    E -->|atomik yayımlama| J

    J -->|durum ve ilerleme| U
    U -->|GLB| R[Three.js editörü: altı morph ve altı kamera]
    R --> X[orijinal GLB + changes.json]

    D[DA3-Small geliştirme deneyi] -. bağımsız aday, otomatik seçilmez .-> G
```

### Çalışma sınırı

- Uygulama `127.0.0.1` üzerinde çalışır. İnternet, bulut API'si, üçüncü taraf depolama veya merkezi veritabanı gerekmez.
- Geliştirme sırasında Vite ve FastAPI ayrı çalışır. Sunum sürümünde Vite çıktısı FastAPI tarafından aynı origin üzerinden sunulur; CORS ve ikinci sunucu ihtiyacı kalkar.
- Tek bir sıcak model işçisi CPU'yu kullanır. Böylece MediaPipe ve şablon her işte tekrar yüklenmez; ağır hesap API'nin asenkron döngüsünü bloke etmez. Sunum başlatıcısı, işçi varlıkları yükleyip hazır olmadan tarayıcıyı açmaz.
- İş durumu uygulama belleğinde tutulur. Sunucu yeniden başlarsa tamamlanmış yerel sonuçlar geçici saklama süresi boyunca kalabilir; bellekteki iş kayıtları yeni oturumda yeniden oluşturulmaz. Kişisel verileri kalıcı bir veritabanına taşıma hedeflenmez.

## 3. Bileşenler ve sorumluluklar

| Bileşen | Sorumluluk | Sınırı |
|---|---|---|
| React yükleme ve editör | Üç zorunlu fotoğrafı, isteğe bağlı profilleri/video ve ölçüyü alır; ilerlemeyi gösterir; GLB morph'larını uygular; karşılaştırma ve indirme sağlar. | Geometri veya kişisel fotoğrafı tarayıcıda yeniden oluşturmaz. |
| FastAPI | Yüklemeyi doğrular, iş kimliği üretir, durumu döndürür, dosyaları sunar ve silme isteğini işler. | Model hesaplamasını request thread'inde çalıştırmaz. |
| İş yöneticisi | `queued → analyzing → fitting → texturing → packaging → ready` durum geçişini ve hata bilgisini yönetir. Tek çalışan işi ve bekleyen işleri sıraya koyar. | Bir işi `ready` olmadan dosya olarak göstermez. |
| Model işçisi | MediaPipe ve yüz şablonunu bir kez açar; kamera, yüzey, doku ve GLB üretir; her aşama sonunda ilerleme bildirir. | Tek seferde bir rekonstrüksiyon yapar. Eşzamanlı iş parçacıkları aynı `Reconstructor` örneğini paylaşmaz. |
| Yerel iş dizini | Her işin kaynaklarını, geçici çıktılarını ve tamamlanmış artefaktlarını UUID ile ayrılmış klasörde tutar. | Ham dosya adı, kimlik ve görüntü içeriği loglara veya depoya yazılmaz. |
| İsteğe bağlı deney çalıştırıcısı | Aynı girdide DA3-Small veya mesh'ten Gaussian PLY üretir. | Çekirdek GLB'yi geciktiremez, sessizce değiştiremez veya başarısızlıkta ana işi düşüremez. |

Kuyruk tek işçili ve seri çalışır. Ön yüz yeni iş gönderildiğinde mevcut iş bitene kadar ikinci gönderimi normal akışta devre dışı bırakır. Kuyruk sınırı ve dolu-kuyruk yanıtı uygulamaya geçerken API sözleşmesinde açıkça belirtilmelidir.

## 4. Uçtan uca veri akışı

### 4.1 Girdi ve kalite kapısı

1. İstemci `front`, `right`, `left` dosyalarını; varsa `profiles[]`, `video` ve ölçülmüş `eye_span_mm` değerini `/api/jobs` alanına gönderir.
2. Backend dosya boyutunu, gerçek dosya imzasını ve çözümlenebilirliği denetler. Dosyaya istemci adı yerine `front`, `right`, `left`, `profile_1` gibi sabit ad verilir.
3. EXIF yönü uygulanır; görüntü çalışma boyutuna küçültülürken dönüşüm ve en-boy oranı korunur. Fotoğraf/video önbelleği iş klasörü dışına çıkmaz.
4. Sert hata: dosya bozuk, yüz yok veya birden fazla yüz var, yüz kadraj dışında, piksel boyutu yetersiz. Yumuşak uyarı: düşük ışık, bulanıklık, benzer çapraz açılar veya zayıf görünürlük. Yumuşak uyarı mümkünse işi durdurmaz; düşük güvenli bölgeleri işaretler.
5. Başın yaw/pitch işaretleri kontrol edilir. Ön görünüm ve iki çaprazın gerçekten farklı yönlerden geldiği doğrulanır. Profil/video kareleri yalnız yeni ve yeterince net açı sağladığında kullanılır.

Yüzü reddetme eşikleri tek başına keskin kararlar olmamalıdır. Kullanılabilir bir seti boş bırakmamak için ölçülebilen uyarı ile kesin hata birbirinden ayrılır.

### 4.2 Kamera ve geometri

1. MediaPipe yüz noktaları ve sabit kanonik yüz topolojisi başlangıç sağlar. Kamera pozu, öncelikle göz, alın ve yanak gibi burun şeklinden daha az etkilenen sabit çıpalardan `solvePnPRansac` ile çözülür.
2. Burun noktaları kamera pozunu belirlemek için kullanılmaz; böylece aynı burun hatası hem kamerayı hem burnu aynı anda kaydırmaz. Kamera iç parametreleri bilinmiyorsa sınırlı odak uzaklığı hipotezleri denenir ve belirsizlik metadata'ya yazılır.
3. Her görünümün yüzey noktaları ortak koordinat sistemine taşınır. Görünürlük, landmark güveni, yüzey yönü ve reprojeksiyon hatasıyla her ölçüme ağırlık verilir. Aykırı ölçüler sağlam kayıpla baskılanır.
4. Çoklu görünümün desteklediği bölgeler kişiye göre uyarlanır; zayıf destekli alanlar kanonik şablona daha sıkı bağlanır. En az iki bağımsız görünümün desteklemediği burun deliği içi, kafa arkası ve örtülü alanlar düşük güvenli öncül olarak kalır.
5. Kamera pozu sabitlendikten sonra burun bölgesinde sınırlı, yumuşak bir düzeltme yapılabilir. Geometri yerel ve kontrollü kalır; yüzün geri kalanı gereksiz yere şekil değiştirmez.
6. Üçgen yönü, alanı ve yerel normaller denetlenir. Ters dönmüş veya aşırı uzamış üçgen varsa yalnız ilgili ofset geri çekilir. Sağlam yüzey üretilemezse hata verilir; bozuk mesh yayımlanmaz.

Bu çözüm yüz taraması değildir. Sonuç, üç fotoğrafın gözlediği alanlarda kişiye uyarlanmış; gözlenmeyen alanlarda şablonla tamamlanmış bir görselleştirme ağıdır.

### 4.3 Doku ve kaplama

- UV atlası, yüzeyin her kamerada görünürlüğüne ve yüzey normalinin kameraya yönelimine göre fotoğraflardan örneklenir.
- Z-buffer ile arkada kalan yüzeylere ait örnekler elenir. Örtüşen fotoğraflar küçük renk farkları için dengelenir ve yumuşak ağırlıkla karıştırılır.
- Atlasın her texel'i için gözlenen/gözlenmeyen veya düşük güvenli kapsama maskesi tutulur. Küçük boşluklar yakın gözlenen renklerle doldurulur; büyük gözlenmeyen alanlar düşük güvenli nötr kaplama alır.
- Görünmeyen kafa arkası ve alt burun, kişiye ait doku veya geometri gibi gösterilmez.

### 4.4 GLB ve metadata

Ana çıktı tek dokulu `original.glb`, yanında `model.json` metadata'sıdır. Geometri metre cinsindedir; eksen, morph isimleri ve yönleri tek sözleşmede sabitlenir. Altı araç sıfır morph ağırlığıyla başlar. Model dosyası açılabilir ve morph'ları çalışır olmadan iş `ready` durumuna geçmez.

Metadata en az şunları taşır:

- `schemaVersion`, model/asset sürümü, geometri ve eksen sözleşmesi;
- `scaleMode`: `estimated_template` veya `measured_outer_eye_span`;
- ölçüm girdisi kullanıldıysa ölçüm ve dayanağı; yoksa fiziksel ölçek iddiası yok;
- kullanılan görünüm sayısı, profiller ve yeni video kareleri;
- doku kapsaması, düşük güvenli bölgeler ve kullanıcı uyarıları;
- aşama süreleri ve altı aracın aralıkları;
- `method` ve kaynak görünüm etiketleri; ham fotoğraf adı veya kişisel kimlik bilgisi değil.

`changes.json` tarayıcıda üretilir ve yalnız düzenleme değerlerini içerir. Sıfır değerli JSON, değişiklik uygulanmamış GLB ile tutarlı olur.

## 5. Yerel API ve iş yaşam döngüsü

| İşlem | Sözleşme |
|---|---|
| `GET /health` | API süreci çalışıyor. |
| `POST /api/jobs` | Multipart fotoğrafları alır; iş UUID'si ve `queued` durumuyla `202` döndürür. Girdi eksik/bozuksa `422`, boyut sınırı aşılırsa `413`. |
| `GET /api/jobs/{id}` | Durum, aşama ve geçen süreyi döndürür; bitince metadata ve `modelUrl`, hata olursa alan bazlı hata kodu/mesajı verir. Bilinmeyen iş `404`. |
| `GET /api/jobs/{id}/original.glb` | Yalnız `ready` işte `model/gltf-binary`; hazır değilse `409`, bilinmiyorsa `404`. Önbellek kapalı. |
| `DELETE /api/jobs/{id}` | Bekleyen işi iptal eder veya çalışan işin yayımlanmasını engeller; iş dizinini işçi güvenle serbest kaldığında temizler. Dışarıya `204`. |

İptal, Python thread'ini zorla durdurmaya dayanmaz. Backend önce işi `deleting` olarak işaretler. İşçi her aşama sınırında iptal belirtecini kontrol eder. Uzun bir OpenCV/NumPy çağrısı iptalden sonra tamamlanırsa sonuç atılır; yayımlama yalnız aynı iş sürümü hâlâ etkinse yapılır. Böylece silinen veya eski bir iş geç sonuç gönderip yeni ekranı ezemez.

Çıktı önce UUID'ye özel geçici ada yazılır. GLB tekrar okunup temel biçim kontrollerinden geçince aynı dosya sisteminde atomik yeniden adla görünür yapılır. Başarısız işte geçici GLB dışarı açılmaz. Tamamlanan ve iptal edilen işler için TTL temizleyicisi eski dosyaları kaldırır; `DELETE` beklemeden ara artefakt üretimi durur.

## 6. Ön yüz düzenleme mimarisi

- GLB bir kez yüklenir. Orijinal ve düzenlenmiş görünüm aynı geometri, doku ve kamera durumunu paylaşır; yalnız düzenlenmiş kopyanın morph ağırlıkları farklıdır.
- Tek WebGL renderer kullanılır. Yan yana görünümde eşit viewport; perde görünümünde scissor alanı ile aynı kamera/ışık kullanılır. İki ayrı kamera veya farklı kadraj, karşılaştırmayı yanıltmaz.
- Altı sabit kamera: `front`, `right_oblique`, `right_profile`, `left_oblique`, `left_profile`, `bottom`. Kamerayı seçmek geometriyi değiştirmez.
- Altı araç: `dorsal_hump`, `tip_projection`, `tip_rotation`, `tip_width`, `alar_base_width`, `bridge_width`. Slider değeri ve birimi metadata ile gelir; koordinat/pivot formülleri tek yerde tutulur.
- Geri alma geçmişi her pointer hareketinde değil slider commit'inde eklenir. `reset` tüm ağırlıkları sıfırlar. Değişiklik JSON'u `schemaVersion`, `scaleMode` ve altı araç değerini taşır.
- Ölçüm referansı yoksa arayüz “yaklaşık model ölçeği” der; mutlak anatomik mm veya klinik sonuç iddiası kurmaz.

## 7. Deney eklentileri ve kesin sınırlar

### DA3-Small

DA3, geliştirme bilgisayarında ayrı bir süreç olarak denenir; üretim işçisi veya frontend bunun hazır olmasına bağlı olmaz. Girdi kırpımıyla kamera iç parametreleri aynı dönüşümü alır. Çıktı yüz maskesi ve sabit çıpalarla hizalanır; göreli derinlik fiziksel mm kabul edilmez.

Yayıma kabul için önceden ayrılmış, modele ve dokuya girmemiş profilde CPU tabanına karşı ölçülmüş iyileşme; görünür mesh/doku bozulmaması; kabul edilebilir sıcak/soğuk süre ve tepe GPU belleği gerekir. Ölçüm kapısı geçilmezse DA3 kapalı kalır ve aynı CPU GLB yayımlanır. Gizli yarışma girdisine bakarak yöntem değiştirilmez.

### Gaussian PLY

Gaussian çıktı, aynı mesh/UV'den yüzeye bağlı örnekleme ile türetilen görsel katmandır. Yeni kimlik geometrisi bulduğu veya GLB'den daha doğru burnu kanıtladığı söylenmez. GLB hazır olup süre bütçesi uygunsa ayrıca üretilir; hata verirse GLB, editör ve JSON indirmesi etkilenmez.

## 8. Veri güvenliği ve işletim

- Yerel sunucu yalnız loopback arayüzüne bağlanır; uzak istemciye açılmaz.
- Fotoğraf ve GLB, sabitlenmiş yerel iş klasöründe tutulur; loglarda dosya adı, fotoğraf içeriği, yüz noktaları veya kimlik bulunmaz.
- Kullanıcı silme istediğinde işin indirilebilir URL'si anında geçersiz olur; işçi serbest kalınca kaynak fotoğraf, ara ürün ve sonuç birlikte silinir.
- Model ağırlığı/şablon sürümü, lisansı ve dosya özeti dağıtım notunda kaydedilir. Ağırlık indirme sunum sırasında değil hazırlıkta yapılır.
- Sunum başlatıcısı, model varlıkları ve worker hazır olmadan tarayıcıyı açmaz. Mevcut `GET /health` yanıtı API sözleşmesindeki haliyle kalır.

## 9. Uygulama sırası

1. **Sözleşme ve fixture:** Altı morph adı/birimi, metadata ve API durumları tek sentetik GLB ile sabitlenir.
2. **İş yaşam döngüsü:** FastAPI upload/status/delete ve sıcak tekil worker bağlanır; dosya izolasyonu, iptal belirteci ve atomik yayımlama tamamlanır.
3. **CPU rekonstrüksiyon:** Fotoğraf kontrolü → kamera → geometri → güven/katlanma kapısı → UV → GLB. Gerçek izinli geliştirme fotoğraflarıyla kalite/süre ölçülür.
4. **Editör:** GLB yükleme, altı kamera/araç, senkron karşılaştırma, undo/reset ve JSON indirme.
5. **Teslim provası:** Offline başlangıç, farklı Windows oturumunda kurulum, silme, bozuk girdi, eksik varlık ve süre senaryoları kayda alınır.
6. **Eklenti kararı:** Yalnız çekirdek akış hazır ve ölçülmüşse DA3-Small ya da Gaussian PLY ayrı görev olarak açılır.

## 10. Kabul ölçütleri

- Üç zorunlu fotoğraftan aynı makinede, ağ olmadan geçerli ve düzenlenebilir GLB üretilir.
- İş başından ilk düzenlenebilir render'a kadar süre gerçek cihazda ve kesintisiz kayıtta ölçülür; challenge için hedef ve mutlak süre sınırı ayrı raporlanır.
- Profil doğrulama karesi geometriye veya dokuya girdiyse bağımsız kalite kanıtı diye kullanılmaz. Ayrı tutulan profil aynı pozda ve sabit bir ölçek tanımıyla ölçülür; medyan ve P90 sonuç raporlanır.
- Sıfır morph, orijinal GLB ile eşdeğer; her aracın yönü/birimi bilinen sentetik yüzeyde beklenen koordinat farkını verir.
- Kötü yüzey yayımlanmaz; hata ve yeniden çekim önerisi kullanıcıya gösterilir. İptal/silme sonrası geç sonuç görünmez.
- Fiziksel ölçek ölçülmemişse `estimated_template` olarak kalır. Tahmini model birimi gerçek mm diye sunulmaz.
- GPU veya Gaussian eklentisi kapanınca zorunlu GLB akışı yine tamamlanır.

## 11. Tasarımın kapsamadığı iddialar

Bu sistem klinik karar, ameliyat sonucu tahmini, fotogrametrik tam kafa taraması veya üç fotoğraftan mutlak anatomik ölçüm vermez. Dokulu kafa; gözlenen yüzey, geometrik öncül ve düşük güvenli tahmini alanları metadata'da ayırt ederek sunar. Süre, benzerlik ve lisans uygunluğu gerçek cihaz, izinli veri ve dağıtılacak kesin varlıklar üzerinde doğrulanmadan sonuç olarak raporlanmaz.

## 12. Teknoloji ve lisans varsayımları

| Katman | Öneri | Lisans/teslim notu |
|---|---|---|
| Model çalışma zamanı | Python 3.12, MediaPipe Face Landmarker, OpenCV, NumPy ve Pillow | Her kütüphane sürümü sabitlenir. Çalışma zamanı lisansı ile indirilen model varlığının lisansı ayrı kaydedilir. |
| API | FastAPI, tek yerel süreç ve bir sıcak model işçisi | Bulut servisi veya API anahtarı yok. Bağımlılıklar kilitli sürümlerle teslim edilir. |
| Ön yüz | React, Vite ve Three.js | Üçüncü taraf model çağrısı yok. GLB/gltf varlık lisansı ile uygulama bağımlılıkları ayrı listelenir. |
| Şablon ve ağırlıklar | Dağıtımda kullanılan kesin dosya, sürüm ve SHA-256 | FLAME/MICA çekirdek değildir. İleride alınacak DA3 ağırlığı için model kartı ve lisans yeniden doğrulanır. |
| Çıktı biçimi | Gömülü doku ve morph hedefleri taşıyan glTF 2.0 GLB; yerel JSON | Fotoğraf, GLB ve kimlik taşıyabilecek metadata GitHub'a eklenmez. |

Lisans kontrolü dosya adından veya kütüphane lisansından çıkarılmaz. Sunuma girecek kesin ağırlıklar, canonical mesh ve varsa Gaussian üretim kodu için ayrı bir envanter tutulur.

## 13. Üç dakikalık demo

1. **0:00–0:35:** Üç çekim yuvasını ve kalite uyarılarını göster; yerel işin başladığını ve aşama durumunu aç.
2. **0:35–1:05:** Dokulu orijinal GLB'yi önden ve profilden göster. Ölçek tahminiyse ekranda açıkça belirt.
3. **1:05–2:20:** Kemer, uç ve kanat araçlarını uygun sabit kamera açılarıyla değiştir. Perde/yan yana kıyası aynı kamera durumunda göster; geri al ve sıfırla.
4. **2:20–2:45:** Ayrı tutulmuş profil varsa aynı projeksiyonda geometri silüetini ve ölçüm yöntemini açıkla. Modele katılmış profil bağımsız kanıt olarak sunulmaz.
5. **2:45–3:00:** Orijinal GLB ve `changes.json` indir. Gaussian PLY yalnız GLB teslim edildikten ve süre uygunsa göster.

Önceden hazırlanmış model kullanılırsa canlı üretim gibi sunulmaz. Süre iddiası yüklemeden ilk düzenlenebilir render'a kadar kesintisiz kayıttan alınır.

## 14. Dört kişilik iş bölümü

| Sorumlu | Teslim | Bağımsız başlangıç |
|---|---|---|
| Model/AI | Kamera, CPU geometri, güven maskesi, atlas ve GLB | CLI ile çalışan tek fixture; sentetik/izinli veri; Reconstructor sözleşmesi |
| Backend | Multipart yükleme, seri worker, durum/iptal, atomik yayın ve TTL temizliği | Modelden bağımsız sahte `ready` yanıtı ve fixture GLB |
| Frontend | Yükleme, ilerleme, GLB, altı araç/kamera, karşılaştırma, undo/reset ve indirme | Backend olmadan örnek GLB ve metadata ile editör |
| Entegrasyon/prova | İzinli geliştirme seti, held-out profil, süre kaydı, lisans envanteri ve Windows prova | Kilitlenmiş fixture, süre tanımı ve tekrarlanabilir kalite tablosu |

Dosya sahipliği modül bazında korunur. API veya GLB sözleşmesi değişirse proje `AGENTS.md` ve ilgili ilerleme notu aynı değişiklikte güncellenir.

## 15. En büyük üç risk

| Risk | Etkisi | Karşılık |
|---|---|---|
| Üç fotoğrafın poz/ışık farkı hatalı kamera veya çift doku üretir | Burun konumu ve görünürlük ağırlıkları bozulur | Kamera çözümünü burun uyarlamasından ayır; düşük güveni şablona çek; yüzey ve doku uyarılarını metadata'ya yaz. |
| CPU geometri/UV süresi hedefi aşar | Gizli kişide zaman sınırı kaçabilir | Varsayılan doku boyutunu önceden sabitle; ilk GLB yolunu sade tut; süreyi tüm iş akışında ölç; GPU'yu çekirdek yola bağlama. |
| İptal, varlık/lisans veya görünmeyen bölge sorunu | Eski sonuç yayımlanabilir ya da teslim iddiası savunulamaz | Worker aşama sınırlarında iptal kontrolü ve atomik yayın; varlık/lisans envanteri; gözlenmeyen alanları tahmin diye işaretle. |

Bu tasarımın ana farkı daha büyük bir model değil; kamera, geometri, görünürlük, ölçek ve iş yaşam döngüsündeki belirsizliği aynı çıktı sözleşmesinde görünür kılmasıdır.

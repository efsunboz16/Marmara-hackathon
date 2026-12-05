# Pro Sicht — Ramazan demo ve jüri hazırlığı

Bu doküman, 3 dakikalık mock demo akışını, sunum iskeletini ve jüri soru-cevaplarını içerir. Mock ekranı gerçek kişiye ait rekonstrüksiyon veya gerçek hat sonucu gibi anlatmayın.

## 3 dakikalık demo akışı

| Süre | Ekran / işlem | Konuşma |
|---|---|---|
| 0:00–0:20 | Başlangıç yükleme ekranı, `mock mod` etiketini göster | “Pro Sicht, birden çok açıdan burun simülasyonu ve kontrollü düzenleme için geliştirdiğimiz prototip. Şu an uçtan uca arayüz akışını mock veriyle gösteriyoruz.” |
| 0:20–0:35 | Fotoğraf yuvaları ve çekim ipuçları | “Ön ve iki 45° açı zorunlu; profil ve kısa video isteğe bağlı. Gerçek kullanımda fotoğraf kalite kontrolü devreye giriyor.” |
| 0:35–0:50 | Mock modda `3B modeli oluştur` | “Bu demoda örnek model kullanıyoruz; ekrandaki süre gerçek üretim performans ölçümü değil.” İlerleme aşamalarını göster. |
| 0:50–1:20 | 3B görünümde Ön, Sağ 45°, Sağ profil, Sol 45°, Sol profil ve Alttan düğmelerini göster | Kamerayı birkaç açıya geçir; örnek mesh’in kaba olduğunu açıkça söyle. |
| 1:20–1:45 | `Yan yana`, sonra `Perde`; perde tutamacını iki konuma al | “Düzenleme öncesi/sonrası karşılaştırması için iki görünüm sağlıyoruz.” |
| 1:45–2:10 | `Ölçüm çizgileri`; sağ profil; bir temel aracı sürükle; geri al/yinele/sıfırla | “Araç değişikliği geri alınabilir. Ölçümler bilgilendirme amaçlı; klinik öneri değildir.” |
| 2:10–2:30 | `Teslim paketini indir`; indirilen `kisi1_changes.json` dosyasını göster | “Mock teslim şu an değişiklik JSON’unu veriyor. Gerçek API modunda GLB ve JSON ZIP teslimi hedefleniyor.” |
| 2:30–3:00 | Kısıtlar ve sonraki adımlar | “Bu prototipin görsel kalitesi ve gerçek kişiye uyumu gerçek test setiyle doğrulanmalı. İzinli veri, FLAME varlıkları, çok açılı hata ölçümü ve hız profili tamamlanmadan klinik doğruluk iddiası yok.” |

## Slayt iskeleti

1. **Problem:** Çok açılı fotoğraftan kişiye özgü burun simülasyonu; bugün hangi çıktıyı gösteriyoruz?
2. **Kullanıcı akışı:** Fotoğraf yuvaları → kalite kontrolü → model üretimi → editör → teslim. Mock ve gerçek hat ayrımını görsel olarak etiketle.
3. **Mimari:** React/Three.js istemcisi, FastAPI işleri, mock akış ve gerçek FLAME hattının sınırı. Bu klonda beş ön fotoğraf Level 0 fallback ile işlendi; FLAME çoklu-görünüm hattı henüz çalıştırılmadı.
4. **Düzenleme:** Altı görünüm, tek/yan yana/perde, 12 araç, undo/redo, ölçüm overlay'i.
5. **Kanıt:** Mock akışın ~4,1 sn yerel örnek turu ve tarayıcı kabul kontrolü; bunu gerçek hat latency'si olarak sunma. Mock editör ekran görüntüsü: `ramazan-mock-editor.png`.
6. **Sınırlamalar ve güven:** Beş ön fotoğraftan Level 0 modeli üretildi; bu FLAME çoklu-görünüm testi değil. FLAME ağırlıkları ve kalan 20 fotoğrafın açı eşlemesi yok. Efsun'un makinesindeki test sonuçlarını kendi demo kabul testimiz gibi sunma. Fotoğraflar biyometrik kişisel veridir; rıza ve yerel saklama ilkesi.
7. **Sonraki kilometre taşları:** İzinli geliştirme seti → gerçek pipeline → hata/latency raporu → kör demo provası → jüri teslimi.

## Jüri için soru-cevap

**Bu ekrandaki model gerçek kişiden mi üretildi?**  
Hayır. Bu gösterim `VITE_USE_MOCK=1` ile sabit örnek GLB kullanıyor. Gerçek fotoğraf hattı ayrıca doğrulanmalı.

**Gerçek hat hangi yöntemi kullanıyor?**  
Efsun'un 5 Aralık 21:16 tarihli notu MediaPipe + FLAME çoklu görünüm uyumlaması, profil hizalama, burun inceltme ve doku aşamalarının kendi demo makinesinde çalıştırıldığını bildiriyor. Biz bu klonda beş ön fotoğrafı yalnızca MediaPipe tabanlı Level 0 fallback ile işledik; FLAME hattını bağımsız doğrulamadık. Jüri demosunda gösterilen akış mock modudur.

**Milimetrik/klinik doğruluk iddianız var mı?**  
Hayır. Ölçek tahmini belirsizlik taşıyor; mevcut ölçümler ve referans aralıkları klinik karar desteği değildir. Bağımsız 3B taramalarla doğrulama yapılmadan doğruluk iddiası kurmuyoruz.

**Gerçek yüz fotoğraflarını nasıl koruyorsunuz?**  
Test için açık rıza gerekir. Yüz fotoğrafı ve türetilen model yerel, erişimi sınırlı ve amaçla sınırlı tutulmalı; repoya veya herkese açık depoya konmamalıdır. Tutma/silme süresi ürünleştirme öncesi tanımlanmalıdır.

**Üretim süreniz 4,1 saniye mi?**  
Hayır. 4,1 saniye bu klondaki mock UI turunun süresidir. Efsun gerçek hattı kendi makinesinde yaklaşık 10–12 saniye ölçtüğünü bildiriyor; bu değer burada gerçek fotoğrafla doğrulanmadı.

**Kullanıcı yüzü yanlış açıyla yüklerse ne olur?**  
Yükleme ekranında açı yönergeleri ve kontrol uçları var. Otomatik poz uyarıları gerçek tarayıcı/API uçtan uca senaryosunda ayrıca doğrulanmalı.

**Kullanıcı değişikliklerini nasıl teslim ediyorsunuz?**  
Mock modunda `kisi1_changes.json` indiriliyor. Backend API ZIP’inde orijinal GLB ve changes JSON şeması var; tam gerçek akışın kabul testi ayrıca yapılmalı.

**Neden örnek kafa bu kadar kaba görünüyor?**  
Mock GLB yalnızca editör etkileşimlerini göstermek için. Gerçek FLAME çıktısı değildir; mock geometri/ışık/doku sunum kalitesini düşürüyor ve iyileştirme gerektiriyor.

## Tekrar öncesi kontrol

- [ ] Chrome’u yalnız yerel demo sekmesiyle aç; bildirimleri ve kişisel sekmeleri gizle.
- [ ] Mock etiketini görünür bırak; gerçek sonuç gibi anlatma.
- [ ] Başlangıç ekranından 3 dakikada yükleme, üretim, 3B, karşılaştırma, araç ve JSON indirmeyi göster.
- [ ] Tam ekran ve ekran paylaşım çözünürlüğünde yazıların okunaklı olduğunu kontrol et.
- [ ] İzinli gerçek veri ve FLAME dosyaları yoksa gerçek hat bölümünü “beklemede” diye sun.
- [ ] Kayıt alındıysa paylaşmadan önce görüntüde kişi fotoğrafı, hesap/sekme/yerel yol veya kimlik olmadığını incele.

## Uygulanabilir prova planı

### Roller ve hazırlık

- **Sunucu:** 3 dakikalık anlatımı yapar; iddiaları bu dosyadaki mock/gerçek hat ayrımına göre kurar.
- **Operatör:** Yerel mock sayfasında ekran adımlarını uygular ve indirme çıktısını kontrol eder.
- **Süre/gözlem:** Süreyi başlatır, kesintileri ve anlaşılmayan adımları kaydeder. Küçük ekipte operatör bu rolü de üstlenebilir.
- **Ön koşul:** Yalnız yerel demo sekmesini aç, mock etiketini görünür bırak, bildirimleri kapat ve örnek JSON indirme konumunu önceden belirle. Gerçek kişi fotoğrafı kullanma.

### Tek tur kabul ölçütü

1. Süre, ilk anlatım cümlesinde başlatılır; son kısıt/sonraki adım cümlesinde durdurulur.
2. Yükleme, mock üretimi, en az üç kamera görünümü, karşılaştırma, araçta değişiklik ve geri alma, JSON teslimi gösterilir.
3. Sunucu, modelin mock olduğunu ve yaklaşık 4,1 saniyenin yalnız mock UI akışı ölçümü olduğunu açıkça söyler.
4. Tur 3 dakikayı aşmaz; JSON dosyası gerçekten iner; ekranda kişisel veri veya hesap bilgisi görünmez.
5. Bir adım aksarsa süreyi durdurmadan not al; yeniden başlatıp aynı hatayı saklama. Gözlem ve düzeltmeyi aşağıdaki kayıt formuna yaz.

### Prova ve kayıt formu

Bu form prova gerçekten yapıldıktan sonra doldurulmalı; önceden sonuç girilmemelidir.

| Alan | Kayıt |
|---|---|
| Tarih / katılan roller | — |
| Tur süresi | — |
| Zorlanan veya atlanan adım | — |
| Mock/gerçek hat açıklaması doğru verildi mi? | — |
| JSON teslimi başarılı mı? | — |
| Gizlilik kontrolü / kayıt dosyası konumu | — |
| Takip işi ve sahibi | — |

**Gerçek hat provası ayrı tutulur:** FLAME ağırlığı, rızalı çok açılı fotoğraf seti ve zor durum örnekleri hazır olmadan gerçek pipeline demosu yapılmış sayılmaz. Mock turunun başarılı olması bu ön koşulları karşılamaz.

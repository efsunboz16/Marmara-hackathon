# Pro Sicht — Ramazan demo ve jüri hazırlığı

Bu doküman, 3 dakikalık mock demo akışını, sunum iskeletini ve jüri soru-cevaplarını içerir. Mock ekranı gerçek kişiye ait rekonstrüksiyon veya gerçek hat sonucu gibi anlatmayın.

## 3 dakikalık demo akışı

| Süre | Ekran / işlem | Konuşma |
|---|---|---|
| 0:00–0:20 | Yeni karşılama ekranı; `Örnek önizleme` durumunu göster | “Pro Sicht, çok açılı fotoğraflardan burun simülasyonunu keşfetmek için geliştirdiğimiz prototip. Bu tarayıcı turunda arayüz ve düzenleyiciyi mock veriyle gösteriyoruz.” |
| 0:20–0:35 | CTA ile fotoğraf alanına git; zorunlu/isteğe bağlı yuvaları ve çekim ipuçlarını göster | “Ön, sağ profil ve sol profil zorunlu; sağ/sol 45° ve kısa video isteğe bağlı. Seçilen dosyalar, gerçek modda kalite kontrolünden geçer.” |
| 0:35–0:50 | Mock modda `3B önizlememi oluştur` | “Bu tur örnek model kullanıyor; ekrandaki süre gerçek üretim performansı değil.” İlerleme aşamalarını göster. |
| 0:50–1:20 | 3B görünümde Ön, Sağ 45°, Sağ profil, Sol 45°, Sol profil ve Alttan düğmelerini göster | Kamerayı birkaç açıya geçir; örnek mesh’in kaba olduğunu açıkça söyle. |
| 1:20–1:45 | `Yan yana`, sonra `Perde`; perde tutamacını iki konuma al | “Düzenleme öncesi/sonrası karşılaştırması için iki görünüm sağlıyoruz.” |
| 1:45–2:10 | `Ölçüm çizgileri`; sağ profil; bir temel aracı sürükle; geri al/yinele/sıfırla | “Araç değişikliği geri alınabilir. Ölçümler bilgilendirme amaçlı; klinik öneri değildir.” |
| 2:10–2:30 | `Teslim paketini indir`; indirilen `kisi1_changes.json` dosyasını göster | “Mock teslim şu an değişiklik JSON’unu veriyor. Gerçek API modunda GLB ve JSON ZIP teslimi hedefleniyor.” |
| 2:30–3:00 | Kısıtlar ve sonraki adımlar | “Bu prototipin görsel kalitesi ve gerçek kişiye uyumu gerçek test setiyle doğrulanmalı. İzinli veri, FLAME varlıkları, çok açılı hata ölçümü ve hız profili tamamlanmadan klinik doğruluk iddiası yok.” |

## Slayt iskeleti

1. **Problem ve ürün:** Çok açılı fotoğraflardan kişiye özel 3B burun simülasyonunu kontrollü biçimde keşfetme.
2. **Kullanıcı akışı:** Karşılama → ön + sağ/sol profil fotoğrafları → isteğe bağlı 45° görünümler → kalite kontrolü → model üretimi → editör → teslim. Bu sunumdaki yerel tarayıcı turunun mock olduğunu açıkça göster.
3. **Mimari ve modlar:** React/Three.js istemcisi, FastAPI işleri, mock akış ve MediaPipe + FLAME gerçek hattı. Beş ön fotoğrafta bu klonda Level 0 fallback doğrulandı; FLAME testi Efsun'un ayrı takım ortamında yapıldı.
4. **Düzenleme:** Altı görünüm, tek/yan yana/perde, 12 araç, undo/redo, ölçüm overlay'i.
5. **Takım test kanıtı:** Efsun'un 4 kişilik geliştirme setinde 8/8 profil kabulü, 4/4 burun inceltme kabulü ve gizli profilde 0,83 mm tüm profil / 0,47 mm burun penceresi sonucu. Kendi tarayıcı turumuzdaki mock süreyi gerçek pipeline süresiyle karıştırma.
6. **Süre ve sınırlar:** Demo makinesi için önceki API ölçümü 21,7–22,2 sn; sonraki değişikliklerden sonra beklenen 24–25 sn yeniden ölçülmeli. Efsun'un dizüstünde 29–34 sn. Fotoğraf uyumu klinik doğruluk değildir; rıza, yerel saklama ve lisans koşulları önemli.
7. **Demo ve sonraki adımlar:** Mock arayüz demosu → ekipçe süreli prova → son hız ölçümü → güvenli kayıt ve jüri sunumu.

## Jüri için soru-cevap

**Bu ekrandaki model gerçek kişiden mi üretildi?**  
Hayır. Bu gösterim `VITE_USE_MOCK=1` ile sabit örnek GLB kullanıyor. Gerçek fotoğraf hattı ayrıca doğrulanmalı.

**Gerçek hat hangi yöntemi kullanıyor?**  
Takım notlarına göre gerçek hat MediaPipe yüz noktaları, FLAME çoklu görünüm uyumlaması, profil siluet hizalama, burun inceltme ve doku pişirmeyi kullanıyor. Efsun'un güncel raporunda dört kişi/beş görünümle takım testleri yer alıyor. Bu klonda beş ön fotoğraf Level 0 fallback ile işlendi; FLAME ağırlığı olmadığı için aynı testi burada bağımsız tekrarlamadık. Bu tarayıcı demosu mock modunda.

**Milimetrik/klinik doğruluk iddianız var mı?**  
Hayır. Ölçek tahmini belirsizlik taşıyor; mevcut ölçümler ve referans aralıkları klinik karar desteği değildir. Bağımsız 3B taramalarla doğrulama yapılmadan doğruluk iddiası kurmuyoruz.

**Gerçek yüz fotoğraflarını nasıl koruyorsunuz?**  
Test için açık rıza gerekir. Yüz fotoğrafı ve türetilen model yerel, erişimi sınırlı ve amaçla sınırlı tutulmalı; repoya veya herkese açık depoya konmamalıdır. Tutma/silme süresi ürünleştirme öncesi tanımlanmalıdır.

**Üretim süreniz 4,1 saniye mi?**  
Hayır. 4,1 saniye bu klondaki mock UI turunun süresidir. Takım ölçümlerinde demo makinesinde önceki gerçek API turu 21,7–22,2 sn; son model/doku değişikliklerinden sonra beklenen 24–25 sn henüz yeniden ölçülmeli. Efsun'un geliştirme dizüstündeki ölçüm 29–34 sn. Cihaz ve hat sürümünü mutlaka birlikte belirtin.

**Kullanıcı yüzü yanlış açıyla yüklerse ne olur?**  
Yükleme ekranında açı yönergeleri ve kontrol uçları var. Otomatik poz uyarıları gerçek tarayıcı/API uçtan uca senaryosunda ayrıca doğrulanmalı.

**Kullanıcı değişikliklerini nasıl teslim ediyorsunuz?**  
Mock modunda `kisi1_changes.json` indiriliyor. Gerçek backend'in teslim ZIP'i ve GLB/JSON akışı ayrı kabul testinde doğrulanmalı; mock indirmeyi gerçek teslim gibi göstermeyin.

**Neden örnek kafa bu kadar kaba görünüyor?**  
Mock GLB yalnızca editör etkileşimlerini göstermek için. Gerçek FLAME çıktısı değildir; mock geometri/ışık/doku sunum kalitesini düşürüyor ve iyileştirme gerektiriyor.

## Tekrar öncesi kontrol

- [ ] Chrome’u yalnız yerel demo sekmesiyle aç; bildirimleri ve kişisel sekmeleri gizle.
- [ ] `Örnek önizleme` etiketini görünür bırak; backend'de `ÖRNEK KAFA MODU` uyarısı varsa gizleme.
- [ ] Yeni karşılama ekranından 3 dakikada fotoğraf alanı, mock üretim, 3B, karşılaştırma, araç ve JSON indirmeyi göster.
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

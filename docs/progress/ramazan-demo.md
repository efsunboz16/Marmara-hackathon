# Pro Sicht — Ramazan demo ve jüri hazırlığı

Bu doküman, 3 dakikalık mock demo akışını, sunum iskeletini ve jüri soru-cevaplarını içerir. Mock ekranı gerçek kişiye ait rekonstrüksiyon veya gerçek hat sonucu gibi anlatmayın.

## 3 dakikalık demo akışı

| Süre | Ekran / işlem | Konuşma |
|---|---|---|
| 0:00–0:20 | Yeni karşılama ekranı; `Örnek önizleme` durumunu göster | “Pro Sicht, çok açılı fotoğraflardan burun simülasyonunu keşfetmek için geliştirdiğimiz prototip. Bu tarayıcı turunda arayüz ve düzenleyiciyi mock veriyle gösteriyoruz.” |
| 0:20–0:35 | CTA ile tek toplu fotoğraf alanına git; birkaç fotoğraf seçip otomatik açı etiketlerini ve kapsama durumunu göster | “1–24 fotoğrafı birlikte seçebilirsiniz; sistem her fotoğrafın açısını bulur. Ön ve iki 45° görünüm en iyi başlangıcı sağlar.” |
| 0:35–0:50 | Mock modda `3B önizlememi oluştur` | “Bu tur örnek model kullanıyor; ekrandaki süre gerçek üretim performansı değil.” İlerleme aşamalarını göster. |
| 0:50–1:20 | 3B görünümde altı standart açıyı göster; gerçek FLAME çıktısı varsa Arka/Üstten ek görünümlerini de aç | Kamerayı birkaç açıya geçir; örnek mesh’in kaba olduğunu açıkça söyle. Mock modelde ek açılar yoksa varmış gibi gösterme. |
| 1:20–1:45 | `Yan yana`, sonra `Perde`; perde tutamacını iki konuma al | “Düzenleme öncesi/sonrası karşılaştırması için iki görünüm sağlıyoruz.” |
| 1:45–2:10 | `Ölçüm çizgileri`; sağ profil; bir temel aracı sürükle; geri al/yinele/sıfırla | “Araç değişikliği geri alınabilir. Ölçümler bilgilendirme amaçlı; klinik öneri değildir.” |
| 2:10–2:30 | `Örnek teslim dosyalarını indir`; seçilen adla örnek GLB ve değişiklik JSON dosyasını, varsa pafta PDF dosyasını göster | “Mock modunda teslim örnek dosyaları ayrı indiriliyor. Gerçek API modunda GLB ve JSON ZIP teslimi hedefleniyor.” |
| 2:30–3:00 | Kısıtlar ve sonraki adımlar | “Bu prototipin görsel kalitesi ve gerçek kişiye uyumu gerçek test setiyle doğrulanmalı. İzinli veri, FLAME varlıkları, çok açılı hata ölçümü ve hız profili tamamlanmadan klinik doğruluk iddiası yok.” |

## Slayt iskeleti

1. **Problem ve ürün:** Çok açılı fotoğraflardan kişiye özel 3B burun simülasyonunu kontrollü biçimde keşfetme.
2. **Kullanıcı akışı:** Karşılama → ön + sağ/sol 45° fotoğrafları → isteğe bağlı profiller → kalite kontrolü → model üretimi → editör → teslim. Bu sunumdaki yerel tarayıcı turunun mock olduğunu açıkça göster.
3. **Mimari ve modlar:** React/Three.js istemcisi, FastAPI işleri, mock akış ve MediaPipe + FLAME gerçek hattı. Güncel backend 1–24 açısız fotoğrafı sınıflandırıyor; yüz ve siluet görünümlerini fit/dokuda kullanıyor. Bu klonda beş fotoğrafta Level 0 fallback doğrulandı; FLAME ağırlıkları/maskeleri bulunmadığı için gerçek hat burada bağımsız çalıştırılmadı.
4. **Düzenleme:** Altı standart görünüm, FLAME çıktısında isteğe bağlı Arka/Üstten görünüm, tek/yan yana/perde, 12 araç, undo/redo ve ölçüm overlay'i. Üst/alt fotoğraflar PnP kamera pozu alıyor; şekil fit'ine girmiyor.
5. **Takım test kanıtı:** Efsun'un notlarında 4 kişide 8/8 profil kabulü; 300 bileşenli gizli profil ölçümünde 0,83 mm tüm profil / 0,47 mm burun penceresi. Yeni tüm-siluet fit'inde 4 kişi için gizli tüm-profil hatası 0,88 → 0,83 mm; burun penceresi 0,49 → 0,50 mm (eşit), saklı arka IoU 0,945 → 0,955. 10 açılı tek kişilik denemede 10/10 açı etiketlendi; 9 fotoğrafla kurulan kafa 5 fotoğraflı tabanla saklı nokta/siluetlerde benzer aralıkta kaldı. Küçük örnek; 4×15+ veri şartı ve fotoğraf sayısı-hata eğrisi henüz tamam değil.
6. **Süre ve sınırlar:** 21,7–22,2 sn demo makinesi ve 29–34 sn geliştirme dizüstü ölçümleri 5 fotoğraflı eski API turuna ait; N-görünüm doku hattı için yeni süre raporlanmadı. Mock süresini gerçek hatla karıştırma. Fotoğraf uyumu klinik doğruluk değildir; rıza, yerel saklama ve lisans koşulları önemli.
7. **Demo ve sonraki adımlar:** Mock arayüz demosu → 4×15+ rızalı veri seti → 20 alt kümeli sağlamlık testi → fotoğraf sayısı-hata ölçümü → Talha ile süreli prova ve güvenli kayıt.

## Jüri için soru-cevap

**Bu ekrandaki model gerçek kişiden mi üretildi?**  
Hayır. Bu gösterim `VITE_USE_MOCK=1` ile sabit örnek GLB kullanıyor. Gerçek fotoğraf hattı ayrıca doğrulanmalı.

**Gerçek hat hangi yöntemi kullanıyor?**  
Takım notlarına göre gerçek hat MediaPipe/WHENet açı bulma, FLAME çoklu görünüm uyumlaması, profil ve diğer siluetlerin fit'i, burun inceltme ve N-görünüm doku kullanıyor. Efsun'un raporu 4 kişilik gizli profil sonuçları ve ayrı 10-açılı tek kişi denemesi içeriyor. Bu klonda beş fotoğraf Level 0 fallback ile işlendi; FLAME ağırlığı ve maskeleri olmadığı için gerçek hat bağımsız tekrarlanmadı. Bu tarayıcı demosu mock modunda.

**Çok açılı kanıtın sınırı:** Efsun'un 10 fotoğraflı tek kişi denemesinde 10/10 açı etiketi doğruydu; 9 ve 5 fotoğrafla kurulan modellerin saklı görünüm ölçümleri benzer çıktı. Üst/alt görünüm kamera pozunda kullanıldı, şekil fit'inde kullanılmadı. Bu sonuçlar 4 kişi × 15+ fotoğraf şartını veya fotoğraf sayısı arttıkça hatanın düştüğünü kanıtlamıyor.

**Milimetrik/klinik doğruluk iddianız var mı?**  
Hayır. Ölçek tahmini belirsizlik taşıyor; mevcut ölçümler ve referans aralıkları klinik karar desteği değildir. Bağımsız 3B taramalarla doğrulama yapılmadan doğruluk iddiası kurmuyoruz.

**Gerçek yüz fotoğraflarını nasıl koruyorsunuz?**  
Test için açık rıza gerekir. Yüz fotoğrafı ve türetilen model yerel, erişimi sınırlı ve amaçla sınırlı tutulmalı; repoya veya herkese açık depoya konmamalıdır. Tutma/silme süresi ürünleştirme öncesi tanımlanmalıdır.

**Üretim süreniz 4,1 saniye mi?**  
Hayır. 4,1 saniye bu klondaki mock UI turunun süresidir. 21,7–22,2 sn (demo makinesi) ve 29–34 sn (Efsun'un dizüstü) ölçümleri 5 fotoğraflı eski API turuna ait. N-görünüm doku hattının güncel süresi raporlanmadı; yeni ölçüm olmadan eski sayıları yeni hatta atfetmeyin.

**Kullanıcı yüzü yanlış açıyla yüklerse ne olur?**  
Toplu yüklemede sistem açı etiketini otomatik bulur ve kapsama göstergesi eksik temel açıları söyler. Son işleme kalitesi gerçek fotoğraf hattının kontrolüne bağlıdır.

**Kullanıcı değişikliklerini nasıl teslim ediyorsunuz?**  
Mock modunda örnek GLB ve değişiklik JSON dosyası ayrı indirilir; pafta oluşturulduysa PDF dosyası da indirilir. Gerçek backend'in teslim ZIP'i ve GLB/JSON akışı ayrı kabul testinde doğrulanmalı; mock indirmeyi gerçek teslim gibi göstermeyin.

**Neden örnek kafa bu kadar kaba görünüyor?**  
Mock GLB yalnızca editör etkileşimlerini göstermek için. Gerçek FLAME çıktısı değildir; mock geometri/ışık/doku sunum kalitesini düşürüyor ve iyileştirme gerektiriyor.

## Tekrar öncesi kontrol

- [ ] Chrome’u yalnız yerel demo sekmesiyle aç; bildirimleri ve kişisel sekmeleri gizle.
- [ ] `Örnek önizleme` etiketini görünür bırak; backend'de `ÖRNEK KAFA MODU` uyarısı varsa gizleme.
- [ ] Yeni karşılama ekranından 3 dakikada fotoğraf alanı, mock üretim, 3B, karşılaştırma, araç ve örnek GLB/JSON indirmeyi; pafta hazırlanmışsa PDF indirmeyi göster.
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
2. Yükleme, mock üretimi, en az üç kamera görünümü, karşılaştırma, araçta değişiklik ve geri alma, örnek GLB/JSON teslimi (varsa pafta PDF dosyası) gösterilir.
3. Sunucu, modelin mock olduğunu ve yaklaşık 4,1 saniyenin yalnız mock UI akışı ölçümü olduğunu açıkça söyler.
4. Tur 3 dakikayı aşmaz; örnek GLB ve JSON dosyaları gerçekten iner (pafta gösterilecekse PDF de); ekranda kişisel veri veya hesap bilgisi görünmez.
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

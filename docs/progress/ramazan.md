# Ramazan ilerleme notu

## Son güncelleme
2026-12-06

## Ramazan görev durumu

| Görev | Durum | Kanıt / eksik koşul |
|---|---|---|
| Mock tarayıcı akışını ve yeni karşılama arayüzünü doğrula | Akış ve otomatik kontroller tamam; son şema görsel kontrolü bekliyor | Önceki tarayıcı kontrolü CTA, 1–24 fotoğraflı yükleme, mock üretim, editöre geçiş ve “Yeni kişi” dönüşünü kapsıyor. Altı açılı inline SVG yönergesi eklendi. Bu oturumda 331 frontend testi ve production build geçti; son görsel kontrol için tarayıcı erişim hizmeti kullanılamadı. |
| GOREVLER §9 #11 — çok açılı veri seti | Ölçüt doğrulanmadı | Görev 4 kişi × 15+ fotoğraf istiyor ve veri repo dışında kalmalı. Efsun'un raporu 4 kişi/5 görünüm testini belgeliyor; kişi başına 15+ fotoğraf şartını karşıladığı belgelenmiyor. |
| GOREVLER §9 #10 — sağlamlık testi | Kısmi: 20 sentetik görünüm alt kümesi işlendi; 3B fit sağlamlığı bekliyor | Modelden bağımsız yön sınıflandırma testi 20/20 senaryoda beklenen sonucu verdi; mevcut fallback regresyonları da geçti. Rastgele kameralarla `fit_multiview` testi Torch olmadığı için çalışmadı; FLAME hattı ile gerçek veri testi ayrıca bekliyor. |
| Gerçek hat kabul testi | Takım sonucu mevcut; bu klonda bağımsız tekrar bekliyor | Efsun'un raporunda 4 kişide 8/8 profil kabulü ve yeni çok açılı sonuçlar var. Bu klonda FLAME ağırlıkları/maskeleri bulunmadığı için aynı test yeniden çalıştırılmadı. |
| GOREVLER §9 #13 — sunum ve demo | Taslak hazır; grafik ve prova bekliyor | `ramazan-demo.md` güncel çok açılı sınırlamaları ve takım ölçümlerini içermeli. Fotoğraf sayısı → hata eğrisi henüz belgelenmedi; Talha ile süreli prova yapılmadı. |
| Ekipçe süre tutulan prova ve ekran kaydı | Ekip planlaması bekliyor | Ekip katılımı ve yalnız demo penceresini kaydedebilecek güvenli kayıt oturumu gerekli. |

## Devam planı — öncelik sırasıyla

1. **§9 #11 veri seti:** Rızalı 4 kişi × 15+ farklı açılı fotoğrafı Efsun'un test makinesinde hazırla; fotoğraf ve türevlerini repoya koyma. Gözlük izi, sakal, karanlık ve rastgele açı koşullarını dahil et.
2. **§9 #10 sağlamlık:** Veri seti hazır olunca önsüz, yalnız arka+yan, iki fotoğraf, ters çevrilmiş ve bulanık gibi 20 rastgele alt kümeyi çalıştır; çökme/level sonuçlarını tabloya yaz.
3. **Gerçek hat kabulü:** Gerekli FLAME ağırlıkları, maskeler ve izinli veriyle Efsun'un ortamında ya da bunlar sağlandıktan sonra bu klonda yeniden çalıştır. Takımın mevcut sonuçlarını yerel tekrar gibi sunma.
4. **§9 #13 sunum:** `ramazan-demo.md`'deki 10-açı denemesi ile 4 kişilik gizli profil ölçümlerinin kapsamını ayır; fotoğraf sayısı başına hata eğrisi çıkmadan böyle bir eğri varmış gibi anlatma.
5. **Ekip provası ve kayıt:** Talha ile 3 dakikalık provayı süre tutarak tamamla; yalnız demo penceresini kaydet ve paylaşmadan önce gizlilik kontrolü yap.

**Kapsam notu:** 5 ön fotoğrafta gerçek görüntüden Level 0 yüz modeli üretildi; bu, FLAME çoklu-görünüm rekonstrüksiyonu veya klinik doğrulama değildir.

## Mock tarayıcı kabul kontrolü — tamamlandı

`VITE_USE_MOCK=1` ile yerel Vite sayfası Chrome’da açıldı. Fotoğraf seçmeden üretim başlatıldı; aşamalar işlendi ve editör yaklaşık **4,1 sn** sonra açıldı. Bu yalnız mock UI süresidir, gerçek pipeline performansı değildir.

| Kontrol | Sonuç |
|---|---|
| Yükleme ekranı, zorunlu/isteğe bağlı yuvalar ve mock uyarısı | Geçti |
| Mock üretim ilerlemesi ve editör geçişi | Geçti |
| Altı görünüm: ön, sağ/sol 45°, sağ/sol profil, alttan | Geçti; tüm butonlar kamerayı değiştirdi |
| Yan yana ve perde karşılaştırması, perde aralığını değiştirme | Geçti |
| Ölçüm çizgileri ve profil etiketleri | Geçti |
| Burun sırtı aracı, undo/redo/reset | Geçti |
| Teslim düğmesi | `kisi1_changes.json` indirildi |

**Görsel bulgular:** Mock kafa düşük ayrıntılı, koyu ve fasetli bir küre/oval görünümünde; burun detayı da kaba. Alttan görünümde ölçüm çizgileri burun ucuna toplanıp üst üste biniyor; bu modda ölçüm overlay’ini kapatmak veya projeksiyonu düzeltmek gerekiyor. Bu örnek gerçek rekonstrüksiyon kalitesi gibi sunulmamalı. Mock ölçümleri de referans aralıklarının dışında (alın-burun 161,7° / 115–130°, burun-dudak 149,9° / 90–105°, Goode 0,513 / 0,55–0,6); klinik sonuç değildir. Ekran kanıtları: [editör ve ölçüm çizgileri](ramazan-mock-editor.png), [alttan görünümde çakışan etiketler](ramazan-mock-bottom.png).

## Fotoğraf hattı — Level 0 tamamlandı, FLAME beklemede

- Yerel izinli test klasöründeki 25 JPEG'den dosya adı ön görünümü belirten 5'i `backend/fallback.py` ile işlendi. Her biri `level: fallback`, 468 köşe, 898 yüz ve 12 araç içeren GLB/meta/report üretti; tüm GLB'ler `trimesh` ile geri okunabildi. Diğer 20 fotoğraf adından açı eşlemesi çıkarılamadığı için kullanılmadı.
- Çıktılar ve yüz dokuları yalnızca Git tarafından yok sayılan `backend/data/ramazan_level0/` altında tutuluyor; fotoğraflar repoya kopyalanmadı. İlk tekil çalıştırma 29,5 sn (model ilk yüklemesi dahil), diğer ayrı çalıştırmalar 0,9–1,3 sn sürdü; bu küçük örnek performans kıyası değildir.
- FLAME modeli `backend/models/flame/flame2023_Open.pkl` bu klonda yok. Efsun'un [güncel ölçüm notu](efsun-sayilar.md) dört kişi ve beş açıyla kendi test ortamında FLAME hattının çalıştığını bildiriyor; burada bağımsız FLAME/çoklu-görünüm testi yapılmadı. Not edilen sonuçlar: 8/8 profil kabulü, 4/4 burun inceltme kabulü, gizli profilde 0,83 mm tüm profil / 0,47 mm burun penceresi hatası. Tam bağımsız test için lisans koşulları uygun ağırlığa, açı eşlemesine ve zor koşul örneklerine erişim gerekiyor.
- Biyometrik görüntüler izinsiz indirilmedi ve GitHub'a konmadı. Fotoğraflar ve türetilen modeller yerelde kalmalı.

## Demo/sunum hazırlığı

- 3 dakikalık demo akışı, güncel takım ölçümlerini içeren 7 slaytlık metin, jüri soru-cevapları ve prova kontrolü [ramazan-demo.md](ramazan-demo.md) dosyasında hazırlandı.
- Yeni karşılama arayüzüyle mock üretim/editör akışı doğrulandı; gerçek ekiple süre tutulan prova yapılmadı. Önceki ekran görüntüsü kanıtı var; video kaydı alınmadı. Güvenli kayıt oturumu ve ekip katılımı gerekiyor.

## Devam edenler / gerekenler

1. Ekipçe mock demoyu 3 dakikalık senaryoyla prova et; gerçek süreyi, aksayan adımları ve JSON indirme sonucunu forma kaydet.
2. Lisanslı FLAME dosyası ve erişim koşulları sağlandığında bu klonda tam hattı yeniden çalıştır; rızalı zor koşul setiyle kabul sonuçlarını kaydet.
3. Talha ile son slayt metnini gözden geçirip süre tutulan prova yap; yalnız demo penceresini kaydet ve gizlilik kontrolü uygula.

## Git kapsamı

İstenen karşılama deneyimi için PR'da `frontend/src/App.jsx`, `frontend/src/pages/Upload.jsx`, `frontend/src/App.css` ve `frontend/src/index.css` değişti. Ramazan görev notları bu iki dokümanda tutuluyor. Kullanıcı fotoğrafları ve yüz modelleri PR kapsamına alınmadı; açı yönergesi inline SVG çizimleriyle gösteriliyor.

## 2026-12-06 — Rapor kapsamındaki frontend düzenlemeleri

- Yükleme yönergesine ön, sağ çapraz (~45°) ve sol çapraz (~45°) için çizimli poz örnekleri eklendi; fotoğraf kontrolü sürerken gönderim engellenip durum metni gösteriliyor. Bu son değişiklikler için tarayıcı kabul kontrolü henüz yapılmadı.
- Alttan görünümde ölçüm etiketleri iki sütun ve iki sıraya ayrılacak şekilde konumlandırıldı. Görsel sonuç bu klonda henüz doğrulanmadı.
- Mock teslim akışı örnek GLB’yi, değişiklik JSON dosyasını ve pafta üretildiyse PDF’yi ayrı indirmeye hazırlandı. Gerçek API'nin ZIP teslimi bu değişiklikle doğrulanmış sayılmaz.
- Statik git diff --check kontrolünde whitespace hatası raporlanmadı; test, build veya tarayıcı kontrolü bu oturumda çalıştırılmadı.

### Başkalarına söylenecekler

Önceki notta N-açılı fotoğraf API entegrasyonunun beklediği yazılmıştı; bu durum güncel değil. Çalışma dalı 6 Aralık'ta origin/main'deki çoklu fotoğraf desteğine fast-forward edildi. Yükleme ekranı tekrarlı `photos` alanını kullanıyor; sözleşme AGENTS.md ve ARCHITECTURE §9.1/§12'de.

## 2026-12-06 — Tek alandan çoklu fotoğraf ve hareketli yükleme ekranı

- Ekranın ana yükleme alanı artık tek seçimle veya sürükle-bırakla 1–24 fotoğraf alıyor. Açılar dosya seçmeden otomatik belirleniyor; küçük resimler, açı etiketleri, eksik açı kapsamı ve dosya kaldırma ekranda gösteriliyor. Eski elle açı seçimi, ikincil ayrıntı bölümünde duruyor.
- Kullanıcı arayüzü bu branch'te N-fotoğraf `photos` API'sine ve açı denetimine bağlandı. Sunucu en fazla 24 fotoğraf / toplam 300 MB kabul ediyor.
- Yükleme alanına yumuşak ışık hareketi, yükleme simgesi animasyonu, küçük resim giriş animasyonu ve açı kontrolü döngüsü eklendi; reduced-motion tercihi genel animasyon kuralıyla korunuyor.
- Mobil kırılma noktalarında başlık/durum çubuğu, yükleme kartı ve küçük resim ızgarası dar alana göre ayarlandı. Editör tek sütuna geçiyor; araç düğmeleri dokunma boyutuna büyüyor, kontroller sarılıyor, ölçüm tablosu kendi içinde yatay kayıyor ve panel sayfa akışını kullanıyor.
- Çizgi karakter turnaround örnekleri ([Behance](https://www.behance.net/gallery/105542499/Head-turnaround-1/modules/605825187), [Animation World Network](https://www.awn.com/animationworld/b-h-ng-little-persimmon-unique-fellowship-asian-animators)) incelendi. Aynı karakterin ön ve iki 45° görünümü özgün, daha büyük ve doğal oranlı portre SVG'leriyle çizildi; dar ekranda fotoğraf yönergesi tam genişlikte gösteriliyor. Hero başlığı “Yüzünüzü yeniden keşfedin.” olarak kısaltıldı.
- Çizimler dar önizleme genişliğinde görsel olarak incelendi. Gerçek mobil cihaz emülasyonu, build veya test çalıştırılmadı. Dal origin/main'e yerel olarak hızlı ileri alındı; uzak sunucuya push yapılmadı.

## 2026-12-06 — Altı açı için şematik poz yönergesi

- Kullanıcının gönderdiği örnek şemaya göre ön, sağ çapraz, sağ profil, sol çapraz, sol profil ve alttan görünümler eklendi. Çizimler inline SVG; kişiye ait fotoğraflar proje varlıklarında tutulmuyor.
- Örnek açı metinleri `0°`, `+45°`, `+90°`, `−45°`, `−90°` ve `alttan` olarak gösteriliyor. Gizlilik metni gerçek örnek fotoğraf bulunduğunu söylemek yerine pozların şematik çizim olduğunu belirtiyor.
- Dar ekranda üç sütunlu, iki satırlı yerleşim kullanılıyor; build veya test çalıştırılmadı.

## 2026-12-06 — Yeni main eşitlemesi ve görev durumu

- Dal, `origin/main` içindeki `8bc69db` (PR #81) noktasına hızlı ileri alındı. Yeni tabanda arka/üst ek kamera görünümleri, tüm görünüm siluet fit'i, N-görünüm doku ve örtüşme görünüm adı düzeltmeleri var; altı standart pafta görünümü korunuyor.
- Güncel görev sahipliğinde Ramazan'ın önceliği artık frontend kodu değil: GOREVLER §9 #11 veri seti, ardından #10 sağlamlık testi; Talha ile §9 #13 sunumu. #11 için 4×15+ veri şartı bekliyor; #10'un sınıflandırma alt kümesi tamamlandı, 3B fit ve gerçek hat testi bekliyor.
- `efsun-sayilar.md`'nin 6 Aralık çok açılı bölümünde Talha'nın 10 fotoğrafının 10/10 açı etiketlendiği, tek kişilik saklı görünüm ölçümlerinin 5 fotoğraflı tabanla aynı kaldığı ve üst/alt görünümün yalnız PnP kamera pozu kullandığı bildiriliyor. Bu, çok açılı hattın çalıştığını gösterir; 4×15+ veri seti veya fotoğraf sayısı-hata eğrisi değildir.
- 5 fotoğraflı hız tablosu eski API ölçümüdür; 10 görünüm ve yeni doku hattının süresi bu notlarda ölçülmüş değil. Yeni ölçüm yapılmadan demo süresi olarak kullanılmamalı.

## 2026-12-06 — Sentetik görünüm alt kümeleri ve otomatik kontroller

Gerçek veya sentetik fotoğraf dosyası kullanmadan, sahte landmark/baş pozu dedektörleriyle `backend/tests/test_views.py` içine tohumlanmış 20 kamera-yaw alt kümesi eklendi. Bu test görünüm sınıflandırmasını ve adlandırmayı sınar; 3B FLAME optimizasyonunu sınamaz.

| Alt küme türü | Sayı | Sonuç |
|---|---:|---|
| Karışık açılar, ön içeren | 4 | 4 sınıflandırıldı |
| Önsüz, yan açılı yüzler | 4 | 4 sınıflandırıldı; `NO_FRONT` uyarısı ve ön referansı üretildi |
| İki fotoğraf | 4 | 4 sınıflandırıldı |
| Ters yaw işareti (ayna senaryosu benzetimi) | 4 | 4 sınıflandırıldı |
| Gürültülü yaw tahmini (bulanıklık benzetimi) | 2 | 2 sınıflandırıldı |
| Yalnız profil ve arka | 2 | 2 beklenen `NO_FACE` hatasıyla reddedildi |
| **Toplam** | **20** | **Beklenmeyen hata: 0** |

`backend/tests/test_views.py`, `test_photo_slots.py` ve `test_fallback.py` birlikte **56 test geçti**. Bu kapsamda mevcut fallback regresyonu ana hat hatasında `fallback` seviyesine düşüşü, yüz bulunamamasında ise hatanın korunmasını doğruladı. `backend/tests/test_fit.py` Torch modülü olmadığı için **1 test olarak atlandı**; bu nedenle rastgele kamera açılarıyla çoklu-görünüm 3B fit sağlamlığı tamamlanmış sayılmıyor. FLAME ağırlıkları bu klonda bulunmadığından gerçek hat/kişi verisi testi yapılamadı.

Frontend tarafında `npm.cmd test` sonucu **9 dosya / 331 test geçti**. `npm.cmd run build` başarılı oldu; Vite minify sonrası 500 kB üzeri JavaScript chunk uyarısı verdi. Tarayıcı erişim hizmeti kullanılamadığı için altı açılı yeni SVG yönergesinin son görsel kontrolü açık kaldı.

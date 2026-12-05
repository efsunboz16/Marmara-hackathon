# Ramazan ilerleme notu

## Son güncelleme
2026-12-05

## Ramazan görev durumu

| Görev | Durum | Kanıt / eksik koşul |
|---|---|---|
| Mock tarayıcı akışını baştan sona elle dene ve bulguları kaydet | Tamamlandı | Kabul tablosu ve iki ekran görüntüsü bu notta bağlantılı; bu klonda da mock üretim 4,1 sn'de editöre geçti ve yan yana görünüm açıldı. |
| Slayt ve demo senaryosu hazırla | Taslak hazır | `ramazan-demo.md` içinde zamanlanmış akış, 7 slayt iskeleti, jüri yanıtları ve prova adımları var; prova ve gerçek sunum dosyası ayrıca hazırlanmalı. |
| Gerçek fotoğraf hattını test et | Kısmen tamamlandı | `data (2)` klasöründeki adlandırması ön fotoğrafa uyan 5 görüntü Level 0 fallback ile işlendi; GLB/meta/report üretildi ve çıktılar doğrulandı. FLAME çoklu-görünüm hattı için ağırlık hâlâ yok. |
| Ekipçe süre tutulan prova ve ekran kaydı | Ekip planlaması bekliyor | Ekip katılımı ve yalnız demo penceresini kaydedebilecek güvenli kayıt oturumu gerekli. |

## Devam planı — öncelik sırasıyla

1. **Mock demo:** Bu klonda başlatıldı ve akışın editöre ulaştığı doğrulandı. Demo sunucusu `http://127.0.0.1:5173/` adresinde çalışıyor; `mock mod` etiketi görünür tutulmalı.
2. **Sunum:** Mevcut 3 dakikalık konuşma ve 7 slayt iskeletini prova edilebilir son metne dönüştür; gerçek hatla ilgili iddiaları Efsun'un güncel ilerleme notuna göre sun ve yerel doğrulama sınırını belirt.
3. **Gerçek hat kabul testi:** Efsun'dan lisans/erişim koşulları uygun FLAME varlıkları, rızalı test seti ve çalışır makine erişimi sağlanmasını bekle. Bunlar olmadan gerçek fotoğraf/model üretme veya biyometrik veri kopyalama.
4. **Ekip provası ve kayıt:** Test seti gerektirmeyen mock demosunu ekipçe süre tutarak prova et; kayıt öncesi yalnız demo penceresi ve gizlilik kontrolü yap.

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
- FLAME modeli `backend/models/flame/flame2023_Open.pkl` bu klonda yok. Efsun'un 21:16 notu FLAME hattının kendi demo makinesinde çalıştığını bildiriyor; burada bağımsız FLAME/çoklu-görünüm testi yapılmadı. Tam test için lisans koşulları uygun ağırlığa ve fotoğraf açılarını eşleştiren bir listeye erişim gerekiyor.
- Biyometrik görüntüler izinsiz indirilmedi ve GitHub'a konmadı. Fotoğraflar ve türetilen modeller yerelde kalmalı.

## Demo/sunum hazırlığı

- 3 dakikalık demo akışı, 7 slaytlık içerik iskeleti, jüri soru-cevapları ve prova kontrolü [ramazan-demo.md](ramazan-demo.md) dosyasında hazırlandı.
- Mock tarayıcı akışı baştan sona denendi; gerçek ekiple prova yapılmadı. Ekran görüntüsü kanıtı var; video kaydı alınmadı. Kayıt aracı/oturumu doğrulanmadı; genel ekran kaydının kişisel sekmeleri içermemesi ayrıca güvenceye alınmalı.

## Devam edenler / gerekenler

1. Mock demoyu 3 dakikalık senaryoyla tamamla; son prova kaydına süreyi, aksayan adımları ve JSON indirme sonucunu yaz.
2. Efsun'dan lisanslı FLAME ağırlığına ve çok açılı test için açı eşlemesine erişimi netleştir; ardından tam hattı dört kişi ve zor durumlarla test edip süre, hata raporu, GLB ve profil kalitesini kaydet.
3. Talha ile slaytları sonlandırıp ekipçe süre tutarak prova et; yalnız demo penceresini kaydet ve gizlilik kontrolü yap.

## Git kapsamı

Yalnızca `docs/progress/ramazan.md` ve `docs/progress/ramazan-demo.md` Ramazan görevi kapsamında değiştirilebilir. Diğer yerel değişiklikler, Efsun notları, kullanıcı verileri ve model dosyaları bu görev kapsamı dışındadır.

# Ramazan ilerleme notu

## Son güncelleme
2026-12-05

## Ramazan görev durumu

| Görev | Durum | Kanıt / eksik koşul |
|---|---|---|
| Mock tarayıcı akışını ve yeni karşılama arayüzünü doğrula | Tamamlandı | Yeni karşılama/yükleme sayfası, CTA, altı fotoğraf yuvası, mock üretim, editöre geçiş ve “Yeni kişi” dönüşü tarayıcıda kontrol edildi. Önceki kabul tablosu ve ekran görüntüleri de mevcut. |
| Slayt ve demo senaryosu hazırla | Senaryo hazır; prova bekliyor | `ramazan-demo.md` güncel 7 slayt içeriğini, 3 dakikalık konuşma akışını ve jüri yanıtlarını içeriyor. Gerçek sunum provası ve kayıt ekip katılımı gerektiriyor. |
| Gerçek fotoğraf hattını test et | Takım ölçümleri mevcut; bağımsız kabul testi bekliyor | Efsun'un güncel notunda dört kişilik/5 görünümlü FLAME hattı sonuçları var. Bu klonda FLAME ağırlığı olmadığı için kendi başıma yeniden çalıştırılamadı; bu klondaki beş fotoğraf yalnız Level 0 fallback ile işlendi. |
| Ekipçe süre tutulan prova ve ekran kaydı | Ekip planlaması bekliyor | Ekip katılımı ve yalnız demo penceresini kaydedebilecek güvenli kayıt oturumu gerekli. |

## Devam planı — öncelik sırasıyla

1. **Mock demo:** Yeni karşılama arayüzü ve editöre kadar akış bu klonda tekrar doğrulandı. Demo sunucusu `http://127.0.0.1:5173/` adresinde çalışıyor; “Örnek önizleme” etiketi görünür tutulmalı.
2. **Sunum:** Güncel metin ve ölçümler `ramazan-demo.md` dosyasına işlendi. Efsun'un takım sonuçlarını kendi klonumuzda yeniden üretilmiş gibi anlatma.
3. **Gerçek hat kabul testi:** Efsun'un güncel notu dört kişilik geliştirme setinde 8/8 profil kabulü, 4/4 burun inceltme kabulü ve gizli profilde 0,83 mm tüm profil / 0,47 mm burun penceresi hatası bildiriyor. Bu klonda lisanslı FLAME ağırlığı bulunmadığı için bağımsız yeniden test ve zor koşul testi hâlâ bekliyor.
4. **Ekip provası ve kayıt:** Üç kişilik süreli prova, kayıt ve gizlilik kontrolü ekip katılımı olmadan tamamlanmış sayılamaz.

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

İstenen karşılama deneyimi için PR'da `frontend/src/App.jsx`, `frontend/src/pages/Upload.jsx`, `frontend/src/App.css` ve `frontend/src/index.css` değişti. Ramazan görev notları bu iki dokümanda tutuluyor. Fotoğraflar, yüz modelleri ve diğer yerel kullanıcı verileri PR kapsamına alınmadı.

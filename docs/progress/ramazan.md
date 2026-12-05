# Ramazan ilerleme notu

## Son güncelleme
2026-12-05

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

## Gerçek hat kontrolü — engelli/beklemede

- Gerçek hat kodu incelendi. FLAME modeli `backend/models/flame/flame2023_Open.pkl` konumunda bekleniyor; lisanslı ağırlık yerelde yok. `backend/data` içinde geliştirme fotoğrafı yok; gönüllülerin izinli çok açılı fotoğrafları ve zor durum seti (gözlük, sakal, düşük ışık) olmadan uçtan uca gerçek hat çalıştırılmadı.
- `backend/pipeline/real.py` içinde video seçimi, DAViD segmentasyonu, gerçek doku callback’i ve nose-refine kabul adımları tamamlanmış görünmüyor. Bu nedenle başarı, doğruluk veya <60 sn gerçek süre iddiası yok.
- Biyometrik görüntüleri izinsiz indirmedim ve GitHub’a koymadım. Bu aşamayı tamamlamak için ekipten izinli dört kişilik veri seti ve lisans/erişim koşullarını karşılayan FLAME ağırlığı gerekir.

## Demo/sunum hazırlığı

- 3 dakikalık demo akışı, 7 slaytlık içerik iskeleti, jüri soru-cevapları ve prova kontrolü [ramazan-demo.md](ramazan-demo.md) dosyasında hazırlandı.
- Mock tarayıcı akışı bu oturumda baştan sona denendi; gerçek ekiple prova yapılmadı. Ekran görüntüsü kanıtı var; video kaydı alınmadı (sistemde ffmpeg/ekran kayıt aracı bulunmadı ve ekran genel kaydı kişisel sekmeleri içerebilirdi).

## Devam edenler / gerekenler

1. Ekipten rızalı fotoğraf seti ve FLAME ağırlığı sağlanınca gerçek hat testini dört kişi ve zor durumlarla çalıştır; süre, hata raporu, GLB ve profil kalitesini kaydet.
2. Jüri sunumu için demo metnini Talha ile slaytlara dönüştürüp ekipçe süre tutarak prova et.
3. Yalnız demo penceresi açıkken, hassas içerik olmadığını kontrol edip ekran kaydı al.

## Yerel çalışma alanı ve Git

- Yerel branch: `feat/frontend-upload-ux`; son görev commit’i önceki turda `f4ff4ac` ile push edilmişti.
- Bu turda ürün kodu değiştirilmedi. Efsun’un yerel notu ile `docs/council/` ve `model/` altındaki kullanıcı dosyaları korunuyor. Push’a yalnız Ramazan ilerleme notu, demo runbook’u ve kırpılmış mock ekran kanıtları alınacak.
- Mock Vite sunucusu `http://127.0.0.1:5173/` adresinde çalışıyor; kapatmak için ilgili terminalde Ctrl+C.

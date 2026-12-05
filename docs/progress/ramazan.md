# Ramazan ilerleme notu

## Son güncelleme
2026-12-05

## Ramazan görev durumu

| Görev | Durum | Kanıt / eksik koşul |
|---|---|---|
| Mock tarayıcı akışını baştan sona elle dene ve bulguları kaydet | Tamamlandı | Kabul tablosu ve iki ekran görüntüsü bu notta bağlantılı. |
| Gerçek hatı dört kişi ve zor durumlarla test et | Beklemede | Lisanslı FLAME ağırlığı ve açık rızalı, dört kişilik çok açılı test seti gerekli; gerçek hat bu oturumda çalıştırılmadı. |
| Slayt ve demo senaryosu hazırla | Hazır / prova bekliyor | `ramazan-demo.md` içinde zamanlanmış akış, slayt iskeleti, jüri yanıtları ve prova adımları var. |
| Ekipçe süre tutulan prova ve ekran kaydı | Yapılmadı | Ekip katılımı ve yalnız demo penceresini kaydedebilecek güvenli kayıt oturumu gerekli. |

**Kapsam notu:** 3B modelleme/rekonstrüksiyon başlatılmadı. Mock kabul kontrolü arayüz testi olup gerçek model testinin yerine geçmez.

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
- Mock tarayıcı akışı baştan sona denendi; gerçek ekiple prova yapılmadı. Ekran görüntüsü kanıtı var; video kaydı alınmadı. Kayıt aracı/oturumu doğrulanmadı; genel ekran kaydının kişisel sekmeleri içermemesi ayrıca güvenceye alınmalı.

## Devam edenler / gerekenler

1. Ekipten rızalı fotoğraf seti ve FLAME ağırlığı sağlanınca gerçek hat testini dört kişi ve zor durumlarla çalıştır; süre, hata raporu, GLB ve profil kalitesini kaydet.
2. Jüri sunumu için demo metnini Talha ile slaytlara dönüştürüp ekipçe süre tutarak prova et.
3. Yalnız demo penceresi açıkken, hassas içerik olmadığını kontrol edip ekran kaydı al.

## Git kapsamı

Yalnızca `docs/progress/ramazan.md` ve `docs/progress/ramazan-demo.md` Ramazan görevi kapsamında değiştirilebilir. Diğer yerel değişiklikler, Efsun notları, kullanıcı verileri ve model dosyaları bu görev kapsamı dışındadır.

## GitHub aktarım doğrulaması

- Ramazan dalı `feat/frontend-upload-ux` yerel ve uzak Git referanslarında aynı commit'i gösterdi; bu kontrol sırasında Ramazan belgeleri için gönderilmeyi bekleyen değişiklik yoktu.
- GitHub API üzerinden PR listesi okunurken `404` alındı. Aynı depo ve dal Git aktarım protokolüyle okunabildiğinden bu yanıt, PR'ın veya uzak dalın olmadığı anlamına gelmez; yalnızca API üzerinden PR durumu doğrulanamadı.
- Dalın Ramazan kapsamındaki değişiklikleri ilerleme notu, demo notu ve bunlara ait iki mock ekran görüntüsüdür. Bu kapsam dışındaki yerel dosyalar PR'a eklenmemelidir.

---
name: demo-kontrol
description: Demo öncesi uçtan uca kontrol: uygulama sıfırdan çalışıyor mu, demo senaryosu sorunsuz mu, yedek plan hazır mı. Kullanım: /demo-kontrol
---
1. README'deki çalıştırma talimatlarını oku. Yoksa koddan çıkarıp README'ye yaz.
2. Uygulamayı talimatlara göre sıfırdan başlat (backend, frontend). Hata çıkarsa düzelt ve README'yi güncelle.
3. `docs/pitch/sunum-metni.md` içindeki demo adımlarını (varsa) tek tek dene. Test edemediğin adımları (ör. kamera, tarayıcı tıklaması) kullanıcıya liste olarak ver, kendisi denesin.
4. Kontrol listesi üret ve sonucunu raporla:
   - [ ] Uygulama tek komutla ayağa kalkıyor
   - [ ] Demo verisi hazır (boş ekranla demo yapılmaz)
   - [ ] İnternet giderse çalışıyor mu? Çalışmıyorsa hangi parça internet istiyor
   - [ ] Hata mesajları kullanıcı dostu (stack trace ekrana düşmüyor)
   - [ ] Ekran çözünürlüğü / yazı boyutu projeksiyonda okunur
   - [ ] Yedek demo videosu kaydedildi mi
   - [ ] API anahtarları .env'de, repoda değil
5. Kırmızı maddeler için en hızlı çözümü öner.

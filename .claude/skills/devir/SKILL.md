---
name: devir
description: Mola, uyku, vardiya değişimi veya bağlam dolmadan önce ilerlemeyi kaydeder; yeni oturumda kaldığı yerden devam etmeyi sağlar. Kullanım: /devir [kaydet|yukle]
---
Argüman "yukle" ise:
1. `docs/progress/` altındaki tüm dosyaları ve `docs/ARCHITECTURE.md` dosyasını oku.
2. `git log --oneline -15` ve `git status` çalıştır.
3. Kullanıcıya 5 maddede özetle: proje durumu, bu kişinin son kaldığı yer, sıradaki 3 iş, diğer ekip üyelerinden haber bekleyen şeyler, bilinen hatalar.

Argüman yoksa veya "kaydet" ise:
1. Kullanıcının adını sor (CLAUDE.md ekip bölümünden tahmin edebiliyorsan sorma).
2. `docs/progress/<isim>.md` dosyasını oluştur ya da güncelle. Başlıklar:
   - Son güncelleme: (saat)
   - Biten işler
   - Yarım kalan iş: tam olarak nerede kalındı, hangi dosya, hangi fonksiyon
   - Sıradaki 3 iş
   - Bilinen hatalar / garip davranışlar
   - Başkalarından beklenenler / başkalarına söylenecekler (API değişikliği vb.)
3. Commit'le: `docs: <isim> ilerleme notu`. Push için kullanıcıya sor.
4. Kullanıcıya hatırlat: "Bağlam doluysa şimdi /clear yapıp /devir yukle ile devam edebilirsin."

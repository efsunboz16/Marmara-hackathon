---
name: mimari-kurulu
description: Hackathon konusu için derin araştırma + 3 bağımsız mimari + eleştiri + hakem süreciyle en güçlü mimariyi çıkarır. Kullanım: /mimari-kurulu <konu metni>
---
Kullanıcının verdiği hackathon konusu için aşağıdaki süreci yönet. Sen orkestratörsün: işi kendin yapma, ajanlara dağıt.

**Aşama 0: Hazırlık (sen)**
- Konu metnini `docs/council/00-brief.md` dosyasına yaz. Ekip bilgisini AGENTS.md'den ekle (ekip yetkinlikleri, stack tercihi).
- AGENTS.md'de "İskelet notu" bölümü varsa brief'e ekle: repoda hazır bir FastAPI + React/Vite iskeleti var, ama konuya uymuyorsa kullanılmak ZORUNDA değil. Mimarlar iskeleti kullanıp kullanmamayı gerekçesiyle belirtsin.
- Kullanıcıya en fazla 3 kısa netleştirme sorusu sor (ör. jüri kriterleri, zorunlu teknoloji/sponsor API'si, donanım). Cevap yoksa varsayımlarını brief'e yaz ve devam et.

**Aşama 1: Araştırma (PARALEL)**
- `sota-scout` ve `problem-scout` ajanlarını AYNI ANDA başlat. İkisine de brief dosyasını ver.

**Aşama 2: Bağımsız mimariler (PARALEL)**
- `architect-bold`, `architect-pragmatic`, `architect-ai-native` ajanlarını AYNI ANDA başlat.
- Birbirlerinin çıktısını görmemeleri önemli. Sadece 00, 01, 02 dosyalarını okusunlar.

**Aşama 3: Eleştiri**
- `red-team` ajanını çalıştır.

**Aşama 4: Karar**
- `judge` ajanını çalıştır.

**Aşama 5: Sunum (sen)**
- Kullanıcıya kısa bir özet ver: puan tablosu, seçilen mimari (tek paragraf), en kritik 3 risk ve çözümü, kişi başı görevler.
- Kullanıcıdan onay iste. Değişiklik isterse sadece `judge` ajanını geri bildirimle yeniden çalıştır.
- Onaydan sonra öner: "Uygulama planı için Superpowers'ın writing-plans skill'ini ARCHITECTURE.md üzerinde çalıştırabiliriz."

Kurallar: Aşamalar arası her dosyanın oluştuğunu kontrol et. Bir ajan başarısız olursa bir kez yeniden dene, yine olmazsa onsuz devam et ve belirt.

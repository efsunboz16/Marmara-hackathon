# Mimari karşılaştırma

1. Konu özeti: `00-brief.md` (herkes önce bunu okusun).
2. Herkes kendi mimari önerisini **`03-arch-<isim>.md`** olarak bu klasöre koysun ve şu başlıkları kullansın:
   - Tek cümlelik fikir ve neden farklı
   - Bileşen diyagramı (Mermaid)
   - Teknoloji seçimleri, gerekçesi ve lisansları
   - Model / AI pipeline detayı
   - Veri akışı
   - Demo senaryosu (3 dk)
   - 4 kişilik iş bölümü
   - En büyük 3 risk
3. Öneriler push edilince **tek bir kişi** Claude'da `judge` agent'ını çalıştırır:
   > judge agent'ı ile docs/council altındaki önerileri karşılaştır ve docs/ARCHITECTURE.md'yi yaz
   Judge her öneriyi jüri kriterlerine göre puanlar, kazananı ya da hibriti seçer, `docs/ARCHITECTURE.md` ve AGENTS.md'yi günceller.
4. İstenirse judge'dan önce `red-team` agent'ı önerileri eleştirir (`04-red-team.md`).

Not: Tam `/mimari-kurulu` 5 Opus agent'ı çalıştırır ve kullanım limitini hızlı tüketir; öneriler zaten elle yazıldıysa yalnız `judge` yeterli.
Yüz fotoğrafları bu klasöre (ve repoya) asla konmaz.

# Talha ilerleme notu

## Son güncelleme
2026-12-05 19:25

## Biten işler
- K0: Geliştirme seti fotoğrafları çekildi (repo dışı), Efsun'da.
- PR #15 (birleşti): 12 aracın uç değer kontrolü (`clampToolValue`, `countFlippedTriangles`).
- PR #19, #24 (birleşti): `package-lock.json` senkronu; Efsun'dan FLAME örneği ve gerçek fit GLB isteği (ikisi de karşılandı).
- PR #22 (birleşti, K1, F15): ölçüm çizgileri, referans bantları, testler mock + FLAME kafada.
- PR #27 (`feat/tools-katlanma-korumasi`): kaydırıcıda katlanma koruması (`limitToFoldFree`), uyarı kaydırıcının altında, birim "°".
  - Testler artık `TEST_FITS_DIR` ile **gerçek fit'lerde de** koşuyor (ARCH §7.3). Veri repo dışında kalıyor.
- **Gerçek fit (Talha) teslim alındı ve doğrulandı** (19:10). Dosyalar `C:\pro-sicht-dev\fits\talha\` klasöründe, repo dışında.
  - Dosyalar OneDrive masaüstüne kopyalanmıştı; bulut senkronu yüzünden oradan taşındı, OneDrive'da kopya kalmadı.
  - GLB 5023 köşe = `glb_to_topo`. Dokusuz; görüntü ya da UV yok.
  - Profil kabul edildi (hata 0,6-0,7 mm, IoU 0,99). Süre 11,5 sn.
  - `TEST_FITS_DIR=C:\pro-sicht-dev\fits npm test` → **383 geçti, 1 atlandı.** Atlanan "simetrik kafada etkisiz" testi gerçek yüze uymuyor.
  - Editor bu kafayla açıldı: 12 araç min/max'a kadar sorunsuz gidiyor, koruma hiç devreye girmiyor, konsolda hata yok. Kişisel veri olduğu için ekran görüntüsü alınmadı; görsel kontrol Talha'da.

## Yarım kalan iş
- Yok.

## Sıradaki işler
1. **Referans bantları ve ölçüm yöntemleri** (§8.7 "literatürle doğrula"). Talha'nın gerçek kafasında 4 ölçümün dördü de bant dışında:
   - alın-burun 146° (bant 115-130)
   - burun-dudak 122,5° (bant 90-105)
   - Goode 0,44 (bant 0,55-0,60)

   Efsun aynı açıyı fotoğraf siluetinde de ~149° ölçtü. Bantlar ya da ölçüm yöntemleri yanlış eşleşmiş olabilir. Böyle kalırsa demoda herkes turuncu görünür.
2. `changes.json` §12.7'ye tam uyum (→22:00, K2).
3. Görüntüleyici cilası (→22:00, K2, §6.2): ışık, ten rengi, sürüklenebilir perde tutamacı.
4. Cetvel ölçümlerini (kanat tabanı genişliği, kök-uç uzunluğu; kişi başı) bu nota metin olarak yaz.

## Bilinen hatalar / garip davranışlar
- "Kendi içine geçme" tam kontrol edilmiyor; ters üçgen sayısı yaklaşık gösterge.
- Ölçüm çizgileri açıkken `viewer.renderView` (pafta) görüntüsüne çizgiler de girer; pafta yazılırken karar verilecek.
- Mock modunda gösterilen kafa yalnız `shared/mock/mock_*`. Başka kafayla denemek için tarayıcı betiği dosya isteğini yönlendiriyor; kodda değişiklik yok.

## Başkalarından beklenenler / başkalarına söylenecekler

### Efsun: "Eğrilik düzeltme" aracı gerçek burunda neredeyse etkisiz
Talha'nın fit'inde ölçüldü:
- **Asimetri:** burun bölgesinin ortalama asimetrisi %100'de yalnız 1,25 → 1,01 mm (−%19).
- **Matematik doğru:** tam ağırlıklı köşede asimetri 1,17 → 0 mm.
- **Sorun, ağırlık dağılımı:** bölgedeki 30 köşenin yalnız **1'inin** ağırlığı ≥ 0,9; 8'i 0,3-0,9 arasında; **21'i < 0,3**. Wendland düşüşü tek bir anchor'dan başladığı için yalnız bir nokta tam etkileniyor.
- **İstek:** `deviation_correction` için ağırlık burnun orta kısmında (kök → uç, kanatların iç kenarına kadar) **düz 1** olsun, yalnız maske kenarında 0'a insin (plato + kenarda yumuşak düşüş).
- **Kontrol:** jüri "eğrilik düzeltme %100" deneyince burun gözle görülür biçimde orta hatta gelmeli. Hedef: ortalama asimetri %100'de 0,2 mm'nin altında.
- **Orta hat:** Talha'nın fit'inde orta hat noktalarının X değeri −0,36…−0,57 mm. Burun bütünüyle hafifçe X=0 düzleminin dışında. Simetri düzleminin yüz noktalarından seçilmesi (ARCH §7.2 #11) bununla ilgili olabilir.

### Efsun: glabella (kapandı)
- PR #25 ile düzeldi: glabella nasion'ın 12-25 mm üstünde; Talha'nın fit'inde 14,2 mm.
- Açı bant dışı kalıyor; bant/yöntem araştırması Talha'da (Sıradaki işler 1).

### Muharrem'e not
- `backend/fallback.py` (level 0) da alın-burun açısını pronasale ile hesaplıyor. Efsun'un `tools.py` değişikliğindeki gibi `rhinion` olmalı.
- **Doku:** Talha'nın son fit'i de dokusuz. Brief'e göre dokusuz (gri) model A kriterinde 0 puan alıyor. `bake_texture` (K2, 22:00) en kritik iş.

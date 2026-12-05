# Talha ilerleme notu

## Son güncelleme
2026-12-05 18:35

## Biten işler
- K0: Geliştirme seti fotoğrafları çekildi (repo dışı), Efsun'da.
- PR #15 (birleşti): 12 aracın uç değer kontrolü (`clampToolValue`, `countFlippedTriangles`, 41 → 107 test).
- PR #19 (birleşti): `package-lock.json` senkronu; Efsun'dan FLAME örneği isteği (PR #20 ile karşılandı).
- Dal `feat/tools-olcum-cizgileri` (K1, F15): ölçüm çizgileri.
  - `measure.js`: alın-burun açısı §8.7'ye göre glabella-nasion-**rhinion** (önce pronasale); referans bantları (`MEASUREMENT_REFS`), `measurementStatus`, `measurementLines`.
  - `features/measureOverlay.js`: kalın çizgi + değer etiketleri, öncesi/sonrası kafalarının çocuğu (tek, yan yana, perde modlarında doğru kafada). Etiketler profilde yüzün iç tarafında, kenardan taşmaz.
  - `Editor.jsx`: "Ölçüm çizgileri" düğmesi (sağ profile geçer); ölçüm tablosunda yeşil/turuncu + referans sütunu + "bilgi amaçlıdır" notu.
  - Testler artık **iki kafada** koşuyor: mock elipsoit ve FLAME ortalama kafa → 240/240.
  - Tarayıcıda (mock modu, Edge headless) mock ve FLAME kafasıyla görsel kontrol yapıldı; konsol hatası yok.

## Yarım kalan iş
- Yok.

## Sıradaki işler
1. Arayüzde ters üçgen koruması: `countFlippedTriangles` > 0 ise son geçerli değerde kal + uyar (ARCH §7.1).
2. `changes.json` §12.7'ye tam uyum (→22:00, K2).
3. Görüntüleyici cilası (→22:00, K2, §6.2): ışık, ten rengi, sürüklenebilir perde tutamacı, birim gösterimi ("deg" → "°").
4. Cetvel ölçümlerini (kanat tabanı genişliği, kök-uç uzunluğu; kişi başı) bu nota metin olarak yaz.

## Bilinen hatalar / garip davranışlar
- "Kendi içine geçme" tam kontrol edilmiyor; ters üçgen sayısı yaklaşık gösterge.
- FLAME ortalama kafada alın-burun açısı 155,8° (referans 115-130°). Bkz. Efsun notu aşağıda.
- Ölçüm çizgileri açıkken `viewer.renderView` (pafta) görüntüsüne çizgiler de girer; pafta yazılırken karar verilecek.
- Mock modunda gösterilen kafa yalnız `shared/mock/mock_*`; FLAME kafasıyla denemek için tarayıcı betiği dosya isteğini yönlendiriyor (kodda değişiklik yok).

## Başkalarından beklenenler / başkalarına söylenecekler
- **Efsun:** Alın-burun açısı frontend'de artık §8.7 tanımıyla (nasion-**rhinion**, sırt teğeti) hesaplanıyor. `backend/pipeline/tools.py` `measurements()` ve dolayısıyla `make_mock.py` / `make_flame_mean.py` hâlâ pronasale kullanıyor → `meta.measurements_before.nasofrontal_deg` ile ekrandaki "Öncesi" farklı. `p("pronasale")` → `p("rhinion")` yapıp mock'ları yeniden üretince `noseTools.test.js` içindeki `DEFINITION_CHANGED` satırını silerim.
- **Efsun:** FLAME ortalama kafada `glabella` nasion'ın yalnız 6 mm üstünde ve ondan 1,4 mm **geride** (glabella 0, 23.5, 105.4; nasion 0, 17.7, 106.8). Glabella kaşlar arası en öndeki nokta olmalı, tipik olarak nasion'ın ~15-20 mm üstü ve önünde. Ama FLAME ortalamasında alın-burun geçişi çok düz: orta hatta nasion'ın 8-30 mm üstündeki en öndeki köşe (3572) ile bile açı 152,5°. Gerçek fit'lerde değeri kontrol edelim; landmark tanımı (`find_landmarks`) da bir göz atılsın.
- **Muharrem:** `backend/fallback.py` (level 0) da alın-burun açısını pronasale ile hesaplıyor; aynı değişiklik (`rhinion`) orada da gerekli.

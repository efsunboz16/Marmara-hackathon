# Talha ilerleme notu

## Son güncelleme
2026-12-05 18:00

## Biten işler
- K0: Geliştirme seti fotoğrafları çekildi (repo dışı), Efsun'da.
- PR #15 (birleşti): 12 aracın uç değer kontrolü.
  - `noseTools.js`: `clampToolValue` (değerler [min, max]'a çekilir), `countFlippedTriangles` (ters dönen üçgen sayısı).
  - `features/exportPackage.js`: `changes.json` değeri de sınırlı (JSON = geometriye uygulanan değer).
  - `noseTools.test.js`: 41 → 107 test (aralıklar brief ile aynı, min/max'ta "X uygula → X ölç", aralık dışı, ters üçgen, bölge dışı hareketsizlik).
  - Efsun'un düzeltmesiyle (`tools.py` yarıçapları) `tip_rotation` katlanması giderildi; şu an 107/107.
- `frontend/package-lock.json` `package.json` ile senkronlandı (paket adı `prosicht-frontend`).

## Yarım kalan iş
- Yok.

## Sıradaki işler
1. Ölçüm çizgileri (→18:00, K1): `measure.js` tanımları (§8.7), referans bandı (yeşil/turuncu), profil görünümünde 3D çizgiler, `Editor.jsx`'e bağlama.
2. Editor'ü gerçek meta ile açmak (→18:00, K1, GOREVLER §6.2): aşağıdaki "Efsun'dan istekler" gelince.
3. Arayüzde ters üçgen koruması: `countFlippedTriangles` > 0 ise son geçerli değerde kal + uyar (ARCH §7.1; Editor artık bende).
4. Cetvel ölçümlerini (kanat tabanı genişliği, kök-uç uzunluğu; kişi başı) bu nota metin olarak yaz.

## Bilinen hatalar / garip davranışlar
- "Kendi içine geçme" tam kontrol edilmiyor; ters üçgen sayısı yaklaşık gösterge.
- Vitest testleri şimdilik yalnız mock elipsoit kafada koşuyor.

## Başkalarından beklenenler / başkalarına söylenecekler
- **Efsun'dan istekler** (Editor'ü ve araç testlerini gerçek FLAME kafasında denemek için; GOREVLER §6.2 K1 maddesi):
  1. **FLAME ortalama kafa örneği (kişisel veri yok, repoya girebilir):** gerçek hattın (`real.py`/`output.py`) ürettiği biçimde bir `meta.json` + GLB, ama kişi yerine FLAME ortalama kafasıyla (dokusuz ya da düz ten rengi doku yeter). Önerilen yer: `shared/mock/flame_mean_meta.json` + `shared/mock/flame_mean_head.glb`. FLAME 2023 Open lisansı (CC-BY-4.0) GLB'yi repoya koymaya izin vermiyorsa ya da masks/embedding içeriyorsa repoya koyma, elden (USB) ver.
     - Bununla: Vitest testlerinin (107) FLAME topolojisinde de koşmasını sağlarım; Editor'de araçlar ve ölçüm çizgileri gerçek kafa biçiminde görülür.
     - Şema §12.5 ile birebir olsun: `topology.glb_to_topo`, `mirror`, `landmarks` (glabella, nasion, rhinion, pronasale, supratip, columella, subnasale, labrale_superius, alar_crease_l/r), `midline_chain`, `tools` (12 araç), `views`, `measurements_before`.
  2. **Takımdan birinin gerçek fit çıktısı (kişisel veri, repoya GİRMEZ):** bir kişinin `meta.json` + dokulu GLB'si, USB/kabloyla Talha'nın bilgisayarında repo dışı bir klasöre (ör. `C:\pro-sicht-dev\fits\`). Yalnız yerel denemede kullanılır, etkinlik sonunda silinir.
  3. Hangisi ne zaman hazır olur, buraya ya da sözlü haber ver.
- **Herkes:** Ramazan'ın görüntüleyici/Editor işleri artık bende (GOREVLER §6.2). Daha önce Ramazan'a yazdığım iki not (ters üçgen koruması ve kilit dosyası) bende kapandı/kapanacak.

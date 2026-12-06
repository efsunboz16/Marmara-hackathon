# Talha ilerleme notu

## Son güncelleme
2026-12-06 08:30 (README veri silme; cerrahi eşlik incelemesi)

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

- Dal `feat/tools-changes-json` (K2, §12.7): `changes.json` şartnameye tam uyum.
  - **Kişi seçimi** (kisi1/2/3) teslim düğmesinin yanında, tarayıcıda hatırlanıyor. Dosya adları `kisiN_*` oluyor; önceden hep `kisi1` idi, test üretiminde 3 kişinin paketleri aynı adı alacaktı.
  - Saatler yerel ve ofsetli (`2026-12-06T12:41:10+03:00`); ekran kaydındaki saatle karşılaştırılabilir.
  - `final` sırası `meta.tools` sırası. Değerler step'e yuvarlı. Eğrilik düzeltmede `measured` artık % (asimetri azalması).
  - `validateChanges`: şema ve tutarlılık denetimi (final ↔ history). Teslimden önce çalışıyor ama teslimi engellemiyor, sorun varsa ekrana yazıyor.
  - `mock_changes.json`: sahte SHA yerine gerçek SHA-256.
  - 271 test. Tarayıcıda uçtan uca denendi (kisi2, klavye, geri al, indir): inen dosya denetimden geçti.

- Dal `feat/viewer-cila` (K2, §6.2): görüntüleyici cilası.
  - **Dokulu model:** ARCH §8.9'daki gibi unlit fotoğraf dokusu + "oran tabanlı yeniden gölgeleme" (`normal0` = orijinal normal). Düzenlenmemiş yerde birebir fotoğraf, düzenlenen burunda gölge değişimi görünür; yoksa unlit dokuda önden değişiklik fark edilmezdi.
  - **Dokusuz model (FLAME, doku gelene kadar):** gri yerine ten rengi `MeshStandardMaterial` + kameraya bağlı üç noktalı ışık (ana, dolgu, kenar). Her görünümde aynı aydınlatma.
  - **Perde:** alttaki kaydırıcı yerine görüntüleyicinin üstünde sürüklenebilir dikey çizgi + tutma düğmesi; klavye (oklar, Home/End) ve `role="slider"`.
  - Tek görünümde de "Sonrası (düzenlenmiş)" etiketi (brief: öncesi/sonrası her zaman etiketli).
  - Tarayıcıda FLAME ve mock kafayla denendi (tek, yan yana, perde sürükleme); konsolda hata yok.

- Dal `feat/fark-haritasi` (K3, F16): fark haritası.
  - `features/diffmap.js`: değer = yer değiştirmenin öncesi yüzey normali üzerindeki bileşeni (mm). + dışarı (büyütme), − içeri (küçültme).
  - Zıt yönlü renk ölçeği: mavi ↔ nötr gri ↔ kırmızı (dataviz kuralı). Ölçek ±max, en az 1 mm, 0,5 mm adımlı. Küçük değişimler de görünsün diye karekök eğrisi.
  - "Fark haritası" düğmesi: sonrası kafası köşe renkleriyle boyanıyor, kaydırıcıyla anlık güncelleniyor.
  - Lejant: renk çubuğu, ±max, "içeri/dışarı" yazısı, en çok içeri ve en çok dışarı değerleri. Tek görünümde sol altta, yan yana/perde modunda sonrası tarafında.
  - 279 test (8 yeni). Tarayıcıda FLAME kafasıyla denendi (kemer −2 → mavi, uç +3 → kırmızı, uç daraltma → mavi); konsolda hata yok.

- Dal `feat/pafta` (K3, F17): PDF pafta.
  - `features/pafta.js`, 2 sayfa A4 yatay.
    - Sayfa 1: 6 görünüm × öncesi/sonrası, yapılan değişiklikler (ölçülen değerle), ölçüm tablosu (tipik ve estetik).
    - Sayfa 2: sağ profilde öncesi/sonrası ölçüm çizgileri, önden ve sağ 45°'den fark haritası, lejant ve en çok içeri/dışarı değeri.
  - jsPDF fontlarında Türkçe karakter yok: sayfalar tuvale (sistem fontu) çiziliyor, PDF'e görüntü olarak giriyor. ~1 MB.
  - "Teslim paketini indir" artık paftayı da üretip gönderiyor (backend zip'e `kisiN_pafta.pdf` ekliyor). Pafta üretilemezse paket paftasız gider, ekrana uyarı yazılır.
  - Demo için ayrı "Pafta (PDF)" düğmesi. Pafta sonrası ekrandaki çizgi ve fark haritası durumu geri yükleniyor.
  - `Viewer.renderView` artık tek bir ekran dışı WebGL bağlamını yeniden kullanıyor. Önceden her görüntüde yeni bağlam açılıyordu; 16 görüntüde tarayıcı sınırı ana görüntüleyiciyi düşürebilirdi.
  - Tarayıcıda FLAME kafasıyla PDF üretilip sayfalar kontrol edildi. Talha'nın gerçek fit'iyle de hatasız üretildi; dosya repo dışında (`C:\pro-sicht-dev\fits\talha\talha_ornek_pafta.pdf`), Claude açmadı.

- Dal `feat/benzerlik-karnesi` (K4, §8.1, §12.8): benzerlik karnesi paneli.
  - `features/scorecard.js`: `report.json` → okunur satırlar.
    - Model düzeyi; yüz ve burun nokta hatası (px); profil siluet uyumu (IoU); profil çizgisi hatası (mm).
    - Burun profili "yalnız FLAME → bizim" iyileşmesi ve ölçek belirsizliği.
    - Durum "iyi/orta/zayıf" (nokta + yazı). Eşikler geliştirme setine göre (`THRESHOLDS`).
  - Üç kaynağa dayanıklı: FLAME hattı (tam), level 0 yedeği (çoğu alan null, not), mock (eksik alanlar). Rapor yoksa model yine açılıyor, panel "rapor yok" diyor.
  - Editor: panelin başında açılır kapanır "Benzerlik karnesi"; her satırın açıklaması ipucu olarak.
  - Talha'nın fit'inde: siluet %99 ve profil 0,6-0,7 mm iyi; nokta hatası 2,8-4,8 px orta; düzey `flame` (burun inceltmesi uygulanmamış).
  - 288 test (6 yeni). Tarayıcıda mock ve gerçek raporla denendi; yalnız panelin görüntüsü alındı.

- Dal `feat/arac-keskinlik`: araç keskinliği ölçümü ve hesap düzeltmeleri.
  - `noseTools.foldSharpness`: Muharrem'in `tool_sharpness.py` ölçümünün JS ikizi (dihedral artışı). FLAME'de birebir aynı sayılar.
  - `npm run keskinlik` (TEST_FITS_DIR ile gerçek fit'ler de): her araç min/max tablosu, ✓ = hedef (≤12°, ≤5 kenar). Şu an 72 durumun 17'si hedefte.
  - Testler: patlama koruması (hiçbir araç > 65°), eğrilik düzeltme pürüzsüz, asimetri ölçümü ağırlıklı.
  - `measureProbe('asymmetry')` ağırlıklı ortalama Σw·a/Σw (Efsun'un önerisi). Python'da karşılığı yok, değişiklik yalnız JS. Talha fit'inde %100 eğrilik düzeltme: −%19 → −%49 (eski ağırlıklarla).
  - Teslim zip'i doğrudan iniyor (Muharrem'in notu); zip adresi artık backend'e çözülüyor (önce geliştirme modunda yanlış sunucuya gidiyordu). Gerçek backend'le tarayıcıda denenmedi; demo makinesinde bir kez denenmeli.

- **Yeni teslim kafa (Talha, dokulu + inceltmeli) doğrulandı** (21:15). Dosyalar `C:/pro-sicht-dev/fits/talha/` klasöründe; eskisi `C:/pro-sicht-dev/arsiv/talha_eski/` klasöründe. OneDrive masaüstünden taşındı, bulutta kopya yok.
  - GLB 6195 köşe = `glb_to_topo` (doku dikişleri). JPEG doku var. `level: refined`, inceltme kabul. Süre 43,5 sn (hız bonusu sınırı 60 sn).
  - Ölçümler: alın-burun 145,3° ve burun-dudak 118,6° (ikisi de tipik aralıkta), Goode 0,615.
  - `TEST_FITS_DIR` ile 422 test geçti. Keskinlik bu kafada 17/24 hedefte. Kalan sertler: tip_projection ±4 (17-18°), radix +3 (19,6°), supratip_break +2 (18,7°), nasal_length (12-16°), dorsal_hump −4 (14,2°).
  - Editor (12 araç min/max, ölçümler), karne ve pafta bu kafayla hatasız; görüntü alınmadı, görsel kontrol Talha'da.
  - Karnede düzeltme: 1 mm altındaki değerler iki ondalıkla ("0,3 → 0,3" yerine "0,34 → 0,25 mm").

- **Talha fit v3 (Efsun, #46 araç bölgeleri)** doğrulandı: yalnız `meta.json` değişti (tip_projection, radix, nasal_length, supratip_break bölgeleri genişledi; süre 33,8 sn). GLB ve report aynı, doku çift görüntüsü sürüyor. Eski sürüm: `C:/pro-sicht-dev/arsiv/talha_v2/`. 423 test geçti; keskinlik bu kafada 19/24 (kalanlar 12-16°).
- Dal `feat/ortusme-modu` (Efsun'un isteği, GOREVLER §6.3): örtüşme modu Editor'e bağlandı.
  - "Fotoğrafla karşılaştır" düğmesi: model, giriş fotoğrafının üstünde o kameradan (Efsun'un `viewer/overlay.js`'i).
  - Kontroller: görünüm (`meta.input_cameras` içindeki slotlar), saydamlık, tel kafes, öncesi/sonrası.
  - Kaydırıcı değişince model fotoğraf üstünde anında güncelleniyor (aynı geometri).
  - Fotoğraf `photos` prop'undan (slot → Blob) gelir; yoksa ekrandan "Fotoğraf seç". Fotoğraf yalnız tarayıcıda kalır.
  - Düzeltme: Overlay kutusu genişliğe göre boyutlanınca dikey fotoğraf yatay alanda oranı bozuyordu (aspect-ratio + max-height çakışması). Editor kutuyu yüksekliğe göre boyutluyor; oran 0,7500 = 1152/1536, birebir.
  - Giriş kamerası olmayan modelde (mock, FLAME örnek, level 0) düğme pasif ve açıklamalı.
  - Tarayıcıda gerçek fit + sentetik dama fotoğrafıyla sayısal denendi (oran, model fotoğraf içinde, kaydırıcıyla güncelleniyor); görüntü alınmadı.

- Dal `docs/readme-lisans` (K4, brief teslim maddesi): README yeniden yazıldı.
  - İçerik: proje özeti, kurulum, çalıştırma (gerçek hat uyarısıyla), test, donanım, kısa mimari, modeller ve lisanslar, yazılım kütüphaneleri, kişisel veri, klasör yapısı.
  - Lisanslar: ARCH §10 + kurulu paketlerin kendi kayıtları (`pip` metadata, `node_modules/*/package.json`). Yalnız gerçekten kullanılanlar yazıldı. DAViD, Open3D, PyAV, pillow-heif, rembg ve MoGe kodda kullanılmıyor; DAViD "planlandı, bağlı değil" diye geçiyor.
  - Kişisel veri iddiaları kodla doğrulandı: yüklenen fotoğraflar iş bitince siliniyor (`jobs.py`), `.gitignore` foto/video/glb/data dışlıyor.
- GOREVLER §9 görev 12, ilk kısım (dal `feat/ortusme-n-gorunum`): "Fotoğrafla karşılaştır" artık `meta.input_cameras`'taki bütün görünümleri listeliyor (eski 5 yuva + `p01`, `p02`, …).
  - `features/inputViews.js` (saf, testli): etiket kameranın bakış yönünden (`−R[2]`): "Sağ 70°", "Arka", "Üstten · Ön". Konumdan hesaplamak gerçek fit'te profili −84° gösteriyordu, bakış yönüyle −89,7°.
  - 6'dan fazla görünümde düğmeler yerine açılır liste; ön fotoğraf yoksa öne en yakın görünüm seçili gelir.
  - Çoklu fotoğraf seçimi dosya adıyla eşleniyor (`views_used[].file`, `job` ya da `report`'tan); yüklemeden `photos: [File]` dizisi gelirse de aynı eşleme.
  - Tarayıcıda denendi: gerçek fit + 10 sentetik ek kamera ve sentetik dama görselleri (gerçek fotoğraf yok). 15 görünüm doğru etiketli, arka/üst/alt kameralarda model çiziliyor, eski 5 yuvalı akış aynen çalışıyor.
- GOREVLER §9 görev 12, ikinci kısım (dal `feat/arka-ust-gorunum`): görünüm düğmelerine "Arka" ve "Üstten" (`viewer/cameras.js` `EXTRA_VIEWS`).
  - Yalnız FLAME kafada (yedek model yalnız yüz maskesi). Hedef kafa merkezine kaydırılıyor; gerçek fit'te arka ön görünümle aynı ölçekte, üst kareye sığıyor.
  - Pafta 6 standart görünümde kaldı. `meta.views` aynı adla tanım verirse o kullanılır.
- README: WHENet modeli ve `ai-edge-litert` lisans satırları (Efsun'un isteği). 300W-LP eğitim verisi araştırma amaçlı diye işaretli.
- Yeniden gölgeleme gücü (6 Aralık 01:30): **`ambient` 0,35 kalıyor** (Talha gözle seçti; kod değişmedi).
  - Kafa: güncel main ile bu makinede üretildi (5 fotoğraf, `refined`, doku + saç kabuğu, uyarı yok, 38 sn; repo dışı `C:/pro-sicht-dev/fits/talha_dokulu/`).
  - Ölçüm (12 araç uç değerde, oynayan köşelerde |oran−1|): 0,35'te ortalama %4,5, sınıra (0,7-1,3) dayanan köşe ort. %1,4, en kötü %7,9 (uç kalkıklığı +15°; burnun alt yüzü). 0,5: %3,7 / %0,6 / %4,8. 0,75: %2,8 / %0,05 / %1,0.
  - Karşılaştırma levhası (öncesi, 0,35, 0,5, 0,75 × 5 araç) gözle incelendi; 0,35'te leke görülmedi, değişim en iyi okunan ayar.
- GOREVLER §9 görev 12, üçüncü kısım (dal `feat/karne-foto-basina`): karnede "Fotoğraf başına uyum" tablosu (`scorecard.photoRows`).
  - Her giriş fotoğrafı: açı etiketi, tür (yüz/profil/siluet), ölçü ve durum. Yüz: nokta hatası (px). Profil: profil hatası (mm) + siluet. Siluet (arka/üst): siluet IoU + kenar hatası (siluet fit'i sonrası). Üstten/alttan yüz: "kamera bulundu". Kullanılmayan: nedeni (iş durumundan).
  - Fit hatasıdır (fotoğraf modele girdi). Altında not: bağımsız doğruluk saklı görünüm testinde (sunum). Her işte saklı test yapılmadı: fotoğraf başına kafa yeniden kurulur (10 fotoğrafta ~5 dk).
  - Tarayıcıda gerçek raporlarla denendi (bu makinede üretilen etiketsiz koşular).
- 6 Ara 08:30 (dal `docs/readme-veri-silme`, dondurma sonrası belge/cila):
  - README "Kişisel veri → Üretilen modeller": "Yeni kişi" DELETE, `JOB_TTL_HOURS` (6 sa), açılışta temizlik (`PURGE_ON_START`), `scripts/purge_data.ps1`, demo için önceden hazırlanan iş uyarısı (Muharrem'in notu).
  - README lisans: yüz ayrıştırma (`jonathandinu/face-parsing`, #100) tabloya ⚠️ "ticari değil" ve model listesine eklendi (model kartından doğrulandı). **Sunum lisans slaydına da girmeli.**
  - Cerrahi eşlik önerileri (#91, Efsun) incelendi: mantık ve testler doğru. 5 kaynağın 5'i iddiayı destekliyor (özet/metinden doğrulandı: Unger 2012, Petroff 1991, Jeong 2024, Qaradaxi 2023, Foda 2001). Eksik künyeli 3 etiket tam künyeye çevrildi; kod değişmedi.

- 6 Ara 09:30 (dal `fix/olcum-cizgileri-cokme`, hata düzeltme): "Ölçüm çizgileri"ne basınca uygulama çöküyordu (`ReferenceError: it is not defined`, `measureOverlay.js` `update`; #85'teki alttan etiket değişikliği). Tek satır düzeltme + `measureOverlay.test.js` (düzeltmesiz 3/3 kırmızı). Tarayıcıda FLAME ortalama kafada profil, alttan, yan yana ve kemer −2 mm denendi, hata yok.

## Yarım kalan iş
- Yok.

## Sıradaki işler
(GOREVLER §9 sonrası sıra.) Görev 12 bitti (saklı test karnede değil, sunumda). Görev 13: sunum (Ramazan'la).
1. (Bitti) README lisans tablosu.
2. Kaynak doğrulama (sunumdan önce): BJORL 2014 (Türk) çalışmasının ölçüm yöntemi; ikinci bir nokta yöntemi normu (tercihen 3D, Türk ya da Avrupa).
3. (Bitti: 0,35 kalıyor, "Biten işler") Yeniden gölgeleme gücü.
4. Cetvel ölçümlerini (kanat tabanı genişliği, kök-uç uzunluğu; kişi başı) bu nota metin olarak yaz.

## Araştırma: ölçüm referans bantları (5 Aralık 19:30, dal `feat/tools-olcum-bantlari`)
**Sorun:** Gerçek kafalarda 4 ölçümün dördü de bant dışındaydı. Örnek Talha: alın-burun 146°, burun-dudak 122,5°, Goode 0,44.

**Bulgular:**
- **Alın-burun açısı: yöntem farkı değil.** Klinik teğet yöntemiyle hesapladım (nasion'dan alına teğet + sırta teğet). Sonuç 144,8° (Talha), 147,9° (FLAME ortalaması); nokta yönteminden yalnız 1-3° az. Efsun fotoğraf siluetinde de ~149° ölçtü. Yani kişilerde burun kökü gerçekten sığ.
- **Asıl hata: "estetik ideal" bandı "normal aralık" gibi kullanılıyordu.** 115-130° ve 90-105° cerrahi hedeflerdir (Zojaji 2019); çoğu insan bunun dışındadır.
- **Aynı nokta yöntemiyle nüfus normu** (Moshkelgosha ve ark. 2015, Open Dent J, PMC4598381; 2D profil fotoğrafı, n=240, 16-18 yaş, İran):
  - alın-burun (G-N-Prn): E 138,2 ± 7,9°, K 140,7 ± 5,1°; aralık 128-159°
  - burun-dudak (Cm-Sn-Ls): E 107,3 ± 12,0°, K 111,2 ± 7,9°; aralık 77-132°
  - Goode: yok
- **Goode tanımı:** "nasion-kanat oluğu doğrusuna dik uzaklık" tanımı mevcut Z farkından yalnız +0,01 farklı (0,44 → 0,45). Tanım sorun değil; kanat oluğu noktası şüpheli (Efsun'a not aşağıda).

**Karar (kodda):** `MEASUREMENT_REFS` iki seviyeli oldu.
- `typical` = nüfus ortalaması ± 1 SS, iki cinsiyetin birleşimi: alın-burun 130-146°, burun-dudak 95-119°. Renk buna göre.
- `aesthetic` = cerrahi hedef; ayrı sütunda gösteriliyor, "sonrası" hedefteyse ✓.
- Goode ve burun boyu için tipik bant yok (renksiz). Her bandın kaynağı tabloda aralığın üstüne gelince görünüyor.
- Sonuç (Talha): alın-burun 146° tipik içinde (yeşil), burun-dudak 122,5° tipiğin biraz üstünde (turuncu).

**Sınırlar (jüriye açıkça söylenecek):**
- Renk bandı tek çalışmadan (İran, 16-18 yaş, 2D fotoğraf); Türk çalışması aynı tanımla destekliyor (aşağıda).
- Bizim ölçümümüz 3D modelde; normlar doğrudan ölçüm ya da 2D fotoğraf.

## Kaynak doğrulama (6 Aralık 00:50)
**1. BJORL 2014 (Türk), yöntemi doğrulandı.** Uzun A, Ozdemir F. "Morphometric analysis of nasal shapes and angles in young adults." Braz J Otorhinolaryngol 2014;80(5):397-402, doi:10.1016/j.bjorl.2014.07.010.
- n = 115 (59 K, 56 E), 18-30 yaş (ort. 21,2), üniversite öğrencisi. Antropometrik ölçüm, Frankfort düzleminde, aynı araştırmacı. Fotoğraf ya da 3D olduğu yazmıyor; doğrudan ölçüm olmalı.
- **Alın-burun: üç nokta g-n-prn** (glabella-nasion-pronasale). K 133,2 ± 8,9°, E 123,9 ± 13,2°.
- **Burun-dudak: üç nokta prn-sn-ls** (kolumella değil, burun ucu). K 98,9 ± 10,0°, E 97,9 ± 8,8°.
- Burun boyu ve kanat genişliği ölçülmüş ama ortalaması verilmemiş.

**2. BMC Oral Health 2019 (3D, İspanya), okundu.** Menéndez López-Mateos ML ve ark. "Three-dimensional photographic analysis of the face in European adults from southern Spain with normal occlusion: reference anthropometric measurements." BMC Oral Health 2019;19:196, doi:10.1186/s12903-019-0898-y.
- n = 100 (50 K, 50 E), 20-30 yaş, 3D lazer + kamera yüz tarayıcı (Planmeca ProFace).
- **Alın-burun açısı yok.** Tabloda "nasolabial angle G-N-Prn" 28,2 ± 4,3° (E) / 24,3 ± 4,3° (K) yazıyor. Bu hem ad hem değer olarak tutarsız: G-N-Prn iç açısı 28° olamaz. Tümleyeni (180 − x) olarak okunursa 152° / 156°, bizim modellerdeki 139-150°'ye yakın. Ama doğrulanamadığı için **kullanılmamalı**.
- **Kullanılabilir uzunluklar (3D, mm):** N-Sn (burun boyu) E 56,9 ± 4,5, K 56,2 ± 2,8. N-Prn E 48,4 ± 4,8, K 47,6 ± 3,0. Kanat genişliği E 36,6 ± 3,3, K 31,2 ± 2,2.

**3. Tanım farkı bizim ölçümümüzde ne kadar?** (FLAME ortalama kafa / Talha fit'i)
- Alın-burun: bizim g-n-rhinion 149,0 / 139,2°; normların g-n-prn tanımı 151,4 / 138,5°. **Fark 0,7-2,4°**, renk bandı için önemsiz.
- Burun-dudak: bizim cm-sn-ls 117,5 / 127,1°; BJORL'un prn-sn-ls tanımı 126,7 / 141,7°. **Fark 9-15°.** BJORL burun-dudak normu bizim ölçümümüzle **karşılaştırılamaz**. Mevcut band (Moshkelgosha, Cm-Sn-Ls) bizim tanımımızla aynı, doğru seçim.

**4. Yeni bulgu: modelde burun boyu kısa.** n-sn FLAME ortalamasında 48,9 mm, Talha'da 46,3 mm. 3D norm 56-57 mm (İspanya), Türk erkek 56,9 mm (Uzun 2006). N-Prn de 38-42 mm, normda 48 mm. Yani **~%15-20 kısa**.
- Ölçek hatası (iris ±%5-6) bunu açıklamıyor. Büyük olasılıkla FLAME'deki `nasion` köşesi anatomik nasion'dan aşağıda (sırta doğru) ya da `subnasale` yukarıda. Efsun'a not aşağıda.
- Sunumda burun boyunu mutlak sayı olarak öne çıkarma; değişim (öncesi → sonrası farkı) güvenilir.

**Karar önerisi (kod değişmedi, Talha onayı bekliyor):**
- Alın-burun tipik bandı: Moshkelgosha kalsın (bizimle aynı nokta tanımı). Açıklamaya Türk normu eklensin: "Türk gençlerde K 133 ± 9°, E 124 ± 13° (Uzun & Ozdemir 2014, aynı g-n-prn tanımı)".
- Burun-dudak: değişmesin (BJORL tanımı farklı).
- Burun boyu: 3D norm (56-57 ± 3-4 mm) bant olarak eklenebilir. Ama model sistematik kısa ölçtüğü için herkes "kısa" görünür. Efsun nasion'u kontrol edene kadar **eklenmesin**.

## Bilinen hatalar / garip davranışlar
- "Kendi içine geçme" tam kontrol edilmiyor; ters üçgen sayısı yaklaşık gösterge.
- Ölçüm çizgileri açıkken `viewer.renderView` (pafta) görüntüsüne çizgiler de girer; pafta yazılırken karar verilecek.
- Mock modunda gösterilen kafa yalnız `shared/mock/mock_*`. Başka kafayla denemek için tarayıcı betiği dosya isteğini yönlendiriyor; kodda değişiklik yok.

## Başkalarından beklenenler / başkalarına söylenecekler

### Muharrem: `FLAME_masks.pkl` artık fiilen zorunlu (indirme betiği "isteğe bağlı" diyor)
- Talha'nın makinesinde güncel main ile gerçek hat (5 fotoğraf) çalıştı: `level: refined`, 31 sn. Ama `TEXTURE_FAILED` + `HAIR_FAILED`: `models/flame/FLAME_masks.pkl` yok.
- `texture/bake.py` `_flame_masks()` (yüz çekirdeği), `pipeline/hair.py`, `silpose.py`, `contour.py` bu dosyayı açıyor. Yokken doku düz renge düşüyor; uyarı metni nedeni söylemiyor ("Doku üretilemedi (FileNotFoundError)").
- Öneri: `scripts/download_models.ps1` maskeyi "[EKSIK] zorunlu" yazsın. İstersen `bake.py` maskesiz çekirdeği atlayıp eski harmanlamayla devam etsin (doku düşmesin). README'yi düzelttim.

### Efsun + Muharrem: WHENet yoksa etiketsiz yüklemede profil hizalaması sessizce kayboluyor
- Talha'nın makinesinde 5 fotoğraf **etiketsiz** (`inputs["photos"]`) verildi, WHENet modeli yokken: iki 90° profil `kind: "silhouette"` oldu (`yaw_deg: null`). Profil hizalaması ve `nose_profile_err_mm` yok. Sol profilin siluet pozu **−126°** bulundu (doğrusu ~−90°), yine de `used: true`. Uyarı yok.
- WHENet indirilince (`download_models.ps1`) sonuç etiketli koşuyla birebir aynı: profiller +91/−92°, profil 0,34/0,49 mm, burun 0,32 → 0,26 mm.
- Demo makinesinde model kurulu, sorun yok. Ama yeni bir makinede kurulumda fark edilmez. Öneri: WHENet yokken etiketsiz yüklemede uyarı (ör. `HEADPOSE_MISSING`), ya da siluet pozu ±90°'ye yakınsa profil hizalamasını yine denemek. README'yi "toplu yüklemede fiilen gerekli" diye düzelttim.

### Efsun: modelde burun boyu norma göre ~%15-20 kısa (nasion yeri?)
- `measurements` n-sn: FLAME ortalama kafa 48,9 mm, Talha 46,3 mm. N-Prn 38-42 mm.
- 3D norm (Menéndez López-Mateos 2019, İspanya, n=100): N-Sn 56-57 mm, N-Prn 48 mm. Türk erkek (Uzun 2006) n-sn 56,9 mm.
- İris ölçeği (±%5-6) bunu açıklamıyor. FLAME `nasion` köşesi anatomik nasion'un (alın-burun girintisinin en derin noktası) altında mı? Profil fotoğrafında nasion'u kontrol edebilir misin?
- Araçlar ve değişim ölçümleri etkilenmiyor; yalnız mutlak burun boyu ve alın-burun açısı (nasion tepe noktası) etkilenir.

### Efsun: "Eğrilik düzeltme" aracı gerçek burunda neredeyse etkisiz
Talha'nın fit'inde ölçüldü:
- **Asimetri:** burun bölgesinin ortalama asimetrisi %100'de yalnız 1,25 → 1,01 mm (−%19).
- **Matematik doğru:** tam ağırlıklı köşede asimetri 1,17 → 0 mm.
- **Sorun, ağırlık dağılımı:** bölgedeki 30 köşenin yalnız **1'inin** ağırlığı ≥ 0,9; 8'i 0,3-0,9 arasında; **21'i < 0,3**. Wendland düşüşü tek bir anchor'dan başladığı için yalnız bir nokta tam etkileniyor.
- **İstek:** `deviation_correction` için ağırlık burnun orta kısmında (kök → uç, kanatların iç kenarına kadar) **düz 1** olsun, yalnız maske kenarında 0'a insin (plato + kenarda yumuşak düşüş).
- **Kontrol:** jüri "eğrilik düzeltme %100" deneyince burun gözle görülür biçimde orta hatta gelmeli. Hedef: ortalama asimetri %100'de 0,2 mm'nin altında.
- **Orta hat:** Talha'nın fit'inde orta hat noktalarının X değeri −0,36…−0,57 mm. Burun bütünüyle hafifçe X=0 düzleminin dışında. Simetri düzleminin yüz noktalarından seçilmesi (ARCH §7.2 #11) bununla ilgili olabilir.

### Efsun: kanat oluğu (alar_crease) noktası çok önde olabilir
- Goode oranı gerçek kafada 0,44, FLAME ortalamasında 0,47-0,48. Estetik hedef 0,55-0,60.
- Uç çıkıklığı (kanat oluğundan uca, nasion-kanat oluğu doğrusuna dik) Talha'da 17,0 mm, FLAME'de 20,5 mm. Normal bir yetişkinde ~25-30 mm beklenir.
- Kanat oluğu noktası Talha'da subnasale'nin yalnız ~4-5 mm gerisinde.
- **İstek:** `alar_crease_l/r` kanadın yüze birleştiği oluğun **en geri** (en derin) noktası olmalı (alar-facial groove). Şu anki köşe kanadın üstünde olabilir.
- Bu nokta `alar_base_width` aracının anchor'ı da. Değişirse aracın bölgesi de kayar; testler yakalar.

### Efsun: glabella (kapandı)
- PR #25 ile düzeldi: glabella nasion'ın 12-25 mm üstünde; Talha'nın fit'inde 14,2 mm.
- Açı bant dışı kalıyor; bant/yöntem araştırması Talha'da (Sıradaki işler 1).

### Efsun: araç keskinliği (`npm run keskinlik`)
- Muharrem'in ölçümünün JS ikizi frontend'de: `cd frontend && npm run keskinlik`. Ağırlık değiştirdikten sonra çalıştır; gerçek fit'ler için `TEST_FITS_DIR=<klasör>` ver.
- **FLAME ortalama kafada hâlâ hedef dışı olanlar** (hedef ≤ 12°, >10° kenar ≤ 5):
  - nasal_length −5: 55,6°/29
  - tip_projection ±4: 37-44°
  - radix ±3: 40-42°
  - columella_show ±3: 31-36°
  - tip_rotation ±15: 27-28°
  - supratip_break: 15-25°
  - tip_width −3, alar_base_width −4: ~23°
- dorsal_hump artık iyi (13,5°/4). Muharrem'in notundaki ilke: "etki bölgesi en büyük yer değiştirmenin 4-5 katı, anatomik eksene hizalı şerit/rampa (top değil)".
- Testte yalnız patlama koruması var (65°); hedef testi yok, çünkü şu an araçların çoğu kırmızı olurdu. Düzelince sıkılaştırılır.

### Efsun: Talha'nın fit'inde burun inceltmesi uygulanmamış
- `report.json` → `level: "flame"`, `nose_refine_accepted: false`, `nose_profile_err_mm: null`. Fit, burun inceltme (#31) birleşmeden önce mi üretildi, yoksa inceltme reddedildi mi? Yeni sürümle yeniden üretilirse karnede "yalnız FLAME → bizim" satırı da görünür (sunum için güçlü kanıt).

### Muharrem'e: README donanım satırı ve `PIPELINE_MODE` (ÖNEMLİ)
- README "Donanım" tablosunda iki boşluk var.
  - GPU modelini doğrula: notlarda hem "RTX 5060" hem "RTX 5050" geçiyor.
  - İşlemci modelini ve işletim sistemini yaz.
  - Test üretiminden önce demo makinesinde ölçülen süreyi yaz (yüklemeden düzenlenebilir modele).
- **`PIPELINE_MODE` varsayılanı `mock` ve `backend/env.example` dosyasında bu satır yok.** Demo makinesinde unutulursa test üretiminde gerçek fotoğraf yerine örnek kafa döner (Kişi 1 çıkmamış sayılır → 0 puan riski).
  - `env.example`'a `PIPELINE_MODE=real` ekle (varsayılan mock'u değiştirmek de bir seçenek).
  - Demo makinesindeki `.env`'de olduğunu kontrol et.
  - README'de büyük uyarı olarak yazıldı.
- `env.example`'daki `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` satırları iskeletten kalma; projede kullanılmıyor, silinebilir.

### Efsun'a: MediaPipe→FLAME gömme dosyasının lisansı
- `mediapipe_landmark_embedding.npz` gerçek hatta kullanılıyor (`real.py` → `load_mp_embedding`), ama dosyada ya da FLAME sayfasında lisans yok.
- ARCH §18.1 kararı: "Hazır embedding ancak lisansı açıkça CC-BY ise kullanılır; değilse eşleme elle (§9 #5, burun için ~10 nokta)."
- README'de "⚠️ lisans belirsiz" diye işaretlendi; brief'in "ticari olmayanlar README'de işaretlenir" kuralı karşılanıyor.
- Ama ürün hakkı Pro Sicht'te olduğu için jüri sorarsa cevap hazır olmalı. Ya elle eşlemeye geç ya da sunumda "geliştirmede kullanıldı, ticari kullanım için kendi eşlememizle değiştirilecek" de.

### Muharrem'e istek: fotoğrafları Editor'e aktar (örtüşme modu)
- `Upload.jsx`: `onDone(done, elapsedS)` → `onDone(done, elapsedS, files)` (seçilen `files` state'i: slot → File).
- `App.jsx`: `setDone({ job, elapsedS, photos })` ve `<Editor ... photos={done.photos} />`.
- Bu kadar. Editor `photos` prop'unu zaten okuyor (`photoForSlot` ile SWAPPED düzeltmesi dahil). Aktarılmazsa örtüşme yine çalışır ama fotoğraf ekrandan elle seçilir.

### Muharrem'e not: dokuda "çift görüntü" (Talha'nın yeni dokulu kafası, 23:10)
- **Gözlem (Talha, paftada):** kaş, göz ve burun kenarları iki kez, hafif gölge gibi üst üste görünüyor.
- **Görüntüleyici değil:** Viewer'ın doku shader'ı ile three.js `MeshBasicMaterial` aynı kafada ön, sağ 45° ve sağ 90°'de piksel piksel aynı (en büyük fark 1/255). Model dosyası da tutarlı: dikiş köşeleri birebir aynı yerde, UV 0-1, doku dönüşümü yok. Kayma dokunun içinde.
- **Kök neden (`backend/texture/bake.py`):** her texel'de görünümlerin ağırlıklı ortalaması, `w = cos^3 × (ön ×1,5)`.
  - Yüz ortasında ön ~%60, iki 45° görünümün her biri ~%20.
  - 45° görünümlerin fit hatası 4,4-4,8 px (ön 2,8 px; report.json).
  - Sonuç: %20'lik iki kaymış kopya gözün ve kaşın üstüne biniyor → çift görüntü.
- **Öneri:**
  1. `COS_POW` 3 → 8-10 (her yerde tek görünüm baskın, geçiş yalnız eşit göründükleri dar şeritte).
  2. Yüz çekirdeğinde (gözler, kaşlar, burun, ağız; landmark maskesi) yalnız ön görünüm (45° ağırlığı 0).
  3. İstenirse geçiş şeridinde çok bantlı (Laplacian) harmanlama: dikiş gizlenir, hayalet olmaz.
- **Kök iyileştirme (Efsun):** 45° görünümlerin fit hatası (4,4-4,8 px) düşerse çift görüntü de azalır.
- **Ayrıca (GLB malzemesi):** `baseColorFactor = [0.4, 0.4, 0.4, 1]`. Viewer bu çarpanı kullanmıyor (unlit doku), ama jüri GLB'yi başka bir görüntüleyicide açarsa yüz %60 koyu görünür. Önceki "ten olduğundan koyu" gözleminin kaynağı da bu. **1,0 olmalı** (brief: dokulu GLB teslim edilecek).
- Talha bu değişikliği deneyemiyor (doku pişirme fotoğraf istiyor). Yeni dokuyla bir teslim kafası gelince Talha'nın bilgisayarında aynı karşılaştırma yapılır.
- **Ten koyu (K2 notun):** #32 ile dokulu model unlit (MeshBasic benzeri shader, NoToneMapping, sRGB doku). Işık artık dokuyu koyulaştırmıyor; yeni dokuyla bir göz atılsın.
- **Zip:** "Teslim paketini indir" zip'i doğrudan indiriyor (`kisiN_teslim.zip`); bağlantı yedek olarak duruyor. Demo makinesinde gerçek backend ile bir kez dene.
- **Perde "aşırı keskin":** #32 ile sürüklenebilir tutamaç geldi. Perde tanımı gereği keskin bir kesik (öncesi | sonrası); yumuşak geçiş istenirse söyle.
- **Kişi etiketi:** Yükleme ekranı `subject_label` göndermiyor, iş yanıtında da yok. Talha bu yüzden kişi seçimini Editor'e koydu (kisi1/2/3). Backend `export` uç noktası `changes.subject`'i zaten kullanıyor; ek iş gerekmiyor.
- `backend/fallback.py` (level 0) da alın-burun açısını pronasale ile hesaplıyor. Efsun'un `tools.py` değişikliğindeki gibi `rhinion` olmalı.
- **Doku:** Talha'nın son fit'i de dokusuz. Brief'e göre dokusuz (gri) model A kriterinde 0 puan alıyor. `bake_texture` (K2, 22:00) en kritik iş.

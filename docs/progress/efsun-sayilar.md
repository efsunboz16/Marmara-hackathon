# Sunum sayıları (AI hattı) — Efsun

Son ölçüm: 2026-12-05 22:40, main `2c85139` (FLAME 300 şekil bileşeni, araç yumuşatma, doku #55). Geliştirme seti: 4 kişi
(ekip), 5 fotoğraf (ön, sağ/sol 45°, sağ/sol 90°), telefonla. Hat CPU'da çalışır; doğruluk ölçümleri Efsun'un dizüstünde, süre iki makinede (aşağıda).
Ölçüm komutları en altta; slayta girecekse bu tablodan al, yuvarlama serbest.

## Tek cümlelik özet
5 telefon fotoğrafından yarım dakikanın altında (demo makinesinde ~22-25 sn) kişiye benzeyen 3B kafa; burun profili fotoğrafa **yarım milimetre** içinde
oturuyor ve bu, modelin hiç görmediği profil fotoğrafında ölçülüyor (ezber değil).

## 1. Doğruluk: saklı profil ablasyonu (asıl kanıt)
Modeli bir profille kur, **öteki profil fotoğrafında** (fit'e hiç girmedi) silüet farkını ölç. 4 kişi × 2 yön.

| Aşama | Tüm profil (alın → çene) | Burun penceresi (nasion → subnasale) |
|---|---|---|
| Yalnız 3 fotoğraf (FLAME fit) | 1,48 mm | 0,82 mm |
| + profil silüet hizalama | 0,87 mm | 0,51 mm |
| + burun inceltme | **0,83 mm** | **0,47 mm** |

- Burun penceresinde toplam **−%43**; burun inceltme 4/4 kişide iyileştirdi.
- Önceki ayar (100 şekil bileşeni) 0,93 / 0,53 mm idi; 300 bileşen bu akşam devreye girdi.
- Dürüst not: tek kişiden 2 yön, 4 kişi; küçük set. "Klinik doğruluk" değil, "fotoğrafa uyum".

## 1b. Çok açılı veri (jüri güncellemesi, 6 Aralık 01:00)
Talha, 10 açı (ön, sağ 20/45/90, sol 15/30/90, arka, üst, alt), etiketsiz verildi.
- Hat 10 fotoğrafın 10'unu doğru sınıflıyor: 7 yüz, 2 profil, 1 arka (siluet + WHENet); üst/alt yüz noktası var ama
  şekle girmiyor (PnP kamera).
- **Saklı görünüm testi (görev 9, `python -m pipeline.heldout_views`; `report.json` `heldout`):** her fotoğraf sırayla
  saklandı, kafa kalan 9 fotoğrafla kuruldu, saklı fotoğrafta ölçüldü. Ölçüler:
  - kafa silueti IoU'su: çene ve omuz çizgisinin üstü; boyun, omuz ve yaka modelde yok;
  - yüz noktası hatası.
  Kamera pozu yüz görünen fotoğrafta yüz noktalarından, öbürlerinde siluetten bulundu.

  | saklı | IoU | nokta (px) |
  |---|---|---|
  | ön | 0,947 | 2,78 |
  | sağ 20° | 0,894 | 3,19 |
  | sağ 45° | 0,885 | 4,73 |
  | sağ 90° | 0,919 | — |
  | sol 15° | 0,926 | 2,71 |
  | sol 30° | 0,917 | 4,08 |
  | sol 90° | 0,917 | — |
  | arka | 0,949 | — |
  | üst | 0,929 | 4,47 |
  | alt | 0,917 | 7,49 |
  | **ortalama** | **0,920** | **4,21** (köşegenin %0,22'si) |

  - Ek 5 fotoğrafta, 9 fotoğraflı kafa ile klasik 5 fotoğraflı kafa eşit: IoU 0,923 ↔ 0,926, nokta 4,1 ↔ 4,2 px.
  - Fotoğraf eklemek zarar vermiyor; şekilde ölçülebilir kazanç da yok (tek kişi). Kazanç: doku kapsaması (arka/üst) ve
    eksik/rastgele açıya dayanıklılık.
  - Eski ölçü (siluet pozu serbest, boyun dahil) yüz fotoğraflarında pozu 26°'ye kadar kaydırıp IoU'yu şişiriyordu;
    bu tablo onun yerine geçer.
- **Bütün kafa inceltme (görev 5), denendi, bayrak kapalı:**
  - Yöntem: saç kabuğundan sonra her köşeye normal yönünde düzgün kaydırma. Model hiçbir maskeden taşmamalı, maske
    konturu modelle örtülmeli. Burun, göz, dudak ve kulak sabit; ters üçgen 0.
  - Eğitim fotoğraflarında kafa IoU'su 0,907 → 0,925 arttı. Saklı fotoğrafta artmadı (sağ 45°, sağ 20°, ön, arka,
    sol 90°; düzgünlük ağırlığı 5):

    | saklı | kapalı | açık |
    |---|---|---|
    | sağ 45° | 0,885 | 0,892 |
    | sağ 20° | 0,894 | 0,891 |
    | ön | 0,947 | 0,934 |
    | arka | 0,949 | 0,943 |
    | sol 90° | 0,917 | 0,914 |

  - 20 kat güçlü düzgünlükle de sonuç aynı (ön 0,931, sağ 45° 0,893, arka 0,948).
  - Yani kaydırma fotoğrafa uyuyor ama genellemiyor; kalan fark maske gürültüsü ve kamera pozu hatası.
  - Karar: kod duruyor (`PIPELINE_HEADREFINE=1`), varsayılan kapalı. Burun inceltmedeki kural: saklı testte iyileşme
    yoksa bayrak kapalı.
- Siluet fit'i (görev 4), 4 kişi saklı profil: tüm profil 0,88 → 0,83 mm, burun penceresi 0,49 → 0,50 mm (eşit).
  Saklı arka görünüm IoU'su 0,945 → 0,955.

## 1c. Sağlamlık (görev 10, `python -m pipeline.robustness`, 6 Aralık 02:30)
Talha'nın 10 fotoğrafı, gerçek API yolu (yükleme → açı bulma → hat → gerekirse yedek hat). 31 senaryo: 11 sabit
(önsüz, yalnız arka + yan, iki yan, tek ön, ters çevrilmiş, 90° yatık, bulanık, karanlık, aynalanmış, yalnız yüzsüz,
hepsi) ve 20 rastgele alt küme (1-8 fotoğraf).
- **0 çökme, 0 asılı iş.** Bütün işler sonuçlandı.
- **Bulgular ve düzeltmeler:**
  - Rastgele 3 alt kümede yüz vardı ama iş 1 sn'de `NO_FACE` ile düşüyordu. Ör. arka + sağ 45° + sol 90°: tek yüz
    45° yuvasına atanıyor, ön kalmıyordu. Düzeltme `backend/views.py`'de, Muharrem'in incelemesinde (ayrı PR): en düz
    yüz öne taşınıyor; ikisi de onunla `refined`.
  - Ters çevrilmiş ön fotoğrafta yüz bulunmuyordu, fotoğraf yalnız siluet olarak kullanılıyordu. Düzeltildi: hat
    fotoğrafı 180°/90°/270° döndürüp yeniden dener (uyarı `PHOTO_ROTATED`).
- **Beklenen `NO_FACE`:** yalnız arka, yalnız iki profil, arka + iki profil. MediaPipe yüz noktası bulamıyor.
  Kullanıcıya "en az bir fotoğraf yüzü göstermeli" mesajı gidiyor.
- **Düşük level:** bulanık ve aynalanmış setlerde `flame` (burun inceltme kabul testinden geçmedi). Doğru davranış.
- Süre: 1 fotoğraf ~16-30 sn, 10 fotoğraf ~70-80 sn.

## 1d. Yeni çok açılı veri seti (görev 9, 10, 11; 6 Aralık 03:50, main `0d96792`)
3 kişi (Efsun, Muharrem, Ramazan), 26 telefon fotoğrafı: ön, 15-50° yanlar, 80-100° profiller, arkaya yakın
140°/150° ve arka. Fotoğraflar repo dışında (`Desktop/data/out/topluyeni_kisi`), dosya adındaki açı yalnız
değerlendirme için; hat açıyı kendisi buluyor.

**Saklı görünüm (görev 9).** Her fotoğraf sırayla dışarıda bırakılır; kafa kalanlarla kurulur, o fotoğrafla ölçülür.
26/26 iş `refined`.

| Kişi | Foto | Kafa siluet IoU ort. (en düşük) | Yüz noktası hatası ort. (px, yüz görünen fotoğraflar) |
|---|---|---|---|
| Efsun | 9 | 0,964 (0,943, sol 140°) | 3,45 |
| Muharrem | 9 | 0,947 (0,937, sağ 90°) | 2,92 |
| Ramazan | 8 | 0,956 (0,946, sağ 45°) | 3,44 |
| **3 kişi** | 26 | **0,955** | **3,27** |

- Talha'nın setinde (§1b) aynı ölçü 0,920'ydi.
- Arka ve arkaya yakın fotoğraflar da 0,94'ün üstünde: Muharrem arka 0,949, Efsun sol 140° 0,943, Ramazan sol 150° 0,962.
- **Ek açılar işe yarıyor mu?** 5 fotoğraflı kafayı (ön, iki 45°, iki profil) "biri hariç hepsi" kafasıyla, 5'in
  dışındaki 11 fotoğrafta karşılaştırdık:
  - 8'inde çok fotoğraflı kafa daha iyi (+0,001 ile +0,009; en büyüğü Efsun sol 140°: 0,934 → 0,943);
  - 2'sinde eşit;
  - 1'inde biraz kötü (Efsun sağ 15°: 0,961 → 0,955).
  - Yani ek açılar zarar vermiyor, en çok arka ve yan tarafı düzeltiyor.

**Sağlamlık (görev 10).** Gerçek API yolu, kişi başına sabit senaryolar + 10 rastgele alt küme (`--seed 1`).

| Kişi | Senaryo | `refined` | `flame` | beklenen `NO_FACE` | çökme |
|---|---|---|---|---|---|
| Efsun | 19 | 18 | 0 | 1 (yalnız sol 140°) | 0 |
| Muharrem | 21 | 15 | 2 | 4 (arka ve/veya profiller) | 0 |
| Ramazan | 19 | 19 | 0 | 0 | 0 |
| **Toplam** | **59** | **52** | **2** | **5** | **0** |

- **`NO_FACE`'lerin hepsi yüz görünmeyen setler:** yalnız arka; arka + profiller; yalnız 140°.
- **İki `flame` (burun inceltme kabul testinden geçmedi):**
  - **Ters çevrilmiş ön:** MediaPipe Muharrem'in baş aşağı yüzünü dik sanıp yanlış noktalar verdi (roll 0,8°). Bu
    yüzden 180° döndürme denemesi tetiklenmedi. Efsun ve Ramazan'da ters yüz bulunmadı, döndürme çalıştı, ikisi de
    `refined`. Telefon fotoğrafında EXIF yönü zaten düzeltildiği için demoda olası değil; bilinen sınır.
  - **Arka + ön + sağ 50°:** tek yan, burun profili zayıf. Model kuruldu, burun kaba seviyede kaldı.
- **Süre:** 1 fotoğraf ~16 sn, 8-9 fotoğraf 55-90 sn.

**Veri seti (görev 11).**
- 3 kişi × 8-9 fotoğraf ve 4 video (`VID_20261206_*`, görev 8 için).
- Hedef 4 kişi × 15+ fotoğraftı; Talha'nın 10 fotoğrafıyla birlikte 4 kişi × 8-10 fotoğrafa ulaşıldı.
- `etiketler.csv`'deki açılar hattın kendi tahmini, gerçek ölçüm değil. Bu yüzden poz doğruluğu için ayrıca kullanılmadı.

## 1e. Dikey açı, yatık baş, arka plan, EXIF (6 Aralık 10:00-10:50, main `a892102`)
Gerçek hat (dokusuz), 4 kişi. Ölçü: temiz kafayla fark, ölçek ve poz eşlendikten sonra (burun bölgesi ortalama mm).
Ek olarak temiz fotoğraflarda kafa siluet IoU'su. Hat deterministik: aynı set iki kez → fark 0,00 mm.
Deney betikleri repo dışında; yapay fotoğraflar EXIF'i (odak uzaklığı) koruyarak yazıldı.

**Dikey açı (Talha, 10 fotoğraf).** Hepsi `refined`, çökme yok.
| Set | Burun farkı (mm) | Ölçek | Not |
|---|---|---|---|
| standart 5 + üst + alt | 0,20 | 1,000 | eğik fotoğraf eklemek zarar vermiyor |
| önsüz (iki 45° + iki profil) | 0,97 | 1,08 | `NO_FRONT`, `SCALE_SUSPECT`; alın-burun −1° |
| üst fotoğraf ön yerine + yanlar | 1,13 | 1,05 | alın-burun −8° |
| alt fotoğraf ön yerine + yanlar | 2,96 | 1,07 | `SCALE_SUSPECT` |
| yalnız üst + iki 45° (profil yok) | 1,27 | 1,06 | alın-burun −11° |
| üst + alt + arka (profil yok) | 1,97 | 1,04 | alın-burun −26°: profilsiz burun profili güvenilmez |

**Yatık baş / telefon (roll).** Hepsi `refined`.
| Set | Burun farkı (mm) | Burun-dudak açısı |
|---|---|---|
| hepsi +7° | 0,52 | −2,5° |
| hepsi +15° | 0,88 | +2,7° |
| hepsi −15° | 0,55 | −8,3° |
| yalnız profiller +15° | 0,35 | +3,3° |
| yalnız yüzler +15° | 0,74 | −0,4° |

**EXIF yok** (aynı 5 fotoğraf, odak uzaklığı silinmiş; hat 26 mm varsayıyor, Talha'nın fotoğrafları 80 mm):
`flame` (burun inceltme reddedildi), burun farkı 1,52 mm, siluet IoU 0,926 → 0,913. Yatıklıktan daha büyük etki.

**Arka plan** (5 standart fotoğraf, kişi maskesiyle yeni arka plana yapıştırıldı). 16/16 `refined`, çökme yok,
temiz fotoğraflarda IoU değişimi ≤ 0,01. Kontrol: aynı yapıştırma fotoğrafın kendi duvar rengine (yöntemin payı).
| Arka plan | Burun farkı ort. (4 kişi, mm) | En büyük açı kayması (alın-burun / burun-dudak) |
|---|---|---|
| kontrol: kendi duvar rengi | 0,53 (0,36-0,65) | ≤3° / ≤9° |
| kalabalık (renkli eşya) | 1,29 (1,06-1,54) | +25° (Ramazan) / +33° (Muharrem) |
| ten renginde duvar | 1,12 (0,97-1,25) | +6° / +18° (Ramazan) |
| arkada ikinci kişi | 1,57 (0,95-2,09) | +10° / −17°; Ramazan'da `PROFILE_REJECTED` |

- Kalabalık arka plan burun profilini bozuyor: kişi maskesinin burun önündeki kenarı kayıyor, profil hizalaması onu izliyor.
  Model yine `refined`, kabul testleri geçiyor; yani testler bu kaymayı yakalamıyor.
- Sunumda: "düz duvar önünde çekim varsayılıyor; kalabalık arka planda burun profil açıları 25-30°'ye kadar kayabiliyor".
- Düzeltme yolu (dondurmadan sonra): profil maskesini yüz ayrıştırıcıdan (SegFormer, dokuda zaten var) almak.

## 2. Hız (CPU, ısınmış sunucu, API üzerinden 5 fotoğraf)
| Aşama | Demo makinesi (Muharrem, Ryzen 9 8940HX) | Geliştirme dizüstü (Efsun) |
|---|---|---|
| Kalite + yüz noktaları | — | ~1 sn |
| FLAME çok görünümlü fit | 2 sn | 2-4 sn |
| Profil silüet hizalama | 4,2 sn | 4-7 sn |
| Burun inceltme | 1,8 sn | 2-4 sn |
| Doku pişirme | 12,5-13 sn | 15-19 sn |
| **Toplam** | **21,7-22,2 sn** | 29-34 sn |

- Demo makinesi ölçümü README'den (Muharrem, 5 Aralık). Sonradan iki ekleme geldi: 300 şekil bileşeni (+~1 sn) ve
  doku çift görüntü düzeltmesi (#55, bende doku +~2 sn). Beklenen **~24-25 sn**; test üretiminden önce demo makinesinde
  yeniden ölç (Muharrem).
- Sunumda: **"yarım dakikanın altında"** de. Kronometre demoda ekranda; sayı değil, canlı süre konuşur.

## 3. Sağlamlık (her işte otomatik kabul testleri)
- Profil hizalama kabul: **8/8** profil; silüet örtüşmesi (IoU, burun bandı) **0,99**; profil hatası 0,36-0,57 mm.
- Burun inceltme kabul: **4/4** kişi; reddedilirse inceltmesiz kafa birebir geri gelir.
- 12 araç × uç değerler × 4 kişi: **0 ters üçgen** (yüzey katlanması yok).
- Araç = ölçülen: her araç kendi ölçüsünü değer kadar değiştiriyor (ör. "uç projeksiyonu +2 mm" → ölçülen +2,00 mm).
- 45° fotoğraflarda yüz noktası izdüşüm hatası 2,4-4,0 px (ön 2,0-2,7 px).

## 4. Ölçümler (4 kişi, model üzerinde)
- Goode oranı 0,54-0,59 (literatür ideali 0,55-0,60).
- Alın-burun açısı 137-144°, burun-dudak açısı 127-140°, burun uzunluğu 46-49 mm.
- Ölçek: iris çapı 11,7 mm varsayımı; belirsizlik ~%5 (rapor `scale_uncertainty_pct`).

## 5. Ne bilerek YOK (jüri sorarsa)
- Video kareleri ve DAViD normal haritası: plan vardı, takvim yetmedi; hat onlarsız tam çalışıyor.
- Ürün içinde LLM yok; yüz verisi makineden çıkmıyor (bulut yok).
- Doğruluk BT/3B tarayıcıyla değil, saklı fotoğrafla ölçüldü.

## Ölçüm komutları (backend klasöründe; çıktılar repo DIŞINA)
- Saklı profil: `python -m pipeline.heldout --data <foto> --out <repo dışı>`
- Geliştirme seti (süre, kabul, ölçüm): `python -m pipeline.devset --data <foto> --out <repo dışı>`
- Araç keskinliği / ters üçgen: `scripts\tool_sharpness.py <iş klasörü>`, `npm run keskinlik`

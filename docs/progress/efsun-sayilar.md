# Sunum sayıları (AI hattı) — Efsun

Son ölçüm: 2026-12-05 21:50, main + `feat/ai-fit300-foto` (FLAME 300 şekil bileşeni). Geliştirme seti: 4 kişi
(ekip), 5 fotoğraf (ön, sağ/sol 45°, sağ/sol 90°), telefonla. Hepsi CPU'da (demo makinesi, RTX 5050 dizüstü).
Ölçüm komutları en altta; slayta girecekse bu tablodan al, yuvarlama serbest.

## Tek cümlelik özet
5 telefon fotoğrafından ~30 sn'de kişiye benzeyen 3B kafa; burun profili fotoğrafa **yarım milimetre** içinde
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

## 2. Hız (CPU, ısınmış)
| Aşama | Süre |
|---|---|
| Kalite + yüz noktaları | ~1 sn |
| FLAME çok görünümlü fit | 2-4 sn |
| Profil silüet hizalama | 4-7 sn |
| Burun inceltme | 2-4 sn |
| Doku pişirme (Muharrem) | 15-18 sn |
| **Toplam (API, 5 fotoğraf)** | **32-34 sn** (dokusuz hat 10-12 sn) |

Not: hedef ~30 sn. Doku aşaması hızlanırsa (Muharrem'e not) 20 sn civarı. Sunumda "yaklaşık yarım dakika" de.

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

# Mimari önerisi: Muharrem (Claude ile)

Girdi: `00-brief.md`. Durum: öneri; takımın diğer önerileriyle `judge` agent'ı karşılaştıracak.

## Tek cümlelik fikir ve neden farklı
3 fotoğraftan MediaPipe noktalarıyla **FLAME 2023 Open** kafa şablonunu çok görünümlü oturtup burnu ayrıca kişiye göre inceltiyoruz, dokuyu fotoğrafların kendisinden UV'ye yansıtıyoruz ve **iris çapıyla gerçek mm ölçeği** kuruyoruz; burun araçları tarayıcıda anlık çalışıyor.
Farkı: (1) burun ortalama değil, ayrı bir burun inceltme aşaması var; (2) kaydırıcıdaki mm gerçek mm (iris kalibrasyonu + ekranda doğrulama); (3) her şey yerel ve hızlı → <1 dk hız bonusu hedefi ve Kişi 2-3 bonusları.

## Bileşen diyagramı
```mermaid
flowchart LR
  subgraph FE[Frontend: React + Three.js]
    U[Yükleme ekranı + anlık poz rehberi] --> V[3D görüntüleyici]
    V --> T[Burun araçları: köşe deformasyonu, anlık]
    T --> C[Karşılaştırma: yan yana + perde, 6 kamera]
    T --> X[Dışa aktarma: GLB + değişiklik JSON]
  end
  subgraph BE[Backend: FastAPI + PyTorch, RTX 5060]
    Q[1. MediaPipe: noktalar, poz/kalite kontrolü] --> F[2. FLAME çok görünümlü oturtma]
    F --> N[3. Burun inceltme]
    N --> S[4. İris ile mm ölçeği]
    S --> TX[5. Doku: UV izdüşüm + harmanlama]
    TX --> G[6. GLB + burun bölgesi meta verisi]
  end
  U -- 3 foto (+profil, video) --> Q
  G -- GLB + meta + süreler --> V
```

## Teknoloji seçimleri ve gerekçesi
| Katman | Seçim | Gerekçe | Lisans |
|---|---|---|---|
| Yüz noktaları | MediaPipe Face Landmarker (Python; tarayıcıda da) | 478 nokta + iris, hızlı, CPU'da bile ms | Apache 2.0 |
| Kafa şablonu | FLAME 2023 Open | Sabit topoloji → burun bölgeleri bir kez tanımlanır; resmi MediaPipe nokta eşlemesi (105 nokta) ve bölge maskeleri (burun) mevcut | CC-BY-4.0 (kayıt gerekli) |
| Oturtma | PyTorch, Adam, GPU | Diferansiyellenebilir render gerektirmeyen nokta/yansıtma kayıpları → Windows'ta derleme derdi yok (nvdiffrast/PyTorch3D yok) | BSD |
| Görünürlük + doku | Open3D raycasting, NumPy, OpenCV (inpaint) | Windows'ta hazır çalışır | MIT / Apache 2.0 |
| 3D görüntüleme | Three.js (GLTFLoader, GLTFExporter, OrbitControls) | Köşe deformasyonu JS'te anlık; GLB dışa aktarma hazır | MIT |
| API | FastAPI (mevcut iskelet) | Hazır, test edilmiş | MIT |
| 2. aşama (isteğe bağlı) | Pixel3DMM (piksel başına UV + normal) | Burun için binlerce eşleşme noktası; A3/A4 için | **CC-BY-NC** (beyan edilmeli) |
| Kullanılmayanlar | Skullptor (eğitilmiş model dağıtılmıyor, kalibre kamera ister), FLAME doku uzayı (NC), Gaussian splat yöntemleri (mesh/doku çıktısı vermez), Supabase ve bulut API'ler (fotoğraf kuralı) | | |

## Model / AI pipeline detayı
1. **Kontrol (F2):** her fotoğrafta yüz bulundu mu, poz açısı (yaw) hedefe yakın mı (0°, +45°, −45°; ±15° tolerans), bulanıklık (Laplacian varyansı), yüz kadraj oranı, gözlük/ışık uyarısı. Teknik olmayan Türkçe mesaj.
2. **FLAME oturtma:** ortak şekil β (100-300), görünüm başına poz + kamera (odak uzaklığı EXIF'ten ya da tahmin), küçük ifade. Kayıp: 105 MediaPipe noktasının yansıtma hatası (3 görünüm birlikte) + β ve ifade düzenlileştirme. Önce kaba (poz), sonra ince (şekil) aşama.
3. **Burun inceltme:** yalnız FLAME burun maskesindeki köşelere serbest kaydırma (offset). Kayıp: burun noktalarının (MediaPipe burun noktaları) çok görünümlü yansıtma hatası + ±45° (varsa ±90°) siluet uyumu + Laplacian düzgünlük + maske kenarında sıfıra inen ağırlık. Gerekirse yüz bölgesinde bir kez alt bölme (subdivision) ile çözünürlük artırma.
4. **Ölçek:** MediaPipe iris noktalarından iris çapı ≈ 11.7 mm kabulüyle model metrik ölçeğe getirilir (FLAME zaten metre biriminde; bu düzeltme kişisel ölçek hatasını giderir).
5. **Doku:** FLAME UV yerleşimi; her texel'in 3D noktası her kameraya yansıtılır, Open3D ile görünürlük, ağırlık = max(0, n·v)^k × kenar uzaklığı; fotoğraflar arası renk/pozlama eşitleme (çakışan bölgede ortalama renk eşleme), dikiş yumuşatma, boşlukları `cv2.inpaint` + ortalama ten rengi. Gözler ve kaşlar fotoğraftan gelir.
6. **Çıktı:** GLB (dokulu, düzenlenmemiş) + `meta.json` (ölçek, araç bölgeleri/ağırlıkları, landmark köşe indeksleri, süreler).

**Burun araçları (tarayıcıda):** her araç bir yer değiştirme alanı: `v' = v + w(v) · d · değer_mm`; `w` burun maskesinde anchor noktadan uzaklığa göre yumuşak (kosinüs) düşüş, maske kenarında 0. Anchor'lar FLAME köşe indeksleriyle sabit: nasion (kök), rhinion (sırt), pronasale (uç), subnasale, alar taban sol/sağ, kolumella. Uç kalkıklığı: uç bölgesinin subnasale'den geçen sol-sağ eksen etrafında döndürülmesi (derece). Genişlik araçları ±x yönünde ayna simetrik. Değerler aralıklarla sınırlı (clamp). Geri alma: değişiklik yığını; sıfırla: orijinal köşeler.

## Veri akışı
Tarayıcı fotoğrafları seçer → MediaPipe (tarayıcı) anlık poz rehberi gösterir → `POST /api/reconstruct` (multipart: on, sag45, sol45, isteğe bağlı sag90, sol90, video) → backend süreleri ölçerek 6 adımı çalıştırır → yanıt: `{model_id, glb_url, meta, timings, warnings}` → Three.js GLB'yi yükler, orijinal köşeleri saklar → kaydırıcılar köşeleri değiştirir → "öncesi" aynı geometrinin orijinal kopyasıdır → dışa aktarma: GLTFExporter ile düzenlenmemiş GLB + `changes.json`.
Veri yerelde kalır: fotoğraflar `data/` ve geçici klasörde, istek sonunda silinebilir; hiçbir bulut servisine gitmez.

## API taslağı (architect kesinleştirecek)
- `POST /api/check-photo` → `{ok, yaw, blur, warnings[]}`
- `POST /api/reconstruct` → `{model_id, glb_url, meta_url, timings:{total_s, adim_s...}, warnings[]}`
- `GET /api/models/{id}/model.glb`, `GET /api/models/{id}/meta.json`
- `DELETE /api/models/{id}` (verileri sil)

## B planı (Kişi 1 garantisi, ilk 3-4 saatte)
MediaPipe yüz ağı (468 köşe, hazır UV) + ön fotoğraftan doku → dokulu yüz modeli GLB. Kalitesi düşük ama "model çıktı" şartını ve tüm arayüz geliştirmesini (araçlar, karşılaştırma, dışa aktarma) FLAME hazır olmadan başlatır. Frontend ve araçlar mock GLB ile başlar.

## Demo senaryosu (jürinin göreceği 3 dk)
1. Kendi fotoğraflarımızla: 3 fotoğraf yüklenir, poz rehberi bir fotoğrafı uyarır, düzeltilir. Süre sayacı başlar.
2. <1 dk içinde dokulu kafa: 6 görünüm düğmesiyle döndürülür; profil siluet uyumu gösterilir.
3. Kemer aracı → kamera kendiliğinden profile döner; −2 mm; "ölçülen: 2,0 mm" göstergesi.
4. Uç kalkıklığı +10°, kanat tabanı −2 mm (alttan görünüm).
5. Karşılaştırma: yan yana + perde; ölçüm çizgileri (ideal aralık renkleri); fark haritası.
6. Dışa aktarma: GLB + JSON; pafta PDF.

## 4 kişilik iş bölümü
| Kişi | Görev | Bağımsız başlamak için |
|---|---|---|
| Efsun (AI) | FLAME oturtma, burun inceltme, ölçek; sonra Pixel3DMM | FLAME dosyaları + takımın kendi fotoğrafları |
| Backend | `check-photo`, doku çıkarma, GLB + meta üretimi, `reconstruct` akışı, süre ölçümü, B planı | B planındaki MediaPipe yüz ağı ile hemen |
| Frontend | Yükleme + poz rehberi, Three.js görüntüleyici, 6 kamera, karşılaştırma (yan yana + perde), mobil uyum | Herhangi bir örnek GLB (mock) |
| Entegrasyon + sunum | Burun araçlarının deformasyonu (anchor + ağırlık), geri al/sıfırla, dışa aktarma, ölçüm çizgileri, testler, ekran kaydı, sunum | FLAME topolojisinde nötr kafa GLB'si (mock) |

## Saatlik yol haritası (başlangıç 13:30)
| Zaman | Hedef |
|---|---|
| 0-1 sa | Kurulum: FLAME indirme, PyTorch GPU testi, mock GLB, API sözleşmesi |
| 1-4 sa | B planı uçtan uca; görüntüleyici + 6 kamera; ilk 2 araç |
| 4-10 sa | FLAME oturtma + doku; 6 temel araç; yan yana + perde |
| 10-14 sa | Burun inceltme, ölçek, entegrasyon; hız ölçümü |
| 14-17 sa (06:30'a kadar) | Video desteği, ölçüm çizgileri, fark haritası, pafta; varsa Pixel3DMM |
| 06:30-12:30 | Yeni özellik yok: sağlamlık testleri, hız, prova, sunum, ekran kaydı denemesi |

**Kesilecekler listesi (zaman yetmezse sırayla at):** Pixel3DMM → pafta → fark haritası → ek araçlar → video → ölçüm çizgileri. Asla kesilmeyecek: Kişi 1 akışı, 6 temel araç, yan yana + perde, dışa aktarma.

## En büyük riskler
1. **FLAME oturtma burnu ortalamaya çeker (A3/A4).** Önlem: ayrı burun inceltme aşaması; zaman kalırsa Pixel3DMM; sunumda "sadece FLAME" ve "bizim" profilini yan yana göster.
2. **Doku dikiş izi ve renk farkı (A2).** Önlem: renk eşitleme + görünürlük ağırlıklı harmanlama; erken ve sık takım fotoğraflarıyla test.
3. **Gizli sette çökme veya yavaşlık (0 puan riski).** Önlem: B planı her zaman hazır; uygunsuz fotoğrafta bile en iyi tahminle devam eden akış; her adımın süresi ekranda; farklı ışıkta takım fotoğraflarıyla sürekli test.

## Nasıl ölçeceğiz
- Hız: her adımın süresi (backend `timings`), hedef toplam <60 sn RTX 5060'ta.
- Ölçek doğruluğu: kaydırıcı değeri ile anchor köşesinin gerçek yer değişimi (mm) eşit mi (test).
- Benzerlik (gözle, takım fotoğraflarıyla): ±45° ve profil fotoğrafına model siluetinin bindirilmesi; landmark yansıtma hatası (piksel).
- Araç kalitesi: aralık uçlarında mesh'te kendini kesme/ters dönmüş yüz kontrolü.

## Doğrulanması gerekenler (henüz test edilmedi)
- FLAME 2023 Open paketinde UV koordinatlarının ve MediaPipe embedding'in bulunduğu.
- RTX 5060'ta PyTorch CUDA çalışması (CUDA 12.8+ gerekli olabilir).
- Pixel3DMM'nin 3 görüntüde süresi ve VRAM kullanımı.
- Ölçüm çizgileri için ideal açı aralıklarının kaynakla doğrulanması.

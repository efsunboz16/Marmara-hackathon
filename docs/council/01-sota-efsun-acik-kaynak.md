# Açık Kaynak Projeler — Neyi Alabiliriz (Efsun)

> Amaç: mimari hazır; bu belge her aşamaya takılabilecek açık kaynak parçaları, lisanslarını ve kişi bazında "alınacaklar" listesini verir.
> Canlı sürüm (görsel şemalı): https://claude.ai/artifact/Q6nJQCaAvU4DzDJH3DS6eM
> İlgili: [`03-arch-efsun.md`](03-arch-efsun.md) (aşama numaraları bu öneriyle aynı), [`01-sota-efsun-komsu-alanlar.md`](01-sota-efsun-komsu-alanlar.md). Nihai karar [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md)'dedir; bu belge yalnız "hangi açık kaynak parçayı nereden alırız" listesidir, mimariyi değiştirmez.

## Özet

3 fotoğraftan dokulu FLAME + burun araçları yapan hazır bir proje yok; ama hattımızın her aşamasına takılabilecek olgun açık kaynak parçalar var. En çok işe yarayacak dördü:

1. **flame-head-tracker (MIT):** MediaPipe ile FLAME oturtma, FOV optimizasyonu ve doku kaydı zaten yazılmış; nokta eşlemesini ve oturtma döngüsünü buradan alıp kapalı formlu çözümümüze uyarlamak ilk saatleri kazandırır.
2. **libigl (MPL2 çekirdek):** burun araçlarının biharmonik alanları ve GP'nin jeodezik çekirdeği için hazır, Windows'ta pip ile kuruluyor.
3. **face-parsing.PyTorch (MIT) + photometric_optimization (MIT):** burun maskesi ve FLAME'in UV açılımı — doku hattının iki eksik parçası.
4. **MediaPipe kanonik yüz modeli + Codrops rehberi:** B planı (FLAME olmadan dokulu yüz) ve arayüz ekibinin başlangıç kodu.

Önceki rinoplasti araçları (RhinOnBlender, imec NOSE) kod değil ama sunum için değerli: onlar 26–40 fotoğraf ya da "ortalama Kafkas burnu" ile çalışıyor; biz 3 fotoğraf, kişiye özgü burun ve Türk normlarıyla. Ticari olmayan lisanslı repolar (DECA, MICA, VHAP, Pixel3DMM) yalnız okuma ya da isteğe bağlı ikinci aşama için.

## Aşama → repo eşlemesi

Mimarinin her aşamasının ticari kullanıma uygun bir açık kaynak karşılığı var; ticari olmayanlar (NC) yalnız referans ya da isteğe bağlı.

```mermaid
flowchart LR
  S0["0 · Kalite kapısı"] --> R0["MediaPipe tasks-vision (Apache 2.0)<br/>poz, iris, blendshape tarayıcıda"]
  S1["1 · Ön işleme"] --> R1["face-parsing.PyTorch (MIT) · MoGe-2 (MIT)<br/>burun/ten/saç/gözlük maskesi, normal"]
  S3["3 · Hızlı FLAME"] --> R3["flame-head-tracker (MIT) · flame_model<br/>nokta eşlemesi, FOV; RealDenseFace Gauss-Newton fikri"]
  S4["4 · Burun inceltme"] --> R4["libigl (MPL2 çekirdek)<br/>jeodezik çekirdek, Laplacian; Pixel3DMM isteğe bağlı (NC)"]
  S5["5 · Doku"] --> R5["photometric_optimization UV (MIT) · Open3D (MIT)<br/>SH ışık için video-head-tracker referans"]
  S6["6 · Araçlar + GLB"] --> R6["libigl biharmonik · trimesh (MIT)<br/>birim alanlar → morph target"]
  S8["8 · Görüntüleyici"] --> R8["three.js GLTFLoader/Exporter (MIT) · Spark (MIT)"]
  SB["B planı"] -.-> RB["MediaPipe canonical_face_model.obj + Codrops rehberi<br/>FLAME olmadan dokulu yüz GLB"]
```

En çok zaman kazandıracak iki satır aşama 3 (flame-head-tracker) ve aşama 4–6 (libigl); ikisi de ilk saatlerde kurulup denenmeli.

## FLAME oturtma ve izleme repoları

Sahnede tam bizim işimizi (3 foto → dokulu FLAME → burun araçları) yapan bir repo yok; ama oturtma, doku ve ışık için olgun parçalar var. En değerlisi MIT lisanslı flame-head-tracker: MediaPipe ile FLAME oturtmayı zaten yapıyor.

| Repo | Ne yapıyor | Lisans | Bizim için alınacak parça |
| --- | --- | --- | --- |
| [flame-head-tracker](https://github.com/PeizhiYan/flame-head-tracker) (PeizhiYan) | MediaPipe ile tek görüntü ve video FLAME oturtma; nokta modunda 4090'da ~0,9 sn/kare, fotometrik modda ~1,9 sn/kare; kamera FOV optimize edilebilir; fotometrik modda `texture.png` kaydeder. Eski v3.1 sürümünde çok-görüşlü mod da listeleniyordu | MIT (bağımlılıkların lisansı ayrı) | **MediaPipe → FLAME nokta eşlemesi ve oturtma döngüsü**, FOV optimizasyonu; v3.1'in çok-görüşlü kodu incelenmeli. DECA/MICA bağımlılıkları (ticari değil) kullanılmamalı |
| [photometric_optimization](https://github.com/HavenFeng/photometric_optimization) (HavenFeng) | FLAME'i görüntülere doku ve ışıkla birlikte oturtan analiz-sentez çerçevesi | MIT | FLAME'in UV açılımı `head_template_mesh.obj` (diğer izleyiciler bu dosyayı buradan kopyalıyor); SH ışık modeli kodu |
| [video-head-tracker](https://github.com/philgras/video-head-tracker) (philgras) | Face2Face'ten esinli; videodan FLAME şekil ve doku parametreleri, SH ışık ve kamera iç parametreleri; girdi yalnız RGB video + yüz ve iris noktaları | Kontrol edilmeli | **SH ışık + kamera iç parametresi ortak tahmini** → ışık ayırma ve odak çözümü için referans |
| [metrical-tracker](https://github.com/Zielon/metrical-tracker) (Zielon) | FLAME mesh'i, doku katsayıları ve iğne deliği kamera iç/dış parametrelerini döner; MICA tahmini ister | MICA ticari değil | Yalnız kod okuma (metrik kamera kurulumu) |
| [Pixel3DMM](https://github.com/SimonGiebenhain/pixel3dmm) | Tek, çok görüntü ve video FLAME oturtma; normal + UV ipucu | CC BY-NC 4.0 | İsteğe bağlı ikinci aşama; "ayrı çekilmiş çok görüntü" modu senaryomuza uyuyor |
| [VHAP](https://github.com/ShenhanQian/VHAP) | Çok-görüşlü fotometrik FLAME izleme; FLAME üzerinde ek köşe maskeleri ve maskeleri gösteren `flame_editor.py` | CC-BY-NC-SA 4.0 | **Maske fikri ve editörü**: burun alt bölgelerini tanımlarken görsel kontrol referansı |
| [flame_model](https://pypi.org/project/flame-model/) (FLAME_PyTorch) | FLAME'in PyTorch katmanı, `pip install flame_model` | FLAME lisansına bağlı | Hazır FLAME katmanı (2023 Open dosyasıyla) |

**Yöntem doğrulaması:** 2026 tarihli RealDenseFace, FLAME oturtmayı yoğun öncellere karşı doğrusal olmayan en küçük kareler problemi olarak çözüyor ve Adam yerine Gauss-Newton kullanıyor, çünkü Adam yüzlerce iterasyon istiyor ([arXiv 2608.09238](https://arxiv.org/pdf/2608.09238)). Bu, kapalı formlu / Gauss-Newton oturtma kararımızı doğrudan destekliyor.

## Doku, deformasyon ve görüntüleme kütüphaneleri

Burun araçlarının matematiksel çekirdeği (harmonik/biharmonik ağırlıklar, ARAP, jeodezik mesafe) hazır ve Windows'ta pip ile kuruluyor: libigl. Bu, araçları sıfırdan yazmak yerine bir öğleden sonralık işe indirir.

| Kütüphane / varlık | Bize ne verir | Lisans | Not |
| --- | --- | --- | --- |
| [libigl Python](https://github.com/libigl/libigl-python-bindings) | Kotanjant Laplacian, harmonik/biharmonik ağırlıklar, ARAP, jeodezik mesafe; NumPy/SciPy uyumlu, `pip install libigl` | Çekirdek `igl` MPL2; `igl.copyleft` GPL | Yalnız çekirdek modülü kullan, copyleft'e dokunma. Araç alanları + GP jeodezik çekirdek buradan |
| [face-parsing.PyTorch](https://github.com/zllrunning/face-parsing.PyTorch) | 19 sınıflı yüz parse (burun, ten, saç, gözlük), hazır `79999_iter.pth` ağırlığı | MIT (veri CelebAMask-HQ) | Hazır paket: [`pip install face_parsing`](https://pypi.org/project/face-parsing) |
| MediaPipe `canonical_face_model.obj` | 468 köşeli yüz ağı + UV + üçgen topolojisi ([MediaPipe belgesi](https://github.com/google-ai-edge/mediapipe/blob/master/docs/solutions/face_mesh.md)) | Apache 2.0 | **B planı:** FLAME hazır olmadan dokulu yüz GLB. [Codrops rehberi (Eylül 2026)](https://tympanus.net/codrops/2026/09/06/building-a-real-time-3d-face-mask-with-mediapipe-threlte-and-three-js/) UV sırasını 468 köşeye göre yeniden dizme tuzağını anlatıyor |
| Open3D | Raycast ile görünürlük, mesh işlemleri | MIT | Muharrem'in önerisinde de var; Windows'ta hazır |
| trimesh, xatlas | GLB okuma/yazma, gerekirse kendi UV açılımı | MIT | FLAME UV dosyasının lisansı sorun çıkarırsa xatlas |
| three.js `GLTFLoader` / `GLTFExporter`, morph target | Tarayıcıda yükleme, düzenleme, dışa aktarma | MIT | Araçlar morph target olarak GLB'de taşınır |
| [Spark](https://github.com/sparkjsdev/spark) + [gsplat](https://github.com/nerfstudio-project/gsplat) | Gaussian katmanı (isteğe bağlı) | MIT / Apache 2.0 | Son sırada |
| PyTorch3D | Diferansiyellenebilir render | BSD | Windows'ta derleme zor; çekirdek hat buna bağlı değil |

## Rinoplasti ve yüz düzenleme projeleri

Daha önce yapılmış açık rinoplasti araçları iki ders veriyor: akış fotogrametriye dayanıyorsa onlarca fotoğraf gerekiyor; parametreli bir burun morfolojisi ise istatistiksel bir burun veritabanından kuruluyor. Biz 3 fotoğraf ve otomatik akışla birinciyi, veriden öğrenilmiş araçlarla ikinciyi daha ileri taşıyoruz.

| Proje | Ne yapmış | Bizim için ders |
| --- | --- | --- |
| **RhinOnBlender** (Blender eklentisi) | Telefonla fotogrametri + sanal rinoplasti planlaması; planlama ile ameliyat sonucu arasında güçlü korelasyon, 3D basılmış kılavuz ([3DBODY.TECH 2018](https://proc.3dbody.tech/papers/2018/18069dornalles.pdf)); grafik bilgisi olmayan cerrahlar için süreci otomatikleştirmiş ([ASJ 2021](https://pubmed.ncbi.nlm.nih.gov/33581695/)) | Hekimin kullandığı ölçüm ve planlama adımları için UX referansı. Lisansı kontrol edilmeli; kod değil, iş akışı referansı |
| **OrtogOnBlender** (fotogrametri) | OpenMVG + OpenMVS ile Blender içinde fotogrametri ([80.lv](https://80.lv/articles/photogrammetry-inside-blender)); akıllı telefonla çekilen 40 fotoğrafla ortalama hata 0,67 mm, ticari 3DZephyr ile eşit ([SciELO](https://scielo.br/j/babt/a/MwfkJ8sVJHgRdgjTJDcZDcm/?ilang=es)) | Telefon fotoğrafıyla mm doğruluğu mümkün, ama 26–40 fotoğraf ister. 3 fotoğraf + şablon önseli yaklaşımımızın gerekçesi; videodan 8–12 kare almak bu farka kısmen köprü kurar |
| **imec NOSE** (2014–15) | "Ortalama Kafkas burnu"nu temel alan, birkaç yüz yüzlük bir veritabanından hesaplanmış, kolay parametrelerle 3D burun morfolojisi aracı ([imec](https://www.imec-int.com/en/what-we-offer/research-portfolio/nose)) | Veriden öğrenilmiş araç fikrimizi doğruluyor; biz bunu FLAME'in binlerce kafalık uzayı ve Türk nüfus normlarıyla yapıyoruz |
| UCI kıkırdak düzenleme yazılımı | Burnun kompozit 3D modelinde kıkırdak yapısını grafik arayüzle değiştirme ([UC Tech Transfer](https://techtransfer.universityofcalifornia.edu/NCD/23971.html)) | "Cerrahın diliyle" araç fikrinin akademik örneği; lisanslı teknoloji, kod yok |
| MediaPipe + three.js yüz maskesi rehberi | Canlı videoda MediaPipe noktalarından dokulu yüz ağı ([Codrops](https://tympanus.net/codrops/2026/09/06/building-a-real-time-3d-face-mask-with-mediapipe-threlte-and-three-js/)) | B planı ve arayüz ekibi için hazır başlangıç kodu |

## Alınacaklar listesi

Şartname "hazır şablon ve kütüphane kullanılabilir; çekirdek akışın yarışma süresince yazılmış olması gerekir" diyor. Bu yüzden kütüphaneler ve varlık dosyaları doğrudan kullanılır; başka bir projenin uçtan uca hattı kopyalanmaz, yalnız fonksiyon düzeyinde alınır ve README'de kaynak gösterilir.

**Efsun (AI)**

- [ ] flame-head-tracker: MediaPipe → FLAME nokta eşlemesinin nasıl kurulduğunu ve FOV optimizasyonunu oku; v3.1 etiketindeki çok-görüşlü kodu incele (MIT, kaynak göster).
- [ ] libigl: `cotmatrix`, `massmatrix`, `harmonic` / biharmonik çözüm ve jeodezik mesafe ile araç alanları ve GP çekirdeği (yalnız MPL2 çekirdek modül).
- [ ] video-head-tracker: SH ışık + kamera iç parametresi ortak tahmininin kayıp tanımlarını referans al (lisansı önce kontrol et).
- [ ] RealDenseFace'in Gauss-Newton tasarımını kapalı formlu oturtmamız için oku.

**Backend**

- [ ] `pip install face_parsing` + `79999_iter.pth` ile burun/ten/saç/gözlük maskesi.
- [ ] photometric_optimization'daki `head_template_mesh.obj` UV açılımı (FLAME 2023 Open ile uyumunu ve lisansını kontrol et; sorun varsa xatlas).
- [ ] Open3D raycast ile görünürlük; trimesh ile GLB yazma.

**Frontend**

- [ ] Codrops MediaPipe + three.js rehberi: `canonical_face_model.obj` UV'lerini 468 köşeye göre dizme → B planı dokulu yüz ve tarayıcıda kalite kapısı.
- [ ] three.js morph target + `GLTFExporter` ile dışa aktarma; Spark yalnız Gaussian katmanı yapılırsa.

**Entegrasyon + sunum**

- [ ] RhinOnBlender ve imec NOSE'u sunumda "önceki çalışmalar ve bizim farkımız" slaytı için kullan: onlar 26–40 fotoğraf ya da ortalama Kafkas burnu, biz 3 fotoğraf + kişiye özgü burun + Türk normları.
- [ ] README'ye "kullanılan açık kaynak parçalar" tablosu: repo, lisans, hangi fonksiyon.

**Kullanılmayacaklar:** DECA, MICA, Pixel3DMM ağırlıkları (ticari değil; Pixel3DMM yalnız isteğe bağlı ikinci aşama), VHAP kodu (CC-BY-NC-SA), libigl `copyleft` modülü (GPL).

## Kaynaklar

- FLAME oturtma: [flame-head-tracker](https://github.com/PeizhiYan/flame-head-tracker) · [photometric_optimization](https://github.com/HavenFeng/photometric_optimization) · [video-head-tracker](https://github.com/philgras/video-head-tracker) · [metrical-tracker](https://github.com/Zielon/metrical-tracker) · [Pixel3DMM](https://github.com/SimonGiebenhain/pixel3dmm) · [VHAP](https://github.com/ShenhanQian/VHAP) · [flame_model (PyPI)](https://pypi.org/project/flame-model/) · [RealDenseFace](https://arxiv.org/pdf/2608.09238)
- Kütüphaneler: [libigl Python](https://github.com/libigl/libigl-python-bindings) · [face-parsing.PyTorch](https://github.com/zllrunning/face-parsing.PyTorch) · [face_parsing (PyPI)](https://pypi.org/project/face-parsing) · [MediaPipe face mesh belgesi](https://github.com/google-ai-edge/mediapipe/blob/master/docs/solutions/face_mesh.md) · [Spark](https://github.com/sparkjsdev/spark) · [gsplat](https://github.com/nerfstudio-project/gsplat)
- Rinoplasti projeleri: [RhinOnBlender (3DBODY.TECH)](https://proc.3dbody.tech/papers/2018/18069dornalles.pdf) · [RhinOnBlender (ASJ 2021)](https://pubmed.ncbi.nlm.nih.gov/33581695/) · [OrtogOnBlender doğruluk](https://scielo.br/j/babt/a/MwfkJ8sVJHgRdgjTJDcZDcm/?ilang=es) · [OrtogOnBlender fotogrametri](https://80.lv/articles/photogrammetry-inside-blender) · [imec NOSE](https://www.imec-int.com/en/what-we-offer/research-portfolio/nose) · [UCI kıkırdak yazılımı](https://techtransfer.universityofcalifornia.edu/NCD/23971.html)
- Rehber: [Codrops MediaPipe + three.js yüz maskesi](https://tympanus.net/codrops/2026/09/06/building-a-real-time-3d-face-mask-with-mediapipe-threlte-and-three-js/)

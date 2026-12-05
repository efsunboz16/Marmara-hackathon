# Muharrem ilerleme notu

## Son güncelleme
2026-12-05 (level 0)

## Biten işler
- K0: demo makinesinde (RTX 5060 Laptop) `pip install -r requirements.txt` + GPU testleri: torch cu130, onnxruntime-gpu `CUDAExecutionProvider`, MediaPipe Face Landmarker, trimesh GLB geri okuma (PR #9).
- **Level 0 hattı** (`backend/fallback.py`, branch `feat/backend-level0`):
  - Ön fotoğraf → MediaPipe 478 nokta → kanonik yüz modeline benzerlik hizalaması → iris (11.7 mm) ölçeği → ön foto izdüşüm dokusu (JPEG) → `model.glb` + `meta.json` (§12.5, 12 araç) + `report.json`.
  - Göz/ağız boşlukları kapatılıyor; ayna eşlemesi kanonik modelden.
  - Sentetik noktalarla ~40 ms (MediaPipe tespiti hariç).
  - Talha'nın `applyTools` / `measureProbe` / `measurements` fonksiyonları level 0 meta'sıyla denendi: 12 aracın hepsi uç değerlerde NaN'sız, ölçülen değişim kaydırıcı değeriyle birebir.
- `jobs.py`: ana hat hata verirse level 0 çalışıyor (uyarı `PIPELINE_FALLBACK`); level 0 da yüz bulamazsa iş `NO_FACE` ile bitiyor.
- `jobs.py`: yayından önce `verify_output`: GLB geri okunuyor, köşe sayısı `glb_to_topo` ile, `glb_to_topo` `n_vertices` ile tutarlı mı, araç var mı. Tutmazsa level 0'a düşer.
- `/health` `models_loaded`: level 0 model dosyaları var mı.
- `download_models.ps1`: `canonical_face_model.obj` indiriyor; FLAME masks/embedding artık isteğe bağlı (uyarı, çıkış 0).
- pytest: 15 test (8 yeni, gerçek yüz yok).

## Yarım kalan iş
- Level 0'ın gerçek fotoğrafla denenmesi: takım üyesinin kendi fotoğrafları `backend/data/` altına (git dışı) konunca `python fallback.py --front ... --out ...`.

## Sıradaki 3 iş
1. Gerçek fotoğrafla level 0 + Ramazan'ın görüntüleyicisinde kontrol (K1).
2. `check-photo`: MediaPipe yaw/pitch/roll, yuva tespiti, blur, yüz oranı (§8.4).
3. DAViD ONNX gerçek çıkarım testi; MediaPipe ±45/±90 tespit oranı.

## Bilinen hatalar / garip davranışlar
- MediaPipe ilk yüklemede stderr'e `Failed to register engine: ALREADY_EXISTS` yazıyor; zararsız.
- Level 0 yalnız yüz maskesi: kulak, saç, kafa arkası yok; yanlar ön fotoğraftan gerildiği için 45°'de doku uzar.

## Başkalarından beklenenler / başkalarına söylenecekler
- **Herkes:** `git pull` sonrası `backend` klasöründe `powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1` (yeni dosya: `models/mediapipe/canonical_face_model.obj`).
- **Ramazan:** level 0'da `level: "fallback"`, uyarı kodları `PIPELINE_FALLBACK`, `FALLBACK_LEVEL0`, `SCALE_UNCERTAIN` (warning). Yeni aşama adı `fallback` (timings'te `fallback_s`, `fallback_detect_s`, `fallback_build_s`). İş `NO_FACE` hatasıyla bitebilir (`error.field = "front"`). `meta.camera.target/distance_mm` mesh'e göre hesaplanıyor; `input_cameras` boş.
- **Talha:** README lisans tablosuna: MediaPipe `face_landmarker.task` ve `canonical_face_model.obj` (Apache-2.0, google-ai-edge/mediapipe).
- **Efsun:** level 0 meta'sı `topology.name = "mediapipe_face_468"`, `frame.aligned_to = "mediapipe_canonical"` (Frankfort değil). `fallback.make_tools` MediaPipe indeksleriyle aynı 12 aracı üretiyor; senin `tools.py` şemanla ayrışırsa söyle.

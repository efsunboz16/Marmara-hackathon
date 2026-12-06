# Model dosyalarini backend/models/ altina indirir ve eksikleri raporlar.
# Kullanim (backend klasorunde): powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1
# backend/models/ git disidir (.gitignore). Kaynaklar: docs/ARCHITECTURE.md 13.1, 18 ve 19.
# Cikis kodu 1 yalniz zorunlu dosya eksikse.
$ErrorActionPreference = "Stop"
$models = Join-Path (Split-Path $PSScriptRoot -Parent) "models"

function Get-Model($rel, $url) {
    $file = Join-Path $models $rel
    New-Item -ItemType Directory -Force (Split-Path $file -Parent) | Out-Null
    if (Test-Path $file) { Write-Output "[var]    $rel"; return }
    Invoke-WebRequest -Uri $url -OutFile $file -UseBasicParsing
    Write-Output "[indi]   $rel"
}

# 1) MediaPipe (Apache-2.0, Google'in resmi depolari). Level 0 icin zorunlu.
Get-Model "mediapipe/face_landmarker.task" "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"
Get-Model "mediapipe/canonical_face_model.obj" "https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/modules/face_geometry/data/canonical_face_model.obj"
# Profil siluet hizalama (pipeline/profile.py) kisi maskesi; yoksa profil asamasi PROFILE_FAILED ile atlanir.
Get-Model "mediapipe/selfie_segmenter.tflite" "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"
# Yuzu gorunmeyen fotograflarda (arka, ust) bas pozu onseli (pipeline/headpose.py, ai-edge-litert ile calisir).
# NXP'nin resmi Hugging Face deposu; model BSD-3-Clause, int8 donusum MIT (README lisans tablosu).
# Yoksa hat dusmez, yuzsuz fotograflarin acisi onselsiz aranir.
Get-Model "whenet/whenet.tflite" "https://huggingface.co/nxp/whenet-imx/resolve/main/assets/quantized_tflite_model/whenet.tflite"
# Dokuda kulak piksellerini ayirmak icin yuz ayristirici (texture/bake.py, onnxruntime; ~340 MB).
# jonathandinu/face-parsing (SegFormer-B5, CelebAMask-HQ): TICARI OLMAYAN arastirma/egitim lisansi, README'de isaretlenir.
# Yoksa hat dusmez, kulak cevresi eski bant dolgusuyla doldurulur.
Get-Model "face_parsing/model.onnx" "https://huggingface.co/jonathandinu/face-parsing/resolve/main/onnx/model.onnx"

# 2) FLAME 2023 Open (CC-BY-4.0): kayit gerektirir, otomatik indirilmez.
#    https://flame.is.tue.mpg.de -> Downloads -> FLAME 2023 Open, FLAME Vertex Masks, Mediapipe landmark embedding
$flameDir = Join-Path $models "flame"
$exit = 0
if (Test-Path (Join-Path $flameDir "flame2023_Open.pkl")) { Write-Output "[var]    flame/flame2023_Open.pkl" }
else { Write-Output "[EKSIK]  flame/flame2023_Open.pkl (zorunlu)"; $exit = 1 }
foreach ($f in @("FLAME_masks.pkl", "mediapipe_landmark_embedding.npz")) {
    if (Test-Path (Join-Path $flameDir $f)) { Write-Output "[var]    flame/$f" }
    else { Write-Output "[uyari]  flame/$f yok (istege bagli; lisans metni yok, ARCHITECTURE 19.1)" }
}

Write-Output ""
if ($exit -ne 0) {
    Write-Output "FLAME eksik. flame.is.tue.mpg.de'de kayit olup zip'leri indirin,"
    Write-Output "icindekileri su klasore koyun: $flameDir"
    Write-Output "Hugging Face vb. resmi olmayan kopyalari kullanmayin. (Level 0 FLAME'siz calisir.)"
    exit 1
}
Write-Output "Tum zorunlu modeller hazir."

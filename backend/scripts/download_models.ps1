# Model dosyalarini backend/models/ altina indirir ve eksikleri raporlar.
# Kullanim (backend klasorunde): powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1
# backend/models/ git disidir (.gitignore). Kaynaklar: docs/ARCHITECTURE.md 13.1 ve 18.
$ErrorActionPreference = "Stop"
$models = Join-Path (Split-Path $PSScriptRoot -Parent) "models"

# 1) MediaPipe Face Landmarker (Apache-2.0, Google'in resmi deposu)
$mpDir = Join-Path $models "mediapipe"
$mpFile = Join-Path $mpDir "face_landmarker.task"
New-Item -ItemType Directory -Force $mpDir | Out-Null
if (Test-Path $mpFile) {
    Write-Output "[var]    mediapipe/face_landmarker.task"
} else {
    $url = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"
    Invoke-WebRequest -Uri $url -OutFile $mpFile -UseBasicParsing
    Write-Output "[indi]   mediapipe/face_landmarker.task"
}

# 2) FLAME 2023 Open (CC-BY-4.0): kayit gerektirir, otomatik indirilmez.
#    https://flame.is.tue.mpg.de -> Downloads -> FLAME 2023 Open, FLAME Vertex Masks, Mediapipe landmark embedding
$flameDir = Join-Path $models "flame"
$flameFiles = @("flame2023_Open.pkl", "FLAME_masks.pkl", "mediapipe_landmark_embedding.npz")
$missing = @()
foreach ($f in $flameFiles) {
    if (Test-Path (Join-Path $flameDir $f)) { Write-Output "[var]    flame/$f" }
    else { Write-Output "[EKSIK]  flame/$f"; $missing += $f }
}
if ($missing.Count -gt 0) {
    Write-Output ""
    Write-Output "FLAME dosyalari eksik. flame.is.tue.mpg.de'de kayit olup zip'leri indirin,"
    Write-Output "icindekileri su klasore koyun: $flameDir"
    Write-Output "Hugging Face vb. resmi olmayan kopyalari kullanmayin."
    exit 1
}
Write-Output ""
Write-Output "Tum modeller hazir."

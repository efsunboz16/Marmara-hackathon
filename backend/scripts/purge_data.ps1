# Etkinlik sonu: bütün kişisel veriyi sil (ARCHITECTURE §8.12). backend klasöründe:
#   powershell -ExecutionPolicy Bypass -File scripts\purge_data.ps1
# backend/data/uploads ve backend/data/outputs içindeki her şey silinir (yüklenen fotoğraflar, dokulu kafalar,
# teslim paketleri). Modeller (backend/models) ve kod etkilenmez. Önce backend'i durdur.
$ErrorActionPreference = "Stop"
$data = Join-Path (Split-Path -Parent $PSScriptRoot) "data"
foreach ($sub in "uploads", "outputs") {
    $dir = Join-Path $data $sub
    if (Test-Path $dir) {
        $n = (Get-ChildItem -LiteralPath $dir -Force | Measure-Object).Count
        Get-ChildItem -LiteralPath $dir -Force | Remove-Item -Recurse -Force -Confirm:$false
        Write-Host "$sub : $n oge silindi"
    } else {
        Write-Host "$sub : yok"
    }
}

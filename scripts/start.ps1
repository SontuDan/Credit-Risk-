# Porneste Credit Risk Studio pe Windows.
#   .\scripts\start.ps1              -> doar pe acest calculator (http://127.0.0.1:8000)
#   .\scripts\start.ps1 -Lan         -> accesibil si din reteaua locala (http://<IP>:8000)
param([switch]$Lan, [int]$Port = 8000)

$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Mediul .venv lipseste. Vezi docs\INSTALARE.md, pasul 2." -ForegroundColor Red
    exit 1
}
$models = Join-Path $root "artifacts\models\registry.json"
if (-not (Test-Path $models)) {
    Write-Host "Modelele nu sunt antrenate (lipseste artifacts\models\registry.json). Vezi docs\INSTALARE.md, pasul 4." -ForegroundColor Red
    exit 1
}
$bindHost = if ($Lan) { "0.0.0.0" } else { "127.0.0.1" }
Write-Host "Credit Risk Studio porneste pe http://$($bindHost):$Port (Ctrl+C pentru oprire)"
Set-Location $root
& $py -m uvicorn crs.api:app --app-dir src --host $bindHost --port $Port

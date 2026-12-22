# Reconstruieste tot lantul: date sintetice -> validare -> antrenare crs-v2 -> scorare -> teste.
# Durata orientativa pe un laptop obisnuit: generarea celor 5 seturi circa 15-25 minute, antrenarea crs-v2 circa 1 ora,
# scorarea circa 1 minut. Generarea este determinista (aceeasi samanta => aceleasi fisiere).
# crs-v2 = hiperparametrii din artifacts\models\tuned_params.json + 4 seturi suplimentare (seminte 43-46) la antrenare;
# testul ramane anul 2025 din setul v1.
# ATENTIE: suprascrie data\synthetic\v1 si artifacts\models\crs-v2. Faceti o copie daca ati modificat ceva manual.
param([switch]$Yes, [switch]$KeepExtra)
$ErrorActionPreference = "Stop"
if (-not $Yes) {
    $ans = Read-Host "Se vor suprascrie data\synthetic\v1 si artifacts\models\crs-v2. Continuati? (da/nu)"
    if ($ans -ne "da") { Write-Host "Anulat."; exit 0 }
}
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
Set-Location $root

function Invoke-Step($name, [scriptblock]$cmd) {
    Write-Host "== $name" -ForegroundColor Cyan
    & $cmd
    if ($LASTEXITCODE -ne 0) { Write-Host "Pasul '$name' a esuat (cod $LASTEXITCODE)." -ForegroundColor Red; exit $LASTEXITCODE }
}

Invoke-Step "1. Generarea setului sintetic v1" { & $py src\synth\generate.py }
Invoke-Step "2. Validarea (criteriile G1-G9)"   { & $py src\synth\validate.py --version v1 }
$extra = @()
foreach ($s in 43..46) {
    Invoke-Step "3. Setul suplimentar _extra_s$s" {
        $env:SYNTH_SEED = "$s"; $env:SYNTH_VERSION = "_extra_s$s"
        & $py src\synth\generate.py
    }
    $extra += "data\synthetic\_extra_s$s\model_dataset.parquet"
}
Remove-Item Env:SYNTH_SEED, Env:SYNTH_VERSION -ErrorAction SilentlyContinue
Invoke-Step "4. Antrenarea ansamblului crs-v2"  {
    $env:CRS_VERSION = "crs-v2"; $env:CRS_PARAMS = "artifacts\models\tuned_params.json"; $env:CRS_EXTRA_DATA = ($extra -join ";")
    & $py src\crs\ml\train.py
}
Remove-Item Env:CRS_VERSION, Env:CRS_PARAMS, Env:CRS_EXTRA_DATA -ErrorAction SilentlyContinue
Invoke-Step "5. Scorarea celor 1 mil. cereri"   { & $py src\crs\ml\score_all.py }
Invoke-Step "6. Jurnalul analistilor"           { & $py src\synth\analysts.py }
Invoke-Step "7. Fisierele de exemplu pentru lot" { & $py scripts\make_examples.py }
if (-not $KeepExtra) {
    # seturile suplimentare (~180 MB fiecare) servesc doar antrenarii; se pot regenera oricand
    foreach ($s in 43..46) { Remove-Item "data\synthetic\_extra_s$s" -Recurse -Force -ErrorAction SilentlyContinue }
}
Invoke-Step "8. Testele"                        { & $py -m pytest tests -q -p no:cacheprovider }
Write-Host "Gata. Porniti platforma cu docker compose up -d --build sau cu .\scripts\start.ps1" -ForegroundColor Green

# Reconstruieste tot lantul: setul sintetic v2 -> validare -> antrenare crs-v4 -> scorare -> jurnal -> exemple -> teste.
# Durata orientativa pe un laptop obisnuit: generarea celor 5 seturi circa 20-30 minute, antrenarea crs-v4 circa 1 ora,
# scorarea circa 1 minut. Generarea este determinista (aceeasi samanta => aceleasi fisiere).
# crs-v4 = hiperparametrii din artifacts\models\tuned_params_v3.json + setul de variabile v3 (v2 curatat, monotonie)
# + 4 seturi v2 suplimentare
# (seminte 43-46) la antrenare; testul ramane anul 2025 din setul v2.
# Setul v1, crs-v2 si crs-v3 (versiuni retrase) nu sunt atinse; se refac separat, vezi docs\INSTALARE.md.
# ATENTIE: suprascrie data\synthetic\v2 si artifacts\models\crs-v4. Faceti o copie daca ati modificat ceva manual.
param([switch]$Yes, [switch]$KeepExtra)
$ErrorActionPreference = "Stop"
if (-not $Yes) {
    $ans = Read-Host "Se vor suprascrie data\synthetic\v2 si artifacts\models\crs-v4. Continuati? (da/nu)"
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

Invoke-Step "1. Generarea setului sintetic v2" { & $py src\synth\generate_v2.py }
Invoke-Step "2. Validarea (portile G1-G14)"    { & $py src\synth\validate_v2.py --version v2 }
$extra = @()
foreach ($s in 43..46) {
    Invoke-Step "3. Setul suplimentar _extra_v2_s$s" {
        # ambele variabile: configul v1, importat de v2, refuza o samanta diferita de 42 fara SYNTH_VERSION
        $env:SYNTH_SEED = "$s"; $env:SYNTH_V2_VERSION = "_extra_v2_s$s"; $env:SYNTH_VERSION = "_extra_s$s"
        & $py src\synth\generate_v2.py
    }
    $extra += "data\synthetic\_extra_v2_s$s\model_dataset.parquet"
}
Remove-Item Env:SYNTH_SEED, Env:SYNTH_V2_VERSION, Env:SYNTH_VERSION -ErrorAction SilentlyContinue
Invoke-Step "4. Antrenarea ansamblului crs-v4"  {
    $env:CRS_VERSION = "crs-v4"; $env:CRS_PARAMS = "artifacts\models\tuned_params_v3.json"
    $env:CRS_DATA = "data\synthetic\v2\model_dataset.parquet"; $env:CRS_FEATURE_SET = "v3"
    $env:CRS_EXTRA_DATA = ($extra -join ";")
    & $py src\crs\ml\train.py
}
Remove-Item Env:CRS_VERSION, Env:CRS_PARAMS, Env:CRS_DATA, Env:CRS_FEATURE_SET, Env:CRS_EXTRA_DATA -ErrorAction SilentlyContinue
Invoke-Step "5. Scorarea celor 1 mil. cereri"   { & $py src\crs\ml\score_all.py }
Invoke-Step "6. Jurnalul analistilor"           { & $py src\synth\analysts.py }
Invoke-Step "7. Fisierele de exemplu pentru lot" { & $py scripts\make_examples.py }
# prognoza cere bibliotecile din requirements-analiza.txt; daca lipsesc, pasul se sare (platforma pastreaza prognoza salvata)
& $py -c "import statsmodels, prophet" 2>$null
if ($LASTEXITCODE -eq 0) { Invoke-Step "8. Prognoza portofoliului" { & $py src\crs\forecast.py } }
else { Write-Host "== 8. Prognoza sarita: instalati requirements-analiza.txt pentru a o reface." -ForegroundColor Yellow }
if (-not $KeepExtra) {
    # seturile suplimentare (~400 MB fiecare) servesc doar antrenarii; se pot regenera oricand
    foreach ($s in 43..46) { Remove-Item "data\synthetic\_extra_v2_s$s" -Recurse -Force -ErrorAction SilentlyContinue }
}
Invoke-Step "9. Testele"                        { & $py -m pytest tests -q -p no:cacheprovider }
Write-Host "Gata. Porniti platforma cu docker compose up -d --build sau cu .\scripts\start.ps1" -ForegroundColor Green

# Instalarea și pornirea platformei Credit Risk Studio

Acest document descrie cum se instalează platforma pe un calculator cu Windows, pe o mașină virtuală cu Linux sau într-un container Docker, cum se activează asistentul AI local și cum se folosește interfața de programare (API).

## 1. Cerințe

| Componentă | Minim | Recomandat |
|---|---|---|
| Sistem de operare | Windows 10/11, Ubuntu 22.04+ sau macOS | Windows 11 sau Ubuntu 24.04 |
| Python | 3.12 | 3.14 (versiunea cu care a fost testată platforma) |
| Memorie RAM | 8 GB | 16 GB (antrenarea pe 1 mil. de cereri și asistentul AI) |
| Spațiu pe disc | 3 GB | 10 GB dacă se instalează și modelul de limbaj local |
| Placă video | nu este necesară | nu este necesară; toate modelele rulează pe procesor |

## 2. Instalarea pe Windows (varianta folosită la dezvoltare)

Comenzile se rulează în PowerShell, din directorul proiectului.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium   # doar pentru testul de interfață
```

Pe Linux, aceiași pași se fac cu `python3.14 -m venv .venv`, iar calea interpretorului devine `.venv/bin/python`.

## 3. Datele

Platforma folosește setul sintetic `data/synthetic/v2` (1 mil. de cereri cu dosarul de la depunere: venit declarat și confirmat, raportul biroului de credit, garanții evaluate sau neevaluate, fidejusori, istoricul intern al clientului). El se obține din setul public Kaggle „credit_risk_dataset” (licența CC0), aflat în `data/raw/credit_risk_dataset.arff`. Generarea este deterministă: aceeași versiune a codului produce exact aceleași fișiere. Structura setului este descrisă în `docs/DICTIONAR_DATE_v2.md`, iar logica lui în `docs/PLAN_DATE_V2.md`.

```powershell
.\.venv\Scripts\python.exe src\synth\generate_v2.py
.\.venv\Scripts\python.exe src\synth\validate_v2.py --version v2   # 14 porti PASS; raportul in reports\validare_v2.md
.\.venv\Scripts\python.exe src\synth\export_csv.py                 # optional: copii CSV in data\synthetic\v2\csv
```

Setul vechi `data/synthetic/v1` (dosare complete) se generează cu `src\synth\generate.py` și se validează cu `src\synth\validate.py --version v1`. El nu mai este necesar pentru platformă; servește doar la reproducerea rezultatelor versiunilor retrase crs-v1 și crs-v2.

## 4. Antrenarea modelelor și scorarea portofoliului

Modelul activ al platformei este **crs-v4**. Fișierele lui se află deja în `artifacts\models\crs-v4` (sunt incluse în depozit), deci pentru a folosi platforma nu trebuie reantrenat nimic: este suficientă scorarea portofoliului, care produce fișierul `artifacts\models\scores_crs-v4.parquet` (neinclus în depozit).

```powershell
.\.venv\Scripts\python.exe src\crs\ml\score_all.py   # circa 1 minut; scrie artifacts\models\scores_crs-v4.parquet
```

Reantrenarea completă a versiunii crs-v4 folosește hiperparametrii din `artifacts\models\tuned_params_v3.json` și setul de variabile v3 (setul v2 curățat, cu constrângeri de monotonie; vezi `reports\curatare_variabile_v3.md`). La antrenare se adaugă la antrenare, patru seturi v2 suplimentare generate cu același proces și alte semințe (43–46); testul rămâne anul 2025 din setul v2. Antrenarea durează circa o oră:

```powershell
# ambele variabile de versiune sunt necesare: configul v1, importat de v2, refuza o samanta diferita de 42 fara SYNTH_VERSION
foreach ($s in 43..46) { $env:SYNTH_SEED = "$s"; $env:SYNTH_V2_VERSION = "_extra_v2_s$s"; $env:SYNTH_VERSION = "_extra_s$s"; .\.venv\Scripts\python.exe src\synth\generate_v2.py }
Remove-Item Env:SYNTH_SEED, Env:SYNTH_V2_VERSION, Env:SYNTH_VERSION
$env:CRS_VERSION = "crs-v4"; $env:CRS_PARAMS = "artifacts\models\tuned_params_v3.json"
$env:CRS_DATA = "data\synthetic\v2\model_dataset.parquet"; $env:CRS_FEATURE_SET = "v3"
$env:CRS_EXTRA_DATA = (43..46 | ForEach-Object { "data\synthetic\_extra_v2_s$_\model_dataset.parquet" }) -join ";"
.\.venv\Scripts\python.exe src\crs\ml\train.py       # scrie artifacts\models\crs-v4 si o activeaza in registry.json
```

Comparația cu versiunea anterioară pe același test v2 se reface cu `src\crs\ml\compare_versions.py` (rapoartele `reports\comparatie_crs-v2_crs-v3.md` și `reports\comparatie_crs-v3_crs-v4.md`, de exemplu `compare_versions.py crs-v3 crs-v4`), iar pipeline-ul multi-model cu `src\crs\ml\multimodel.py` (raportul `reports\multimodel_crs-v3.md`). Ablația care a dus la setul v3 se reface cu `src\crs\ml\ablation.py` (circa 10 minute). Diagnosticul de supra-învățare pentru crs-v3 și crs-v4 se rulează cu `$env:CRS_DATA = "data\synthetic\v2\model_dataset.parquet"` înainte de `src\crs\ml\diagnose.py crs-v3 crs-v4` și se scrie în `reports\diagnostic_modele_v2.md`.

Versiunile crs-v1 (AUC 0,8276) și crs-v2 (AUC 0,8333 pe testul v1, 0,8264 pe testul v2) sunt retrase. Artefactele crs-v2 rămân în `artifacts\models\crs-v2` pentru comparație, iar metricile ambelor rămân în `reports\diagnostic_modele.md` și în `artifacts\models\registry.json`.

Jurnalul sintetic al analiștilor (pagina „Performanța analiștilor”), fișierele de exemplu pentru evaluarea în lot și prognoza portofoliului se obțin după scorare:

```powershell
.\.venv\Scripts\python.exe src\synth\analysts.py        # data\synthetic\v2\analysts.parquet si analyst_reviews.parquet
.\.venv\Scripts\python.exe scripts\make_examples.py     # exemple\loturi\01...05_*.csv
.\.venv\Scripts\python.exe src\crs\forecast.py          # artifacts\models\forecast_portfolio.json si reports\prognoza_portofoliu.md
```

Prognoza folosește bibliotecile din `requirements-analiza.txt` (statsmodels, prophet), care se instalează separat: `.\.venv\Scripts\python.exe -m pip install -r requirements-analiza.txt`. Platforma citește doar rezultatul salvat, deci imaginea Docker nu are nevoie de ele.

Fine-tuning-ul hiperparametrilor și curba de învățare se rulează cu `src\crs\ml\tune.py`; rezultatul se află în `reports\tuning\tuning_report.md`. O versiune nouă a modelului (de exemplu crs-v5) se antrenează ca „challenger”, fără a o înlocui pe cea activă, adăugând `$env:CRS_ACTIVATE = "0"` la comenzile de mai sus.

Scriptul `scripts\rebuild.ps1` rulează în ordine pașii 3 și 4 (inclusiv seturile suplimentare și antrenarea crs-v4), jurnalul analiștilor, fișierele de exemplu și apoi testele; la final șterge seturile suplimentare (opțiunea `-KeepExtra` le păstrează). El cere confirmare, deoarece suprascrie `data\synthetic\v2` și `artifacts\models\crs-v4`.

Pentru o verificare rapidă se poate antrena o versiune redusă: `$env:CRS_SAMPLE = "50000"` înainte de `train.py` produce versiunea `crs-smoke`, fără a o modifica pe cea activă.

## 5. Pornirea platformei

```powershell
.\scripts\start.ps1          # doar pe acest calculator: http://127.0.0.1:8000
.\scripts\start.ps1 -Lan     # accesibil și din rețeaua locală: http://<adresa-IP>:8000
```

Pe Linux: `./scripts/start.sh` sau `./scripts/start.sh --lan`.

La prima pornire se creează baza aplicației `artifacts/app.db` cu trei conturi de test:

| Utilizator | Parolă inițială | Rol | Drepturi |
|---|---|---|---|
| admin | Admin#2026 | administrator | tot, inclusiv utilizatori și chei API |
| analist | Analist#2026 | analist de risc | evaluare, portofoliu, modele, monitorizare |
| ofiter | Ofiter#2026 | ofițer de credit | evaluare și decizia finală în coada manuală |

**Parolele inițiale trebuie schimbate** înainte ca platforma să fie accesibilă din rețea. Fiecare utilizator se autentifică și își schimbă parola proprie din pagina Administrare, secțiunea „Schimbare parolă” (sau cu `POST /api/v1/auth/password`). Modul `-Lan` nu folosește HTTPS. În afara unei rețele de încredere, platforma trebuie pusă în spatele unui proxy invers cu TLS, de exemplu Caddy sau nginx.

## 6. Docker și mașina virtuală

Imaginea (`credit-risk-studio:1.0`, circa 4 GB, în mare parte PyTorch) conține doar codul și bibliotecile. Datele și modelele se montează din directorul proiectului, în mod doar-citire, deci pașii 3 și 4 trebuie făcuți înainte.

Pe Windows, Docker Desktop are nevoie de funcțiile „Virtual Machine Platform” și WSL. Ele se activează o singură dată, ca administrator, urmate de o repornire:

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
# repornire Windows, apoi:
wsl.exe --install --no-distribution
winget install Docker.DockerDesktop
```

Pornirea platformei:

```powershell
docker compose up -d --build        # platforma la http://127.0.0.1:8000
docker compose ps                   # starea trebuie să fie „healthy”
docker compose logs crs --tail 20   # jurnalul serverului
docker compose down                 # oprire (volumul crs-state se păstrează)
```

Implicit, portul 8000 al containerului este legat doar la `127.0.0.1`, deci platforma nu este vizibilă din rețeaua locală. Pe un server sau o mașină virtuală, accesul din rețea se deschide explicit, după schimbarea parolelor inițiale: `$env:CRS_BIND = "0.0.0.0"; docker compose up -d`. Ghidul pas cu pas, cu imagini, se află în [GHID_UTILIZARE.md](GHID_UTILIZARE.md).

Asistentul AI din container folosește implicit Ollama instalat pe calculatorul gazdă (`host.docker.internal:11434`). Pe o mașină virtuală fără Ollama se pornește și containerul Ollama:

```powershell
$env:CRS_OLLAMA_URL = "http://ollama:11434"
docker compose --profile llm up -d --build
docker compose exec ollama ollama pull qwen3:4b-instruct   # o singură dată, circa 2,5 GB
```

Baza aplicației (utilizatori, jurnal de audit, coada manuală) se păstrează în volumul `crs-state`, separat de baza folosită la rularea directă din `.venv`. Configurația a fost verificată pe calculatorul de dezvoltare cu Docker 29.10.2: containerul ajunge „healthy”, evaluarea dă exact același rezultat ca rularea locală, iar testul de interfață trece.

Pe o mașină virtuală (VirtualBox, Hyper-V sau un server în cloud) cu Ubuntu, varianta cea mai simplă este instalarea Docker Engine și rularea acelorași comenzi. Portul 8000 trebuie deschis în firewall doar pentru rețeaua din care se lucrează.
## 7. Asistentul AI local (opțional)

Asistentul răspunde la întrebări despre portofoliu și redactează explicația deciziei pentru client. El folosește un model de limbaj gratuit, rulat local prin [Ollama](https://ollama.com), deci datele nu părăsesc calculatorul. Fără Ollama, platforma funcționează integral: asistentul recunoaște întrebările frecvente după cuvinte-cheie, iar explicațiile se construiesc din șabloane pe baza contribuțiilor SHAP.

Instalarea pe Windows:

```powershell
winget install Ollama.Ollama
ollama pull qwen3:4b-instruct   # model implicit, circa 2,5 GB; varianta instruct răspunde direct, fără etapa de raționament
```

Modelul se poate schimba prin variabile de mediu, înainte de pornirea platformei:

```powershell
$env:CRS_OLLAMA_MODEL = "gemma3:4b"            # alt model descărcat cu ollama pull
$env:CRS_OLLAMA_URL   = "http://127.0.0.1:11434"
```

Dacă modelul nu răspunde în 60 de secunde (variabila `CRS_LLM_TIMEOUT`), asistentul revine automat la modul de rezervă. Modelul traduce doar întrebarea în SQL. Rezumatul afișat (valoarea maximă și minimă) se calculează direct din rezultat, iar tabelul și interogarea executată sunt afișate integral, deci nicio cifră nu provine din text generat. Explicația pentru client redactată de model se afișează împreună cu factorii exacți calculați de model și trebuie verificată înainte de a fi trimisă. Starea asistentului se vede în `GET /api/v1/health`, câmpul `llm_available`. Întrebările transformate în SQL trec printr-un filtru care permite doar interogări de citire (`SELECT`/`WITH`) pe tabelele cunoscute și limitează rezultatul la 200 de rânduri.

## 8. Interfața de programare (API)

Documentația interactivă (OpenAPI) se află la `http://127.0.0.1:8000/docs`. Autentificarea se face fie cu un jeton de sesiune (`Authorization: Bearer <token>`), fie cu o cheie API pentru sisteme externe (`X-API-Key: <cheie>`), creată de administrator.

Exemplu în PowerShell: evaluarea unei cereri. Cu modelul crs-v4 sunt obligatorii doar produsul, suma, termenul, vârsta și venitul declarat (lista `required` din `GET /api/v1/meta`); celelalte câmpuri pot lipsi. Când lipsesc informații importante, răspunsul are `preliminary: true`, decizia poate fi „Aprobat conditionat”, iar `missing_documents` arată documentele necesare (de exemplu venitul minim care trebuie confirmat sau valoarea minimă a evaluării gajului).

```powershell
$s = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/auth/login `
     -ContentType 'application/json' -Body '{"username":"analist","password":"Analist#2026"}'
$cerere = '{"application":{"person_age":35,"person_income":60000,"income_confirmed":55000,
            "product":"Consum","loan_amnt":8000,"term_months":24,"loan_intent":"PERSONAL",
            "employment_type":"salariat","person_home_ownership":"RENT","loan_grade":"B"}}'
$r = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/score -ContentType 'application/json' `
     -Headers @{ Authorization = "Bearer $($s.token)" } -Body $cerere
$r.decision; $r.pd; $r.score; $r.grade      # Aprobat  0,0205  599  C
```

Fără `employment_type`, `person_home_ownership` și `loan_grade`, aceeași cerere primește „Aprobat conditionat” (PD 0,019), iar `missing_documents` cere completarea datelor clientului; valorile folosite între timp apar în `assumptions`.

Răspunsul conține și regulile de eliminare (`knockouts`), motivele deciziei (`reasons`), opinia fiecărui model (`components`), prețul ajustat la risc (`pricing`) și alternativele care ar schimba decizia (`alternatives`). Fiecare evaluare se înregistrează în jurnalul de audit (`decision_id`).

Evaluarea în lot: `GET /api/v1/batch/template` oferă fișierul CSV model, iar `POST /api/v1/batch` primește un CSV de cel mult 20 MB și 50.000 de rânduri.

## 9. Testele

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_api.py -q   # 19 teste ale API-ului, cu o bază temporară
.\.venv\Scripts\python.exe tests\ui_smoke.py                # cu serverul pornit: parcurge toate paginile, capturi în reports\ui
```

## 10. Probleme frecvente

| Simptom | Cauză și soluție |
|---|---|
| `start.ps1` spune că lipsește `registry.json` | Modelele nu au fost antrenate: pasul 4. |
| Portul 8000 este ocupat | `.\scripts\start.ps1 -Port 8010` |
| Asistentul spune că modelul local nu rulează | Ollama nu este pornit sau modelul nu a fost descărcat: `ollama list`. |
| Executarea scripturilor PowerShell este blocată | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, o singură dată. |

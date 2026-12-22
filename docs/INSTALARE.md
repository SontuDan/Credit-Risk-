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

Setul sintetic `data/synthetic/v1` (1 mil. de cereri, aproximativ 180 MB în format Parquet) se obține din setul public Kaggle „credit_risk_dataset” (licența CC0), aflat în `data/raw/credit_risk_dataset.arff`. Generarea este deterministă: aceeași versiune a codului produce exact aceleași fișiere.

```powershell
.\.venv\Scripts\python.exe src\synth\generate.py
.\.venv\Scripts\python.exe src\synth\validate.py --version v1   # trebuie să afișeze ALL GATES PASS
```

## 4. Antrenarea modelelor și scorarea portofoliului

Modelul activ al platformei este **crs-v2**. Fișierele lui se află deja în `artifacts\models\crs-v2` (sunt incluse în depozit), deci pentru a folosi platforma nu trebuie reantrenat nimic: este suficientă scorarea portofoliului, care produce fișierul `artifacts\models\scores_crs-v2.parquet` (circa 36 MB, neinclus în depozit).

```powershell
.\.venv\Scripts\python.exe src\crs\ml\score_all.py   # circa 1 minut; scrie artifacts\models\scores_crs-v2.parquet
```

Reantrenarea completă a versiunii crs-v2 folosește hiperparametrii din `artifacts\models\tuned_params.json` și, la antrenare, patru seturi suplimentare generate cu același proces și alte semințe (43–46); testul rămâne anul 2025 din setul v1. Antrenarea durează circa o oră:

```powershell
foreach ($s in 43..46) { $env:SYNTH_SEED = "$s"; $env:SYNTH_VERSION = "_extra_s$s"; .\.venv\Scripts\python.exe src\synth\generate.py }
Remove-Item Env:SYNTH_SEED, Env:SYNTH_VERSION
$env:CRS_VERSION = "crs-v2"; $env:CRS_PARAMS = "artifacts\models\tuned_params.json"
$env:CRS_EXTRA_DATA = "data\synthetic\_extra_s43\model_dataset.parquet;data\synthetic\_extra_s44\model_dataset.parquet;data\synthetic\_extra_s45\model_dataset.parquet;data\synthetic\_extra_s46\model_dataset.parquet"
.\.venv\Scripts\python.exe src\crs\ml\train.py       # scrie artifacts\models\crs-v2 si o activeaza in registry.json
```

Prima versiune, crs-v1 (AUC 0,8276 pe test), a fost retrasă; artefactele ei au fost șterse, iar metricile ei rămân în `reports\diagnostic_modele.md` și în `artifacts\models\registry.json`.

Jurnalul sintetic al analiștilor (pagina „Performanța analiștilor”) și fișierele de exemplu pentru evaluarea în lot se obțin după scorare:

```powershell
.\.venv\Scripts\python.exe src\synth\analysts.py        # data\synthetic\v1\analysts.parquet si analyst_reviews.parquet
.\.venv\Scripts\python.exe scripts\make_examples.py     # exemple\loturi\01...05_*.csv
```

Fine-tuning-ul hiperparametrilor și curba de învățare (decizia dacă setul de date trebuie mărit) se rulează cu `src\crs\ml\tune.py`; rezultatul se află în `reports\tuning\tuning_report.md`. O versiune nouă a modelului (de exemplu crs-v3) se antrenează ca „challenger”, fără a o înlocui pe cea activă:

```powershell
$env:CRS_VERSION = "crs-v3"; $env:CRS_PARAMS = "artifacts\models\tuned_params.json"; $env:CRS_ACTIVATE = "0"
.\.venv\Scripts\python.exe src\crs\ml\train.py
```

Scriptul `scripts\rebuild.ps1` rulează în ordine pașii 3 și 4 (inclusiv seturile suplimentare și antrenarea crs-v2), jurnalul analiștilor, fișierele de exemplu și apoi testele; la final șterge seturile suplimentare (opțiunea `-KeepExtra` le păstrează). El cere confirmare, deoarece suprascrie `data\synthetic\v1` și `artifacts\models\crs-v2`.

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

Exemplu în PowerShell: evaluarea unei cereri. Câmpurile lipsă primesc valori implicite, vizibile în `GET /api/v1/meta`.

```powershell
$s = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/auth/login `
     -ContentType 'application/json' -Body '{"username":"analist","password":"Analist#2026"}'
$cerere = '{"application":{"person_age":35,"person_income":60000,"income_confirmed":55000,
            "product":"Consum","loan_amnt":8000,"term_months":24,"loan_intent":"PERSONAL"}}'
$r = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/score -ContentType 'application/json' `
     -Headers @{ Authorization = "Bearer $($s.token)" } -Body $cerere
$r.decision; $r.pd; $r.score; $r.grade      # Aprobat  0,013  612  B
```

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

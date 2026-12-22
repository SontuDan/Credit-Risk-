# Structura proiectului Credit Risk Studio

Acest document explica, pentru fiecare folder si fiecare fisier din depozit, ce contine, ce reprezinta si cum se lucreaza cu el. Coloana "Cum se foloseste" indica fie comanda care se ruleaza, fie pagina platformei care il foloseste, fie mentiunea "se citeste doar" pentru documente. Toate comenzile se ruleaza in PowerShell, din radacina proiectului.

Folderele `.venv` (mediul Python), `data` (setul sintetic, aproximativ 180 MB, regenerabil) si `universal` (proiecte vechi folosite ca inspiratie) nu sunt incluse in depozit si nu sunt descrise aici.

## Unde este modelul si cum lucreaza

Pe scurt: **cinci modele voteaza, un meta-model le combina**. Modelul activ este versiunea **crs-v2**.

### Fisierele modelului

Modelul antrenat se afla in folderul `artifacts\models\crs-v2`:

| Fisier | Ce contine |
|---|---|
| `scorecard.joblib` | Scorecard clasic: variabile grupate in intervale (WoE, optbinning) si regresie logistica. Este modelul interpretabil de referinta. |
| `scorecard_points.csv` | Tabelul de puncte al scorecard-ului (cate puncte primeste fiecare interval al fiecarei variabile). Se deschide in Excel. |
| `lightgbm.joblib` | Model LightGBM (arbori de decizie construiti succesiv, gradient boosting). |
| `xgboost.joblib` | Model XGBoost (gradient boosting, alta implementare). |
| `catboost.joblib` | Model CatBoost (gradient boosting cu tratare nativa a variabilelor categoriale). |
| `mlp.pt` | Reteaua neuronala (MLP cu embedding pentru variabilele categoriale), salvata cu PyTorch. |
| `mlp_prep.json` | Pregatirea datelor pentru retea: medii, abateri standard si codificarea categoriilor. |
| `ensemble.json` | Ponderile stacking-ului: interceptul si ponderea fiecarui model in ansamblu. |
| `metrics.json` | Toate rezultatele: AUC, Gini, KS, Brier pe test, pragurile de decizie, impactul economic, echitatea, clasele de risc, importanta variabilelor, hiperparametrii. |
| `curves.json` | Datele pentru graficele din pagina "Laborator modele": curbe ROC, calibrare, curba de profit. |
| `MODEL_CARD.md` | Fisa modelului: scop, date, arhitectura, performanta, prag, echitate, limite. Se citeste doar (apare si in pagina "Laborator modele"). |

In acelasi folder `artifacts\models` se mai afla `registry.json` (lista versiunilor si versiunea activa), `tuned_params.json` (hiperparametrii gasiti la fine-tuning) si, local, `scores_crs-v2.parquet` (scorurile celor 1 milion de cereri; nu este in depozit si se reface cu `score_all.py`). Versiunea anterioara, crs-v1, este marcata in `registry.json` ca "retras" cu `artifacts_removed: true`; fisierele ei au fost sterse, iar metricile ei raman in `reports\diagnostic_modele.md`.

### Codul care a creat modelul

Codul de antrenare se afla in `src\crs\ml\`:

| Fisier | Rol |
|---|---|
| `features.py` | Lista variabilelor folosite de modele si pregatirea lor (variabile numerice, categoriale, derivate precum DSTI). |
| `models.py` | Cele cinci modele de baza, cu aceeasi interfata (antrenare, predictie, salvare, incarcare). |
| `ensemble.py` | Stacking-ul: un meta-model logistic peste log-sansele celor cinci modele, cu ponderi nenegative. |
| `train.py` | Antrenarea completa: imparte datele pe perioade (antrenare 2021-2023, validare 2024, test 2025), antreneaza modelele, calculeaza ponderile, alege pragul, scrie folderul versiunii si actualizeaza `registry.json`. |
| `tune.py` | Fine-tuning-ul hiperparametrilor si curba de invatare; scrie `artifacts\models\tuned_params.json` si `reports\tuning\`. |
| `scoring.py` | Transformarea PD in scor 300-850, clasa A-G, dobanda recomandata, pierdere si profit asteptat. |
| `metrics.py` | Metricile de performanta (AUC, Gini, KS, PR-AUC, Brier, calibrare). |
| `score_all.py` | Scorarea tuturor cererilor cu modelul activ si scorul de anomalie pentru antifrauda. |
| `diagnose.py` | Diagnosticul de supra-invatare, sub-invatare si lucru pe date noi; scrie `reports\diagnostic_modele.md`. |
| `profile_data.py` | Profilarea setului de date (calitate, putere predictiva, stabilitate, scurgere de informatie). |

Datele pe care s-a antrenat modelul sunt generate de `src\synth\` (generatorul setului sintetic de 1 milion de cereri, calibrat pe setul public Kaggle credit_risk_dataset). Versiunea crs-v2 a folosit la antrenare setul v1 plus patru seturi suplimentare generate cu acelasi proces si alte seminte (43-46); testul este anul 2025 din setul v1.

### Fluxul unei decizii

Fiecare cerere trece prin aceiasi pasi, implementati in `src\crs\engine.py`:

1. **Cerere**: datele vin din formularul "Evaluare cerere", dintr-un rand al unui lot CSV sau din API (`POST /api/v1/score`). In formular, campul "Cod fiscal" (codul clientului din datele sintetice) stabileste statutul clientului (nou, cunoscut, fost, activ) si completeaza automat datele personale si istoricul intern; utilizatorul le verifica inainte de evaluare.
2. **Validare**: fiecare camp este verificat (tip, interval, valori permise); campurile lipsa primesc valori implicite; se calculeaza variabilele derivate (rata lunara, DSTI).
3. **Reguli de eliminare (KO1-KO8)**: lista neagra, varsta minima, varsta la scadenta, suspiciune de frauda, intarziere de 30+ zile in 12 luni, restructurare sau istoric Stage 2/3, venit confirmat sub prag, DSTI peste plafon. O regula incalcata duce la refuz.
4. **Cinci modele**: scorecard, LightGBM, XGBoost, CatBoost si reteaua neuronala calculeaza fiecare o probabilitate de neplata.
5. **Stacking**: meta-modelul combina log-sansele celor cinci modele cu ponderile din `ensemble.json` (crs-v2: LightGBM 0,393, CatBoost 0,326, XGBoost 0,293, retea neuronala 0,047, scorecard 0).
6. **PD**: rezultatul este probabilitatea de neplata (90+ zile de intarziere in primele 12 luni).
7. **Scor si clasa**: PD-ul se transforma in scor 300-850 (600 de puncte la sansa 50:1, 20 de puncte pentru dublarea sansei) si in clasa de risc A-G (A: PD sub 1%, B: sub 2%, C: sub 4%, D: sub 7%, E: sub 12%, F: sub 20%, G: restul).
8. **Decizie**: **Aprobat** daca PD este sub pragul de aprobare (crs-v2: PD <= 6,04%), **Examinare manuala** in zona gri (PD intre 6,04% si 9,06%), **Refuzat** peste 9,06% sau la orice regula de eliminare incalcata. Cererile din zona gri trimise din pagina de evaluare intra in coada manuala, unde decide un ofiter (principiul celor patru ochi).
9. **Explicatie SHAP**: contributia fiecarei variabile la decizie (ce creste si ce scade riscul), alternativele care ar schimba decizia si, optional, un text pentru client redactat de modelul de limbaj local.

### Rezultatele modelului crs-v2

Rezultatele sunt masurate pe setul de test out-of-time 2025 (145.340 de credite acordate, nevazute la antrenare). Sursele sunt `artifacts\models\crs-v2\metrics.json` si `reports\diagnostic_modele.md`.

| Model | AUC | Gini | KS | Brier |
|---|---|---|---|---|
| Scorecard (WoE + regresie logistica) | 0,7682 | 0,536 | 0,396 | 0,0457 |
| LightGBM | 0,8330 | 0,666 | 0,494 | 0,0397 |
| XGBoost | 0,8325 | 0,665 | 0,492 | 0,0398 |
| CatBoost | 0,8310 | 0,662 | 0,490 | 0,0396 |
| Retea neuronala | 0,8156 | 0,631 | 0,460 | 0,0407 |
| **Ansamblu crs-v2** | **0,8333** | **0,667** | **0,494** | **0,0395** |
| Scorul actual al institutiei (referinta) | 0,7067 | 0,413 | 0,298 | 0,0480 |
| Plafonul de credit (PD real cunoscut) | 0,8275 | 0,655 | 0,492 | 0,0394 |

La pragul de aprobare (PD <= 6,04%, ales prin maximizarea profitului pe validarea 2024), ansamblul aproba 77,2% din cereri, iar neplata la cererile aprobate este 2,10%, fata de 5,13% pe tot portofoliul acordat.

Acuratetea (proportia de clasificari corecte la pragul 0,5) este 95,48% pe test. Ea trebuie citita fata de plafonul teoretic: un model trivial care spune "toti platesc" are 94,87%, iar un oracol care ar cunoaste probabilitatea reala de neplata si frauda are 95,92%; nicio metoda nu poate trece de acest plafon cu datele disponibile la depunerea cererii. Diferenta dintre AUC pe antrenare si pe test este 0,004, deci modelul nu supra-invata; pe un set nou generat cu alta saminta, AUC este 0,828. Detaliile se afla in `reports\diagnostic_modele.md`.

## Fisierele din radacina

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `README.md` | Prezentarea proiectului: ce face platforma, rezultatele, arhitectura, pornirea rapida, limitele. | Se citeste doar; este pagina principala a depozitului pe GitHub. |
| `GATES.md` | Criteriile de acceptare (G1-G9) ale setului sintetic v1, fiecare cu comanda de verificare. | Se citeste; criteriile se verifica cu `.venv\Scripts\python.exe src\synth\validate.py --version v1`. |
| `PLAN_TEZA_MASTER.md` | Planul tezei de master: tema, structura capitolelor, metodologia. | Se citeste doar. |
| `PLAN_IMPLEMENTARE_PLATFORMA.md` | Planul de implementare a platformei: analiza pietei, functiile, arhitectura. | Se citeste doar. |
| `requirements.txt` | Bibliotecile Python necesare platformei, cu versiuni fixe. | `python -m pip install -r requirements.txt` (vezi `docs\INSTALARE.md`). |
| `requirements-dev.txt` | Bibliotecile suplimentare pentru teste (pytest, httpx, Playwright). | `python -m pip install -r requirements-dev.txt`, apoi `python -m playwright install chromium`. |
| `Dockerfile` | Reteta imaginii Docker: Python, dependente, codul din `src` si `web`, utilizator fara drepturi de administrator, verificarea starii. | Folosit automat de `docker compose up -d --build`. |
| `docker-compose.yml` | Configuratia containerului: portul 8000 legat doar la 127.0.0.1, montarea datelor si a modelelor (doar citire), volumul `crs-state` pentru baza aplicatiei, Ollama optional. | `docker compose up -d --build` porneste platforma; `docker compose down` o opreste. |
| `.dockerignore` | Fisierele care nu se copiaza in imaginea Docker (date, mediul Python, rapoarte). | Folosit automat la construirea imaginii. |
| `.gitignore` | Fisierele care nu intra in depozit (mediul Python, cache-uri, date, baza aplicatiei, scoruri, setari locale). | Folosit automat de git. |

## `src` - codul sursa

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `src\load_kaggle.py` | Incarcarea setului public Kaggle credit_risk_dataset (fisier ARFF) folosit la calibrarea generatorului. | Apelat de generator; nu se ruleaza separat. |

### `src\crs` - platforma

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `__init__.py` | Marcheaza folderul ca pachet Python. | Nu necesita interactiune. |
| `api.py` | Serverul web FastAPI: toate rutele `/api/v1/...` (autentificare, scorare, lot, portofoliu, modele, monitorizare, coada manuala, audit, administrare) si servirea interfetei din `web`. Contine blocarea contului dupa 5 parole gresite si regula celor patru ochi. | Pornit de Docker sau de `scripts\start.ps1`; documentatia interactiva la http://127.0.0.1:8000/docs. |
| `engine.py` | Motorul decizional: validare, reguli de eliminare, cele cinci modele, stacking, PD, scor, clasa, decizie, explicatie SHAP, alternative, scorarea loturilor. | Folosit de paginile "Evaluare cerere" si "Evaluare in lot" si de API. |
| `settings.py` | Setarile platformei: cai catre date, modele si baza aplicatiei, adresa si modelul Ollama, politica de creditare (varsta, DSTI maxim, venit minim). | Se modifica doar pentru alta politica de creditare; caile si Ollama se pot schimba prin variabilele de mediu `CRS_DATA_DIR`, `CRS_MODELS_DIR`, `CRS_APP_DB`, `CRS_OLLAMA_URL`, `CRS_OLLAMA_MODEL`. |
| `store.py` | Baza aplicatiei (SQLite): utilizatori si parole (hash), sesiuni, jurnalul deciziilor, loturile, coada manuala, cheile API. | Folosit de API; baza se afla in `artifacts\app.db` local sau in volumul Docker `crs-state`. |
| `data.py` | Interogarile analitice DuckDB peste fisierele Parquet (dashboard, cautare, client 360, antifrauda, reject inference) si profilul clientului dupa codul fiscal (`client_profile`: statut si date pentru completarea automata, la data de referinta 31.12.2026). | Folosit de paginile "Dashboard", "Cautare si client 360", "Antifrauda", "Reject inference" si de campul "Cod fiscal" din "Evaluare cerere" (`GET /api/v1/clients/{cod}/profile`). |
| `monitor.py` | Stabilitatea populatiei (PSI) si testul de stres al portofoliului. | Folosit de pagina "Monitorizare si stres". |
| `analysts.py` | Indicatorii de performanta ai analistilor (jurnal sintetic istoric si activitatea reala din platforma). | Folosit de pagina "Performanta analistilor". |
| `assistant.py` | Asistentul AI: traduce intrebarile in SQL doar de citire cu modelul local Ollama, filtreaza interogarile nesigure si redacteaza explicatia pentru client. | Folosit de pagina "Asistent AI" si de rezultatul evaluarii. |
| `scenarios.py` | Cele 12 scenarii de demonstratie, fiecare cu decizia asteptata. | Folosit de lista "Scenariu" din pagina "Evaluare cerere" si de `scripts\make_examples.py`. |

### `src\crs\ml` - invatarea automata

Fisierele sunt descrise in sectiunea "Codul care a creat modelul". Comenzile principale:

| Fisier | Comanda |
|---|---|
| `__init__.py` | Marcheaza folderul ca pachet; nu necesita interactiune. |
| `train.py` | Reantrenarea crs-v2: vezi `docs\INSTALARE.md`, sectiunea 4 (circa o ora). |
| `tune.py` | `.venv\Scripts\python.exe src\crs\ml\tune.py` |
| `score_all.py` | `.venv\Scripts\python.exe src\crs\ml\score_all.py` (circa 1 minut; obligatoriu dupa o antrenare). |
| `diagnose.py` | `.venv\Scripts\python.exe src\crs\ml\diagnose.py crs-v2` |
| `profile_data.py` | `.venv\Scripts\python.exe src\crs\ml\profile_data.py` (scrie `reports\profil_date_v1.md`). |
| `features.py`, `models.py`, `ensemble.py`, `scoring.py`, `metrics.py` | Module folosite de celelalte; nu se ruleaza separat. |

### `src\synth` - generatorul de date sintetice

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `__init__.py` | Marcheaza folderul ca pachet. | Nu necesita interactiune. |
| `config.py` | Parametrii generatorului: volumul, perioadele, ratele tinta, sementa (`SYNTH_SEED`) si numele versiunii (`SYNTH_VERSION`). | Se modifica doar pentru alt scenariu de date. |
| `schema.py` | Schema tabelelor sintetice (coloana, tip, descriere); sursa dictionarului de date. | Folosit de generator si de `docs\DICTIONAR_DATE_v1.md`. |
| `generate.py` | Generatorul celor 1.000.000 de cereri (solicitanti, credite, plati, birou de credit), calibrat pe Kaggle; determinist. | `.venv\Scripts\python.exe src\synth\generate.py` (scrie `data\synthetic\v1`). |
| `validate.py` | Verificarea setului dupa criteriile G1-G9. | `.venv\Scripts\python.exe src\synth\validate.py --version v1` (trebuie sa afiseze ALL GATES PASS). |
| `profile_synth.py` | Profilul descriptiv al setului (doar agregate). | `.venv\Scripts\python.exe src\synth\profile_synth.py --version v1` |
| `analysts.py` | Jurnalul sintetic al celor 12 analisti (cine a examinat fiecare cerere din zona manuala si cum). | `.venv\Scripts\python.exe src\synth\analysts.py` (dupa `score_all.py`). |

## `web` - interfata

Interfata este HTML si JavaScript fara compilare; se deschide la http://127.0.0.1:8000 dupa pornirea platformei.

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `web\index.html` | Pagina unica a aplicatiei; incarca stilurile si scripturile. | Servita de API la adresa radacina. |
| `web\css\app.css` | Stilurile interfetei (culori, tabele, formulare, grafice). | Se modifica pentru aspect; apoi `docker compose up -d --build`. |
| `web\js\app.js` | Autentificarea, meniul lateral, rutele paginilor, numarul de cereri din coada manuala. | Folosit automat. |
| `web\js\core.js` | Functii comune: apelurile API, formatarea numerelor, tabele, grafice, mesaje de eroare. | Folosit de toate paginile. |
| `web\js\pages\evaluate.js` | Pagina "Evaluare cerere": campul "Cod fiscal" cu butoanele "Verifica clientul" si "Istoria clientului", formularul, scenariile, cererea reala aleatoare, rezultatul, simulatorul. | Meniul "Evaluare cerere". |
| `web\js\pages\ops.js` | Paginile "Evaluare in lot", "Coada manuala", "Asistent AI", "Jurnal de audit", "Administrare". | Meniurile cu aceleasi nume. |
| `web\js\pages\portfolio.js` | Pagina "Dashboard" (portofoliul). | Meniul "Dashboard". |
| `web\js\pages\explore.js` | Pagina "Cautare si client 360". | Meniul "Cautare si client 360". |
| `web\js\pages\models.js` | Pagina "Laborator modele" (comparatie, versiuni, curbe, fisa modelului). | Meniul "Laborator modele". |
| `web\js\pages\risk.js` | Paginile "Monitorizare si stres", "Antifrauda", "Reject inference". | Meniurile cu aceleasi nume. |
| `web\js\pages\team.js` | Pagina "Performanta analistilor". | Meniul "Performanta analistilor" (admin si analist). |
| `web\fonts\golos-*.woff2` | Fontul Golos (8 fisiere: alfabet latin si latin extins, grosimi 400-700), inclus local ca interfata sa nu depinda de internet. | Folosit automat. |
| `web\vendor\echarts.min.js` | Biblioteca de grafice Apache ECharts, inclusa local. | Folosita automat. |

## `tests` - testele

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `tests\test_api.py` | Teste end-to-end ale API-ului pe modelul si datele reale: autentificare, roluri, scorare, lot, coada manuala, patru ochi, audit, chei API, profilul clientului dupa codul fiscal. | `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider` (79 de teste, toate trebuie sa treaca). |
| `tests\test_assistant.py` | Teste ale asistentului fara model de limbaj real: extragerea SQL, filtrul de siguranta, modul de rezerva. | Rulat de aceeasi comanda pytest. |
| `tests\test_features_v2.py` | Teste pentru scenarii, loturile de exemplu, jurnalul analistilor si hiperparametri. | Rulat de aceeasi comanda pytest. |
| `tests\ui_smoke.py` | Verificarea interfetei in browser (Chromium fara fereastra): fiecare pagina se incarca fara erori; capturile merg in `reports\ui\` (neincluse in depozit). | Cu platforma pornita: `$env:CRS_BASE="http://127.0.0.1:8000"; .venv\Scripts\python.exe tests\ui_smoke.py` (trebuie sa afiseze UI OK). |

## `scripts` - scripturi utilitare

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `scripts\start.ps1` | Pornirea platformei pe Windows fara Docker. | `.\scripts\start.ps1` (doar acest calculator) sau `.\scripts\start.ps1 -Lan`; se opreste cu Ctrl+C. |
| `scripts\start.sh` | Acelasi lucru pe Linux sau macOS. | `./scripts/start.sh` |
| `scripts\rebuild.ps1` | Reconstruirea completa: date, validare, seturi suplimentare, antrenarea crs-v2, scorare, jurnalul analistilor, exemple, teste. Cere confirmare. | `.\scripts\rebuild.ps1` (mai mult de o ora). |
| `scripts\make_examples.py` | Genereaza cele cinci fisiere CSV din `exemple\loturi`. | `.venv\Scripts\python.exe scripts\make_examples.py` |
| `scripts\guide_screens.py` | Capturile de ecran ale ghidului (`docs\ghid\*.png`), facute automat in browser. | Cu platforma pornita: `$env:CRS_BASE="http://127.0.0.1:8000"; .venv\Scripts\python.exe scripts\guide_screens.py` |
| `scripts\build_guide_html.py` | Construieste `docs\GHID_UTILIZARE.html` (ghidul cu imaginile incorporate, se deschide cu dublu clic). | `.venv\Scripts\python.exe scripts\build_guide_html.py` |
| `scripts\llm_benchmark.py` | Compara modelele locale Ollama pentru asistent (viteza si corectitudinea cifrelor). | Cu Ollama pornit: `.venv\Scripts\python.exe scripts\llm_benchmark.py` (scrie `reports\llm_benchmark.md`). |

## `docs` - documentatia

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `docs\GHID_UTILIZARE.md` | Ghidul de utilizare pas cu pas, cu capturi de ecran: Docker, autentificare, fiecare pagina, oprire, probleme frecvente. | Se citeste; dupa modificari se reface HTML-ul cu `scripts\build_guide_html.py`. |
| `docs\GHID_UTILIZARE.html` | Acelasi ghid, ca pagina autonoma cu imaginile incorporate. | Dublu clic pentru deschidere in browser. |
| `docs\ghid\01..12_*.png` | Cele 12 capturi de ecran folosite in ghid. | Se refac cu `scripts\guide_screens.py`. |
| `docs\INSTALARE.md` | Instalarea pe Windows, Linux sau Docker, datele, antrenarea, asistentul AI, securitatea, exemplele de API. | Se citeste doar. |
| `docs\STRUCTURA_PROIECT.md` | Acest document. | Se citeste doar. |
| `docs\METODOLOGIE_DATE_v1.md` | Metodologia setului sintetic: calibrarea pe Kaggle, regulile de business, limitele. | Se citeste doar (material pentru capitolul de date al tezei). |
| `docs\DICTIONAR_DATE_v1.md` | Dictionarul de date: fiecare tabel si fiecare coloana, cu tip si descriere. | Se citeste doar. |

## `exemple\loturi` - fisiere pentru evaluarea in lot

| Fisier | Ce contine | Cum se foloseste |
|---|---|---|
| `01_scenarii_demonstrative.csv` | Cele 12 scenarii, cu coloana `decizie_asteptata`. | Se incarca in pagina "Evaluare in lot". |
| `02_cereri_reale_2025.csv` | 300 de cereri din perioada de test 2025. | Idem. |
| `03_portofoliu_mixt_150.csv` | 150 de cereri noi, variatii ale scenariilor. | Idem. |
| `04_stres_venit_minus_30.csv` | Cererile din fisierul 02 cu venitul confirmat redus cu 30%. | Idem; se compara cu fisierul 02. |
| `05_lot_cu_erori.csv` | 10 cereri, dintre care trei cu date gresite. | Idem; arata tratarea erorilor de date. |

## `artifacts` - modelele

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `artifacts\models\crs-v2\*` | Modelul activ (vezi sectiunea "Unde este modelul si cum lucreaza"). | Incarcat automat de platforma la pornire. |
| `artifacts\models\registry.json` | Lista versiunilor (crs-v1 retras, crs-v2 champion) si versiunea activa. | Citit de platforma; actualizat de `train.py`. Pagina "Laborator modele" il afiseaza. |
| `artifacts\models\tuned_params.json` | Hiperparametrii alesi la fine-tuning, folositi la antrenarea crs-v2. | Citit de `train.py` prin `CRS_PARAMS`. |

## `reports` - rapoarte

| Fisier | Ce contine si ce reprezinta | Cum se foloseste |
|---|---|---|
| `reports\diagnostic_modele.md` si `.json` | Diagnosticul modelelor crs-v1 si crs-v2: supra-invatare, sub-invatare, acuratete fata de plafon, calibrare, date noi. | Se citeste doar; se reface cu `diagnose.py`. |
| `reports\validare_v1.md` | Rezultatul criteriilor G1-G9 pentru setul sintetic v1. | Se citeste doar; se reface cu `validate.py`. |
| `reports\profil_date_v1.md` si `.json` | Profilul setului de date: calitate, putere predictiva (IV), stabilitate. | Se citeste doar; se reface cu `profile_data.py`. |
| `reports\llm_benchmark.md` si `.json` | Compararea modelelor locale pentru asistent. | Se citeste doar; se reface cu `scripts\llm_benchmark.py`. |
| `reports\tuning\tuning_report.md` si `.json` | Rezultatul fine-tuning-ului si curba de invatare. | Se citeste doar; se reface cu `tune.py`. |
| `reports\qa\QA_API_RAPORT.md` | Raportul de testare QA al API-ului: scenariile verificate, defectele gasite si corecturile. | Se citeste doar. |
| `reports\qa\QA_UI_RAPORT.md` | Raportul de testare QA al interfetei, cu trimiteri la capturi. | Se citeste doar. |
| `reports\qa\ui\*.png` | Cele 24 de capturi citate in raportul QA al interfetei. | Se deschid din raport. |

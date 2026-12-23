# Credit Risk Studio

Platformă de evaluare a riscului de credit pentru persoane fizice, realizată ca parte practică a tezei de master „Dezvoltarea modelelor de învățare automată pentru evaluarea riscului de credit” (ASEM, programul Tehnologii informaționale în analiza datelor).

Platforma combină cinci modele într-un ansamblu, explică fiecare decizie și acoperă ciclul complet: decizia pe cerere, portofoliul, validarea modelelor, monitorizarea, antifrauda și auditul.

## Ce face

| Zonă | Funcții |
|---|---|
| Decizie | Evaluarea unei cereri: reguli de eliminare, probabilitate de neplată, scor 300–850, clasă A–G, preț ajustat la risc, motivele deciziei (SHAP), alternative care schimbă decizia, simulator „ce-ar fi dacă”, 16 scenarii de demonstrație (inclusiv dosare incomplete, gaj neevaluat și client revenit). Evaluare în lot din CSV, cu tablou al lotului și tratarea rândurilor invalide (exemple în `exemple/loturi`). Coada de examinare manuală pentru zona gri. |
| Portofoliu | Indicatori (neplată, PAR30, pierdere așteptată), evoluție lunară, prognoza portofoliului (naiv, ETS, SARIMA, Prophet), stadii IFRS 9, analiză pe segmente, vintage, matrice de migrare, căutare și fișa clientului (client 360). |
| Modele | Comparația celor cinci modele pe testul out-of-time, curbe ROC, calibrare, curba de profit, importanța variabilelor, echitate pe gen și vârstă, fișa modelului. |
| Risc | Stabilitatea populației (PSI) pe variabile și pe scor, test de stres macroeconomic, coada antifraudă (Isolation Forest), reject inference. |
| Control | Performanța analiștilor (volum, severitate, puterea de separare, viteză, abaterea de la model; jurnal sintetic de 76.468 de examinări făcute de 12 analiști și activitatea reală din platformă), jurnal de audit pentru fiecare decizie, roluri (administrator, analist, ofițer, API), chei API, asistent AI local (opțional). |

## Rezultate – modelul activ crs-v4 (set de test 2025, 134.817 credite acordate, setul de date v2)

| Model | AUC | Gini | KS |
|---|---|---|---|
| Scorecard (WoE + regresie logistică) | 0,7634 | 0,527 | 0,387 |
| LightGBM | 0,8290 | 0,658 | 0,486 |
| XGBoost | 0,8280 | 0,656 | 0,484 |
| CatBoost | 0,8230 | 0,646 | 0,474 |
| Rețea neuronală (MLP cu embedding) | 0,8102 | 0,620 | 0,449 |
| **Ansamblu crs-v4 (stacking cu ponderi nenegative)** | **0,8288** | **0,658** | **0,483** |
| Scorul actual al instituției (referință) | 0,7068 | 0,414 | 0,299 |
| Plafonul teoretic (riscul real și frauda cunoscute, referință) | 0,8665 | 0,733 | 0,554 |

Setul de date v2 reproduce dosarul real de la depunere: venitul poate fi doar declarat, raportul biroului de credit poate lipsi, gajul poate fi neevaluat, iar clientul poate fi nou, activ sau revenit. Din acest motiv cifrele nu se compară direct cu crs-v2 (AUC 0,8333 pe testul setului v1, cu dosare complete). Pe același test v2, crs-v2 are AUC 0,8264.

crs-v4 folosește setul de variabile v3: setul v2 curățat după ablație, cu 55 de variabile în loc de 68. Rămân doar variabilele cu mecanism de risc real (gajul, fidejusorul, confirmarea și sursa venitului). LightGBM, XGBoost și CatBoost respectă constrângeri de monotonie: de exemplu, o dobândă sau un DSTI mai mare nu poate scădea riscul.

Față de crs-v3 (AUC 0,8294, 68 de variabile), diferența de AUC este de −0,0006. Diferența nu este semnificativă: intervalul de încredere de 95% prin bootstrap este [−0,0012; +0,0001]. În schimb, relațiile ilogice scad: PD-ul scădea la creșterea dobânzii în 29% din cererile verificate cu crs-v3 și doar în 7% cu crs-v4. Câmpurile scoase din model se colectează în continuare pentru documente și reguli. Detaliile se află în [reports/curatare_variabile_v3.md](reports/curatare_variabile_v3.md) și [reports/comparatie_crs-v3_crs-v4.md](reports/comparatie_crs-v3_crs-v4.md).

Pragul se alege prin maximizarea profitului: aprobare dacă PD ≤ 6,08%, iar zona de examinare manuală merge până la 9,11%. La acest prag, ansamblul aprobă 79,2% din cereri, cu o rată de neplată de 2,12% la cele aprobate. Pe tot portofoliul acordat, rata este de 4,88%. Când modelul aprobă, dar dosarul este incomplet (venit neconfirmat, gaj neevaluat), decizia devine „Aprobat condiționat”, cu lista exactă a documentelor care trebuie aduse. Un refuz clar rămâne refuz.

Acuratețea ansamblului pe test este 95,64%. Ea se raportează față de plafonul teoretic, nu față de 100%: modelul trivial „toți plătesc” are 95,12%, iar plafonul teoretic are 96,10%. Diferența de AUC dintre antrenare și test este 0,0129 (0,842 față de 0,829), o supra-învățare ușoară. Detaliile se află în `artifacts/models/crs-v4/MODEL_CARD.md` și în [reports/diagnostic_modele_v2.md](reports/diagnostic_modele_v2.md). Versiunile crs-v1, crs-v2 și crs-v3 sunt retrase și rămân în registrul versiunilor.

## Arhitectura

```
web/ (HTML + JS, fără compilare, ECharts)  ->  FastAPI /api/v1  ->  motorul de decizie (src/crs/engine.py)
                                                     |                   -> ansamblul de 5 modele (src/crs/ml)
                                                     |-> DuckDB peste Parquet (analize de portofoliu)
                                                     |-> SQLite (utilizatori, audit, coada manuală)
                                                     '-> Ollama (model de limbaj local, opțional)
```

| Director | Conținut |
|---|---|
| `src/synth` | Generatoarele seturilor sintetice v1 și v2 (1 mil. de cereri fiecare, calibrate pe setul Kaggle) și validarea lor |
| `src/crs/ml` | Variabile, modele, ansamblu, metrici, antrenare, scorarea portofoliului |
| `src/crs` | API, motorul de decizie, analize, monitorizare, asistent, stocare |
| `web` | Interfața |
| `tests` | Teste API (pytest) și testul de interfață (Playwright) |
| `docs` | Ghidul de utilizare cu imagini, structura proiectului, metodologia datelor, dicționarul de date, instalarea |
| `exemple/loturi` | Cinci fișiere CSV pentru evaluarea în lot |
| `artifacts/models` | Modelul activ crs-v4 (cele cinci modele, ponderile ansamblului, metricile, fișa modelului) și registrul versiunilor |
| `reports` | Diagnosticul modelelor, fine-tuning și curba de învățare, compararea modelelor AI locale, validarea datelor, rapoartele QA |

Datele (`data/`) nu sunt incluse în depozit: se regenerează determinist cu `scripts\rebuild.ps1`, din setul public Kaggle.

## Pornire rapidă

```powershell
docker compose up -d --build   # apoi http://127.0.0.1:8000, utilizator analist / Analist#2026
docker compose down            # oprirea, la final
.\scripts\start.ps1            # varianta fără Docker
```

Înainte de prima pornire trebuie generate datele și scorurile (`data/` și `scores_crs-v4.parquet` nu sunt în depozit); pașii se află în [docs/INSTALARE.md](docs/INSTALARE.md).

Ghidul pas cu pas, cu imagini, se află în [docs/GHID_UTILIZARE.md](docs/GHID_UTILIZARE.md) (și ca pagină autonomă, `docs/GHID_UTILIZARE.html`). Ce conține fiecare folder și fișier, unde este modelul și cum ia decizia se află în [docs/STRUCTURA_PROIECT.md](docs/STRUCTURA_PROIECT.md). Instalarea completă, Docker, asistentul AI și exemplele de API se află în [docs/INSTALARE.md](docs/INSTALARE.md).

## Limite

- Datele sunt sintetice. Efectele variabilelor adăugate peste setul Kaggle sunt stabilite prin reguli de business, nu estimate din date reale.
- Unele relații din setul Kaggle sunt foarte abrupte; de exemplu, raportul sumă/venit de peste 0,30 la chiriași ridică puternic neplata. Ansamblul le reproduce fidel.
- Pragurile de politică (DSTI maxim 50%, venit minim confirmat) și corespondența dintre zilele de întârziere și categoriile BNM trebuie verificate cu reglementările în vigoare.
- Parolele conturilor de test trebuie schimbate înainte de orice acces din rețea.

# Plan de implementare – platforma „Credit Risk Studio” (CRS)

Data: 2026-12-21
Scop: produsul software al tezei (capitolul IV). Este o platformă web de evaluare a riscului de credit, cu motor ML multi-model, explicabilitate, monitorizare, antifraudă, API și asistent AI local.

## 1. Analiza pieței (rezumat)

### Platforme comerciale
| Produs | Ce oferă |
|---|---|
| FICO Platform | Motor decizional, testare champion/challenger, coduri de motiv |
| Experian PowerCurve | Strategii de originare, modele challenger, monitorizare |
| SAS Credit Scoring | Scorecard-uri, guvernanță |
| Provenir și Taktile | Fluxuri decizionale low-code, antifraudă, monitorizare |
| Zest AI și Upstart | ML explicabil; motivele refuzului din SHAP, iar Upstart folosește un LLM pentru textul explicației |
| timveroOS și GiniMachine | Motor decizional versionat, scorecard-uri, audit; modele construite fără cod |

### Dimensiunea pieței
- Software pentru riscul de credit: creștere anuală de ~8–10%, adică 12,8 mld. USD în 2024 și 20,6 mld. USD în 2030 (Global Industry Analysts).
- AI în creditare: creștere anuală de ~26%, de la 11,6 mld. USD în 2025 la 37,3 mld. USD în 2030 (The Business Research Company).

### Contextul regional
- În Republica Moldova, Biroul de Credit funcționează conform Legii 122/2008.
- OCN-urile sunt supravegheate de BNM (Legea 178/2020). Creditarea responsabilă e reglementată de BNM prin HCE 060/2026; anterior, de Decizia CNPF 20/5/2022.
- În România, Biroul de Credit folosește scorul FICO (300–850).
- **Nu am găsit niciun furnizor local de scoring în Moldova.** Aceasta poate fi o motivație a tezei.

### Funcțiile comune ale produselor profesionale
- motor decizional (reguli plus modele);
- testare champion/challenger;
- API în timp real și evaluare în lot;
- motivele deciziei explicate;
- antifraudă;
- monitorizare și drift;
- coada de examinare manuală;
- jurnal de audit;
- dashboard-uri de portofoliu.

### Reglementare
- **EU AI Act:** scoringul de credit al persoanelor fizice este sistem cu risc ridicat (Anexa III 5(b)). Obligațiile se aplică de la 02.12.2027, conform Digital Omnibus; data trebuie verificată în Jurnalul Oficial al UE.
- **GDPR art. 22:** dreptul de a nu fi supus unei decizii exclusiv automate și dreptul la explicație.
- **Ghidul EBA/GL/2020/06**, privind modelele automate de evaluare a solvabilității.

Platforma răspunde la aceste cerințe prin:
- explicații pentru fiecare decizie;
- jurnal de audit;
- supraveghere umană (examinare manuală);
- fișa modelului (model card).

### Repere din literatură
- Pe setul Kaggle, modelele GBM fără scurgere de informație (leakage) ajung la AUC 0,92–0,95.
- Ansamblurile eterogene și stacking-ul sunt printre cele mai bune metode (Lessmann et al., 2015).
- GBM rămâne de regulă mai bun decât rețelele neuronale pe date tabelare (Gunnarsson et al., 2021; Grinsztajn et al., 2022). Ansamblul GBM + rețea neuronală e justificat ca diversificare.

## 2. Arhitectura

```
            +--------------------------- Browser (interfața web HTML/JS + ECharts) ---------------------------+
            | Evaluare cerere | Dashboard portofoliu | Căutare/Client 360 | Laborator modele | Monitorizare |
            | Antifraudă | Coada manuală | Simulator de stres | Asistent AI | Audit | Administrare            |
            +------------------------------------------------+-------------------------------------------------+
                                                             | REST/JSON (OpenAPI, cheie API)
+------------------------------------------------------------v-------------------------------------------------+
| FastAPI (uvicorn)                                                                                             |
|  /api/v1/score  /batch  /explain  /whatif  /portfolio/*  /search  /clients/{id}  /models  /monitoring/*       |
|  /fraud/*  /review/*  /stress  /assistant  /audit  /auth                                                      |
|  Motor decizional: reguli de eliminare -> ansamblu ML -> PD calibrat -> scor 300-850 -> clasă -> decizie       |
|                    -> limită și dobândă recomandate -> motive (SHAP) -> text explicativ (LLM local, opțional)  |
+------------+------------------------+-----------------------------+--------------------------+---------------+
             |                        |                             |                          |
     Parquet + DuckDB          SQLite (app.db)                artefacte modele            Ollama (opțional)
     (date 1M, analize)  (audit, decizii, utilizatori,     artifacts/models/<versiune>/   model local Qwen3 /
                          coada manuală, registru modele)  (modele, metrici, model card)  Gemma 3 (RO)
```

### Stack tehnologic
| Componentă | Tehnologie |
|---|---|
| Limbaj | Python 3.14 |
| ML | scikit-learn, LightGBM, XGBoost, CatBoost, PyTorch (MLP) |
| Explicabilitate | SHAP |
| Server | FastAPI, uvicorn |
| Date | DuckDB, SQLite |
| Interfață | HTML/CSS/JS fără pas de build, ECharts inclus local |
| Asistent AI | Ollama (opțional) |
| Implementare | Docker Compose |

Node.js nu este instalat. Interfața fără pas de build rulează direct pe server sau pe o mașină virtuală, fără unelte suplimentare.

## 3. Motorul ML

### Datele
- Se antrenează pe creditele acordate, cu ținta observată `target_default_12m`.
- Împărțirea e pe perioade (out-of-time):
  - antrenare: cererile din 2021–2023;
  - validare: 2024;
  - test: 2025.
- Se exclud: identificatorii, datele calendaristice, decizia și motivul refuzului, `incumbent_pd` și coloanele `gt_*`.
  - `incumbent_pd` rămâne ca reper de comparație: modelul nou trebuie să fie mai bun decât scorul existent al instituției.
  - Coloanele `gt_*` se folosesc doar la evaluarea reject inference.

### Modelele
1. **Scorecard:** variabile grupate în intervale (binning) și transformate WoE, plus regresie logistică, cu puncte. Este modelul clasic, interpretabil, preferat de reglementatori.
2. **LightGBM.**
3. **XGBoost.**
4. **CatBoost.**
5. **Rețea neuronală (MLP, PyTorch),** cu straturi de embedding pentru variabilele categoriale.
6. **Ansamblu stacking:** un meta-model (regresie logistică) primește predicțiile out-of-fold ale modelelor 1–5.
7. **Calibrare:** isotonică sau Platt, făcută pe setul de validare.
8. **Detectarea anomaliilor (antifraudă):** Isolation Forest pe cereri, combinat cu cei 7 indicatori antifraudă.

### Evaluarea
- **Metrici:** AUC, Gini, KS, PR-AUC, Brier, curba de calibrare.
- **Pragul de decizie:** maximizează profitul așteptat. Venitul din dobândă se compară cu pierderea așteptată EL = PD × LGD × EAD.
- **Echitate:** pe gen și pe grupe de vârstă.
- **Stabilitate:** PSI pe luni.

### Registrul de modele
Fiecare versiune are propriul folder, cu:
- metricile și parametrii;
- fișa modelului (model card);
- amprenta datelor;
- marcajul de model activ (champion) sau challenger.

## 4. Funcționalitățile interfeței

| Modul | Ce introduce utilizatorul | Ce afișează |
|---|---|---|
| **Evaluare cerere** | Formular: date client, venit, produs, sumă, termen, gaj, birou de credit | Rezultatul regulilor de eliminare, PD, scor 300–850, clasă, decizie, limită și dobândă recomandate, top 5 motive (SHAP), explicație text, comparația PD pe cele 5 modele |
| **Simulator „ce-ar fi dacă”** | Glisoare: sumă, termen, venit confirmat, gaj | PD și decizia, recalculate în timp real; sugestii de modificare pentru aprobare (contrafactual) |
| **Evaluare în lot** | Încărcare CSV | Tabel cu rezultate, distribuția scorurilor, descărcare CSV |
| **Dashboard portofoliu** | Filtre: perioadă, produs, regiune, canal | Indicatori (volum, rata de aprobare, neplată, PAR30/90, Stage 1/2/3, EL), cohorte după luna acordării (vintage), tranziții între grupele de întârziere (roll-rate), defalcări |
| **Căutare / Client 360** | ID client, cerere sau credit; filtre | Profilul clientului, cererile, creditele, evoluția lunară a întârzierilor, gajurile, evenimentele |
| **Laborator modele** | Alegerea modelelor și a pragului | Metricile comparate, curbele ROC/PR/calibrare, importanța variabilelor, matricea de confuzie, curba de profit, echitatea |
| **Monitorizare** | Perioada | PSI pe scor și pe variabile, AUC pe luni, alerte |
| **Antifraudă** | Pragul | Coada cererilor suspecte, scorul de anomalie, indicatorii activi |
| **Coada manuală** | Decizia analistului și motivul | Cererile din zona gri, istoricul deciziilor manuale |
| **Simulator de stres** | Scenariu macro (șoc al log-șansei de neplată, LGD) | PD, EL și neplata estimate pe portofoliu |
| **Reject inference** | – | Neplata estimată la refuzați comparată cu cea reală (ground truth); efectul asupra modelului |
| **Asistent AI** | Întrebare în limba română | Răspuns despre portofoliu (SQL read-only peste DuckDB) sau explicația unei decizii |
| **Audit** | Filtre | Fiecare decizie: date de intrare, versiunea modelului, rezultat, utilizator, ora |
| **Administrare** | – | Modelul activ, utilizatori și roluri (analist, ofițer credit, administrator), chei API |

## 5. Etapele de implementare

| Etapă | Livrabil | Criteriu de acceptare |
|---|---|---|
| F1 | Motorul ML: caracteristici, 5 modele, stacking, calibrare, evaluare, registru | AUC pe test (2025) ≥ AUC-ul scorului existent + 0,03; raport de evaluare |
| F2 | API FastAPI + motor decizional + SQLite (audit, coada manuală, utilizatori) | `/score` răspunde sub 300 ms; documentația OpenAPI; teste pytest trec |
| F3 | Interfața web: evaluare, simulator, dashboard, căutare, laborator | Toate paginile încarcă date reale; dashboard-ul pe 1M rânduri răspunde sub 2 s |
| F4 | Monitorizare (PSI), antifraudă, echitate, stres, reject inference | Pagini funcționale cu cifre verificate |
| F5 | Asistent AI local (Ollama) cu varianta de rezervă bazată pe șabloane | Funcționează și fără Ollama; SQL doar de citire, tabele permise |
| F6 | Docker Compose, scripturi de pornire, teste, fișa modelului (AI Act/GDPR) | Pornire cu o singură comandă pe o mașină virtuală nouă |

## 6. Riscuri

1. Unele biblioteci s-ar putea să nu aibă încă pachete pentru Python 3.14. Soluție: un mediu separat cu Python 3.12 sau 3.13, prin Docker.
2. Ollama cere 8–16 GB RAM. Soluție: modele de 3–4B parametri, sau explicații din șabloane, fără LLM.
3. Datele sunt sintetice. Soluție: limita se declară explicit în teză, iar platforma acceptă și date reale în același format.

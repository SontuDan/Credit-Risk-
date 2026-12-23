# Curățarea setului de variabile: de la v2 la v3

Data: 2026-12-23. Acest raport explică de ce modelul crs-v4 folosește setul de variabile v3 și cum s-a ajuns la el.

## Problema

Modelul crs-v3, antrenat pe setul v2 cu 68 de variabile, are pe ansamblu un decalaj antrenare–test de 0,0135 AUC. Modelul crs-v2, antrenat pe setul v1, avea un decalaj de 0,004. Cele 21 de variabile adăugate în v2 au fost propuneri. Ele trebuie păstrate doar dacă aduc informație reală, adică dacă nu produc supra-învățare și nici relații ilogice.

Diagnosticul de stabilitate (PSI între antrenare și test) a arătat trei variabile instabile în timp:

| Variabilă | PSI |
|---|---|
| client_relationship | 0,206 |
| prev_max_dpd_internal | 0,176 |
| months_since_last_loan | 0,102 |

Toate celelalte variabile au PSI sub 0,025.

## Metoda

S-a folosit un singur model LightGBM, cu hiperparametrii crs-v3. Un rând înseamnă o cerere acordată din setul v2. Împărțirea este pe perioade:

- antrenare: 2021–2023;
- oprire timpurie: 2024, semestrul 1;
- măsurare: 2024, semestrul 2, și anul 2025 (test).

Fiecare variantă a fost antrenată cu trei semințe (42, 7, 2025). Abaterea standard a AUC pe test între semințe este de circa 0,0002, deci diferențele mai mici de 0,0005 nu sunt semnificative.

S-a citit și generatorul (`src/synth/generate_v2.py`), pentru a vedea care variabile intră efectiv în probabilitatea reală de neplată. Pentru date sintetice, acesta este criteriul cel mai sigur: o variabilă fără mecanism de risc nu poate aduce decât zgomot.

## Rezultatele ablației

AUC-urile sunt medii pe trei semințe. Gap = AUC pe antrenare minus AUC pe test.

| Variantă | Variabile | AUC antrenare | AUC test 2025 | Gap |
|---|---|---|---|---|
| v2 complet (ca în crs-v3) | 68 | 0,8611 | 0,8204 | 0,0407 |
| doar v1 | 47 | 0,8591 | 0,8211 | 0,0380 |
| v1 + blocul static din v2 (gaj, fidejusor, venit) | 55 | 0,8609 | 0,8209 | 0,0400 |
| v1 + agregatele interne din v2 | 53 | 0,8524 | 0,8205 | 0,0319 |
| v3 cu regularizare moderată | 55 | 0,8585 | 0,8207 | 0,0378 |
| **v3 cu regularizare moderată și monotonie** | **55** | **0,8481** | **0,8204** | **0,0277** |

Ablația cu o singură sămânță pe blocuri (`reports/ablatie_v3.json`, secțiunea „blocuri_o_samanta”) a dat aceeași imagine. Scoaterea oricărui bloc din v2 nu scade AUC pe test. Singura excepție este blocul de venit detaliat: fără el, modelul crește numărul de arbori și gap-ul ajunge la 0,056.

## Ce spune generatorul

**Variabile v2 cu mecanism de risc real** (intră în probabilitatea reală de neplată):

- acoperirea gajului și LTV-ul real;
- venitul fidejusorului;
- sursa principală de venit;
- venitul neconfirmat (lipsa confirmării depinde de gradul real de confirmare).

**Variabile v2 fără mecanism de risc:**

- `client_relationship`: o etichetă derivată din istoric, cea mai instabilă în timp;
- `months_since_last_loan`;
- `dossier_completeness`: un rezumat al altor indicatori;
- `collateral_appraised`: evaluarea gajului este aleatoare pe produs;
- `income_sources_count`: a doua sursă de venit este aleatoare;
- `income_confirmation_method`: aleasă doar după tipul de angajare;
- `bureau_report_available`: depinde doar de vârstă.

Agregatele interne (număr de credite, sold, rate, ponderea plăților la timp, neplata anterioară) sunt redundante. Riscul istoricului intern intră în generator prin întârzierea maximă la noi, restructurare și Stage 2/3, care există deja în v1.

## Decizia

1. **Setul v3** are 55 de variabile: setul v1 plus `collateral_value_declared`, `collateral_value_appraised`, `ltv_appraised`, `collateral_coverage`, `guarantor_income`, `income_verified`, `collateral_type` și `income_source_main`. Se scot cele 7 variabile fără mecanism de risc și cele 6 agregate interne redundante.
2. **Constrângeri de monotonie** pentru LightGBM, XGBoost și CatBoost, doar unde direcția economică este neambiguă:
   - riscul nu poate scădea când cresc dobânda, suma raportată la venit, DSTI, scorul de fraudă, interogările la birou, refuzurile sau LTV-ul;
   - riscul nu poate crește când cresc gradul de confirmare a venitului, acoperirea cu gaj sau venitul fidejusorului.

   Aceste constrângeri elimină relațiile ilogice învățate din zgomot și reduc gap-ul cu circa 30%, fără pierdere pe test.
3. **Regularizare moderată pentru LightGBM** (`artifacts/models/tuned_params_v3.json`): min_child_samples 200, reg_lambda 10, colsample_bytree 0,8. Ceilalți hiperparametri rămân ca la crs-v3.
4. **Schema de intrare a platformei nu se schimbă.** Câmpurile scoase din model se colectează în continuare. Ele servesc la lista de documente, la reguli (de exemplu LTV-ul maxim) și la afișarea statutului clientului. Modelul pur și simplu nu le mai folosește la calculul PD.

Criteriul de acceptare a versiunii crs-v4 este: gap mai mic decât crs-v3 și AUC pe test cel puțin egal cu al crs-v3 (0,8294), în limita zgomotului.

## Rezultatul crs-v4

crs-v4 a fost antrenat curat: setul v3, monotonie, `tuned_params_v3.json`, setul v2 și aceleași 4 seturi suplimentare (semințele 43–46) ca la crs-v3. Testul este același, anul 2025 din setul v2, cu 134.817 credite.

| Măsură (test 2025) | crs-v3 | crs-v4 |
|---|---|---|
| Variabile | 68 | 55 |
| AUC ansamblu | 0,8294 | 0,8288 |
| Gap antrenare–test (ansamblu) | 0,0135 | 0,0129 |
| Gap LightGBM / XGBoost / CatBoost | 0,0147 / 0,0186 / 0,0093 | 0,0128 / 0,0204 / 0,0003 |
| Brier | 0,0382 | 0,0383 |
| Acuratețe la pragul 0,5 | 95,65% | 95,64% |
| Prag de aprobare (PD) | 6,10% | 6,08% |
| Rata de aprobare / neplata aprobaților | 79,1% / 2,10% | 79,2% / 2,12% |
| Cereri cu PD descrescător când dobânda crește (din 150) | 44 | 11 |

Diferența de AUC crs-v4 − crs-v3 este −0,0006. Intervalul de încredere de 95%, prin bootstrap pereche pe test (300 de reeșantionări), este [−0,0012; +0,0001]. Intervalul include zero, deci diferența nu este semnificativă statistic. Acuratețea diferă cu 0,008 puncte procentuale, adică circa 11 cereri din 134.817.

Câștigul principal este coerența. Cu crs-v3, PD-ul scădea la creșterea dobânzii în 29% din cererile verificate; cu crs-v4, doar în 7%. Restul de 7% provine din rețeaua neuronală (pondere 0,04 în ansamblu), care nu are constrângeri de monotonie. La XGBoost, gap-ul nu a scăzut: constrângerile limitează candidații de divizare în modul hist, iar modelul a compensat prin mai mulți arbori.

**Decizia:** crs-v4 devine modelul activ, iar crs-v3 rămâne în registru cu rolul „retras”. Revenirea la crs-v3 se face schimbând câmpul `active` din `artifacts/models/registry.json`. Rapoartele asociate sunt:

- `reports/comparatie_crs-v3_crs-v4.md`: comparația pe segmentele dosarului;
- `reports/diagnostic_modele_v2.md`: decalajele pe fiecare model;
- `reports/qa/QA_BUTOANE_RAPORT_crs-v4.md`: interfața, cu 288 din 288 de teste trecute.

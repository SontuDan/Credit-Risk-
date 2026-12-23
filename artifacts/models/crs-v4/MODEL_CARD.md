# Fisa modelului – crs-v4

Data antrenarii: 2026-12-23T21:57:57

## Scop

Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit
ale persoanelor fizice, ca sprijin pentru decizia ofiterului de credit. Conform EU AI Act (Anexa III 5(b)),
un astfel de sistem este cu risc ridicat; decizia finala in zona gri apartine unui om (coada manuala).

## Date

Set sintetic v2 calibrat pe Kaggle credit_risk_dataset; fisier `data\synthetic\v2\model_dataset.parquet`, SHA-256 `97f43718652c56d7...`.
Randuri: antrenare 1.444.394; validare A 291.677; validare B 312.925; test 134.817. Impartire pe perioade: antrenare 2021-2023, validare 2024, test 2025.
Variabile folosite de modele: 55.
Setul v2 adauga dosarul incomplet (venit confirmat sau doar declarat, raport de birou lipsa), garantiile
(tip, valoare declarata si evaluata, LTV, acoperire), istoricul intern detaliat si fidejusorul; valorile
necunoscute raman lipsa in date, iar modelele le trateaza ca informatie (vezi docs/DICTIONAR_DATE_v2.md).
Setul de variabile v3 este setul v2 curatat dupa ablatie (reports/curatare_variabile_v3.md): raman doar
variabilele cu mecanism de risc real (gajul, fidejusorul, confirmarea si sursa venitului), iar LightGBM,
XGBoost si CatBoost respecta constrangeri de monotonie pentru 10 variabile (de exemplu, o dobanda sau un DSTI mai mare nu poate scadea riscul).
Antrenarea si validarea folosesc in plus 4 seturi generate cu acelasi proces si alte seminte (cate 1 milion de cereri fiecare); testul ramane anul 2025 din setul v2 principal.
Genul nu este folosit ca predictor; este folosit doar la analiza echitatii.

## Arhitectura

Cinci modele de baza (scorecard WoE + regresie logistica, LightGBM, XGBoost, CatBoost, retea neuronala MLP
cu embedding), combinate prin stacking cu un meta-model logistic antrenat pe validarea B.
Ponderi in ansamblu: Scorecard (WoE + LR) 0,000, LightGBM 0,416, XGBoost 0,368, CatBoost 0,278, Retea neuronala (MLP) 0,038.

## Performanta pe test (2025)

| Model | AUC | Gini | KS | PR-AUC | Brier |
|---|---|---|---|---|---|
| Scorecard (WoE + LR) | 0,7634 | 0,5269 | 0,3872 | 0,1576 | 0,0439 |
| LightGBM | 0,8290 | 0,6580 | 0,4856 | 0,3415 | 0,0384 |
| XGBoost | 0,8280 | 0,6561 | 0,4836 | 0,3394 | 0,0385 |
| CatBoost | 0,8230 | 0,6459 | 0,4739 | 0,3409 | 0,0384 |
| Retea neuronala (MLP) | 0,8102 | 0,6205 | 0,4495 | 0,3106 | 0,0394 |
| Ansamblu (stacking) | 0,8288 | 0,6576 | 0,4832 | 0,3444 | 0,0383 |
| Scorul actual al institutiei | 0,7068 | 0,4136 | 0,2989 | 0,1168 | 0,0460 |
| Plafon teoretic (PD real) | 0,8240 | 0,6479 | 0,4894 | 0,3527 | 0,0381 |

## Decizie si impact economic

Prag de aprobare (maximizeaza profitul pe validarea B): PD sub 6,08%;
zona de examinare manuala pana la PD 9,11%.
Pe test: rata de aprobare 79,2%, neplata la aprobati 2,12%
(fata de 4,88% pe tot portofoliul acordat).

## Echitate (test)

- gen: raportul ratelor de aprobare (disparate impact) = 0,999 (pragul regulii 4/5 este 0,8)
- grupa de varsta: raportul ratelor de aprobare (disparate impact) = 0,960 (pragul regulii 4/5 este 0,8)

## Limite

- Datele sunt sintetice; efectele variabilelor noi sunt stabilite prin reguli de business, nu estimate din date reale.
- Modelul este antrenat doar pe cererile acordate (bias de selectie); vezi analiza reject inference.
- Pragurile economice (cost resurse, LGD) sunt presupuneri documentate in `crs/ml/scoring.py`.

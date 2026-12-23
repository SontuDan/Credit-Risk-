# Fisa modelului – crs-v3

Data antrenarii: 2026-12-23T00:06:01

## Scop

Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit
ale persoanelor fizice, ca sprijin pentru decizia ofiterului de credit. Conform EU AI Act (Anexa III 5(b)),
un astfel de sistem este cu risc ridicat; decizia finala in zona gri apartine unui om (coada manuala).

## Date

Set sintetic v2 calibrat pe Kaggle credit_risk_dataset; fisier `data\synthetic\v2\model_dataset.parquet`, SHA-256 `97f43718652c56d7...`.
Randuri: antrenare 1.444.394; validare A 291.677; validare B 312.925; test 134.817. Impartire pe perioade: antrenare 2021-2023, validare 2024, test 2025.
Variabile folosite de modele: 68.
Setul v2 adauga dosarul incomplet (venit confirmat sau doar declarat, raport de birou lipsa), garantiile
(tip, valoare declarata si evaluata, LTV, acoperire), istoricul intern detaliat si fidejusorul; valorile
necunoscute raman lipsa in date, iar modelele le trateaza ca informatie (vezi docs/DICTIONAR_DATE_v2.md).
Antrenarea si validarea folosesc in plus 4 seturi generate cu acelasi proces si alte seminte (cate 1 milion de cereri fiecare); testul ramane anul 2025 din setul v2 principal.
Genul nu este folosit ca predictor; este folosit doar la analiza echitatii.

## Arhitectura

Cinci modele de baza (scorecard WoE + regresie logistica, LightGBM, XGBoost, CatBoost, retea neuronala MLP
cu embedding), combinate prin stacking cu un meta-model logistic antrenat pe validarea B.
Ponderi in ansamblu: Scorecard (WoE + LR) 0,000, LightGBM 0,386, XGBoost 0,319, CatBoost 0,370, Retea neuronala (MLP) 0,000.

## Performanta pe test (2025)

| Model | AUC | Gini | KS | PR-AUC | Brier |
|---|---|---|---|---|---|
| Scorecard (WoE + LR) | 0,7634 | 0,5269 | 0,3872 | 0,1576 | 0,0439 |
| LightGBM | 0,8281 | 0,6562 | 0,4851 | 0,3424 | 0,0384 |
| XGBoost | 0,8287 | 0,6574 | 0,4864 | 0,3413 | 0,0384 |
| CatBoost | 0,8258 | 0,6516 | 0,4786 | 0,3399 | 0,0384 |
| Retea neuronala (MLP) | 0,8060 | 0,6120 | 0,4451 | 0,3003 | 0,0397 |
| Ansamblu (stacking) | 0,8294 | 0,6587 | 0,4883 | 0,3464 | 0,0382 |
| Scorul actual al institutiei | 0,7068 | 0,4136 | 0,2989 | 0,1168 | 0,0460 |
| Plafon teoretic (PD real) | 0,8240 | 0,6479 | 0,4894 | 0,3527 | 0,0381 |

## Decizie si impact economic

Prag de aprobare (maximizeaza profitul pe validarea B): PD sub 6,10%;
zona de examinare manuala pana la PD 9,15%.
Pe test: rata de aprobare 79,1%, neplata la aprobati 2,10%
(fata de 4,88% pe tot portofoliul acordat).

## Echitate (test)

- gen: raportul ratelor de aprobare (disparate impact) = 0,999 (pragul regulii 4/5 este 0,8)
- grupa de varsta: raportul ratelor de aprobare (disparate impact) = 0,961 (pragul regulii 4/5 este 0,8)

## Limite

- Datele sunt sintetice; efectele variabilelor noi sunt stabilite prin reguli de business, nu estimate din date reale.
- Modelul este antrenat doar pe cererile acordate (bias de selectie); vezi analiza reject inference.
- Pragurile economice (cost resurse, LGD) sunt presupuneri documentate in `crs/ml/scoring.py`.

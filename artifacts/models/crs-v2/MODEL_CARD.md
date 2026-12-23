# Fisa modelului – crs-v2

Data antrenarii: 2026-12-22T20:41:24

## Scop

Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit
ale persoanelor fizice, ca sprijin pentru decizia ofiterului de credit. Conform EU AI Act (Anexa III 5(b)),
un astfel de sistem este cu risc ridicat; decizia finala in zona gri apartine unui om (coada manuala).

## Date

Set sintetic v1 calibrat pe Kaggle credit_risk_dataset; fisier `data\synthetic\v1\model_dataset.parquet`, SHA-256 `6b2076f2ee8892f3...`.
Randuri: antrenare 1.566.059; validare A 315.442; validare B 337.788; test 145.340. Impartire pe perioade: antrenare 2021-2023, validare 2024, test 2025.
Antrenarea si validarea folosesc in plus 4 seturi generate cu acelasi proces si alte seminte (cate 1 milion de cereri fiecare); testul ramane anul 2025 din setul v1, ca la versiunile anterioare.
Genul nu este folosit ca predictor; este folosit doar la analiza echitatii.

## Arhitectura

Cinci modele de baza (scorecard WoE + regresie logistica, LightGBM, XGBoost, CatBoost, retea neuronala MLP
cu embedding), combinate prin stacking cu un meta-model logistic antrenat pe validarea B.
Ponderi in ansamblu: Scorecard (WoE + LR) 0,000, LightGBM 0,393, XGBoost 0,293, CatBoost 0,326, Retea neuronala (MLP) 0,047.

## Performanta pe test (2025)

| Model | AUC | Gini | KS | PR-AUC | Brier |
|---|---|---|---|---|---|
| Scorecard (WoE + LR) | 0,7682 | 0,5364 | 0,3963 | 0,1704 | 0,0457 |
| LightGBM | 0,8330 | 0,6660 | 0,4939 | 0,3610 | 0,0397 |
| XGBoost | 0,8325 | 0,6650 | 0,4919 | 0,3588 | 0,0398 |
| CatBoost | 0,8310 | 0,6620 | 0,4895 | 0,3605 | 0,0396 |
| Retea neuronala (MLP) | 0,8156 | 0,6313 | 0,4597 | 0,3303 | 0,0407 |
| Ansamblu (stacking) | 0,8333 | 0,6666 | 0,4936 | 0,3633 | 0,0395 |
| Scorul actual al institutiei | 0,7067 | 0,4133 | 0,2983 | 0,1225 | 0,0480 |
| Plafon teoretic (PD real) | 0,8275 | 0,6549 | 0,4923 | 0,3702 | 0,0394 |

## Decizie si impact economic

Prag de aprobare (maximizeaza profitul pe validarea B): PD sub 6,04%;
zona de examinare manuala pana la PD 9,05%.
Pe test: rata de aprobare 77,2%, neplata la aprobati 2,10%
(fata de 5,13% pe tot portofoliul acordat).

## Echitate (test)

- gen: raportul ratelor de aprobare (disparate impact) = 0,997 (pragul regulii 4/5 este 0,8)
- grupa de varsta: raportul ratelor de aprobare (disparate impact) = 0,952 (pragul regulii 4/5 este 0,8)

## Limite

- Datele sunt sintetice; efectele variabilelor noi sunt stabilite prin reguli de business, nu estimate din date reale.
- Modelul este antrenat doar pe cererile acordate (bias de selectie); vezi analiza reject inference.
- Pragurile economice (cost resurse, LGD) sunt presupuneri documentate in `crs/ml/scoring.py`.

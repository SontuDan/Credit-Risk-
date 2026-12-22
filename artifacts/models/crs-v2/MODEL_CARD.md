# Fisa modelului – crs-v2

Data antrenarii: 2026-12-22T20:41:24

## Scop

Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit
ale persoanelor fizice, ca sprijin pentru decizia ofiterului de credit. Conform EU AI Act (Anexa III 5(b)),
un astfel de sistem este cu risc ridicat; decizia finala in zona gri apartine unui om (coada manuala).

## Date

Set sintetic v1 calibrat pe Kaggle credit_risk_dataset; fisier `data\synthetic\v1\model_dataset.parquet`, SHA-256 `6b2076f2ee8892f3...`.
Randuri: {'train': 1566059, 'valid_a': 315442, 'valid_b': 337788, 'test': 145340}. Impartire pe perioade: antrenare 2021-2023, validare 2024, test 2025.
Antrenarea si validarea folosesc in plus 4 seturi generate cu acelasi proces si alte seminte (cate 1 milion de cereri fiecare); testul ramane anul 2025 din setul v1, ca la versiunile anterioare.
Genul nu este folosit ca predictor; este folosit doar la analiza echitatii.

## Arhitectura

Cinci modele de baza (scorecard WoE + regresie logistica, LightGBM, XGBoost, CatBoost, retea neuronala MLP
cu embedding), combinate prin stacking cu un meta-model logistic antrenat pe validarea B.
Ponderi: {'scorecard': 0.0, 'lightgbm': 0.393108, 'xgboost': 0.292982, 'catboost': 0.325924, 'mlp': 0.047084}.

## Performanta pe test (2025)

| Model | AUC | Gini | KS | PR-AUC | Brier |
|---|---|---|---|---|---|
| scorecard | 0.76821 | 0.53642 | 0.39627 | 0.17038 | 0.045701 |
| lightgbm | 0.83302 | 0.66603 | 0.49392 | 0.36104 | 0.039668 |
| xgboost | 0.83249 | 0.66497 | 0.49187 | 0.35881 | 0.03976 |
| catboost | 0.83097 | 0.66195 | 0.4895 | 0.36053 | 0.039623 |
| mlp | 0.81563 | 0.63126 | 0.45966 | 0.33026 | 0.040703 |
| ensemble | 0.83328 | 0.66657 | 0.4936 | 0.36332 | 0.039546 |
| incumbent | 0.70667 | 0.41334 | 0.29834 | 0.12248 | 0.047969 |
| oracle_true_pd | 0.82747 | 0.65494 | 0.49233 | 0.37017 | 0.039388 |

## Decizie si impact economic

Prag de aprobare (maximizeaza profitul pe validarea B): PD <= 0.06037;
zona de examinare manuala pana la PD <= 0.09055.
Pe test: rata de aprobare 0.7724, neplata la aprobati 0.02096
(fata de 0.05129 pe tot portofoliul acordat).

## Echitate (test)

- gender: raportul ratelor de aprobare (disparate impact) = 0.9972
- age_band: raportul ratelor de aprobare (disparate impact) = 0.9517

## Limite

- Datele sunt sintetice; efectele variabilelor noi sunt stabilite prin reguli de business, nu estimate din date reale.
- Modelul este antrenat doar pe cererile acordate (bias de selectie); vezi analiza reject inference.
- Pragurile economice (cost resurse, LGD) sunt presupuneri documentate in `crs/ml/scoring.py`.

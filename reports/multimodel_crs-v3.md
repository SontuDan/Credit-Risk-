# Pipeline multi-model peste crs-v3

Generat 2026-12-23 00:10:28 de `src/crs/ml/multimodel.py`. Date: `data\synthetic\v2\model_dataset.parquet` plus 4 seturi suplimentare (doar 2021-2024).

Randuri: train 1.444.394; valid_a 291.677; valid_b 312.925; test 134.817.

## Cum functioneaza

Nivelul 0 are doua feluri de modele. Modelele generale ale versiunii vad toate variabilele. Expertii vad doar un bloc de variabile, deci fiecare invata bine o singura parte a dosarului. Nivelul 1 este antrenat pe validarea B (2024 S2) si combina log-sansele modelelor de nivel 0. Testul (2025) nu este folosit la nicio alegere.

- `stacking_baza`: ansamblul existent al versiunii (5 modele, ponderi nenegative).
- `stacking_extins`: aceeasi metoda, pe modelele generale si pe cei 6 experti.
- `meta_gbm`: LightGBM mic peste log-sanse si contextul dosarului (`bureau_report_available`, `income_verified`, `collateral_appraised`, `has_collateral`, `client_relationship`, `dossier_completeness`, `product`). Log-sansele au restrictie monotona crescatoare, asa ca meta-modelul decide doar cat crede fiecare model in fiecare situatie.

## Rezultatul pe testul din 2025

| Model | AUC | Gini | KS | Brier | PD mediu |
|---|---|---|---|---|---|
| stacking_baza | 0,8294 | 0,6587 | 0,4883 | 0,03821 | 0,0472 |
| stacking_extins | 0,8294 | 0,6587 | 0,4884 | 0,03821 | 0,0472 |
| meta_gbm | 0,8294 | 0,6588 | 0,4882 | 0,03822 | 0,0471 |
| plafon_teoretic | 0,8665 | 0,7329 | 0,5540 | 0,03396 | 0,0487 |

## Concluzie

Combinatiile mai complexe nu imbunatatesc ansamblul de baza: cel mai bun castig de AUC este 0,0000 (stacking_extins), sub pragul de 0,002 pe care il consideram relevant. Modelele generale pe arbori vad deja toate variabilele si interactiunile dintre blocuri, asa ca expertii nu aduc informatie noua, iar meta-modelul le da pondere aproape nula. Distanta de 0,0371 pana la plafonul teoretic vine din factorii pe care datele cererii nu ii contin, nu din felul in care sunt combinate modelele. Se pastreaza ansamblul de baza, care este mai simplu.

## Modelele de nivel 0, fiecare singur, pe test

| Model | AUC | Gini | Pondere in stacking extins |
|---|---|---|---|
| scorecard | 0,7634 | 0,5269 | 0,000 |
| lightgbm | 0,8281 | 0,6562 | 0,386 |
| xgboost | 0,8287 | 0,6574 | 0,317 |
| catboost | 0,8258 | 0,6516 | 0,371 |
| mlp | 0,8060 | 0,6120 | 0,000 |
| Cererea si produsul (expert) | 0,7431 | 0,4862 | 0,000 |
| Capacitatea de plata (expert) | 0,6949 | 0,3899 | 0,000 |
| Biroul de credit (expert) | 0,6188 | 0,2376 | 0,000 |
| Istoricul intern (expert) | 0,5620 | 0,1240 | 0,000 |
| Gajul si garantia (expert) | 0,5676 | 0,1353 | 0,000 |
| Semnale de frauda (expert) | 0,5616 | 0,1231 | 0,041 |

## Ce foloseste meta-modelul (ponderea castigului)

| Intrare | Pondere |
|---|---|
| lightgbm | 0,461 |
| xgboost | 0,424 |
| catboost | 0,109 |
| Semnale de frauda (expert) | 0,002 |
| Capacitatea de plata (expert) | 0,002 |
| `product` (context) | 0,001 |
| mlp | 0,001 |
| Gajul si garantia (expert) | 0,000 |
| `dossier_completeness` (context) | 0,000 |
| Biroul de credit (expert) | 0,000 |
| Istoricul intern (expert) | 0,000 |
| Cererea si produsul (expert) | 0,000 |
| `client_relationship` (context) | 0,000 |
| `collateral_appraised` (context) | 0,000 |
| `has_collateral` (context) | 0,000 |

## Relatia cu clientul

| Valoare | N | Neplata | AUC stacking_baza | AUC stacking_extins | AUC meta_gbm | AUC plafon_teoretic |
|---|---|---|---|---|---|---|
| activ | 16.391 | 0,0302 | 0,7935 | 0,7935 | 0,7946 | 0,8497 |
| nou | 107.957 | 0,0533 | 0,8304 | 0,8305 | 0,8304 | 0,8658 |
| revenit | 10.469 | 0,0317 | 0,8164 | 0,8164 | 0,8155 | 0,8629 |

## Venit confirmat la decizie

| Valoare | N | Neplata | AUC stacking_baza | AUC stacking_extins | AUC meta_gbm | AUC plafon_teoretic |
|---|---|---|---|---|---|---|
| False | 18.183 | 0,0549 | 0,8245 | 0,8245 | 0,8251 | 0,8587 |
| True | 116.634 | 0,0479 | 0,8300 | 0,8300 | 0,8299 | 0,8676 |

## Gaj evaluat la decizie (doar cererile cu gaj)

| Valoare | N | Neplata | AUC stacking_baza | AUC stacking_extins | AUC meta_gbm | AUC plafon_teoretic |
|---|---|---|---|---|---|---|
| False | 13.107 | 0,0379 | 0,8661 | 0,8661 | 0,8659 | 0,9044 |
| True | 16.323 | 0,0425 | 0,8590 | 0,8590 | 0,8597 | 0,8937 |

## Raport de birou disponibil

| Valoare | N | Neplata | AUC stacking_baza | AUC stacking_extins | AUC meta_gbm | AUC plafon_teoretic |
|---|---|---|---|---|---|---|
| False | 4.274 | 0,0517 | 0,8050 | 0,8049 | 0,8060 | 0,8541 |
| True | 130.543 | 0,0487 | 0,8301 | 0,8302 | 0,8301 | 0,8669 |

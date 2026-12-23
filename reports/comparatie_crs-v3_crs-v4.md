# Comparatia crs-v3 si crs-v4

Generat 2026-12-23 22:00:21 de `src/crs/ml/compare_versions.py`. Setul de test: cererile acordate in 2025 din `data\synthetic\v2\model_dataset.parquet` (134.817 credite, neplata observata 0,0488).

Fiecare versiune foloseste propriul set de variabile. crs-v3 a fost antrenat pe alte date (v1, dosare complete) si nu vede gajul detaliat si istoricul intern; aici este evaluat pe dosarele v2, unde unele informatii lipsesc la decizie.

## Pe tot setul de test

| Model | AUC | Gini | KS | Brier | PD mediu | Acuratete (prag 0,5) |
|---|---|---|---|---|---|---|
| crs-v3 | 0,8294 | 0,6587 | 0,4883 | 0,03821 | 0,0472 | 0,9565 |
| crs-v4 | 0,8288 | 0,6576 | 0,4832 | 0,03826 | 0,0471 | 0,9564 |
| plafon_teoretic | 0,8665 | 0,7329 | 0,5540 | 0,03396 | 0,0487 | 0,9610 |

Acuratetea modelului trivial „toti platesc” este 0,9512. Acuratetea la pragul 0,5 depinde mult de rata mica de neplata; AUC, Gini si KS arata mai bine puterea de separare.

## Relatia cu clientul

| Valoare | N | Neplata | AUC crs-v3 | AUC crs-v4 | AUC plafon_teoretic |
|---|---|---|---|---|---|
| activ | 16.391 | 0,0302 | 0,7935 | 0,7970 | 0,8497 |
| nou | 107.957 | 0,0533 | 0,8304 | 0,8296 | 0,8658 |
| revenit | 10.469 | 0,0317 | 0,8164 | 0,8128 | 0,8629 |

## Venit confirmat la decizie

| Valoare | N | Neplata | AUC crs-v3 | AUC crs-v4 | AUC plafon_teoretic |
|---|---|---|---|---|---|
| False | 18.183 | 0,0549 | 0,8245 | 0,8248 | 0,8587 |
| True | 116.634 | 0,0479 | 0,8300 | 0,8293 | 0,8676 |

## Gaj evaluat la decizie (doar cererile cu gaj)

| Valoare | N | Neplata | AUC crs-v3 | AUC crs-v4 | AUC plafon_teoretic |
|---|---|---|---|---|---|
| False | 13.107 | 0,0379 | 0,8661 | 0,8660 | 0,9044 |
| True | 16.323 | 0,0425 | 0,8590 | 0,8591 | 0,8937 |

## Raport de birou disponibil

| Valoare | N | Neplata | AUC crs-v3 | AUC crs-v4 | AUC plafon_teoretic |
|---|---|---|---|---|---|
| False | 4.274 | 0,0517 | 0,8050 | 0,8033 | 0,8541 |
| True | 130.543 | 0,0487 | 0,8301 | 0,8296 | 0,8669 |

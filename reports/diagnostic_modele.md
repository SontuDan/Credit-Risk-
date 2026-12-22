# Diagnosticul modelelor: supra-invatare, sub-invatare si date noi

Generat: 2026-12-22T20:45:57.

Datele sintetice contin doua surse de neplata: riscul de credit (probabilitatea reala gt_true_pd) si frauda ascunsa (0,44% din creditele acordate, care nu se platesc niciodata). De aceea raportul foloseste doua repere: oracolul de credit, care cunoaste riscul real de credit dar nu si frauda, si oracolul complet, care cunoaste si frauda. Oracolul complet nu poate fi atins cu variabilele disponibile la depunerea cererii, iar un model bun poate depasi oracolul de credit daca recunoaste o parte din frauda (de exemplu prin scorul antifrauda).

Supra-invatarea (overfitting) se vede ca diferenta dintre AUC pe antrenare si AUC pe test, comparata cu aceeasi diferenta la oracolul de credit, care reflecta doar schimbarea populatiei intre perioade. Sub-invatarea (underfitting) se vede ca un AUC pe test mult sub oracolul de credit.

## Versiunea crs-v1

| Model | AUC antrenare | AUC validare A | AUC validare B | AUC test 2025 | Diferenta antrenare-test | Verdict |
|---|---|---|---|---|---|---|
| scorecard | 0.7643 | 0.76749 | 0.76669 | 0.7681 | -0.0038 | sub-invatare (departe de plafon); fara supra-invatare |
| lightgbm | 0.87077 | 0.82218 | 0.81861 | 0.8266 | 0.04417 | la nivelul riscului de credit; supra-invatare evidenta |
| xgboost | 0.86318 | 0.821 | 0.8178 | 0.82576 | 0.03742 | la nivelul riscului de credit; supra-invatare evidenta |
| catboost | 0.84462 | 0.82049 | 0.81714 | 0.82411 | 0.02051 | la nivelul riscului de credit; supra-invatare usoara |
| mlp | 0.81599 | 0.79449 | 0.78743 | 0.79777 | 0.01822 | sub-invatare (departe de plafon); supra-invatare usoara |
| ensemble | 0.86046 | 0.82343 | 0.81997 | 0.82755 | 0.03291 | la nivelul riscului de credit; supra-invatare evidenta |
| oracol_credit | 0.82124 | 0.82507 | 0.82696 | 0.82747 | -0.00623 | referinta |
| oracol_complet | 0.85864 | 0.86697 | 0.86336 | 0.86943 | -0.01079 | referinta |

Pe test, AUC al oracolului de credit este 0.82747, iar al oracolului complet 0.86943.

| Acuratete pe test 2025 | Valoare |
|---|---|
| Modelul (prag 0,5) | 0.95453 |
| Modelul trivial "toti platesc" | 0.94871 |
| Oracolul de credit (prag 0,5) | 0.95476 |
| Oracolul complet, cu frauda cunoscuta (prag 0,5) | 0.95915 |
| Plafonul Bayes complet, media max(p, 1-p) | 0.95893 |

Calibrarea pe decile (PD mediu prezis fata de rata observata):

| Decila | Prezis | Observat |
|---|---|---|
| 1 | 0.00192 | 0.00089 |
| 2 | 0.00525 | 0.0044 |
| 3 | 0.00965 | 0.00839 |
| 4 | 0.01539 | 0.01555 |
| 5 | 0.02202 | 0.02174 |
| 6 | 0.03021 | 0.03193 |
| 7 | 0.04103 | 0.04376 |
| 8 | 0.05654 | 0.05766 |
| 9 | 0.0834 | 0.08697 |
| 10 | 0.22963 | 0.24164 |

Lucrul pe date noi (set generat cu alta saminta, nevazut la antrenare):

| Set | n | Rata neplata | AUC model | AUC oracol credit | AUC oracol complet | Acuratete model | Acuratete oracol complet | Acuratete trivial | Brier |
|---|---|---|---|---|---|---|---|---|---|
| test_nou_2025 | 145,726 | 0.04964 | 0.82048 | 0.82068 | 0.86342 | 0.9554 | 0.96038 | 0.95036 | 0.039207 |
| nou_2021_2024 | 430,383 | 0.05305 | 0.81424 | 0.82168 | 0.85674 | 0.95137 | 0.95587 | 0.94695 | 0.042575 |

## Versiunea crs-v2

| Model | AUC antrenare | AUC validare A | AUC validare B | AUC test 2025 | Diferenta antrenare-test | Verdict |
|---|---|---|---|---|---|---|
| scorecard | 0.76361 | 0.76761 | 0.76679 | 0.76821 | -0.0046 | sub-invatare (departe de plafon); fara supra-invatare |
| lightgbm | 0.83728 | 0.8294 | 0.82635 | 0.83302 | 0.00426 | peste riscul de credit (prinde si o parte din frauda); fara supra-invatare |
| xgboost | 0.84456 | 0.82842 | 0.82597 | 0.83249 | 0.01207 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| catboost | 0.82744 | 0.82757 | 0.82447 | 0.83097 | -0.00353 | peste riscul de credit (prinde si o parte din frauda); fara supra-invatare |
| mlp | 0.81497 | 0.81205 | 0.80671 | 0.81563 | -0.00066 | aproape de plafon; fara supra-invatare |
| ensemble | 0.83723 | 0.82953 | 0.82662 | 0.83328 | 0.00395 | peste riscul de credit (prinde si o parte din frauda); fara supra-invatare |
| oracol_credit | 0.82124 | 0.82507 | 0.82696 | 0.82747 | -0.00623 | referinta |
| oracol_complet | 0.85864 | 0.86697 | 0.86336 | 0.86943 | -0.01079 | referinta |

Pe test, AUC al oracolului de credit este 0.82747, iar al oracolului complet 0.86943.

| Acuratete pe test 2025 | Valoare |
|---|---|
| Modelul (prag 0,5) | 0.95483 |
| Modelul trivial "toti platesc" | 0.94871 |
| Oracolul de credit (prag 0,5) | 0.95476 |
| Oracolul complet, cu frauda cunoscuta (prag 0,5) | 0.95915 |
| Plafonul Bayes complet, media max(p, 1-p) | 0.95893 |

Calibrarea pe decile (PD mediu prezis fata de rata observata):

| Decila | Prezis | Observat |
|---|---|---|
| 1 | 0.00127 | 0.00089 |
| 2 | 0.00401 | 0.0042 |
| 3 | 0.00852 | 0.00805 |
| 4 | 0.01432 | 0.01459 |
| 5 | 0.02104 | 0.02043 |
| 6 | 0.02934 | 0.03 |
| 7 | 0.04029 | 0.04114 |
| 8 | 0.0562 | 0.05931 |
| 9 | 0.08425 | 0.08965 |
| 10 | 0.23788 | 0.24467 |

Lucrul pe date noi (set generat cu alta saminta, nevazut la antrenare):

| Set | n | Rata neplata | AUC model | AUC oracol credit | AUC oracol complet | Acuratete model | Acuratete oracol complet | Acuratete trivial | Brier |
|---|---|---|---|---|---|---|---|---|---|
| test_nou_2025 | 145,726 | 0.04964 | 0.82795 | 0.82068 | 0.86342 | 0.95599 | 0.96038 | 0.95036 | 0.038632 |
| nou_2021_2024 | 430,383 | 0.05305 | 0.82125 | 0.82168 | 0.85674 | 0.9519 | 0.95587 | 0.94695 | 0.042025 |

## Comparatia versiunilor

| Versiune | AUC test 2025 | KS | Brier | Diferenta antrenare-test | AUC date noi 2025 | AUC date noi 2021-2024 | Acuratete test |
|---|---|---|---|---|---|---|---|
| crs-v1 | 0.82755 | 0.48019 | 0.039999 | 0.03291 | 0.82048 | 0.81424 | 0.95453 |
| crs-v2 | 0.83328 | 0.4936 | 0.039546 | 0.00395 | 0.82795 | 0.82125 | 0.95483 |

# Diagnosticul modelelor: supra-invatare, sub-invatare si date noi

Generat: 2026-12-23T21:58:39.

Datele sintetice contin doua surse de neplata: riscul de credit (probabilitatea reala gt_true_pd) si frauda ascunsa (0,44% din creditele acordate, care nu se platesc niciodata). De aceea raportul foloseste doua repere: oracolul de credit, care cunoaste riscul real de credit dar nu si frauda, si oracolul complet, care cunoaste si frauda. Oracolul complet nu poate fi atins cu variabilele disponibile la depunerea cererii, iar un model bun poate depasi oracolul de credit daca recunoaste o parte din frauda (de exemplu prin scorul antifrauda).

Supra-invatarea (overfitting) se vede ca diferenta dintre AUC pe antrenare si AUC pe test, comparata cu aceeasi diferenta la oracolul de credit, care reflecta doar schimbarea populatiei intre perioade. Sub-invatarea (underfitting) se vede ca un AUC pe test mult sub oracolul de credit.

## Versiunea crs-v3

| Model | AUC antrenare | AUC validare A | AUC validare B | AUC test 2025 | Diferenta antrenare-test | Verdict |
|---|---|---|---|---|---|---|
| scorecard | 0.76483 | 0.76455 | 0.76553 | 0.76343 | 0.0014 | sub-invatare (departe de plafon); fara supra-invatare |
| lightgbm | 0.84281 | 0.83031 | 0.83253 | 0.82811 | 0.0147 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| xgboost | 0.84727 | 0.83003 | 0.83259 | 0.82868 | 0.01859 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| catboost | 0.8351 | 0.82906 | 0.83177 | 0.82581 | 0.00929 | la nivelul riscului de credit; fara supra-invatare |
| mlp | 0.82068 | 0.81227 | 0.80915 | 0.80603 | 0.01465 | aproape de plafon; supra-invatare usoara |
| ensemble | 0.84287 | 0.83109 | 0.83379 | 0.82937 | 0.0135 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| oracol_credit | 0.82396 | 0.82854 | 0.83044 | 0.82396 | 0.0 | referinta |
| oracol_complet | 0.86183 | 0.86382 | 0.87133 | 0.86647 | -0.00464 | referinta |

Pe test, AUC al oracolului de credit este 0.82396, iar al oracolului complet 0.86647.

| Acuratete pe test 2025 | Valoare |
|---|---|
| Modelul (prag 0,5) | 0.95652 |
| Modelul trivial "toti platesc" | 0.95119 |
| Oracolul de credit (prag 0,5) | 0.95654 |
| Oracolul complet, cu frauda cunoscuta (prag 0,5) | 0.96097 |
| Plafonul Bayes complet, media max(p, 1-p) | 0.96129 |

Calibrarea pe decile (PD mediu prezis fata de rata observata):

| Decila | Prezis | Observat |
|---|---|---|
| 1 | 0.00123 | 0.00163 |
| 2 | 0.00395 | 0.00438 |
| 3 | 0.0081 | 0.00749 |
| 4 | 0.01353 | 0.01424 |
| 5 | 0.01978 | 0.02107 |
| 6 | 0.02758 | 0.02796 |
| 7 | 0.03794 | 0.03872 |
| 8 | 0.05291 | 0.05734 |
| 9 | 0.07914 | 0.08211 |
| 10 | 0.22779 | 0.2332 |

## Versiunea crs-v4

| Model | AUC antrenare | AUC validare A | AUC validare B | AUC test 2025 | Diferenta antrenare-test | Verdict |
|---|---|---|---|---|---|---|
| scorecard | 0.76483 | 0.76455 | 0.76553 | 0.76343 | 0.0014 | sub-invatare (departe de plafon); fara supra-invatare |
| lightgbm | 0.84174 | 0.83033 | 0.83284 | 0.82899 | 0.01275 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| xgboost | 0.84841 | 0.82979 | 0.83191 | 0.82805 | 0.02036 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| catboost | 0.82327 | 0.82657 | 0.82775 | 0.82297 | 0.0003 | la nivelul riscului de credit; fara supra-invatare |
| mlp | 0.8262 | 0.81345 | 0.8105 | 0.81023 | 0.01597 | aproape de plafon; supra-invatare usoara |
| ensemble | 0.84171 | 0.83083 | 0.83273 | 0.82879 | 0.01292 | peste riscul de credit (prinde si o parte din frauda); supra-invatare usoara |
| oracol_credit | 0.82396 | 0.82854 | 0.83044 | 0.82396 | 0.0 | referinta |
| oracol_complet | 0.86183 | 0.86382 | 0.87133 | 0.86647 | -0.00464 | referinta |

Pe test, AUC al oracolului de credit este 0.82396, iar al oracolului complet 0.86647.

| Acuratete pe test 2025 | Valoare |
|---|---|
| Modelul (prag 0,5) | 0.95644 |
| Modelul trivial "toti platesc" | 0.95119 |
| Oracolul de credit (prag 0,5) | 0.95654 |
| Oracolul complet, cu frauda cunoscuta (prag 0,5) | 0.96097 |
| Plafonul Bayes complet, media max(p, 1-p) | 0.96129 |

Calibrarea pe decile (PD mediu prezis fata de rata observata):

| Decila | Prezis | Observat |
|---|---|---|
| 1 | 0.00125 | 0.00156 |
| 2 | 0.00399 | 0.00423 |
| 3 | 0.00815 | 0.00749 |
| 4 | 0.01359 | 0.01409 |
| 5 | 0.01992 | 0.02151 |
| 6 | 0.02776 | 0.02848 |
| 7 | 0.03798 | 0.0408 |
| 8 | 0.05273 | 0.05504 |
| 9 | 0.07837 | 0.08115 |
| 10 | 0.22745 | 0.23379 |

## Comparatia versiunilor

| Versiune | AUC test 2025 | KS | Brier | Diferenta antrenare-test | AUC date noi 2025 | AUC date noi 2021-2024 | Acuratete test |
|---|---|---|---|---|---|---|---|
| crs-v3 | 0.82937 | 0.48831 | 0.038208 | 0.0135 | - | - | 0.95652 |
| crs-v4 | 0.82879 | 0.48321 | 0.038259 | 0.01292 | - | - | 0.95644 |

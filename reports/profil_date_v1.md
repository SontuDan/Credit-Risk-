# Profilul setului de date sintetic v1

Raport generat automat de `src/crs/ml/profile_data.py` la 2026-12-22 20:04. Fisierul analizat este `data/synthetic/v1/model_dataset.parquet`, in care un rand reprezinta o cerere de credit cu atributele clientului, tinta observata si adevarul de baza simulat. Coloanele `gt_*` sunt folosite exclusiv pentru diagnostic.

## 1. Forma setului de date

Setul contine 1 000 000 randuri si 62 coloane. Pentru analiza au fost citite 55 coloane, care ocupa in memorie aproximativ 213.6 MB (textul fiind incarcat ca variabile categoriale). Modelul foloseste 47 variabile: 21 numerice, 12 booleene si 14 categoriale.

| Tip Arrow | Numar coloane |
|---|---|
| large_string | 21 |
| bool | 16 |
| double | 13 |
| int64 | 11 |
| timestamp[ms] | 1 |

Din totalul cererilor, 588 941 (58.89%) au fost acordate, iar 411 059 (41.11%) nu au fost acordate (refuzate sau aprobate dar neacordate). Tinta `target_default_12m` este observata doar la cererile acordate: la acestea lipseste in 0 cazuri, iar la cererile neacordate este completata in 0 cazuri. Rata de neplata pe cererile acordate este 5.32%.

| An | Cereri | Acordate | Neplati | Rata neplata |
|---|---|---|---|---|
| 2021 | 157 090 | 94 304 | 4 974 | 5.27% |
| 2022 | 176 516 | 102 842 | 6 170 | 6.00% |
| 2023 | 197 303 | 116 307 | 6 072 | 5.22% |
| 2024 | 221 275 | 130 148 | 6 635 | 5.10% |
| 2025 | 247 816 | 145 340 | 7 455 | 5.13% |

Impartirea temporala folosita la modelare (doar cereri acordate):

| Esantion | Acordate | Neplati | Rata neplata |
|---|---|---|---|
| train 2021-2023 | 313 453 | 17 216 | 5.49% |
| valid 2024 S1 | 62 934 | 3 286 | 5.22% |
| valid 2024 S2 | 67 214 | 3 349 | 4.98% |
| test 2025 | 145 340 | 7 455 | 5.13% |
| Total | 588 941 | 31 306 | 5.32% |

## 2. Valori lipsa, coloane constante si duplicate

Dintre cele 47 variabile ale modelului, 3 au valori lipsa; celelalte sunt complete.

| Variabila | Lipsa (numar) | Lipsa (%) |
|---|---|---|
| loan_int_rate | 95 449 | 9.54% |
| person_emp_length | 27 114 | 2.71% |
| prev_max_dpd_internal | 819 669 | 81.97% |

Variabilele cu o valoare dominanta in cel putin 99% din randuri (aproape constante) sunt urmatoarele:

| Variabila | Niveluri | Valoare dominanta | Cota |
|---|---|---|---|
| restructured_24m | 2 | False | 99.56% |
| ever_stage23 | 2 | False | 99.39% |

Verificarea unicitatii arata 0 valori duplicate si 0 valori lipsa pentru `application_id`. Exista 0 randuri complet duplicate, iar daca se ignora identificatorii `application_id` si `loan_id` numarul de randuri duplicate este 0. Coloana `loan_id` lipseste la 0 credite acordate, este completata la 0 cereri neacordate si are 0 valori duplicate.

## 3. Variabile numerice

Statisticile sunt calculate pe toate cele 1 000 000 de cereri, ignorand valorile lipsa. Ultima coloana arata cota valorilor aflate in afara intervalului [Q1 - 1,5*IQR; Q3 + 1,5*IQR].

| Variabila | Min | P1 | P25 | Mediana | P75 | P99 | Max | Medie | Std | Asimetrie | Outlieri IQR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| loan_amnt | 500.000 | 1 125.000 | 4 900.000 | 8 125.000 | 12 750.000 | 29 800.000 | 35 000.000 | 9 627.514 | 6 414.891 | 1.206 | 3.52% |
| term_months | 3.000 | 3.000 | 18.000 | 24.000 | 48.000 | 84.000 | 84.000 | 32.167 | 17.786 | 0.589 | 0.00% |
| loan_int_rate | 5.420 | 5.420 | 8.020 | 11.030 | 13.400 | 18.550 | 23.220 | 11.017 | 3.246 | 0.211 | 0.05% |
| person_age | 20.000 | 20.000 | 24.000 | 26.000 | 31.000 | 50.000 | 83.000 | 27.963 | 6.400 | 1.774 | 4.17% |
| person_income | 4 000.000 | 13 700.000 | 38 400.000 | 56 000.000 | 81 000.000 | 238 400.000 | 2.88e+06 | 67 219.113 | 54 867.244 | 9.781 | 4.87% |
| income_confirmed | 0.000 | 5 700.000 | 27 900.000 | 43 200.000 | 64 800.000 | 196 600.000 | 2.86e+06 | 52 480.113 | 46 266.723 | 9.798 | 4.74% |
| income_confirmed_ratio | 0.0008 | 0.157 | 0.702 | 0.834 | 0.915 | 0.992 | 1.000 | 0.778 | 0.189 | -1.442 | 5.73% |
| person_emp_length | 0.000 | 0.000 | 2.000 | 4.000 | 7.000 | 18.000 | 44.000 | 4.889 | 3.977 | 1.285 | 2.75% |
| cb_person_cred_hist_length | 2.000 | 2.000 | 3.000 | 5.000 | 8.000 | 18.010 | 35.000 | 6.058 | 4.136 | 1.610 | 3.84% |
| loan_percent_income | 0.000 | 0.020 | 0.090 | 0.150 | 0.230 | 0.530 | 1.300 | 0.172 | 0.114 | 1.286 | 2.81% |
| bureau_inquiries_6m | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 4.000 | 10.000 | 0.721 | 0.897 | 1.409 | 4.51% |
| bureau_active_loans | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 3.000 | 7.000 | 0.701 | 0.838 | 1.194 | 3.43% |
| existing_debt_payment | 0.000 | 0.000 | 0.000 | 54.265 | 311.080 | 1 605.781 | 33 402.140 | 215.882 | 393.676 | 9.743 | 5.85% |
| prev_applications_internal | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 2.000 | 4.000 | 0.200 | 0.451 | 2.273 | 18.03% |
| refusals_12m | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 2.000 | 5.000 | 0.138 | 0.379 | 2.856 | 12.66% |
| own_contribution_pct | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.290 | 0.300 | 0.027 | 0.072 | 2.476 | 13.67% |
| monthly_payment | 8.160 | 39.180 | 192.410 | 341.430 | 584.510 | 1 954.502 | 3 252.430 | 456.176 | 392.212 | 2.118 | 5.95% |
| dsti | 0.0002 | 0.013 | 0.085 | 0.150 | 0.250 | 1.150 | 430.260 | 0.212 | 0.594 | 442.133 | 6.21% |
| fraud_score | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 7.000 | 0.537 | 0.694 | 1.256 | 1.06% |
| dependents_under18 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 5.000 | 0.428 | 0.761 | 2.123 | 2.60% |
| dependents_over18 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0.106 | 0.328 | 3.150 | 9.97% |

Verificarea valorilor imposibile sau neplauzibile este prezentata mai jos. Regulile de tip "imposibil" (sume negative, varsta in afara intervalului 18-100, rapoarte negative) ar trebui sa aiba zero cazuri; regulile de tip "neplauzibil" (de exemplu DSTI peste 1) semnaleaza cazuri extreme, posibile dar rare in practica.

| Regula | Randuri | Cota |
|---|---|---|
| loan_amnt < 0 | 0 | 0.000% |
| person_income < 0 | 0 | 0.000% |
| person_income = 0 | 0 | 0.000% |
| income_confirmed < 0 | 0 | 0.000% |
| existing_debt_payment < 0 | 0 | 0.000% |
| monthly_payment <= 0 | 0 | 0.000% |
| person_age < 18 sau > 100 | 0 | 0.000% |
| dsti < 0 | 0 | 0.000% |
| dsti > 1 (rata depaseste venitul confirmat) | 13 263 | 1.326% |
| dsti > 5 | 520 | 0.052% |
| income_confirmed_ratio < 0 sau > 1 | 0 | 0.000% |
| income_confirmed > person_income | 0 | 0.000% |
| own_contribution_pct < 0 sau > 1 | 0 | 0.000% |
| loan_percent_income < 0 | 0 | 0.000% |
| loan_int_rate <= 0 sau > 40 | 0 | 0.000% |
| term_months <= 0 | 0 | 0.000% |
| fraud_score in afara 0-7 | 0 | 0.000% |
| person_emp_length < 0 | 0 | 0.000% |
| person_emp_length > varsta - 14 | 0 | 0.000% |
| cb_person_cred_hist_length < 0 | 0 | 0.000% |
| cb_person_cred_hist_length > varsta - 18 | 73 404 | 7.340% |
| contoare negative (interogari, credite, cereri, refuzuri, intretinuti) | 0 | 0.000% |

## 4. Variabile categoriale si booleene

Pentru fiecare nivel se prezinta cota in totalul cererilor, numarul de credite acordate, numarul de neplati si rata de neplata (doar pe cererile acordate). Nivelurile cu o cota sub 0,5% sunt marcate cu "rar". Valorile lipsa apar ca `(lipsa)`.

### `restructured_24m` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 99.56% | 588 941 | 31 306 | 5.32% |  |
| True | 0.44% | 0 | 0 | - | rar |

### `ever_stage23` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 99.39% | 588 941 | 31 306 | 5.32% |  |
| True | 0.61% | 0 | 0 | - |  |

### `has_collateral` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 77.01% | 448 131 | 25 024 | 5.58% |  |
| True | 22.99% | 140 810 | 6 282 | 4.46% |  |

### `has_guarantor` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 85.54% | 500 182 | 27 522 | 5.50% |  |
| True | 14.46% | 88 759 | 3 784 | 4.26% |  |

### `is_resident` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| True | 97.99% | 576 994 | 30 656 | 5.31% |  |
| False | 2.01% | 11 947 | 650 | 5.44% |  |

### `flag_shared_phone` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 97.75% | 576 316 | 29 828 | 5.18% |  |
| True | 2.25% | 12 625 | 1 478 | 11.71% |  |

### `flag_shared_guarantor` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 98.82% | 582 415 | 30 417 | 5.22% |  |
| True | 1.18% | 6 526 | 889 | 13.62% |  |

### `flag_multi_approvals_3d` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 98.80% | 582 381 | 30 344 | 5.21% |  |
| True | 1.20% | 6 560 | 962 | 14.66% |  |

### `flag_partner_complaints` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 97.83% | 576 455 | 30 259 | 5.25% |  |
| True | 2.17% | 12 486 | 1 047 | 8.39% |  |

### `flag_holiday_application` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 85.58% | 504 663 | 26 266 | 5.20% |  |
| True | 14.42% | 84 278 | 5 040 | 5.98% |  |

### `flag_recent_refusal` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 87.34% | 516 279 | 26 988 | 5.23% |  |
| True | 12.66% | 72 662 | 4 318 | 5.94% |  |

### `flag_online_application` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| False | 80.17% | 477 401 | 24 191 | 5.07% |  |
| True | 19.83% | 111 540 | 7 115 | 6.38% |  |

### `channel` (cardinalitate 3, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| filiala | 72.27% | 431 514 | 21 362 | 4.95% |  |
| online | 19.83% | 111 540 | 7 115 | 6.38% |  |
| partener | 7.90% | 45 887 | 2 829 | 6.17% |  |

### `product` (cardinalitate 6, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| Consum | 47.17% | 279 202 | 15 394 | 5.51% |  |
| Business | 17.50% | 115 728 | 3 142 | 2.71% |  |
| Refinantare | 15.99% | 87 615 | 5 047 | 5.76% |  |
| HIL | 11.08% | 62 058 | 4 716 | 7.60% |  |
| Online Cash | 5.68% | 28 968 | 2 318 | 8.00% |  |
| Auto | 2.59% | 15 370 | 689 | 4.48% |  |

### `loan_intent` (cardinalitate 6, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| EDUCATION | 19.86% | 123 045 | 6 288 | 5.11% |  |
| MEDICAL | 18.61% | 99 673 | 6 491 | 6.51% |  |
| VENTURE | 17.50% | 115 728 | 3 142 | 2.71% |  |
| PERSONAL | 16.97% | 100 822 | 5 622 | 5.58% |  |
| DEBTCONSOLIDATION | 15.99% | 87 615 | 5 047 | 5.76% |  |
| HOMEIMPROVEMENT | 11.08% | 62 058 | 4 716 | 7.60% |  |

### `loan_grade` (cardinalitate 7, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| A | 33.00% | 233 095 | 6 634 | 2.85% |  |
| B | 32.12% | 205 075 | 9 873 | 4.81% |  |
| C | 19.86% | 108 327 | 7 977 | 7.36% |  |
| D | 11.14% | 33 168 | 4 942 | 14.90% |  |
| E | 2.95% | 7 544 | 1 400 | 18.56% |  |
| F | 0.74% | 1 628 | 394 | 24.20% |  |
| G | 0.20% | 104 | 86 | 82.69% | rar |

### `currency` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| MDL | 95.33% | 560 244 | 29 933 | 5.34% |  |
| EUR | 4.67% | 28 697 | 1 373 | 4.78% |  |

### `interest_type` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| fix | 85.01% | 501 235 | 26 666 | 5.32% |  |
| flotant | 14.99% | 87 706 | 4 640 | 5.29% |  |

### `person_home_ownership` (cardinalitate 4, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| RENT | 50.60% | 256 837 | 16 644 | 6.48% |  |
| MORTGAGE | 41.21% | 275 325 | 14 041 | 5.10% |  |
| OWN | 7.85% | 54 967 | 510 | 0.93% |  |
| OTHER | 0.34% | 1 812 | 111 | 6.13% | rar |

### `cb_person_default_on_file` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| N | 82.30% | 518 989 | 24 223 | 4.67% |  |
| Y | 17.70% | 69 952 | 7 083 | 10.13% |  |

### `ext_max_dpd_12m` (cardinalitate 4, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| 0 | 79.66% | 515 469 | 25 748 | 5.00% |  |
| 1-30 | 12.68% | 73 472 | 5 558 | 7.56% |  |
| 31-60 | 5.01% | 0 | 0 | - |  |
| 60+ | 2.66% | 0 | 0 | - |  |

### `prev_max_dpd_internal` (cardinalitate 5, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| (lipsa) | 81.97% | 490 487 | 26 727 | 5.45% |  |
| 0 | 14.05% | 83 982 | 3 740 | 4.45% |  |
| 1-30 | 2.52% | 14 472 | 839 | 5.80% |  |
| 31-60 | 0.92% | 0 | 0 | - |  |
| 60+ | 0.54% | 0 | 0 | - |  |

### `marital_status` (cardinalitate 4, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| necasatorit | 64.43% | 378 031 | 20 114 | 5.32% |  |
| casatorit | 32.31% | 191 498 | 10 157 | 5.30% |  |
| divortat | 2.72% | 16 260 | 870 | 5.35% |  |
| vaduv | 0.55% | 3 152 | 165 | 5.23% |  |

### `region` (cardinalitate 5, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| Chisinau | 29.98% | 177 320 | 9 303 | 5.25% |  |
| Nord | 25.02% | 147 189 | 7 893 | 5.36% |  |
| Centru | 24.98% | 146 829 | 7 929 | 5.40% |  |
| Sud | 14.99% | 88 104 | 4 671 | 5.30% |  |
| UTA Gagauzia | 5.03% | 29 499 | 1 510 | 5.12% |  |

### `locality_type` (cardinalitate 2, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| rural | 50.22% | 294 283 | 16 099 | 5.47% |  |
| urban | 49.78% | 294 658 | 15 207 | 5.16% |  |

### `employment_type` (cardinalitate 4, suma cotelor 100.00%)

| Nivel | Cota | Acordate | Neplati | Rata neplata | Marcaj |
|---|---|---|---|---|---|
| salariat | 79.05% | 489 694 | 24 226 | 4.95% |  |
| independent | 13.99% | 74 370 | 4 826 | 6.49% |  |
| fara_loc_de_munca | 6.83% | 24 430 | 2 234 | 9.14% |  |
| pensionar | 0.13% | 447 | 20 | 4.47% | rar |

In total, 4 niveluri au o cota sub 0,5%: `restructured_24m`=True (0.44%); `loan_grade`=G (0.20%); `person_home_ownership`=OTHER (0.34%); `employment_type`=pensionar (0.13%).

## 5. Puterea predictiva univariata (acordate 2021-2023)

Calculul foloseste 313 453 credite acordate in perioada 2021-2023, cu rata de neplata 5.49%. Valoarea informationala (IV) se calculeaza pe 10 bine cuantilice pentru variabilele numerice (lipsa formeaza un bin separat) si pe niveluri pentru cele categoriale si booleene, cu o corectie de 0,5 in fiecare celula. AUC-ul univariat este orientat, adica max(AUC, 1-AUC); pentru variabilele numerice scorul este valoarea bruta (lipsa inlocuita cu mediana), iar pentru cele categoriale scorul este rata de neplata a nivelului. Directia "+" inseamna ca valorile mai mari cresc riscul. Marcajul "suspect de scurgere de informatie" se aplica pentru IV > 0,5, iar "slab" pentru IV < 0,02.

| Loc | Variabila | Tip | IV | AUC orientat | Directie | Marcaj |
|---|---|---|---|---|---|---|
| 1 | loan_grade | categoriala | 0.3481 | 0.6521 | + |  |
| 2 | loan_int_rate | numerica | 0.2951 | 0.6499 | + |  |
| 3 | person_home_ownership | categoriala | 0.1670 | 0.5662 | + |  |
| 4 | income_confirmed | numerica | 0.1588 | 0.6134 | - |  |
| 5 | person_income | numerica | 0.1264 | 0.5991 | - |  |
| 6 | product | categoriala | 0.1003 | 0.5746 | + |  |
| 7 | loan_intent | categoriala | 0.0971 | 0.5759 | + |  |
| 8 | dsti | numerica | 0.0966 | 0.5878 | + |  |
| 9 | cb_person_default_on_file | categoriala | 0.0956 | 0.5570 | + |  |
| 10 | fraud_score | numerica | 0.0675 | 0.5402 | + |  |
| 11 | loan_percent_income | numerica | 0.0667 | 0.5684 | + |  |
| 12 | bureau_inquiries_6m | numerica | 0.0351 | 0.5407 | + |  |
| 13 | income_confirmed_ratio | numerica | 0.0344 | 0.5446 | - |  |
| 14 | employment_type | categoriala | 0.0336 | 0.5342 | + |  |
| 15 | ext_max_dpd_12m | categoriala | 0.0250 | 0.5280 | + |  |
| 16 | flag_shared_phone | booleana | 0.0242 | 0.5136 | + |  |
| 17 | flag_multi_approvals_3d | booleana | 0.0225 | 0.5100 | + |  |
| 18 | channel | categoriala | 0.0145 | 0.5275 | + | slab |
| 19 | flag_shared_guarantor | booleana | 0.0141 | 0.5076 | + | slab |
| 20 | term_months | numerica | 0.0136 | 0.5152 | - | slab |
| 21 | existing_debt_payment | numerica | 0.0123 | 0.5057 | - | slab |
| 22 | loan_amnt | numerica | 0.0123 | 0.5056 | - | slab |
| 23 | has_collateral | booleana | 0.0116 | 0.5222 | + | slab |
| 24 | own_contribution_pct | numerica | 0.0099 | 0.5199 | + | slab |
| 25 | flag_online_application | booleana | 0.0096 | 0.5198 | + | slab |
| 26 | has_guarantor | booleana | 0.0084 | 0.5157 | + | slab |
| 27 | flag_partner_complaints | booleana | 0.0055 | 0.5059 | + | slab |
| 28 | person_emp_length | numerica | 0.0052 | 0.5077 | - | slab |
| 29 | monthly_payment | numerica | 0.0049 | 0.5160 | + | slab |
| 30 | person_age | numerica | 0.0040 | 0.5073 | - | slab |
| 31 | flag_holiday_application | booleana | 0.0025 | 0.5089 | + | slab |
| 32 | prev_max_dpd_internal | categoriala | 0.0025 | 0.5068 | + | slab |
| 33 | refusals_12m | numerica | 0.0024 | 0.5073 | + | slab |
| 34 | bureau_active_loans | numerica | 0.0022 | 0.5113 | + | slab |
| 35 | flag_recent_refusal | booleana | 0.0021 | 0.5074 | + | slab |
| 36 | cb_person_cred_hist_length | numerica | 0.0018 | 0.5081 | - | slab |
| 37 | prev_applications_internal | numerica | 0.0018 | 0.5055 | - | slab |
| 38 | locality_type | categoriala | 0.0012 | 0.5085 | + | slab |
| 39 | currency | categoriala | 0.000668 | 0.5027 | + | slab |
| 40 | dependents_under18 | numerica | 0.000649 | 0.5020 | + | slab |
| 41 | region | categoriala | 0.000347 | 0.5049 | + | slab |
| 42 | is_resident | booleana | 0.000283 | 0.5012 | + | slab |
| 43 | dependents_over18 | numerica | 0.000261 | 0.5004 | + | slab |
| 44 | marital_status | categoriala | 5.73e-05 | 0.5018 | + | slab |
| 45 | interest_type | categoriala | 1.08e-05 | 0.5006 | + | slab |
| 46 | restructured_24m | booleana | 0.0000 | 0.5000 | + | slab |
| 47 | ever_stage23 | booleana | 0.0000 | 0.5000 | + | slab |

## 6. Verificarea scurgerii de informatie

Toate cele 47 variabile ale modelului descriu cererea, clientul si istoricul acestuia la momentul depunerii (sume, termen, venituri, istoric de birou, indicatori antifrauda calculati la cerere). Niciuna nu este o variabila ulterioara rezultatului: nu exista informatii despre plati, intarzieri dupa acordare, decizie sau identificatorul creditului. Variabilele `refusals_12m`, `flag_recent_refusal` si `prev_max_dpd_internal` se refera la cereri si credite anterioare, nu la cererea curenta. Nicio variabila nu depaseste pragul IV de 0,5 (vezi sectiunea 5), ceea ce confirma lipsa unei scurgeri evidente.

Coloanele din `model_dataset` care nu fac parte din lista de variabile (15) si motivul excluderii:

| Coloana | Motivul excluderii |
|---|---|
| `application_id` | identificator al cererii, fara continut predictiv |
| `client_id` | identificator al clientului, fara continut predictiv |
| `application_date` | data calendaristica; folosita doar pentru impartirea pe perioade |
| `application_seq` | numar de ordine tehnic al cererii |
| `incumbent_pd` | PD-ul modelului existent al institutiei; reper de comparatie, nu variabila de intrare |
| `review_type` | tipul examinarii (automat/manual) rezulta din procesul de decizie |
| `decision` | decizia institutiei, ulterioara cererii; ar introduce scurgere de informatie |
| `refusal_reason` | motivul refuzului, rezultat al deciziei |
| `gender` | atribut protejat; folosit doar la analiza echitatii |
| `loan_id` | identificator al creditului, exista doar dupa acordare |
| `target_default_12m` | variabila tinta |
| `gt_true_pd` | adevar de baza (PD real simulat); doar pentru diagnostic |
| `gt_true_default_12m` | adevar de baza (neplata simulata, inclusiv pentru cererile neacordate) |
| `gt_is_fraud` | adevar de baza privind frauda; doar pentru diagnostic |
| `is_disbursed` | indicator de acordare; defineste populatia pe care tinta este observata |

## 7. Stabilitatea in timp (PSI 2021-2023 fata de 2025)

Indicele de stabilitate a populatiei (PSI) compara distributia fiecarei variabile in 2021-2023 cu cea din 2025, folosind 10 bine cuantilice definite pe perioada de referinta (sau nivelurile, pentru variabilele categoriale). Se raporteaza atat pe toate cererile (populatia care solicita credit), cat si doar pe cererile acordate. Pragurile uzuale sunt 0,10 (schimbare moderata) si 0,25 (schimbare semnificativa).

| Variabila | PSI toate cererile | PSI acordate | Marcaj |
|---|---|---|---|
| prev_applications_internal | 0.2989 | 0.2951 | instabil (>0,25) |
| prev_max_dpd_internal | 0.2810 | 0.2782 | instabil (>0,25) |
| cb_person_cred_hist_length | 0.0245 | 0.0234 |  |
| person_emp_length | 0.0162 | 0.0142 |  |
| refusals_12m | 0.0117 | 0.0113 |  |
| flag_recent_refusal | 0.0102 | 0.0101 |  |
| person_age | 0.0102 | 0.0095 |  |
| ever_stage23 | 0.0069 | 0.0000 |  |
| restructured_24m | 0.0056 | 0.0000 |  |
| fraud_score | 0.0025 | 0.0027 |  |
| person_income | 0.000812 | 0.000441 |  |
| income_confirmed | 0.000696 | 0.000318 |  |
| loan_percent_income | 0.000587 | 0.000306 |  |
| loan_grade | 6.28e-05 | 0.000281 |  |
| existing_debt_payment | 0.000251 | 9.88e-05 |  |
| dsti | 0.000217 | 9.02e-05 |  |
| bureau_inquiries_6m | 3.05e-05 | 0.000203 |  |
| loan_int_rate | 5.57e-05 | 0.000164 |  |
| monthly_payment | 5.82e-05 | 0.000154 |  |
| person_home_ownership | 3.07e-05 | 0.000125 |  |
| income_confirmed_ratio | 5.78e-05 | 8.68e-05 |  |
| dependents_under18 | 4.32e-05 | 7.95e-05 |  |
| locality_type | 1.78e-05 | 7.09e-05 |  |
| loan_amnt | 6.55e-05 | 4.32e-05 |  |
| marital_status | 3.14e-05 | 6.35e-05 |  |
| region | 3.56e-05 | 6.17e-05 |  |
| bureau_active_loans | 5.06e-05 | 5.81e-05 |  |
| term_months | 2.51e-05 | 5.5e-05 |  |
| employment_type | 1.57e-05 | 4.92e-05 |  |
| cb_person_default_on_file | 1.18e-06 | 4.41e-05 |  |
| product | 1.03e-05 | 4.2e-05 |  |
| loan_intent | 9.5e-06 | 3.49e-05 |  |
| ext_max_dpd_12m | 2.02e-06 | 2.73e-05 |  |
| has_collateral | 9.78e-06 | 1.04e-05 |  |
| flag_multi_approvals_3d | 9.33e-06 | 1.56e-06 |  |
| dependents_over18 | 5.96e-07 | 7.66e-06 |  |
| own_contribution_pct | 3.13e-06 | 5.86e-06 |  |
| is_resident | 3.86e-08 | 5.83e-06 |  |
| channel | 6.9e-07 | 5.42e-06 |  |
| flag_shared_guarantor | 2.38e-06 | 5.14e-06 |  |
| flag_holiday_application | 6.55e-09 | 5.03e-06 |  |
| currency | 2.92e-06 | 1.27e-06 |  |
| flag_online_application | 6.26e-08 | 1.82e-06 |  |
| interest_type | 3.46e-08 | 1.77e-06 |  |
| flag_partner_complaints | 1.9e-07 | 1.73e-06 |  |
| flag_shared_phone | 5.97e-07 | 6.47e-07 |  |
| has_guarantor | 1.67e-07 | 2.5e-07 |  |

## 8. Corelatii intre variabilele numerice

Corelatia Spearman a fost calculata pe un esantion aleator de 200 000 de cereri (toate cererile, nu doar cele acordate). 
Exista 2 perechi cu |rho| > 0,8:

| Variabila A | Variabila B | Spearman |
|---|---|---|
| bureau_active_loans | existing_debt_payment | 0.937 |
| person_income | income_confirmed | 0.879 |

Pentru context, cele mai puternice 10 corelatii sunt:

| Variabila A | Variabila B | Spearman |
|---|---|---|
| bureau_active_loans | existing_debt_payment | 0.937 |
| person_income | income_confirmed | 0.879 |
| person_age | cb_person_cred_hist_length | 0.785 |
| loan_amnt | monthly_payment | 0.706 |
| loan_amnt | loan_percent_income | 0.647 |
| term_months | monthly_payment | -0.548 |
| monthly_payment | dsti | 0.547 |
| loan_percent_income | dsti | 0.526 |
| bureau_active_loans | dsti | 0.483 |
| refusals_12m | fraud_score | 0.477 |

Pentru variabilele categoriale si booleene s-a calculat coeficientul V al lui Cramer pe acelasi esantion. 
Exista 1 perechi cu V > 0,8, ceea ce indica variabile redundante (una este, practic, o recodificare a celeilalte):

| Variabila A | Variabila B | V Cramer |
|---|---|---|
| flag_online_application | channel | 1.000 |

## 9. Concluzii

### Diagnostic pe adevarul de baza (2025, credite acordate)

| Indicator | Valoare |
|---|---|
| Credite acordate in 2025 | 145 340 |
| Rata de neplata observata | 5.13% |
| Media PD-ului real (gt_true_pd) | 4.69% |
| AUC al gt_true_pd (plafon teoretic) | 0.8275 |
| Acuratete Bayes asteptata, mean(max(p, 1-p)) | 95.88% |
| Acuratete Bayes realizata (prag 0,5 pe gt_true_pd) | 95.48% |
| Acuratete "mereu fara neplata" | 94.87% |
| Cota creditelor cu PD real >= 0,5 | 0.988% |
| AUC al modelului existent (incumbent_pd) | 0.7067 |
| Acordul dintre tinta si gt_true_default_12m | 100.00% |
| Cota fraudelor reale (gt_is_fraud) | 0.442% |
| Rata neplata / PD real mediu la fraude | 100.00% / 4.28% |
| Rata neplata / PD real mediu fara fraude | 4.71% / 4.70% |

Rata de neplata observata (5.13%) este mai mare decat media PD-ului real (4.69%). Diferenta provine din fraude: la cererile frauduloase rata de neplata este 100.00%, in timp ce PD-ul real mediu este 4.28%; fara fraude, rata observata (4.71%) si PD-ul real mediu (4.70%) sunt apropiate. Prin urmare, `gt_true_pd` nu include componenta de frauda, iar AUC-ul sau este un plafon aproximativ, nu unul strict.

### Probleme de calitate a datelor

- Unicitate: 0 duplicate de `application_id`, 0 randuri complet duplicate si 0 duplicate daca se ignora identificatorii.
- Valori lipsa: `loan_int_rate` (9.54%), `person_emp_length` (2.71%), `prev_max_dpd_internal` (81.97%); tratamentul lor (imputare sau indicator de lipsa) trebuie stabilit explicit in pregatirea datelor.
- Valori extreme sau neplauzibile: dsti > 1 (rata depaseste venitul confirmat): 13 263 randuri; dsti > 5: 520 randuri; cb_person_cred_hist_length > varsta - 18: 73 404 randuri.
- Distributii foarte asimetrice: `dsti` (asimetrie 442.1, outlieri IQR 6.21%), `income_confirmed` (asimetrie 9.8, outlieri IQR 4.74%), `person_income` (asimetrie 9.8, outlieri IQR 4.87%), `existing_debt_payment` (asimetrie 9.7, outlieri IQR 5.85%); pentru modelele liniare sunt recomandate transformari logaritmice sau binarea, iar modelele pe arbori nu sunt afectate.
- Variabile aproape constante: `restructured_24m` (99.56%), `ever_stage23` (99.39%).
- Niveluri rare (< 0,5%): 4, care pot necesita grupare pentru modelele liniare.
- Reguli de excludere ale politicii de creditare: urmatoarele niveluri apar in cereri, dar nu sunt niciodata acordate, deci modelul nu le vede in invatare si nu poate estima riscul lor: `restructured_24m`=True (0.44% din cereri), `ever_stage23`=True (0.61% din cereri), `ext_max_dpd_12m`=31-60 (5.01% din cereri), `ext_max_dpd_12m`=60+ (2.66% din cereri), `prev_max_dpd_internal`=31-60 (0.92% din cereri), `prev_max_dpd_internal`=60+ (0.54% din cereri). Aceste cazuri trebuie tratate prin reguli de politica, nu prin model.
- Variabile categoriale redundante (V Cramer > 0,8): `flag_online_application`~`channel` (1.00).

### Ce conteaza pentru modelare

- Dezechilibrul clasei: rata de neplata pe creditele acordate este 5.32% (in 2025: 5.13%), deci acuratetea nu este o metrica utila; modelul trivial "mereu fara neplata" are deja 94.87% acuratete in 2025. Se recomanda AUC, Gini, PR-AUC, Brier si calibrarea.
- Zgomotul ireductibil: chiar cunoscand PD-ul real, AUC-ul maxim realizabil in 2025 este 0.8275, iar acuratetea Bayes asteptata este 95.88%, practic egala cu cea a modelului trivial (94.87%), deoarece doar 0.988% dintre credite au PD real peste 0,5. Un model cu AUC apropiat de 0.827 este, practic, optimal; modelul existent atinge 0.7067.
- Cele mai informative variabile (IV) sunt: `loan_grade` (0.348), `loan_int_rate` (0.295), `person_home_ownership` (0.167), `income_confirmed` (0.159), `person_income` (0.126).
- Variabile slabe (IV < 0,02): 30 (`channel`, `flag_shared_guarantor`, `term_months`, `existing_debt_payment`, `loan_amnt`, `has_collateral`, `own_contribution_pct`, `flag_online_application`, `has_guarantor`, `flag_partner_complaints`, `person_emp_length`, `monthly_payment`, `person_age`, `flag_holiday_application`, `prev_max_dpd_internal`, `refusals_12m`, `bureau_active_loans`, `flag_recent_refusal`, `cb_person_cred_hist_length`, `prev_applications_internal`, `locality_type`, `currency`, `dependents_under18`, `region`, `is_resident`, `dependents_over18`, `marital_status`, `interest_type`, `restructured_24m`, `ever_stage23`); pot fi pastrate in modelele pe arbori, dar sunt candidate la eliminare in scorecard.
- Nicio variabila nu depaseste IV 0,5, deci nu exista semne de scurgere de informatie; coloanele de decizie si `gt_*` sunt excluse.
- Stabilitate: 2 variabile au PSI > 0,10 si 2 au PSI > 0,25 intre 2021-2023 si 2025; acestea trebuie monitorizate si justifica validarea out-of-time pe 2024 si testarea pe 2025.
- Multicoliniaritate: 2 perechi numerice cu |Spearman| > 0,8 (bureau_active_loans~existing_debt_payment, person_income~income_confirmed); pentru regresia logistica se recomanda pastrarea unei singure variabile din fiecare pereche.
- Selectia la acordare: tinta este observata doar pentru 58.89% dintre cereri; modelul invata pe populatia acordata, ceea ce introduce o deplasare de selectie (reject inference nu este aplicat).


_Durata rularii: 83.6 secunde._

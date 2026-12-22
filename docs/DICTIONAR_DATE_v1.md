# Dictionarul de date – setul sintetic v1

Generat automat din `src/synth/schema.py`. Nu se editeaza manual.

## clients

Granularitate: un rand = un client.

| Coloana | Tip | Descriere |
|---|---|---|
| `client_id` | text | Identificatorul clientului (cheie primara). |
| `gender` | text | Genul: M sau F. Nu influenteaza riscul simulat; se foloseste la analiza echitatii. |
| `birth_date` | data | Data nasterii, derivata din varsta la prima cerere. |
| `marital_status` | text | Starea civila: necasatorit, casatorit, divortat, vaduv. |
| `dependents_under18` | intreg | Numarul persoanelor in intretinere sub 18 ani. |
| `dependents_over18` | intreg | Numarul membrilor familiei peste 18 ani in intretinere. |
| `region` | text | Regiunea: Chisinau, Nord, Centru, Sud, UTA Gagauzia. |
| `locality_type` | text | Mediul de resedinta: urban sau rural. |
| `is_resident` | boolean | Clientul este rezident al Republicii Moldova. |
| `debtor_type` | intreg | Tipul debitorului conform raportului BNM: 21 persoana fizica rezidenta, 22 nerezidenta. |
| `employment_type` | text | Tipul ocuparii: salariat, independent, pensionar, fara_loc_de_munca. |
| `is_blacklisted` | boolean | Clientul figureaza in lista neagra interna. |
| `first_application_date` | data | Data primei cereri a clientului. |

## applications

Granularitate: un rand = o cerere de credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `application_id` | text | Identificatorul cererii (cheie primara), atribuit in ordinea datei. |
| `client_id` | text | Clientul care a depus cererea (cheie straina catre clients). |
| `application_date` | data | Data depunerii cererii (2021-01-01 ... 2025-12-31). |
| `application_seq` | intreg | Numarul de ordine al cererii pentru acelasi client (1 = prima cerere). |
| `channel` | text | Canalul de depunere: filiala, online, partener. |
| `product` | text | Produsul: Consum, Online Cash, Auto, HIL, Business, Refinantare. |
| `loan_intent` | text | Scopul creditului (Kaggle): EDUCATION, MEDICAL, VENTURE, PERSONAL, HOMEIMPROVEMENT, DEBTCONSOLIDATION. |
| `loan_grade` | text | Clasa de risc atribuita de creditor (Kaggle): A (cel mai bun) ... G. |
| `loan_amnt` | numar | Suma solicitata, in unitatile monetare ale setului Kaggle. |
| `term_months` | intreg | Termenul creditului, in luni. |
| `currency` | text | Valuta: MDL sau EUR. |
| `interest_type` | text | Tipul dobanzii: fix sau flotant. |
| `loan_int_rate` | numar | Rata anuala a dobanzii, %. Lipsa in ~9,6% din cazuri, ca in Kaggle. |
| `person_age` | intreg | Varsta solicitantului la data cererii. |
| `person_income` | numar | Venitul anual declarat. |
| `income_confirmed` | numar | Venitul anual confirmat documentar. |
| `income_confirmed_ratio` | numar | Raportul venit confirmat / venit declarat. |
| `person_emp_length` | numar | Vechimea in munca, ani. Lipsa in ~2,7% din cazuri, ca in Kaggle. |
| `person_home_ownership` | text | Situatia locativa (Kaggle): RENT, OWN, MORTGAGE, OTHER. |
| `cb_person_default_on_file` | text | Neplata istorica in biroul de credit (Kaggle): Y sau N. |
| `cb_person_cred_hist_length` | intreg | Durata istoricului de credit, ani. |
| `loan_percent_income` | numar | Suma solicitata / venitul anual declarat. |
| `bureau_inquiries_6m` | intreg | Numarul interogarilor la biroul de credit in ultimele 6 luni. |
| `bureau_active_loans` | intreg | Numarul creditelor active la alti creditori. |
| `existing_debt_payment` | numar | Plata lunara pentru datoriile existente. |
| `ext_max_dpd_12m` | text | Intarzierea maxima la alti creditori in ultimele 12 luni: 0, 1-30, 31-60, 60+. |
| `prev_applications_internal` | intreg | Numarul cererilor anterioare la aceeasi institutie. |
| `prev_max_dpd_internal` | text | Intarzierea maxima interna anterioara (doar clienti repetati): 0, 1-30, 31-60, 60+. |
| `restructured_24m` | boolean | Credit restructurat la aceeasi institutie in ultimele 24 de luni. |
| `ever_stage23` | boolean | Clientul a avut vreodata un credit in Stage 2 sau 3 (IFRS 9). |
| `refusals_12m` | intreg | Numarul refuzurilor in ultimele 12 luni. |
| `has_collateral` | boolean | Creditul are gaj real (imobil, auto, echipamente etc.). |
| `has_guarantor` | boolean | Creditul are fidejusiune (garant persoana fizica). |
| `own_contribution_pct` | numar | Aportul propriu, cota din valoarea bunului (Auto, HIL). |
| `monthly_payment` | numar | Rata lunara (anuitate) calculata din suma, dobanda si termen. |
| `dsti` | numar | Gradul de indatorare: (rata lunara + datorii existente) / venitul lunar confirmat. |
| `flag_shared_phone` | boolean | Antifrauda: telefon comun cu alti clienti. |
| `flag_shared_guarantor` | boolean | Antifrauda: garant comun cu alti clienti. |
| `flag_multi_approvals_3d` | boolean | Antifrauda: doua sau mai multe aprobari in 3 zile. |
| `flag_partner_complaints` | boolean | Antifrauda: partener cu reclamatii. |
| `flag_holiday_application` | boolean | Antifrauda: cerere depusa duminica. |
| `flag_recent_refusal` | boolean | Antifrauda: refuz in ultimele 12 luni. |
| `flag_online_application` | boolean | Antifrauda: cerere online. |
| `fraud_score` | intreg | Suma celor 7 indicatori antifrauda (0-7). |
| `incumbent_pd` | numar | PD estimat de scorul existent al institutiei (model imperfect). |
| `review_type` | text | Tipul examinarii: Automat sau Manual. |
| `decision` | text | Rezultatul: Aprobat si acordat, Aprobat neacordat, Refuzat. |
| `refusal_reason` | text | Motivul refuzului (prima regula incalcata sau scorul); gol daca e aprobat. |

## ground_truth

Granularitate: un rand = o cerere (valori neobservabile in realitate).

| Coloana | Tip | Descriere |
|---|---|---|
| `application_id` | text | Cererea (cheie primara si straina catre applications). |
| `true_pd` | numar | Probabilitatea reala de neplata din procesul de generare. Neobservabila in realitate. |
| `true_default_12m` | boolean | Neplata reala in 12 luni, inclusiv pentru cererile refuzate. Doar pentru evaluarea reject inference. |
| `is_fraud` | boolean | Cererea este frauduloasa (neobservabil direct). |

## loans

Granularitate: un rand = un credit acordat.

| Coloana | Tip | Descriere |
|---|---|---|
| `loan_id` | text | Identificatorul creditului (cheie primara). |
| `application_id` | text | Cererea din care provine creditul (cheie straina). |
| `client_id` | text | Clientul (cheie straina). |
| `disbursement_date` | data | Data acordarii. |
| `maturity_date` | data | Data scadentei finale (sfarsitul lunii). |
| `product` | text | Produsul. |
| `loan_amnt` | numar | Suma acordata. |
| `term_months` | intreg | Termenul, in luni. |
| `interest_rate` | numar | Rata anuala a dobanzii, % (valorile lipsa completate cu mediana clasei). |
| `currency` | text | Valuta. |
| `monthly_payment` | numar | Rata lunara (anuitate). |
| `own_contribution_pct` | numar | Aportul propriu. |
| `has_collateral` | boolean | Are gaj real. |
| `has_guarantor` | boolean | Are fidejusiune. |
| `main_collateral_type` | text | Codul gajului principal (D-U, raport BNM col. 16); O = fidejusiune; gol = fara gaj. |
| `ltv` | numar | Suma / valoarea de piata a gajului real. |
| `default_12m` | boolean | Tinta observata: 90+ zile de intarziere in primele 12 luni. |
| `default_month` | numar | Luna (MOB) in care s-au depasit 90 de zile de intarziere. |
| `lgd_realized` | numar | Pierderea efectiva in caz de neplata (cota din expunere); doar la creditele in neplata. |
| `status_end_window` | text | Starea la sfarsitul ferestrei de 12 luni: Activ, Rambursat, Inchis anticipat, Default. |

## collateral

Granularitate: un rand = un gaj al unui credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `collateral_id` | text | Identificatorul gajului (cheie primara). |
| `loan_id` | text | Creditul garantat (cheie straina). |
| `collateral_type` | text | Codul tipului de gaj conform raportului BNM (E, F, G, H, I, J, K, O). |
| `market_value` | numar | Valoarea de piata. |
| `collateral_label` | text | Denumirea tipului de gaj. |
| `is_main` | boolean | Gajul principal: cel mai valoros gaj real; fidejusiunea doar daca e singura. |

## performance

Granularitate: un rand = un credit intr-o luna (primele 12 luni sau pana la inchidere).

| Coloana | Tip | Descriere |
|---|---|---|
| `loan_id` | text | Creditul (cheie straina); cheia primara este (loan_id, mob). |
| `mob` | intreg | Luni de la acordare (1-12). |
| `snapshot_date` | data | Sfarsitul lunii raportate. |
| `balance` | numar | Soldul principalului la sfarsitul lunii. |
| `dpd` | intreg | Zile de intarziere. |
| `dpd_bucket` | text | Grupa de intarziere: 0, 1-30, 31-60, 61-90, 91+. |
| `par30` | boolean | Portofoliu la risc: intarziere peste 30 de zile. |
| `par90` | boolean | Portofoliu la risc: intarziere peste 90 de zile. |
| `bnm_category` | intreg | Categoria BNM 1-5 (praguri provizorii, de verificat cu regulamentul). |
| `ifrs_stage` | intreg | Etapa IFRS 9: 1 (<=30 zile), 2 (31-90), 3 (>90). |
| `status` | text | Starea in luna: Activ, Intarziat, Default, Rambursat, Inchis anticipat. |

## events

Granularitate: un rand = un eveniment al unui credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `event_id` | text | Identificatorul evenimentului (cheie primara). |
| `loan_id` | text | Creditul (cheie straina). |
| `event_type` | text | Tipul: rambursare_anticipata, restructurare, actiune_in_instanta. |
| `event_date` | data | Data evenimentului (sfarsitul lunii). |

## model_dataset

Granularitate: un rand = o cerere, cu atributele clientului, tinta si adevarul de baza.

| Coloana | Tip | Descriere |
|---|---|---|
| `application_id` | text | Identificatorul cererii (cheie primara), atribuit in ordinea datei. |
| `client_id` | text | Clientul care a depus cererea (cheie straina catre clients). |
| `application_date` | data | Data depunerii cererii (2021-01-01 ... 2025-12-31). |
| `application_seq` | intreg | Numarul de ordine al cererii pentru acelasi client (1 = prima cerere). |
| `channel` | text | Canalul de depunere: filiala, online, partener. |
| `product` | text | Produsul: Consum, Online Cash, Auto, HIL, Business, Refinantare. |
| `loan_intent` | text | Scopul creditului (Kaggle): EDUCATION, MEDICAL, VENTURE, PERSONAL, HOMEIMPROVEMENT, DEBTCONSOLIDATION. |
| `loan_grade` | text | Clasa de risc atribuita de creditor (Kaggle): A (cel mai bun) ... G. |
| `loan_amnt` | numar | Suma solicitata, in unitatile monetare ale setului Kaggle. |
| `term_months` | intreg | Termenul creditului, in luni. |
| `currency` | text | Valuta: MDL sau EUR. |
| `interest_type` | text | Tipul dobanzii: fix sau flotant. |
| `loan_int_rate` | numar | Rata anuala a dobanzii, %. Lipsa in ~9,6% din cazuri, ca in Kaggle. |
| `person_age` | intreg | Varsta solicitantului la data cererii. |
| `person_income` | numar | Venitul anual declarat. |
| `income_confirmed` | numar | Venitul anual confirmat documentar. |
| `income_confirmed_ratio` | numar | Raportul venit confirmat / venit declarat. |
| `person_emp_length` | numar | Vechimea in munca, ani. Lipsa in ~2,7% din cazuri, ca in Kaggle. |
| `person_home_ownership` | text | Situatia locativa (Kaggle): RENT, OWN, MORTGAGE, OTHER. |
| `cb_person_default_on_file` | text | Neplata istorica in biroul de credit (Kaggle): Y sau N. |
| `cb_person_cred_hist_length` | intreg | Durata istoricului de credit, ani. |
| `loan_percent_income` | numar | Suma solicitata / venitul anual declarat. |
| `bureau_inquiries_6m` | intreg | Numarul interogarilor la biroul de credit in ultimele 6 luni. |
| `bureau_active_loans` | intreg | Numarul creditelor active la alti creditori. |
| `existing_debt_payment` | numar | Plata lunara pentru datoriile existente. |
| `ext_max_dpd_12m` | text | Intarzierea maxima la alti creditori in ultimele 12 luni: 0, 1-30, 31-60, 60+. |
| `prev_applications_internal` | intreg | Numarul cererilor anterioare la aceeasi institutie. |
| `prev_max_dpd_internal` | text | Intarzierea maxima interna anterioara (doar clienti repetati): 0, 1-30, 31-60, 60+. |
| `restructured_24m` | boolean | Credit restructurat la aceeasi institutie in ultimele 24 de luni. |
| `ever_stage23` | boolean | Clientul a avut vreodata un credit in Stage 2 sau 3 (IFRS 9). |
| `refusals_12m` | intreg | Numarul refuzurilor in ultimele 12 luni. |
| `has_collateral` | boolean | Creditul are gaj real (imobil, auto, echipamente etc.). |
| `has_guarantor` | boolean | Creditul are fidejusiune (garant persoana fizica). |
| `own_contribution_pct` | numar | Aportul propriu, cota din valoarea bunului (Auto, HIL). |
| `monthly_payment` | numar | Rata lunara (anuitate) calculata din suma, dobanda si termen. |
| `dsti` | numar | Gradul de indatorare: (rata lunara + datorii existente) / venitul lunar confirmat. |
| `flag_shared_phone` | boolean | Antifrauda: telefon comun cu alti clienti. |
| `flag_shared_guarantor` | boolean | Antifrauda: garant comun cu alti clienti. |
| `flag_multi_approvals_3d` | boolean | Antifrauda: doua sau mai multe aprobari in 3 zile. |
| `flag_partner_complaints` | boolean | Antifrauda: partener cu reclamatii. |
| `flag_holiday_application` | boolean | Antifrauda: cerere depusa duminica. |
| `flag_recent_refusal` | boolean | Antifrauda: refuz in ultimele 12 luni. |
| `flag_online_application` | boolean | Antifrauda: cerere online. |
| `fraud_score` | intreg | Suma celor 7 indicatori antifrauda (0-7). |
| `incumbent_pd` | numar | PD estimat de scorul existent al institutiei (model imperfect). |
| `review_type` | text | Tipul examinarii: Automat sau Manual. |
| `decision` | text | Rezultatul: Aprobat si acordat, Aprobat neacordat, Refuzat. |
| `refusal_reason` | text | Motivul refuzului (prima regula incalcata sau scorul); gol daca e aprobat. |
| `gender` | text | Genul: M sau F. Nu influenteaza riscul simulat; se foloseste la analiza echitatii. |
| `marital_status` | text | Starea civila: necasatorit, casatorit, divortat, vaduv. |
| `dependents_under18` | intreg | Numarul persoanelor in intretinere sub 18 ani. |
| `dependents_over18` | intreg | Numarul membrilor familiei peste 18 ani in intretinere. |
| `region` | text | Regiunea: Chisinau, Nord, Centru, Sud, UTA Gagauzia. |
| `locality_type` | text | Mediul de resedinta: urban sau rural. |
| `is_resident` | boolean | Clientul este rezident al Republicii Moldova. |
| `employment_type` | text | Tipul ocuparii: salariat, independent, pensionar, fara_loc_de_munca. |
| `loan_id` | text | Creditul acordat; gol daca cererea nu a fost acordata. |
| `target_default_12m` | boolean | Tinta observata (90+ zile in 12 luni); goala la cererile neacordate. |
| `gt_true_pd` | numar | ADEVAR DE BAZA - nu se foloseste ca predictor. PD real. |
| `gt_true_default_12m` | boolean | ADEVAR DE BAZA - nu se foloseste ca predictor. Neplata reala, si la refuzati. |
| `gt_is_fraud` | boolean | ADEVAR DE BAZA - nu se foloseste ca predictor. Frauda. |
| `is_disbursed` | boolean | Cererea a fost acordata (exista credit). |

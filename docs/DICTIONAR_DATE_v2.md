# Dictionarul de date – setul sintetic v2

Generat automat din `src/synth/schema_v2.py`. Nu se editeaza manual. Logica setului este descrisa in `docs/PLAN_DATE_V2.md`.

## products

Granularitate: un rand = un produs de credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `product` | text | Produsul (cheie primara). |
| `min_amount` | numar | Suma minima. |
| `max_amount` | numar | Suma maxima. |
| `terms_months` | text | Termenele oferite, in luni, separate prin virgula. |
| `collateral_required` | boolean | Gajul real este obligatoriu. |
| `max_ltv` | numar | LTV maxim admis (suma / valoarea evaluata a gajului); 0 = produs fara gaj. |
| `fee_pct` | numar | Comisionul de acordare, cota din suma. |

## branches

Granularitate: un rand = o filiala (inclusiv canalul online).

| Coloana | Tip | Descriere |
|---|---|---|
| `branch_id` | text | Identificatorul filialei (cheie primara); F00 = canalul online. |
| `branch_name` | text | Denumirea filialei. |
| `region` | text | Regiunea. |
| `locality_type` | text | Mediul: urban sau rural. |

## employees

Granularitate: un rand = un angajat.

| Coloana | Tip | Descriere |
|---|---|---|
| `employee_id` | text | Identificatorul angajatului (cheie primara). |
| `role` | text | Rolul: ofiter_credit, analist_risc, membru_comitet, evaluator. |
| `branch_id` | text | Filiala (cheie straina); gol pentru comitet si evaluatori. |
| `hire_date` | data | Data angajarii. |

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
| `home_branch_id` | text | Filiala de baza a clientului (cheie straina catre branches). |

## applications

Granularitate: un rand = o cerere de credit, in starea dosarului la momentul deciziei.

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
| `income_confirmed` | numar | Venitul anual confirmat documentar la momentul deciziei; gol daca nu era confirmat inca. |
| `income_confirmed_ratio` | numar | Raportul venit confirmat / venit declarat la decizie; gol daca venitul nu era confirmat. |
| `person_emp_length` | numar | Vechimea in munca, ani. Lipsa in ~2,7% din cazuri, ca in Kaggle. |
| `person_home_ownership` | text | Situatia locativa (Kaggle): RENT, OWN, MORTGAGE, OTHER. |
| `cb_person_default_on_file` | text | Neplata istorica in biroul de credit: Y, N, necunoscut (fara raport). |
| `cb_person_cred_hist_length` | intreg | Durata istoricului de credit, ani; gol fara raport. |
| `loan_percent_income` | numar | Suma solicitata / venitul anual declarat. |
| `bureau_inquiries_6m` | intreg | Interogari la biroul de credit in 6 luni; gol fara raport. |
| `bureau_active_loans` | intreg | Credite active la alti creditori; gol fara raport. |
| `existing_debt_payment` | numar | Ratele lunare pentru datoriile existente: la alti creditori (din raportul biroului) plus creditele active la aceasta institutie. |
| `ext_max_dpd_12m` | text | Intarzierea maxima la alti creditori in 12 luni: 0, 1-30, 31-60, 60+, necunoscut (fara raport). |
| `prev_applications_internal` | intreg | Numarul cererilor anterioare la aceeasi institutie. |
| `prev_max_dpd_internal` | text | Intarzierea maxima pe creditele clientului la noi in ultimele 12 luni incheiate inainte de cerere: 0, 1-30, 31-60, 60+; gol daca nu are credite anterioare. |
| `restructured_24m` | boolean | Un credit anterior la noi a fost restructurat in cele 24 de luni dinaintea cererii. |
| `ever_stage23` | boolean | Un credit anterior la noi a avut peste 30 de zile de intarziere (Stage 2/3 IFRS 9) inainte de cerere. |
| `refusals_12m` | intreg | Refuzuri in ultimele 12 luni: cererile refuzate la noi plus refuzurile declarate la alti creditori. |
| `has_collateral` | boolean | Cererea propune un gaj real. |
| `has_guarantor` | boolean | Creditul are fidejusiune (garant persoana fizica). |
| `own_contribution_pct` | numar | Aportul propriu, cota din valoarea bunului (Auto, HIL). |
| `monthly_payment` | numar | Rata lunara (anuitate) calculata din suma, dobanda si termen. |
| `dsti` | numar | Gradul de indatorare: (rata lunara + datorii existente) / venitul lunar confirmat, sau declarat daca venitul nu era confirmat (vezi dsti_basis). |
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
| `branch_id` | text | Filiala care a primit cererea (cheie straina); F00 = online. |
| `officer_id` | text | Ofiterul de credit care a instrumentat cererea (cheie straina catre employees). |
| `decision_date` | data | Data deciziei. |
| `income_verified` | boolean | Venitul era confirmat documentar la momentul deciziei. |
| `income_sources_count` | intreg | Numarul surselor de venit declarate. |
| `income_source_main` | text | Sursa principala de venit: salariu, afacere, pensie, remitente, chirie, alte. |
| `income_confirmation_method` | text | Metoda de confirmare la decizie: CNAS, SFS, adeverinta, extras_cont sau neconfirmat. |
| `dsti_basis` | text | Venitul folosit la DSTI: confirmat sau declarat (DSTI preliminar). |
| `collateral_type` | text | Tipul gajului real propus, cod BNM (E, F, G, H, I, J, K) sau fara. |
| `collateral_value_declared` | numar | Valoarea gajului declarata de client; gol fara gaj. |
| `collateral_appraised` | boolean | Gajul era evaluat de un evaluator la momentul deciziei. |
| `collateral_value_appraised` | numar | Valoarea evaluata a gajului la decizie; gol daca nu era evaluat. |
| `collateral_haircut` | numar | Reducerea standard aplicata valorii gajului, dupa tip; gol fara gaj. |
| `ltv_appraised` | numar | Suma / valoarea evaluata a gajului; gol daca gajul nu era evaluat. |
| `collateral_coverage` | numar | Acoperirea cu gaj (RCG): valoarea evaluata dupa reducere / suma; gol daca nu era evaluat. |
| `guarantor_income` | numar | Venitul anual al fidejusorului; gol fara fidejusor. |
| `bureau_report_available` | boolean | Raportul biroului de credit era disponibil la decizie. |
| `dossier_completeness` | numar | Cota informatiilor critice prezente la decizie: venit confirmat, gaj evaluat (daca exista), raport de birou, vechime. |
| `post_approval_outcome` | text | Dupa aprobare: debursat, anulat_venit (venit confirmat sub prag), anulat_ltv (LTV evaluat peste plafon), renuntare; gol la refuz. |
| `client_relationship` | text | Relatia la data cererii: nou (fara credite anterioare la noi), activ (are un credit deschis), revenit (toate creditele inchise). |
| `internal_loans_count` | intreg | Creditele acordate clientului de aceasta institutie inainte de cerere. |
| `internal_active_loans` | intreg | Dintre acestea, creditele inca deschise la data cererii (inclusiv cele in neplata). |
| `internal_balance` | numar | Soldul curent total al creditelor deschise la noi, la data cererii. |
| `internal_monthly_payment` | numar | Ratele lunare ale creditelor deschise la noi; sunt incluse si in existing_debt_payment. |
| `internal_ontime_share` | numar | Ponderea lunilor platite la timp pe creditele anterioare la noi; gol fara istoric de plata. |
| `months_since_last_loan` | numar | Lunile de la ultima debursare la noi pana la cerere; gol fara credite anterioare. |
| `internal_ever_default` | boolean | Un credit anterior la noi a ajuns in neplata (90+ zile) inainte de cerere. |

## income_sources

Granularitate: un rand = o sursa de venit declarata intr-o cerere.

| Coloana | Tip | Descriere |
|---|---|---|
| `income_source_id` | text | Identificatorul sursei (cheie primara). |
| `application_id` | text | Cererea (cheie straina). |
| `source_type` | text | Tipul: salariu, afacere, pensie, remitente, chirie, alte. |
| `is_main` | boolean | Sursa principala a cererii. |
| `declared_annual` | numar | Venitul anual declarat din aceasta sursa. |
| `confirmed_annual` | numar | Venitul anual confirmat documentar; gol daca nu a fost confirmat niciodata. |
| `confirmation_method` | text | Metoda de confirmare; gol daca nu a fost confirmat. |
| `confirmed_date` | data | Data confirmarii; poate fi dupa decizie (conditie inainte de debursare). |

## application_collateral

Granularitate: un rand = un bun propus in gaj la o cerere.

| Coloana | Tip | Descriere |
|---|---|---|
| `app_collateral_id` | text | Identificatorul bunului propus (cheie primara). |
| `application_id` | text | Cererea (cheie straina). |
| `collateral_type` | text | Codul BNM al tipului de gaj (E, F, G, H, I, J, K). |
| `collateral_label` | text | Denumirea tipului de gaj. |
| `declared_value` | numar | Valoarea declarata de client. |
| `appraised_value` | numar | Valoarea din raportul de evaluare; gol daca bunul nu a fost evaluat niciodata. |
| `appraisal_date` | data | Data raportului de evaluare. |
| `appraiser_id` | text | Evaluatorul (cheie straina catre employees). |
| `haircut` | numar | Reducerea standard aplicata valorii, dupa tip. |

## guarantors

Granularitate: un rand = un fidejusor al unei cereri.

| Coloana | Tip | Descriere |
|---|---|---|
| `guarantor_id` | text | Identificatorul fidejusiunii (cheie primara). |
| `application_id` | text | Cererea (cheie straina). |
| `relation` | text | Relatia cu solicitantul: ruda, sot_sotie, coleg, prieten. |
| `guarantor_income` | numar | Venitul anual al fidejusorului. |
| `guarantor_age` | intreg | Varsta fidejusorului. |

## bureau_reports

Granularitate: un rand = o interogare a biroului de credit pentru o cerere.

| Coloana | Tip | Descriere |
|---|---|---|
| `bureau_report_id` | text | Identificatorul raportului (cheie primara). |
| `application_id` | text | Cererea (cheie straina); un raport pe cerere. |
| `report_date` | data | Data interogarii. |
| `available` | boolean | Raportul a fost primit (consimtamant si raspuns tehnic). |
| `inquiries_6m` | intreg | Interogari in ultimele 6 luni; gol daca raportul lipseste. |
| `active_loans` | intreg | Credite active la alti creditori; gol daca raportul lipseste. |
| `total_monthly_payment` | numar | Total rate lunare la alti creditori; gol daca raportul lipseste. |
| `max_dpd_12m` | text | Intarzierea maxima in 12 luni: 0, 1-30, 31-60, 60+; gol daca raportul lipseste. |
| `default_on_file` | text | Neplata istorica inregistrata: Y sau N; gol daca raportul lipseste. |

## bureau_loans

Granularitate: un rand = un credit extern raportat de birou.

| Coloana | Tip | Descriere |
|---|---|---|
| `bureau_loan_id` | text | Identificatorul creditului extern (cheie primara). |
| `bureau_report_id` | text | Raportul de birou (cheie straina). |
| `creditor_type` | text | Creditorul: banca sau OCN. |
| `open_date` | data | Data acordarii creditului extern. |
| `amount` | numar | Suma initiala. |
| `monthly_payment` | numar | Rata lunara. |
| `status` | text | Starea: activ sau inchis. |
| `max_dpd_12m` | text | Intarzierea maxima in ultimele 12 luni: 0, 1-30, 31-60, 60+. |

## application_status_history

Granularitate: un rand = o schimbare de statut a unei cereri.

| Coloana | Tip | Descriere |
|---|---|---|
| `application_id` | text | Cererea (cheie straina); cheia primara este (application_id, step). |
| `step` | intreg | Numarul pasului, in ordine cronologica. |
| `status` | text | Statutul: depusa, raport_birou, venit_confirmat, gaj_evaluat, scorata, comitet, aprobata, refuzata, debursata, anulata. |
| `status_date` | data | Data statutului. |
| `note` | text | Detaliu: motivul refuzului sau al anularii; gol in rest. |

## committee_protocol

Granularitate: un rand = o sedinta de comitet pentru o cerere examinata manual.

| Coloana | Tip | Descriere |
|---|---|---|
| `protocol_id` | text | Identificatorul protocolului (cheie primara). |
| `application_id` | text | Cererea examinata manual (cheie straina). |
| `meeting_date` | data | Data sedintei. |
| `members` | intreg | Numarul membrilor care au votat. |
| `votes_for` | intreg | Voturi pentru aprobare. |
| `decision` | text | Decizia comitetului: aprobat sau refuzat. |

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
| `branch_id` | text | Filiala (cheie straina). |
| `fee_amount` | numar | Comisionul de acordare. |
| `dae` | numar | Dobanda anuala efectiva, %, aproximata din dobanda nominala si comision. |
| `income_confirmed_final` | numar | Venitul anual confirmat inainte de debursare. |
| `collateral_value_final` | numar | Valoarea evaluata a gajului real la debursare; gol fara gaj. |
| `client_relationship` | text | Relatia clientului la cererea creditului: nou, activ (avea deja un credit deschis) sau revenit. |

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

## repayment_schedule

Granularitate: un rand = o rata planificata a unui credit, in primele 12 luni.

| Coloana | Tip | Descriere |
|---|---|---|
| `loan_id` | text | Creditul (cheie straina); cheia primara este (loan_id, installment_no). |
| `installment_no` | intreg | Numarul ratei (1-12). |
| `due_date` | data | Data scadentei (sfarsitul lunii). |
| `principal_due` | numar | Partea de principal a ratei. |
| `interest_due` | numar | Partea de dobanda a ratei. |
| `installment_amount` | numar | Rata totala (anuitate). |

## payments

Granularitate: un rand = o plata efectiva a unui credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `payment_id` | text | Identificatorul platii (cheie primara). |
| `loan_id` | text | Creditul (cheie straina). |
| `mob` | intreg | Luna de la acordare in care s-a facut plata. |
| `payment_date` | data | Data platii. |
| `installments_paid` | intreg | Numarul ratelor acoperite de plata (peste 1 la recuperarea restantelor). |
| `amount_paid` | numar | Suma platita, inclusiv soldul ramas la rambursarea anticipata. |
| `is_early_repayment` | boolean | Plata inchide creditul inainte de scadenta. |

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
| `provision_rate_bnm` | numar | Cota provizionului dupa categoria BNM (presupunere de lucru, de verificat). |
| `provision_bnm` | numar | Provizionul BNM: sold x cota. |
| `ecl_ifrs` | numar | Pierderea asteptata IFRS 9: sold x PD (12 luni sau pe durata vietii, dupa etapa) x LGD. |

## collection_actions

Granularitate: un rand = o actiune de colectare intr-o luna de intarziere.

| Coloana | Tip | Descriere |
|---|---|---|
| `collection_id` | text | Identificatorul actiunii (cheie primara). |
| `loan_id` | text | Creditul (cheie straina). |
| `mob` | intreg | Luna de la acordare. |
| `action_date` | data | Data actiunii. |
| `action_type` | text | Tipul: sms, apel, scrisoare, vizita, preaviz. |
| `dpd_at_action` | intreg | Zilele de intarziere la data actiunii. |
| `result` | text | Rezultatul: plata (intarzierea scade luna urmatoare), promisiune, fara_raspuns. |

## restructurings

Granularitate: un rand = o restructurare a unui credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `restructuring_id` | text | Identificatorul restructurarii (cheie primara). |
| `loan_id` | text | Creditul (cheie straina). |
| `restructuring_date` | data | Data restructurarii. |
| `restructuring_type` | text | Tipul: amanare_rate sau prelungire_termen. |
| `months_deferred` | intreg | Lunile amanate sau adaugate la termen. |

## events

Granularitate: un rand = un eveniment al unui credit.

| Coloana | Tip | Descriere |
|---|---|---|
| `event_id` | text | Identificatorul evenimentului (cheie primara). |
| `loan_id` | text | Creditul (cheie straina). |
| `event_type` | text | Tipul: rambursare_anticipata, restructurare, actiune_in_instanta. |
| `event_date` | data | Data evenimentului (sfarsitul lunii). |

## internal_exposure

Granularitate: un rand = un credit anterior al clientului la noi, vazut la data unei cereri noi (soldul si plata la zi).

| Coloana | Tip | Descriere |
|---|---|---|
| `application_id` | text | Cererea noua (cheie straina); cheia primara este (application_id, loan_id). |
| `loan_id` | text | Un credit anterior al aceluiasi client la noi, acordat inainte de cerere (cheie straina). |
| `snapshot_date` | data | Data instantaneului = data cererii noi. |
| `months_on_book` | intreg | Lunile incheiate de la acordare pana la cerere. |
| `status_at_application` | text | Starea creditului la data cererii: activ, intarziat, default, rambursat, inchis_anticipat. |
| `balance` | numar | Soldul curent al creditului la data cererii; 0 daca este inchis. |
| `monthly_payment` | numar | Rata lunara datorata; 0 daca creditul este inchis. |
| `dpd_current` | intreg | Zilele de intarziere la ultima luna incheiata. |
| `max_dpd_12m` | intreg | Intarzierea maxima in ultimele 12 luni incheiate. |
| `max_dpd_ever` | intreg | Intarzierea maxima de la acordare. |
| `ontime_share` | numar | Ponderea lunilor platite la timp; gol daca nu s-a incheiat nicio luna. |

## model_dataset

Granularitate: un rand = o cerere, cu variabilele din momentul deciziei, tinta si adevarul de baza.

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
| `income_confirmed` | numar | Venitul anual confirmat documentar la momentul deciziei; gol daca nu era confirmat inca. |
| `income_confirmed_ratio` | numar | Raportul venit confirmat / venit declarat la decizie; gol daca venitul nu era confirmat. |
| `person_emp_length` | numar | Vechimea in munca, ani. Lipsa in ~2,7% din cazuri, ca in Kaggle. |
| `person_home_ownership` | text | Situatia locativa (Kaggle): RENT, OWN, MORTGAGE, OTHER. |
| `cb_person_default_on_file` | text | Neplata istorica in biroul de credit: Y, N, necunoscut (fara raport). |
| `cb_person_cred_hist_length` | intreg | Durata istoricului de credit, ani; gol fara raport. |
| `loan_percent_income` | numar | Suma solicitata / venitul anual declarat. |
| `bureau_inquiries_6m` | intreg | Interogari la biroul de credit in 6 luni; gol fara raport. |
| `bureau_active_loans` | intreg | Credite active la alti creditori; gol fara raport. |
| `existing_debt_payment` | numar | Ratele lunare pentru datoriile existente: la alti creditori (din raportul biroului) plus creditele active la aceasta institutie. |
| `ext_max_dpd_12m` | text | Intarzierea maxima la alti creditori in 12 luni: 0, 1-30, 31-60, 60+, necunoscut (fara raport). |
| `prev_applications_internal` | intreg | Numarul cererilor anterioare la aceeasi institutie. |
| `prev_max_dpd_internal` | text | Intarzierea maxima pe creditele clientului la noi in ultimele 12 luni incheiate inainte de cerere: 0, 1-30, 31-60, 60+; gol daca nu are credite anterioare. |
| `restructured_24m` | boolean | Un credit anterior la noi a fost restructurat in cele 24 de luni dinaintea cererii. |
| `ever_stage23` | boolean | Un credit anterior la noi a avut peste 30 de zile de intarziere (Stage 2/3 IFRS 9) inainte de cerere. |
| `refusals_12m` | intreg | Refuzuri in ultimele 12 luni: cererile refuzate la noi plus refuzurile declarate la alti creditori. |
| `has_collateral` | boolean | Cererea propune un gaj real. |
| `has_guarantor` | boolean | Creditul are fidejusiune (garant persoana fizica). |
| `own_contribution_pct` | numar | Aportul propriu, cota din valoarea bunului (Auto, HIL). |
| `monthly_payment` | numar | Rata lunara (anuitate) calculata din suma, dobanda si termen. |
| `dsti` | numar | Gradul de indatorare: (rata lunara + datorii existente) / venitul lunar confirmat, sau declarat daca venitul nu era confirmat (vezi dsti_basis). |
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
| `branch_id` | text | Filiala care a primit cererea (cheie straina); F00 = online. |
| `officer_id` | text | Ofiterul de credit care a instrumentat cererea (cheie straina catre employees). |
| `decision_date` | data | Data deciziei. |
| `income_verified` | boolean | Venitul era confirmat documentar la momentul deciziei. |
| `income_sources_count` | intreg | Numarul surselor de venit declarate. |
| `income_source_main` | text | Sursa principala de venit: salariu, afacere, pensie, remitente, chirie, alte. |
| `income_confirmation_method` | text | Metoda de confirmare la decizie: CNAS, SFS, adeverinta, extras_cont sau neconfirmat. |
| `dsti_basis` | text | Venitul folosit la DSTI: confirmat sau declarat (DSTI preliminar). |
| `collateral_type` | text | Tipul gajului real propus, cod BNM (E, F, G, H, I, J, K) sau fara. |
| `collateral_value_declared` | numar | Valoarea gajului declarata de client; gol fara gaj. |
| `collateral_appraised` | boolean | Gajul era evaluat de un evaluator la momentul deciziei. |
| `collateral_value_appraised` | numar | Valoarea evaluata a gajului la decizie; gol daca nu era evaluat. |
| `collateral_haircut` | numar | Reducerea standard aplicata valorii gajului, dupa tip; gol fara gaj. |
| `ltv_appraised` | numar | Suma / valoarea evaluata a gajului; gol daca gajul nu era evaluat. |
| `collateral_coverage` | numar | Acoperirea cu gaj (RCG): valoarea evaluata dupa reducere / suma; gol daca nu era evaluat. |
| `guarantor_income` | numar | Venitul anual al fidejusorului; gol fara fidejusor. |
| `bureau_report_available` | boolean | Raportul biroului de credit era disponibil la decizie. |
| `dossier_completeness` | numar | Cota informatiilor critice prezente la decizie: venit confirmat, gaj evaluat (daca exista), raport de birou, vechime. |
| `post_approval_outcome` | text | Dupa aprobare: debursat, anulat_venit (venit confirmat sub prag), anulat_ltv (LTV evaluat peste plafon), renuntare; gol la refuz. |
| `client_relationship` | text | Relatia la data cererii: nou (fara credite anterioare la noi), activ (are un credit deschis), revenit (toate creditele inchise). |
| `internal_loans_count` | intreg | Creditele acordate clientului de aceasta institutie inainte de cerere. |
| `internal_active_loans` | intreg | Dintre acestea, creditele inca deschise la data cererii (inclusiv cele in neplata). |
| `internal_balance` | numar | Soldul curent total al creditelor deschise la noi, la data cererii. |
| `internal_monthly_payment` | numar | Ratele lunare ale creditelor deschise la noi; sunt incluse si in existing_debt_payment. |
| `internal_ontime_share` | numar | Ponderea lunilor platite la timp pe creditele anterioare la noi; gol fara istoric de plata. |
| `months_since_last_loan` | numar | Lunile de la ultima debursare la noi pana la cerere; gol fara credite anterioare. |
| `internal_ever_default` | boolean | Un credit anterior la noi a ajuns in neplata (90+ zile) inainte de cerere. |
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

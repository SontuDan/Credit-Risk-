"""Schema tabelelor sintetice v2: coloana, tip, descriere. Sursa unica pentru dictionarul de date v2.

Tabelele comune cu v1 pastreaza coloanele v1, in aceeasi ordine, si adauga coloane noi la sfarsit.
"""
from __future__ import annotations

from pathlib import Path

from synth import schema as v1

PRODUCTS = [
    ("product", "text", "Produsul (cheie primara)."),
    ("min_amount", "numar", "Suma minima."),
    ("max_amount", "numar", "Suma maxima."),
    ("terms_months", "text", "Termenele oferite, in luni, separate prin virgula."),
    ("collateral_required", "boolean", "Gajul real este obligatoriu."),
    ("max_ltv", "numar", "LTV maxim admis (suma / valoarea evaluata a gajului); 0 = produs fara gaj."),
    ("fee_pct", "numar", "Comisionul de acordare, cota din suma."),
]

BRANCHES = [
    ("branch_id", "text", "Identificatorul filialei (cheie primara); F00 = canalul online."),
    ("branch_name", "text", "Denumirea filialei."),
    ("region", "text", "Regiunea."),
    ("locality_type", "text", "Mediul: urban sau rural."),
]

EMPLOYEES = [
    ("employee_id", "text", "Identificatorul angajatului (cheie primara)."),
    ("role", "text", "Rolul: ofiter_credit, analist_risc, membru_comitet, evaluator."),
    ("branch_id", "text", "Filiala (cheie straina); gol pentru comitet si evaluatori."),
    ("hire_date", "data", "Data angajarii."),
]

CLIENTS = v1.CLIENTS + [
    ("home_branch_id", "text", "Filiala de baza a clientului (cheie straina catre branches)."),
]

_APP_V1 = [(c, t, d) for c, t, d in v1.APPLICATIONS]
_desc = {c: (c, t, d) for c, t, d in _APP_V1}
_desc["income_confirmed"] = ("income_confirmed", "numar",
                             "Venitul anual confirmat documentar la momentul deciziei; gol daca nu era confirmat inca.")
_desc["income_confirmed_ratio"] = ("income_confirmed_ratio", "numar",
                                   "Raportul venit confirmat / venit declarat la decizie; gol daca venitul nu era confirmat.")
_desc["dsti"] = ("dsti", "numar", "Gradul de indatorare: (rata lunara + datorii existente) / venitul lunar confirmat, "
                 "sau declarat daca venitul nu era confirmat (vezi dsti_basis).")
_desc["bureau_inquiries_6m"] = ("bureau_inquiries_6m", "intreg", "Interogari la biroul de credit in 6 luni; gol fara raport.")
_desc["bureau_active_loans"] = ("bureau_active_loans", "intreg", "Credite active la alti creditori; gol fara raport.")
_desc["cb_person_cred_hist_length"] = ("cb_person_cred_hist_length", "intreg", "Durata istoricului de credit, ani; gol fara raport.")
_desc["ext_max_dpd_12m"] = ("ext_max_dpd_12m", "text", "Intarzierea maxima la alti creditori in 12 luni: 0, 1-30, 31-60, 60+, necunoscut (fara raport).")
_desc["cb_person_default_on_file"] = ("cb_person_default_on_file", "text", "Neplata istorica in biroul de credit: Y, N, necunoscut (fara raport).")
_desc["has_collateral"] = ("has_collateral", "boolean", "Cererea propune un gaj real.")
_desc["existing_debt_payment"] = ("existing_debt_payment", "numar", "Ratele lunare pentru datoriile existente: la alti "
                                  "creditori (din raportul biroului) plus creditele active la aceasta institutie.")
_desc["prev_max_dpd_internal"] = ("prev_max_dpd_internal", "text", "Intarzierea maxima pe creditele clientului la noi in "
                                  "ultimele 12 luni incheiate inainte de cerere: 0, 1-30, 31-60, 60+; gol daca nu are credite anterioare.")
_desc["restructured_24m"] = ("restructured_24m", "boolean", "Un credit anterior la noi a fost restructurat in cele 24 de luni dinaintea cererii.")
_desc["ever_stage23"] = ("ever_stage23", "boolean", "Un credit anterior la noi a avut peste 30 de zile de intarziere (Stage 2/3 IFRS 9) inainte de cerere.")
_desc["refusals_12m"] = ("refusals_12m", "intreg", "Refuzuri in ultimele 12 luni: cererile refuzate la noi plus refuzurile declarate la alti creditori.")
APPLICATIONS = [_desc[c] for c, _t, _d in _APP_V1] + [
    ("branch_id", "text", "Filiala care a primit cererea (cheie straina); F00 = online."),
    ("officer_id", "text", "Ofiterul de credit care a instrumentat cererea (cheie straina catre employees)."),
    ("decision_date", "data", "Data deciziei."),
    ("income_verified", "boolean", "Venitul era confirmat documentar la momentul deciziei."),
    ("income_sources_count", "intreg", "Numarul surselor de venit declarate."),
    ("income_source_main", "text", "Sursa principala de venit: salariu, afacere, pensie, remitente, chirie, alte."),
    ("income_confirmation_method", "text", "Metoda de confirmare la decizie: CNAS, SFS, adeverinta, extras_cont sau neconfirmat."),
    ("dsti_basis", "text", "Venitul folosit la DSTI: confirmat sau declarat (DSTI preliminar)."),
    ("collateral_type", "text", "Tipul gajului real propus, cod BNM (E, F, G, H, I, J, K) sau fara."),
    ("collateral_value_declared", "numar", "Valoarea gajului declarata de client; gol fara gaj."),
    ("collateral_appraised", "boolean", "Gajul era evaluat de un evaluator la momentul deciziei."),
    ("collateral_value_appraised", "numar", "Valoarea evaluata a gajului la decizie; gol daca nu era evaluat."),
    ("collateral_haircut", "numar", "Reducerea standard aplicata valorii gajului, dupa tip; gol fara gaj."),
    ("ltv_appraised", "numar", "Suma / valoarea evaluata a gajului; gol daca gajul nu era evaluat."),
    ("collateral_coverage", "numar", "Acoperirea cu gaj (RCG): valoarea evaluata dupa reducere / suma; gol daca nu era evaluat."),
    ("guarantor_income", "numar", "Venitul anual al fidejusorului; gol fara fidejusor."),
    ("bureau_report_available", "boolean", "Raportul biroului de credit era disponibil la decizie."),
    ("dossier_completeness", "numar", "Cota informatiilor critice prezente la decizie: venit confirmat, gaj evaluat (daca exista), raport de birou, vechime."),
    ("post_approval_outcome", "text", "Dupa aprobare: debursat, anulat_venit (venit confirmat sub prag), anulat_ltv (LTV evaluat peste plafon), renuntare; gol la refuz."),
    # istoricul intern, calculat din creditele reale ale clientului la data cererii (detaliul in internal_exposure)
    ("client_relationship", "text", "Relatia la data cererii: nou (fara credite anterioare la noi), activ (are un credit deschis), revenit (toate creditele inchise)."),
    ("internal_loans_count", "intreg", "Creditele acordate clientului de aceasta institutie inainte de cerere."),
    ("internal_active_loans", "intreg", "Dintre acestea, creditele inca deschise la data cererii (inclusiv cele in neplata)."),
    ("internal_balance", "numar", "Soldul curent total al creditelor deschise la noi, la data cererii."),
    ("internal_monthly_payment", "numar", "Ratele lunare ale creditelor deschise la noi; sunt incluse si in existing_debt_payment."),
    ("internal_ontime_share", "numar", "Ponderea lunilor platite la timp pe creditele anterioare la noi; gol fara istoric de plata."),
    ("months_since_last_loan", "numar", "Lunile de la ultima debursare la noi pana la cerere; gol fara credite anterioare."),
    ("internal_ever_default", "boolean", "Un credit anterior la noi a ajuns in neplata (90+ zile) inainte de cerere."),
]

INCOME_SOURCES = [
    ("income_source_id", "text", "Identificatorul sursei (cheie primara)."),
    ("application_id", "text", "Cererea (cheie straina)."),
    ("source_type", "text", "Tipul: salariu, afacere, pensie, remitente, chirie, alte."),
    ("is_main", "boolean", "Sursa principala a cererii."),
    ("declared_annual", "numar", "Venitul anual declarat din aceasta sursa."),
    ("confirmed_annual", "numar", "Venitul anual confirmat documentar; gol daca nu a fost confirmat niciodata."),
    ("confirmation_method", "text", "Metoda de confirmare; gol daca nu a fost confirmat."),
    ("confirmed_date", "data", "Data confirmarii; poate fi dupa decizie (conditie inainte de debursare)."),
]

APPLICATION_COLLATERAL = [
    ("app_collateral_id", "text", "Identificatorul bunului propus (cheie primara)."),
    ("application_id", "text", "Cererea (cheie straina)."),
    ("collateral_type", "text", "Codul BNM al tipului de gaj (E, F, G, H, I, J, K)."),
    ("collateral_label", "text", "Denumirea tipului de gaj."),
    ("declared_value", "numar", "Valoarea declarata de client."),
    ("appraised_value", "numar", "Valoarea din raportul de evaluare; gol daca bunul nu a fost evaluat niciodata."),
    ("appraisal_date", "data", "Data raportului de evaluare."),
    ("appraiser_id", "text", "Evaluatorul (cheie straina catre employees)."),
    ("haircut", "numar", "Reducerea standard aplicata valorii, dupa tip."),
]

GUARANTORS = [
    ("guarantor_id", "text", "Identificatorul fidejusiunii (cheie primara)."),
    ("application_id", "text", "Cererea (cheie straina)."),
    ("relation", "text", "Relatia cu solicitantul: ruda, sot_sotie, coleg, prieten."),
    ("guarantor_income", "numar", "Venitul anual al fidejusorului."),
    ("guarantor_age", "intreg", "Varsta fidejusorului."),
]

BUREAU_REPORTS = [
    ("bureau_report_id", "text", "Identificatorul raportului (cheie primara)."),
    ("application_id", "text", "Cererea (cheie straina); un raport pe cerere."),
    ("report_date", "data", "Data interogarii."),
    ("available", "boolean", "Raportul a fost primit (consimtamant si raspuns tehnic)."),
    ("inquiries_6m", "intreg", "Interogari in ultimele 6 luni; gol daca raportul lipseste."),
    ("active_loans", "intreg", "Credite active la alti creditori; gol daca raportul lipseste."),
    ("total_monthly_payment", "numar", "Total rate lunare la alti creditori; gol daca raportul lipseste."),
    ("max_dpd_12m", "text", "Intarzierea maxima in 12 luni: 0, 1-30, 31-60, 60+; gol daca raportul lipseste."),
    ("default_on_file", "text", "Neplata istorica inregistrata: Y sau N; gol daca raportul lipseste."),
]

BUREAU_LOANS = [
    ("bureau_loan_id", "text", "Identificatorul creditului extern (cheie primara)."),
    ("bureau_report_id", "text", "Raportul de birou (cheie straina)."),
    ("creditor_type", "text", "Creditorul: banca sau OCN."),
    ("open_date", "data", "Data acordarii creditului extern."),
    ("amount", "numar", "Suma initiala."),
    ("monthly_payment", "numar", "Rata lunara."),
    ("status", "text", "Starea: activ sau inchis."),
    ("max_dpd_12m", "text", "Intarzierea maxima in ultimele 12 luni: 0, 1-30, 31-60, 60+."),
]

APPLICATION_STATUS_HISTORY = [
    ("application_id", "text", "Cererea (cheie straina); cheia primara este (application_id, step)."),
    ("step", "intreg", "Numarul pasului, in ordine cronologica."),
    ("status", "text", "Statutul: depusa, raport_birou, venit_confirmat, gaj_evaluat, scorata, comitet, aprobata, refuzata, "
     "debursata, anulata."),
    ("status_date", "data", "Data statutului."),
    ("note", "text", "Detaliu: motivul refuzului sau al anularii; gol in rest."),
]

COMMITTEE_PROTOCOL = [
    ("protocol_id", "text", "Identificatorul protocolului (cheie primara)."),
    ("application_id", "text", "Cererea examinata manual (cheie straina)."),
    ("meeting_date", "data", "Data sedintei."),
    ("members", "intreg", "Numarul membrilor care au votat."),
    ("votes_for", "intreg", "Voturi pentru aprobare."),
    ("decision", "text", "Decizia comitetului: aprobat sau refuzat."),
]

LOANS = v1.LOANS + [
    ("branch_id", "text", "Filiala (cheie straina)."),
    ("fee_amount", "numar", "Comisionul de acordare."),
    ("dae", "numar", "Dobanda anuala efectiva, %, aproximata din dobanda nominala si comision."),
    ("income_confirmed_final", "numar", "Venitul anual confirmat inainte de debursare."),
    ("collateral_value_final", "numar", "Valoarea evaluata a gajului real la debursare; gol fara gaj."),
    ("client_relationship", "text", "Relatia clientului la cererea creditului: nou, activ (avea deja un credit deschis) sau revenit."),
]

INTERNAL_EXPOSURE = [
    ("application_id", "text", "Cererea noua (cheie straina); cheia primara este (application_id, loan_id)."),
    ("loan_id", "text", "Un credit anterior al aceluiasi client la noi, acordat inainte de cerere (cheie straina)."),
    ("snapshot_date", "data", "Data instantaneului = data cererii noi."),
    ("months_on_book", "intreg", "Lunile incheiate de la acordare pana la cerere."),
    ("status_at_application", "text", "Starea creditului la data cererii: activ, intarziat, default, rambursat, inchis_anticipat."),
    ("balance", "numar", "Soldul curent al creditului la data cererii; 0 daca este inchis."),
    ("monthly_payment", "numar", "Rata lunara datorata; 0 daca creditul este inchis."),
    ("dpd_current", "intreg", "Zilele de intarziere la ultima luna incheiata."),
    ("max_dpd_12m", "intreg", "Intarzierea maxima in ultimele 12 luni incheiate."),
    ("max_dpd_ever", "intreg", "Intarzierea maxima de la acordare."),
    ("ontime_share", "numar", "Ponderea lunilor platite la timp; gol daca nu s-a incheiat nicio luna."),
]

REPAYMENT_SCHEDULE = [
    ("loan_id", "text", "Creditul (cheie straina); cheia primara este (loan_id, installment_no)."),
    ("installment_no", "intreg", "Numarul ratei (1-12)."),
    ("due_date", "data", "Data scadentei (sfarsitul lunii)."),
    ("principal_due", "numar", "Partea de principal a ratei."),
    ("interest_due", "numar", "Partea de dobanda a ratei."),
    ("installment_amount", "numar", "Rata totala (anuitate)."),
]

PAYMENTS = [
    ("payment_id", "text", "Identificatorul platii (cheie primara)."),
    ("loan_id", "text", "Creditul (cheie straina)."),
    ("mob", "intreg", "Luna de la acordare in care s-a facut plata."),
    ("payment_date", "data", "Data platii."),
    ("installments_paid", "intreg", "Numarul ratelor acoperite de plata (peste 1 la recuperarea restantelor)."),
    ("amount_paid", "numar", "Suma platita, inclusiv soldul ramas la rambursarea anticipata."),
    ("is_early_repayment", "boolean", "Plata inchide creditul inainte de scadenta."),
]

PERFORMANCE = v1.PERFORMANCE + [
    ("provision_rate_bnm", "numar", "Cota provizionului dupa categoria BNM (presupunere de lucru, de verificat)."),
    ("provision_bnm", "numar", "Provizionul BNM: sold x cota."),
    ("ecl_ifrs", "numar", "Pierderea asteptata IFRS 9: sold x PD (12 luni sau pe durata vietii, dupa etapa) x LGD."),
]

COLLECTION_ACTIONS = [
    ("collection_id", "text", "Identificatorul actiunii (cheie primara)."),
    ("loan_id", "text", "Creditul (cheie straina)."),
    ("mob", "intreg", "Luna de la acordare."),
    ("action_date", "data", "Data actiunii."),
    ("action_type", "text", "Tipul: sms, apel, scrisoare, vizita, preaviz."),
    ("dpd_at_action", "intreg", "Zilele de intarziere la data actiunii."),
    ("result", "text", "Rezultatul: plata (intarzierea scade luna urmatoare), promisiune, fara_raspuns."),
]

RESTRUCTURINGS = [
    ("restructuring_id", "text", "Identificatorul restructurarii (cheie primara)."),
    ("loan_id", "text", "Creditul (cheie straina)."),
    ("restructuring_date", "data", "Data restructurarii."),
    ("restructuring_type", "text", "Tipul: amanare_rate sau prelungire_termen."),
    ("months_deferred", "intreg", "Lunile amanate sau adaugate la termen."),
]

_CLIENT_COLS = ["gender", "marital_status", "dependents_under18", "dependents_over18",
                "region", "locality_type", "is_resident", "employment_type"]
_cl = {c: (c, t, d) for c, t, d in CLIENTS}
MODEL_DATASET = APPLICATIONS + [_cl[c] for c in _CLIENT_COLS] + [
    c for c in v1.MODEL_DATASET if c[0] in ("loan_id", "target_default_12m", "gt_true_pd", "gt_true_default_12m",
                                             "gt_is_fraud", "is_disbursed")]

SCHEMA = {
    "products": PRODUCTS, "branches": BRANCHES, "employees": EMPLOYEES, "clients": CLIENTS,
    "applications": APPLICATIONS, "income_sources": INCOME_SOURCES, "application_collateral": APPLICATION_COLLATERAL,
    "guarantors": GUARANTORS, "bureau_reports": BUREAU_REPORTS, "bureau_loans": BUREAU_LOANS,
    "application_status_history": APPLICATION_STATUS_HISTORY, "committee_protocol": COMMITTEE_PROTOCOL,
    "ground_truth": v1.GROUND_TRUTH, "loans": LOANS, "collateral": v1.COLLATERAL,
    "repayment_schedule": REPAYMENT_SCHEDULE, "payments": PAYMENTS, "performance": PERFORMANCE,
    "collection_actions": COLLECTION_ACTIONS, "restructurings": RESTRUCTURINGS, "events": v1.EVENTS,
    "internal_exposure": INTERNAL_EXPOSURE, "model_dataset": MODEL_DATASET,
}

GRAIN = {
    **v1.GRAIN,
    "products": "un rand = un produs de credit",
    "branches": "un rand = o filiala (inclusiv canalul online)",
    "employees": "un rand = un angajat",
    "applications": "un rand = o cerere de credit, in starea dosarului la momentul deciziei",
    "income_sources": "un rand = o sursa de venit declarata intr-o cerere",
    "application_collateral": "un rand = un bun propus in gaj la o cerere",
    "guarantors": "un rand = un fidejusor al unei cereri",
    "bureau_reports": "un rand = o interogare a biroului de credit pentru o cerere",
    "bureau_loans": "un rand = un credit extern raportat de birou",
    "application_status_history": "un rand = o schimbare de statut a unei cereri",
    "committee_protocol": "un rand = o sedinta de comitet pentru o cerere examinata manual",
    "repayment_schedule": "un rand = o rata planificata a unui credit, in primele 12 luni",
    "payments": "un rand = o plata efectiva a unui credit",
    "collection_actions": "un rand = o actiune de colectare intr-o luna de intarziere",
    "restructurings": "un rand = o restructurare a unui credit",
    "internal_exposure": "un rand = un credit anterior al clientului la noi, vazut la data unei cereri noi (soldul si plata la zi)",
    "model_dataset": "un rand = o cerere, cu variabilele din momentul deciziei, tinta si adevarul de baza",
}


def write_dictionary(path: Path) -> None:
    lines = ["# Dictionarul de date – setul sintetic v2", "",
             "Generat automat din `src/synth/schema_v2.py`. Nu se editeaza manual. "
             "Logica setului este descrisa in `docs/PLAN_DATE_V2.md`.", ""]
    for name, cols in SCHEMA.items():
        lines += [f"## {name}", "", f"Granularitate: {GRAIN[name]}.", "",
                  "| Coloana | Tip | Descriere |", "|---|---|---|"]
        lines += [f"| `{c}` | {t} | {d} |" for c, t, d in cols]
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")

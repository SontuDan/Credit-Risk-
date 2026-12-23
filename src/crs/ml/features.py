"""Specificatia variabilelor folosite de modele si pregatirea lor.

Un rand = o cerere de credit. Modelele se antreneaza doar pe cererile acordate
(tinta observata `target_default_12m`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "target_default_12m"

NUMERIC = [
    "loan_amnt", "term_months", "loan_int_rate", "person_age", "person_income", "income_confirmed",
    "income_confirmed_ratio", "person_emp_length", "cb_person_cred_hist_length", "loan_percent_income",
    "bureau_inquiries_6m", "bureau_active_loans", "existing_debt_payment", "prev_applications_internal",
    "refusals_12m", "own_contribution_pct", "monthly_payment", "dsti", "fraud_score",
    "dependents_under18", "dependents_over18",
]
BOOLEAN = [
    "restructured_24m", "ever_stage23", "has_collateral", "has_guarantor", "is_resident",
    "flag_shared_phone", "flag_shared_guarantor", "flag_multi_approvals_3d", "flag_partner_complaints",
    "flag_holiday_application", "flag_recent_refusal", "flag_online_application",
]
CATEGORICAL = [
    "channel", "product", "loan_intent", "loan_grade", "currency", "interest_type",
    "person_home_ownership", "cb_person_default_on_file", "ext_max_dpd_12m", "prev_max_dpd_internal",
    "marital_status", "region", "locality_type", "employment_type",
]
FEATURES = NUMERIC + BOOLEAN + CATEGORICAL

# Exclus intentionat: identificatori, date calendaristice, decizia institutiei, incumbent_pd (reper),
# coloanele gt_* (adevar de baza) si genul (atribut protejat, folosit doar la analiza echitatii).
PROTECTED = ["gender"]

# Valorile admise pentru variabilele categoriale (folosite la validarea cererilor din API)
CATEGORY_VALUES = {
    "channel": ["filiala", "online", "partener"],
    "product": ["Consum", "Online Cash", "Auto", "HIL", "Business", "Refinantare"],
    "loan_intent": ["EDUCATION", "MEDICAL", "VENTURE", "PERSONAL", "HOMEIMPROVEMENT", "DEBTCONSOLIDATION"],
    "loan_grade": ["A", "B", "C", "D", "E", "F", "G"],
    "currency": ["MDL", "EUR"],
    "interest_type": ["fix", "flotant"],
    "person_home_ownership": ["RENT", "OWN", "MORTGAGE", "OTHER"],
    "cb_person_default_on_file": ["N", "Y"],
    "ext_max_dpd_12m": ["0", "1-30", "31-60", "60+"],
    "prev_max_dpd_internal": ["nou", "0", "1-30", "31-60", "60+"],
    "marital_status": ["necasatorit", "casatorit", "divortat", "vaduv"],
    "region": ["Chisinau", "Nord", "Centru", "Sud", "UTA Gagauzia"],
    "locality_type": ["urban", "rural"],
    "employment_type": ["salariat", "independent", "pensionar", "fara_loc_de_munca"],
}

# Etichete in romana pentru motivele deciziei
LABELS_RO = {
    "loan_amnt": "Suma solicitata", "term_months": "Termenul creditului", "loan_int_rate": "Rata dobanzii",
    "person_age": "Varsta", "person_income": "Venitul declarat", "income_confirmed": "Venitul confirmat",
    "income_confirmed_ratio": "Gradul de confirmare a venitului", "person_emp_length": "Vechimea in munca",
    "cb_person_cred_hist_length": "Durata istoricului de credit", "loan_percent_income": "Suma raportata la venit",
    "bureau_inquiries_6m": "Interogari la biroul de credit (6 luni)", "bureau_active_loans": "Credite active la alti creditori",
    "existing_debt_payment": "Plati lunare pentru datorii existente", "prev_applications_internal": "Cereri anterioare",
    "refusals_12m": "Refuzuri in ultimele 12 luni", "own_contribution_pct": "Aportul propriu",
    "monthly_payment": "Rata lunara", "dsti": "Gradul de indatorare (DSTI)", "fraud_score": "Scorul antifrauda",
    "dependents_under18": "Persoane in intretinere sub 18 ani", "dependents_over18": "Persoane in intretinere peste 18 ani",
    "restructured_24m": "Restructurare in ultimele 24 de luni", "ever_stage23": "Istoric Stage 2/3",
    "has_collateral": "Gaj real", "has_guarantor": "Garant", "is_resident": "Rezidenta",
    "flag_shared_phone": "Telefon comun cu alti clienti", "flag_shared_guarantor": "Garant comun cu alti clienti",
    "flag_multi_approvals_3d": "Aprobari multiple in 3 zile", "flag_partner_complaints": "Partener cu reclamatii",
    "flag_holiday_application": "Cerere depusa duminica", "flag_recent_refusal": "Refuz recent",
    "flag_online_application": "Cerere online", "channel": "Canalul de depunere", "product": "Produsul",
    "loan_intent": "Scopul creditului", "loan_grade": "Clasa interna de risc a cererii", "currency": "Valuta",
    "interest_type": "Tipul dobanzii", "person_home_ownership": "Situatia locativa",
    "cb_person_default_on_file": "Neplata istorica in biroul de credit", "ext_max_dpd_12m": "Intarzieri la alti creditori (12 luni)",
    "prev_max_dpd_internal": "Intarzieri anterioare la noi", "marital_status": "Starea civila", "region": "Regiunea",
    "locality_type": "Mediul de resedinta", "employment_type": "Tipul ocuparii",
}

# Etichete in romana pentru valorile categoriale codificate (aceleasi ca in web/js/pages/evaluate.js)
VALUE_LABELS_RO = {
    "employment_type": {"salariat": "salariat", "independent": "independent", "pensionar": "pensionar",
                        "fara_loc_de_munca": "fara loc de munca"},
    "person_home_ownership": {"RENT": "chirie", "OWN": "proprietate", "MORTGAGE": "ipoteca", "OTHER": "alta"},
    "loan_intent": {"EDUCATION": "studii", "MEDICAL": "medical", "VENTURE": "afacere", "PERSONAL": "personal",
                    "HOMEIMPROVEMENT": "renovare", "DEBTCONSOLIDATION": "consolidare datorii"},
    "cb_person_default_on_file": {"N": "nu", "Y": "da"},
    "prev_max_dpd_internal": {"nou": "client nou", "0": "0 zile", "1-30": "1-30 zile", "31-60": "31-60 zile",
                              "60+": "peste 60 zile"},
    "ext_max_dpd_12m": {"0": "0 zile", "1-30": "1-30 zile", "31-60": "31-60 zile", "60+": "peste 60 zile"},
}


# Indicatori de lipsa folositi de reteaua neuronala (modelele pe arbori trateaza lipsa nativ)
MISSING_INDICATORS = ["loan_int_rate", "person_emp_length"]

# ----------------------------------------------------------------------------- seturi de variabile pe versiuni
# Setul "v1" este cel cu care au fost antrenate crs-v1 si crs-v2 si ramane neschimbat. Setul "v2" adauga
# variabilele dosarului partial (venit neconfirmat, gaj propus si evaluat, raport de birou lipsa) din datele v2.
# Listele de mai sus sunt modificate pe loc de use(), ca modulele care le-au importat sa vada setul activ.
_V1 = {"NUMERIC": list(NUMERIC), "BOOLEAN": list(BOOLEAN), "CATEGORICAL": list(CATEGORICAL),
       "CATEGORY_VALUES": {k: list(v) for k, v in CATEGORY_VALUES.items()},
       "MISSING_INDICATORS": list(MISSING_INDICATORS)}
_V2_NUMERIC = ["collateral_value_declared", "collateral_value_appraised", "ltv_appraised", "collateral_coverage",
               "guarantor_income", "income_sources_count", "dossier_completeness",
               # istoricul intern la data cererii (sold curent, rate, plata la zi), din creditele reale ale clientului
               "internal_loans_count", "internal_active_loans", "internal_balance", "internal_monthly_payment",
               "internal_ontime_share", "months_since_last_loan"]
_V2_BOOLEAN = ["income_verified", "collateral_appraised", "bureau_report_available", "internal_ever_default"]
_V2_CATEGORICAL = ["collateral_type", "income_source_main", "income_confirmation_method", "client_relationship"]
_V2_VALUES = {
    "collateral_type": ["fara", "E", "F", "G", "H", "I", "J", "K"],
    "income_source_main": ["salariu", "afacere", "pensie", "remitente", "chirie", "alte"],
    "income_confirmation_method": ["neconfirmat", "CNAS", "SFS", "adeverinta", "extras_cont"],
    "client_relationship": ["nou", "activ", "revenit"],
}
_V2 = {
    "NUMERIC": _V1["NUMERIC"] + _V2_NUMERIC,
    "BOOLEAN": _V1["BOOLEAN"] + _V2_BOOLEAN,
    "CATEGORICAL": _V1["CATEGORICAL"] + _V2_CATEGORICAL,
    "CATEGORY_VALUES": {**{k: list(v) for k, v in _V1["CATEGORY_VALUES"].items()},
                        "ext_max_dpd_12m": ["0", "1-30", "31-60", "60+", "necunoscut"],
                        "cb_person_default_on_file": ["N", "Y", "necunoscut"], **_V2_VALUES},
    "MISSING_INDICATORS": _V1["MISSING_INDICATORS"] + [
        "income_confirmed", "income_confirmed_ratio", "cb_person_cred_hist_length", "bureau_inquiries_6m",
        "bureau_active_loans", "collateral_value_declared", "collateral_value_appraised", "ltv_appraised",
        "collateral_coverage", "internal_ontime_share", "months_since_last_loan"],
}
# Setul "v3" (crs-v4) este setul v2 curatat dupa ablatie (reports/curatare_variabile_v3.md). Pastreaza din v2 doar
# variabilele cu mecanism de risc real: valoarea si acoperirea gajului, venitul fidejusorului, confirmarea si sursa
# venitului. Scoate variabilele fara mecanism de risc sau redundante, care cresc decalajul antrenare-test fara castig
# pe 2025: relatia cu institutia, lunile de la ultimul credit, completitudinea dosarului, indicatorii "gaj evaluat" si
# "raport de birou", numarul surselor de venit, metoda de confirmare si agregatele interne (riscul istoricului intern
# intra deja prin intarzierea maxima, restructurare si Stage 2/3 din v1). Schema de intrare a motorului ramane v2:
# campurile scoase se colecteaza in continuare pentru documente si reguli, dar modelul nu le mai foloseste.
_V3_NUMERIC = ["collateral_value_declared", "collateral_value_appraised", "ltv_appraised", "collateral_coverage",
               "guarantor_income"]
_V3 = {
    "NUMERIC": _V1["NUMERIC"] + _V3_NUMERIC,
    "BOOLEAN": _V1["BOOLEAN"] + ["income_verified"],
    "CATEGORICAL": _V1["CATEGORICAL"] + ["collateral_type", "income_source_main"],
    "CATEGORY_VALUES": {k: list(v) for k, v in _V2["CATEGORY_VALUES"].items()},
    "MISSING_INDICATORS": [c for c in _V2["MISSING_INDICATORS"]
                           if c not in ("internal_ontime_share", "months_since_last_loan")],
    # Directia obligatorie a efectului (1 = riscul nu scade cand valoarea creste, -1 = nu creste), doar unde
    # mecanismul economic este neambiguu. Previne relatii ilogice invatate din zgomot si reduce supra-invatarea.
    "MONOTONE": {"loan_int_rate": 1, "loan_percent_income": 1, "dsti": 1, "fraud_score": 1, "bureau_inquiries_6m": 1,
                 "refusals_12m": 1, "income_confirmed_ratio": -1, "collateral_coverage": -1, "ltv_appraised": 1,
                 "guarantor_income": -1},
}
FEATURE_SETS = {"v1": _V1, "v2": _V2, "v3": _V3}
# Seturile pentru dosar partial: motorul accepta si valideaza campurile dupa schema v2, oricare ar fi setul modelului
PARTIAL_SETS = ("v2", "v3")
INPUT_V2 = _V2
ACTIVE = {"name": "v1"}

LABELS_RO.update({
    "collateral_value_declared": "Valoarea gajului declarata de client",
    "collateral_value_appraised": "Valoarea gajului evaluata",
    "ltv_appraised": "LTV (suma / valoarea evaluata a gajului)",
    "collateral_coverage": "Acoperirea cu gaj dupa reducere (RCG)",
    "guarantor_income": "Venitul fidejusorului",
    "income_sources_count": "Numarul surselor de venit",
    "dossier_completeness": "Completitudinea dosarului",
    "income_verified": "Venit confirmat documentar",
    "collateral_appraised": "Gaj evaluat",
    "bureau_report_available": "Raport de la biroul de credit",
    "collateral_type": "Tipul gajului propus",
    "income_source_main": "Sursa principala de venit",
    "income_confirmation_method": "Metoda de confirmare a venitului",
    "internal_loans_count": "Credite anterioare la noi",
    "internal_active_loans": "Credite active la noi",
    "internal_balance": "Soldul curent la noi",
    "internal_monthly_payment": "Rate lunare la noi",
    "internal_ontime_share": "Ponderea lunilor platite la timp la noi",
    "months_since_last_loan": "Luni de la ultimul credit la noi",
    "internal_ever_default": "Neplata anterioara la noi",
    "client_relationship": "Relatia cu institutia",
})
VALUE_LABELS_RO.update({
    "collateral_type": {"fara": "fara gaj", "E": "imobil locativ", "F": "imobil comercial", "G": "teren",
                        "H": "bunuri personale", "I": "mijloc de transport", "J": "echipamente", "K": "depozit"},
    "income_source_main": {"salariu": "salariu", "afacere": "afacere", "pensie": "pensie", "remitente": "remitente",
                           "chirie": "chirie", "alte": "alte venituri"},
    "income_confirmation_method": {"neconfirmat": "neconfirmat", "CNAS": "date CNAS", "SFS": "date SFS",
                                   "adeverinta": "adeverinta de salariu", "extras_cont": "extras de cont"},
    "client_relationship": {"nou": "client nou", "activ": "client activ (are credit deschis)",
                            "revenit": "client revenit (credite inchise)"},
})
VALUE_LABELS_RO["ext_max_dpd_12m"]["necunoscut"] = "necunoscut (fara raport)"
VALUE_LABELS_RO["cb_person_default_on_file"]["necunoscut"] = "necunoscut (fara raport)"


def use(name: str) -> None:
    """Activeaza setul de variabile al unei versiuni de model ("v1", "v2" sau "v3"), modificand listele pe loc."""
    s = FEATURE_SETS[name]
    NUMERIC[:], BOOLEAN[:], CATEGORICAL[:] = s["NUMERIC"], s["BOOLEAN"], s["CATEGORICAL"]
    FEATURES[:] = s["NUMERIC"] + s["BOOLEAN"] + s["CATEGORICAL"]
    MISSING_INDICATORS[:] = s["MISSING_INDICATORS"]
    CATEGORY_VALUES.clear()
    CATEGORY_VALUES.update({k: list(v) for k, v in s["CATEGORY_VALUES"].items()})
    ACTIVE["name"] = name


def set_for_features(features: list[str]) -> str:
    """Numele setului care are exact lista de variabile data (salvata la antrenarea unei versiuni)."""
    for name, s in FEATURE_SETS.items():
        if s["NUMERIC"] + s["BOOLEAN"] + s["CATEGORICAL"] == list(features):
            return name
    raise ValueError("lista de variabile a modelului nu corespunde niciunui set cunoscut")


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Aduce un cadru de date la forma standard: tipuri numerice, booleene 0/1, categorii text.

    Numericele lipsa raman NaN. O categorie lipsa devine "necunoscut" daca setul activ are aceasta valoare,
    "fara" pentru gaj si "neconfirmat" pentru metoda de confirmare; altfel ramane lipsa (cod -1).
    """
    out = pd.DataFrame(index=df.index)
    for c in NUMERIC:
        out[c] = pd.to_numeric(df[c], errors="coerce").astype("float64") if c in df else np.nan
    for c in BOOLEAN:
        out[c] = (df[c].astype("boolean").fillna(False) if c in df else pd.Series(False, index=df.index)).astype("int8")
    fill = {"prev_max_dpd_internal": "nou", "collateral_type": "fara", "income_confirmation_method": "neconfirmat",
            "client_relationship": "nou"}
    for c in CATEGORICAL:
        s = df[c].astype("object") if c in df else pd.Series(None, index=df.index, dtype="object")
        if c in fill:
            s = s.where(s.notna(), fill[c])
        elif "necunoscut" in CATEGORY_VALUES[c]:
            s = s.where(s.notna(), "necunoscut")
        out[c] = pd.Categorical(s.astype(str), categories=CATEGORY_VALUES[c])
    return out


def monotone() -> dict[str, int]:
    """Constrangerile de monotonie ale setului activ (gol pentru v1 si v2, care au fost antrenate fara ele)."""
    return dict(FEATURE_SETS[ACTIVE["name"]].get("MONOTONE", {}))


def to_target(df: pd.DataFrame) -> np.ndarray:
    return df[TARGET].astype(bool).to_numpy().astype(int)

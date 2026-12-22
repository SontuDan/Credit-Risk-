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


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Aduce un cadru de date la forma standard: tipuri numerice, booleene 0/1, categorii text fara lipsa."""
    out = pd.DataFrame(index=df.index)
    for c in NUMERIC:
        out[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    for c in BOOLEAN:
        out[c] = df[c].astype("boolean").fillna(False).astype("int8")
    for c in CATEGORICAL:
        s = df[c].astype("object")
        if c == "prev_max_dpd_internal":
            s = s.where(s.notna(), "nou")
        out[c] = pd.Categorical(s.astype(str), categories=CATEGORY_VALUES[c])
    return out


def to_target(df: pd.DataFrame) -> np.ndarray:
    return df[TARGET].astype(bool).to_numpy().astype(int)

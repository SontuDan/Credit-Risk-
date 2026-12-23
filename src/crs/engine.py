"""Motorul decizional: reguli de eliminare -> ansamblu ML -> PD -> scor -> clasa -> decizie -> motive.

Motorul lucreaza in doua moduri, dupa setul de variabile al modelului incarcat:
- setul "v1" (crs-v1, crs-v2): dosar complet; campurile lipsa primesc valorile implicite din DEFAULTS;
- seturile "v2" (crs-v3) si "v3" (crs-v4, v2 curatat): dosar partial. Sunt obligatorii doar produsul, suma, termenul, varsta si venitul declarat.
  Restul campurilor pot lipsi si raman lipsa pentru model, ca in datele de antrenare. Daca PD-ul indica aprobare,
  dar lipseste venitul confirmat sau evaluarea gajului, decizia este "Aprobat conditionat", cu lista documentelor.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache

import numpy as np
import pandas as pd

from .ml import features as F
from .ml.ensemble import Ensemble
from .ml.features import BOOLEAN, CATEGORICAL, CATEGORY_VALUES, FEATURES, LABELS_RO, NUMERIC, prepare
from .ml.scoring import ECON, expected_profit, pd_to_grade, pd_to_score, risk_based_rate
from .settings import MODELS_DIR, POLICY, POLICY_V2

PRODUCT_TERMS = {
    "Online Cash": [3, 6, 9, 12], "Consum": [12, 18, 24, 36, 48], "Auto": [24, 36, 48, 60],
    "HIL": [24, 36, 48, 60, 84], "Business": [12, 24, 36, 48, 60], "Refinantare": [12, 24, 36, 48, 60],
}
FLAG_COLS = ["flag_shared_phone", "flag_shared_guarantor", "flag_multi_approvals_3d", "flag_partner_complaints",
             "flag_holiday_application", "flag_recent_refusal", "flag_online_application"]

# Valori implicite pentru campurile nefurnizate (cerere tipica), folosite doar de modelele pe setul v1
DEFAULTS = {
    "channel": "filiala", "product": "Consum", "loan_intent": "PERSONAL", "loan_grade": "B", "currency": "MDL",
    "interest_type": "fix", "loan_amnt": 8000, "term_months": 24, "loan_int_rate": None, "person_age": 30,
    "person_income": 55000, "income_confirmed": None, "person_emp_length": 4, "person_home_ownership": "RENT",
    "cb_person_default_on_file": "N", "cb_person_cred_hist_length": 4, "bureau_inquiries_6m": 0,
    "bureau_active_loans": 0, "existing_debt_payment": 0.0, "ext_max_dpd_12m": "0",
    "prev_applications_internal": 0, "prev_max_dpd_internal": "nou", "restructured_24m": False,
    "ever_stage23": False, "refusals_12m": 0, "has_collateral": False, "has_guarantor": False,
    "own_contribution_pct": 0.0, "dependents_under18": 0, "dependents_over18": 0, "is_resident": True,
    "marital_status": "necasatorit", "region": "Chisinau", "locality_type": "urban", "employment_type": "salariat",
    "flag_shared_phone": False, "flag_shared_guarantor": False, "flag_multi_approvals_3d": False,
    "flag_partner_complaints": False, "flag_holiday_application": False, "is_blacklisted": False,
}

# ----------------------------------------------------------------------------- dosar partial (setul v2)
REQUIRED_V2 = ["product", "loan_amnt", "term_months", "person_age", "person_income"]
# Valori pe care institutia le cunoaste fara client (canalul si conditiile standard ale produsului) si indicatorii
# antifrauda, care lipsesc cand nu s-a semnalat nimic. Nu sunt informatii despre client.
SYSTEM_DEFAULTS_V2 = {
    "channel": "filiala", "currency": "MDL", "interest_type": "fix", "own_contribution_pct": 0.0,
    "is_blacklisted": False, "has_guarantor": False, "flag_shared_phone": False, "flag_shared_guarantor": False,
    "flag_multi_approvals_3d": False, "flag_partner_complaints": False, "flag_holiday_application": False,
}
# Istoricul intern al unui client fara cod fiscal sau fara credite la noi: este un fapt (nu are istoric), nu o estimare
NEW_CLIENT_V2 = {
    "client_relationship": "nou", "prev_applications_internal": 0, "prev_max_dpd_internal": "nou",
    "refusals_12m": 0, "restructured_24m": False, "ever_stage23": False, "internal_loans_count": 0,
    "internal_active_loans": 0, "internal_balance": 0.0, "internal_monthly_payment": 0.0,
    "internal_ever_default": False,
}
INTERNAL_FIELDS = set(NEW_CLIENT_V2) | {"internal_ontime_share", "months_since_last_loan"}
# Date despre client care nu lipsesc niciodata in setul de antrenare v2. Un None aici ar duce modelul in afara
# datelor invatate, deci necunoscutul se inlocuieste cu valoarea tipica a setului (aceeasi ca in DEFAULTS v1),
# iar presupunerea apare in rezultat. Lipsurile reale din date (birou, venit confirmat, gaj neevaluat, vechime,
# dobanda, istoric intern) raman None, pentru ca modelul a invatat ce inseamna ele.
IMPUTE_V2 = {
    "loan_intent": "PERSONAL", "person_home_ownership": "RENT", "marital_status": "necasatorit",
    "region": "Chisinau", "locality_type": "urban", "employment_type": "salariat",
    "dependents_under18": 0, "dependents_over18": 0, "is_resident": True,
}
# sursa principala a venitului dupa tipul ocuparii (combinatia cea mai frecventa in setul v2)
INCOME_SOURCE_BY_EMPLOYMENT = {"salariat": "salariu", "independent": "afacere", "pensionar": "pensie",
                               "fara_loc_de_munca": "remitente"}
# Campuri a caror valoare tipica nu este neutra (interactioneaza puternic cu alte variabile): cand sunt necunoscute,
# PD-ul este media PD-urilor pe fiecare valoare, ponderata cu frecventa ei in setul de antrenare v2 (probabilitatea
# totala). Valoarea din IMPUTE_V2 ramane in dosar doar pentru afisare si explicatii. Pe testul 2025, fara situatia
# locativa: AUC 0,804 si PD mediu 0,071 cu media, fata de 0,798 si 0,096 cu valoarea „chirie” (neplata reala 0,055).
MARGINAL_V2 = {
    "person_home_ownership": {"RENT": 0.5061, "MORTGAGE": 0.4121, "OWN": 0.0784, "OTHER": 0.0035},
}
# campuri cu efect mare asupra riscului: daca au fost presupuse, o aprobare devine conditionata
KEY_IMPUTED = ["loan_grade", "employment_type", "person_home_ownership"]
BUREAU_NUMERIC = ["cb_person_cred_hist_length", "bureau_inquiries_6m", "bureau_active_loans"]
BUREAU_CATEGORICAL = ["cb_person_default_on_file", "ext_max_dpd_12m"]
COLLATERAL_FIELDS = ["collateral_value_declared", "collateral_value_appraised"]
# tipul de gaj propus implicit de alternativa "Adaugarea unui gaj"
PRODUCT_COLLATERAL = {"Auto": "I", "HIL": "E", "Business": "F", "Consum": "H", "Refinantare": "E"}
# campuri calculate de motor; daca vin in cerere (de ex. dintr-un rezultat anterior) se recalculeaza
DERIVED = {"income_confirmed_ratio", "loan_percent_income", "monthly_payment", "dsti", "fraud_score",
           "flag_online_application", "ltv_appraised", "collateral_coverage", "dossier_completeness",
           "dsti_basis", "assumptions", "imputed", "marginal"}

# Rata folosita pentru rata lunara cand dobanda lipseste: mediana pe clasa de risc din setul Kaggle, la fel ca in
# generatoare (src/synth/generate.py, generate_v2.py: rate_effective)
GRADE_MEDIAN_RATE = {"A": 7.49, "B": 10.99, "C": 13.48, "D": 15.31, "E": 16.82, "F": 18.54, "G": 20.16}

# Intervalele admise pentru campurile numerice introduse de utilizator (valori in afara lor sunt erori de date).
NUM_RANGES = {
    "loan_amnt": (100, 10_000_000), "term_months": (1, 360), "loan_int_rate": (0, 100), "person_age": (18, 100),
    "person_income": (1, 1_000_000_000), "income_confirmed": (0, 1_000_000_000), "person_emp_length": (0, 70),
    "cb_person_cred_hist_length": (0, 80), "bureau_inquiries_6m": (0, 100), "bureau_active_loans": (0, 100),
    "existing_debt_payment": (0, 100_000_000), "prev_applications_internal": (0, 1000), "refusals_12m": (0, 365),
    "own_contribution_pct": (0, 1), "dependents_under18": (0, 20), "dependents_over18": (0, 20),
}
NUM_RANGES_V2 = {
    "external_debt_payment": (0, 100_000_000), "collateral_value_declared": (1, 10_000_000_000),
    "collateral_value_appraised": (1, 10_000_000_000), "guarantor_income": (0, 1_000_000_000),
    "income_sources_count": (1, 5), "internal_loans_count": (0, 100), "internal_active_loans": (0, 50),
    "internal_balance": (0, 1_000_000_000), "internal_monthly_payment": (0, 100_000_000),
    "internal_ontime_share": (0, 1), "months_since_last_loan": (0, 600),
}
INTEGER_FIELDS = {"term_months", "person_age", "bureau_inquiries_6m", "bureau_active_loans",
                  "prev_applications_internal", "refusals_12m", "dependents_under18", "dependents_over18",
                  "income_sources_count", "internal_loans_count", "internal_active_loans"}
TRUE_WORDS, FALSE_WORDS = {"1", "true", "da", "yes", "y"}, {"0", "false", "nu", "no", "n", ""}
LABELS_RO.setdefault("external_debt_payment", "Plati lunare la alti creditori")


def _label(c: str) -> str:
    return LABELS_RO.get(c, c)


def _missing(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "") or (isinstance(v, float) and math.isnan(v))


def _to_number(c: str, v):
    """Numar din valoarea primita; accepta si "12,5" (virgula zecimala). Alt tip ridica ValueError."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str, np.integer, np.floating)):
        raise ValueError(f"{_label(c)}: trebuie sa fie un numar")
    if isinstance(v, str):
        s = v.strip().replace(" ", "")
        if "," in s and "." not in s:
            s = s.replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            raise ValueError(f"{_label(c)}: '{v}' nu este un numar") from None
    v = float(v)
    if math.isinf(v):
        raise ValueError(f"{_label(c)}: valoare infinita")
    return v


def _to_bool(c: str, v) -> bool:
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    if isinstance(v, str) and v.strip().lower() in TRUE_WORDS | FALSE_WORDS:
        return v.strip().lower() in TRUE_WORDS
    raise ValueError(f"{_label(c)}: valoare logica nepermisa '{v}' (permis: da/nu, true/false, 1/0)")


def annuity(amount, rate_pct, term):
    r = rate_pct / 100 / 12
    return amount * r / (1 - (1 + r) ** (-term)) if r > 0 else amount / term


def _money(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


class DecisionEngine:
    def __init__(self, version: str | None = None):
        reg = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))
        self.version = version or reg["active"]
        d = MODELS_DIR / self.version
        self.ensemble = Ensemble.load(d)          # activeaza setul de variabile al versiunii
        self.feature_set = F.ACTIVE["name"]
        self.metrics = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
        self.approve_below = self.metrics["cutoff"]["approve_below"]
        self.refer_below = self.metrics["cutoff"]["refer_below"]
        self.grade_rates = {g["grade"]: g for g in self.metrics.get("grades_test", [])}

    @property
    def partial(self) -> bool:
        """True pentru modelele pe seturile v2 si v3 (dosar partial, gaj, istoric intern)."""
        return self.feature_set in F.PARTIAL_SETS

    def _activate(self) -> None:
        # Listele de variabile sunt globale; daca alt model a fost incarcat intre timp, se reactiveaza setul propriu.
        if F.ACTIVE["name"] != self.feature_set:
            F.use(self.feature_set)

    @property
    def defaults(self) -> dict:
        """Valorile cu care se precompleteaza formularul: cererea tipica (v1) sau doar valorile institutiei (v2)."""
        return dict(DEFAULTS) if not self.partial else {**SYSTEM_DEFAULTS_V2, "product": "Consum", "term_months": 24}

    @property
    def required(self) -> list[str]:
        return list(REQUIRED_V2) if self.partial else []

    @property
    def accepted_fields(self) -> set[str]:
        self._activate()
        base = set(DEFAULTS) | {"income_confirmed", "loan_int_rate", "flag_recent_refusal"}
        if self.partial:
            v2 = F.INPUT_V2   # schema de intrare a dosarului partial, aceeasi pentru v2 si v3
            base |= set(v2["NUMERIC"] + v2["BOOLEAN"] + v2["CATEGORICAL"]) | {"external_debt_payment"}
        return base - DERIVED

    # --------------------------------------------------------------- pregatirea cererii
    def complete(self, app: dict) -> dict:
        """Verifica fiecare camp si calculeaza campurile derivate (v1: completeaza si valorile implicite).

        Ridica ValueError cu toate problemele gasite (mesaje in romana), inainte de orice calcul, ca o valoare
        imposibila (termen 0, datorii negative, venit confirmat peste cel declarat) sa nu ocoleasca regulile.
        """
        if not isinstance(app, dict):
            raise ValueError("cererea trebuie sa fie un obiect cu campuri")
        self._activate()
        if self.partial:
            return self._complete_v2(app)
        a = {**DEFAULTS, **{k: v for k, v in app.items() if not _missing(v)}}
        errs = []
        for c in BOOLEAN + ["is_blacklisted"]:
            if c in ("flag_online_application",):
                continue
            try:
                a[c] = _to_bool(c, a.get(c, False))
            except ValueError as e:
                errs.append(str(e))
        for c in CATEGORICAL:
            v = a.get(c)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
                v = str(int(v))  # ex. 0 pentru "0 zile"
            if not isinstance(v, str):
                errs.append(f"{_label(c)}: valoare nepermisa")
                continue
            a[c] = v.strip()
            if a[c] not in CATEGORY_VALUES[c]:
                errs.append(f"{_label(c)}: valoare nepermisa '{a[c]}'; permise: {', '.join(map(str, CATEGORY_VALUES[c]))}")
        for c, (lo, hi) in NUM_RANGES.items():
            if a.get(c) is None:
                continue
            try:
                x = _to_number(c, a[c])
            except ValueError as e:
                errs.append(str(e))
                continue
            if c in INTEGER_FIELDS and not x.is_integer():
                errs.append(f"{_label(c)}: trebuie sa fie un numar intreg")
            elif not (lo <= x <= hi):
                errs.append(f"{_label(c)}: {x:g} este in afara intervalului permis [{lo:g}; {hi:g}]")
            a[c] = x
        if not errs:
            terms = PRODUCT_TERMS.get(a["product"], [])
            if terms and int(a["term_months"]) not in terms:
                errs.append(f"Termen: {int(a['term_months'])} luni nu este oferit pentru produsul {a['product']}; "
                            f"termene permise: {', '.join(map(str, terms))}")
            if a.get("income_confirmed") is not None and a["income_confirmed"] > a["person_income"]:
                errs.append("Venit confirmat: nu poate depasi venitul declarat; corectati venitul declarat")
            if a["person_emp_length"] > a["person_age"] - 14:
                errs.append("Vechime in munca: mai mare decat permite varsta solicitantului")
        if errs:
            raise ValueError("; ".join(errs))
        if a.get("income_confirmed") is None:
            a["income_confirmed"] = a["person_income"]
        a["income_confirmed_ratio"] = round(a["income_confirmed"] / max(a["person_income"], 1), 4)
        a["loan_percent_income"] = round(a["loan_amnt"] / max(a["person_income"], 1), 2)
        rate = a["loan_int_rate"] if a.get("loan_int_rate") is not None else GRADE_MEDIAN_RATE.get(a.get("loan_grade"), 11.0)
        a["monthly_payment"] = round(annuity(a["loan_amnt"], rate, a["term_months"]), 2)
        a["dsti"] = round((a["monthly_payment"] + a["existing_debt_payment"]) / max(a["income_confirmed"] / 12, 1), 4)
        a["flag_online_application"] = a["channel"] == "online"
        a["flag_recent_refusal"] = bool(a.get("flag_recent_refusal")) or a["refusals_12m"] > 0
        a["fraud_score"] = int(sum(bool(a[f]) for f in FLAG_COLS))
        return a

    def _complete_v2(self, app: dict) -> dict:
        """Dosar partial: lipsurile raman lipsa (None), cu exceptia valorilor institutiei si a istoricului unui client
        fara istoric. Fiecare presupunere facuta este trecuta in lista "assumptions" a rezultatului."""
        given = {k: v for k, v in app.items() if not _missing(v) and k not in DERIVED}
        errs, assumptions = [], []
        lacking = [c for c in REQUIRED_V2 if c not in given]
        if lacking:
            raise ValueError("Campuri obligatorii lipsa: " + ", ".join(_label(c) for c in lacking))
        # datoriile la alti creditori: campul nou external_debt_payment; existing_debt_payment este acceptat ca sinonim
        if "external_debt_payment" not in given and "existing_debt_payment" in given:
            given["external_debt_payment"] = given["existing_debt_payment"]
        given.pop("existing_debt_payment", None)
        a = {**SYSTEM_DEFAULTS_V2, **given}
        IN = F.INPUT_V2   # schema de intrare v2; modelul (v2 sau v3) primeste apoi doar coloanele lui

        for c in IN["BOOLEAN"] + ["is_blacklisted"]:
            if c == "flag_online_application" or a.get(c) is None:
                continue
            try:
                a[c] = _to_bool(c, a[c])
            except ValueError as e:
                errs.append(str(e))
        for c in IN["CATEGORICAL"]:
            v = a.get(c)
            if v is None:
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
                v = str(int(v))
            if not isinstance(v, str):
                errs.append(f"{_label(c)}: valoare nepermisa")
                continue
            a[c] = v.strip()
            if a[c] not in IN["CATEGORY_VALUES"][c]:
                errs.append(f"{_label(c)}: valoare nepermisa '{a[c]}'; permise: {', '.join(map(str, IN["CATEGORY_VALUES"][c]))}")
        for c, (lo, hi) in {**NUM_RANGES, **NUM_RANGES_V2}.items():
            if a.get(c) is None:
                continue
            try:
                x = _to_number(c, a[c])
            except ValueError as e:
                errs.append(str(e))
                continue
            if c in INTEGER_FIELDS and not x.is_integer():
                errs.append(f"{_label(c)}: trebuie sa fie un numar intreg")
            elif not (lo <= x <= hi):
                errs.append(f"{_label(c)}: {x:g} este in afara intervalului permis [{lo:g}; {hi:g}]")
            a[c] = x
        if errs:
            raise ValueError("; ".join(errs))

        # --- date despre client necunoscute, dar niciodata lipsa la antrenare: valoarea tipica, cu presupunere
        imputed, marginal = [], []
        def impute(c, v, why):
            a[c] = v
            imputed.append(c)
            shown = F.VALUE_LABELS_RO.get(c, {}).get(v, v) if isinstance(v, str) else ("da" if v is True else v)
            assumptions.append(f"{_label(c)}: necunoscut, considerat „{shown}” ({why})")
        if a.get("loan_grade") is None:
            if a.get("loan_int_rate") is not None:   # clasa al carei nivel tipic de dobanda este cel mai apropiat
                g = min(GRADE_MEDIAN_RATE, key=lambda k: abs(GRADE_MEDIAN_RATE[k] - a["loan_int_rate"]))
                impute("loan_grade", g, f"clasa corespunzatoare dobanzii de {a['loan_int_rate']:g}%")
            else:
                # clasa mediana; media pe clase ar presupune clasa independenta de restul dosarului si da rezultate
                # mai slabe pe testul 2025 (AUC 0,826 fata de 0,833 cu clasa B)
                impute("loan_grade", "B", "clasa mediana a cererilor")
        for c, v in IMPUTE_V2.items():
            if a.get(c) is None:
                if c in MARGINAL_V2:
                    impute(c, v, "PD-ul este media pe toate situatiile, ponderata cu frecventa lor")
                    marginal.append(c)
                else:
                    impute(c, v, "valoarea tipica a cererilor")
        if a.get("income_source_main") is None:
            impute("income_source_main", INCOME_SOURCE_BY_EMPLOYMENT[a["employment_type"]],
                   "sursa uzuala pentru tipul ocuparii")

        # --- coerenta dosarului
        terms = PRODUCT_TERMS.get(a["product"], [])
        if terms and int(a["term_months"]) not in terms:
            errs.append(f"Termen: {int(a['term_months'])} luni nu este oferit pentru produsul {a['product']}; "
                        f"termene permise: {', '.join(map(str, terms))}")
        if a.get("person_emp_length") is not None and a["person_emp_length"] > a["person_age"] - 14:
            errs.append("Vechime in munca: mai mare decat permite varsta solicitantului")

        # venitul: confirmat daca exista venitul confirmat
        verified = a.get("income_verified")
        if verified is None:
            verified = a.get("income_confirmed") is not None
        if verified and a.get("income_confirmed") is None:
            errs.append("Venit confirmat: obligatoriu cand venitul este marcat ca fiind confirmat")
        if not verified and a.get("income_confirmed") is not None:
            errs.append("Venit confirmat: completat, dar venitul este marcat ca neconfirmat")
        if a.get("income_confirmed") is not None and a["income_confirmed"] > a["person_income"]:
            errs.append("Venit confirmat: nu poate depasi venitul declarat; corectati venitul declarat")
        method = a.get("income_confirmation_method")
        if not verified and method not in (None, "neconfirmat"):
            errs.append("Metoda de confirmare a venitului: aleasa, dar venitul nu este confirmat")
        if verified and method == "neconfirmat":
            errs.append("Metoda de confirmare a venitului: „neconfirmat”, dar venitul este confirmat")
        a["income_verified"] = bool(verified)
        if not verified:
            a["income_confirmation_method"] = "neconfirmat"

        # biroul de credit: raport disponibil daca s-a completat cel putin un camp din el
        bureau_given = [c for c in BUREAU_NUMERIC if a.get(c) is not None] + \
                       [c for c in BUREAU_CATEGORICAL if a.get(c) not in (None, "necunoscut")]
        bureau = a.get("bureau_report_available")
        if bureau is None:
            bureau = bool(bureau_given)
        if not bureau and bureau_given:
            errs.append("Raportul de la biroul de credit este marcat indisponibil, dar sunt completate campuri din el: "
                        + ", ".join(_label(c) for c in bureau_given))
        a["bureau_report_available"] = bool(bureau)
        if not bureau:
            for c in BUREAU_NUMERIC:
                a[c] = None
            for c in BUREAU_CATEGORICAL:
                a[c] = "necunoscut"

        # gajul: exista daca s-a ales un tip; evaluat daca exista valoarea evaluata
        ctype = a.get("collateral_type")
        has_coll = a.get("has_collateral")
        if has_coll is None:
            has_coll = ctype not in (None, "fara") or any(a.get(c) is not None for c in COLLATERAL_FIELDS)
        if has_coll and ctype in (None, "fara") and a["product"] in PRODUCT_COLLATERAL:
            # tipul uzual al produsului (Auto: mijloc de transport, HIL: imobil locativ ...); altfel modelul ar vedea
            # „fara gaj” la o cerere cu gaj. Presupunerea apare in rezultat.
            a["collateral_type"] = ctype = PRODUCT_COLLATERAL[a["product"]]
            assumptions.append(f"Tipul gajului: nespecificat, considerat „{F.VALUE_LABELS_RO['collateral_type'][ctype]}” "
                               f"(tipul uzual pentru {a['product']})")
        if not has_coll and (ctype not in (None, "fara") or any(a.get(c) is not None for c in COLLATERAL_FIELDS)):
            errs.append("Gaj: cererea este marcata fara gaj, dar sunt completate datele gajului")
        if has_coll and a["product"] not in POLICY_V2["max_ltv"]:
            errs.append(f"Gaj: produsul {a['product']} nu se acorda cu gaj")
        appraised = a.get("collateral_appraised")
        if appraised is None:
            appraised = a.get("collateral_value_appraised") is not None
        if appraised and a.get("collateral_value_appraised") is None:
            errs.append("Valoarea gajului evaluata: obligatorie cand gajul este marcat ca evaluat")
        if not appraised and a.get("collateral_value_appraised") is not None:
            errs.append("Valoarea gajului evaluata: completata, dar gajul este marcat ca neevaluat")
        a["has_collateral"], a["collateral_appraised"] = bool(has_coll), bool(has_coll and appraised)
        if not has_coll:
            a["collateral_type"] = "fara"

        # fidejusorul: exista daca s-a completat venitul lui
        if a.get("guarantor_income") is not None and a.get("has_guarantor") is False and "has_guarantor" in given:
            errs.append("Venitul fidejusorului: completat, dar cererea este marcata fara garant")
        if a.get("guarantor_income") is not None:
            a["has_guarantor"] = True

        # istoricul intern: fara relatie data, clientul este tratat ca nou
        if not any(c in given for c in INTERNAL_FIELDS):
            assumptions.append("Istoric intern: nu s-a indicat clientul (cod fiscal), cererea este tratata ca de la un "
                               "client nou, fara credite la noi")
        rel = a.get("client_relationship") or "nou"
        if rel == "nou":   # un client nou nu are istoric: valorile sunt cunoscute (zero), nu estimate
            for c, v in NEW_CLIENT_V2.items():
                if a.get(c) is None:
                    a[c] = v
        a["client_relationship"] = rel
        n_loans, n_active = a.get("internal_loans_count"), a.get("internal_active_loans")
        if rel == "nou" and (n_loans or 0) > 0:
            errs.append("Relatia cu institutia: „client nou”, dar are credite anterioare la noi")
        if rel == "activ" and n_active is not None and n_active == 0:
            errs.append("Relatia cu institutia: „client activ”, dar nu are credite active la noi")
        if rel == "revenit" and (n_active or 0) > 0:
            errs.append("Relatia cu institutia: „client revenit”, dar are credite active la noi")
        if n_loans is not None and n_active is not None and n_active > n_loans:
            errs.append("Credite active la noi: mai multe decat creditele anterioare")
        if errs:
            raise ValueError("; ".join(errs))
        for c in IN["BOOLEAN"]:
            if a.get(c) is None and c != "flag_online_application":
                a[c] = False

        # --- campuri derivate, calculate ca in generatorul v2 (src/synth/generate_v2.py)
        if a.get("external_debt_payment") is None:
            a["external_debt_payment"] = 0.0
            assumptions.append("Datorii la alti creditori: nedeclarate, considerate 0")
        a["existing_debt_payment"] = round(a["external_debt_payment"] + (a.get("internal_monthly_payment") or 0.0), 2)
        if a.get("income_sources_count") is None:
            a["income_sources_count"] = 1.0   # venitul declarat este cel putin o sursa
        a["income_confirmed_ratio"] = round(a["income_confirmed"] / max(a["person_income"], 1), 4) if verified else None
        a["loan_percent_income"] = round(a["loan_amnt"] / max(a["person_income"], 1), 2)
        rate = a["loan_int_rate"] if a.get("loan_int_rate") is not None else GRADE_MEDIAN_RATE.get(a.get("loan_grade"), 11.0)
        a["monthly_payment"] = round(annuity(a["loan_amnt"], rate, a["term_months"]), 2)
        basis = a["income_confirmed"] if verified else a["person_income"]
        a["dsti_basis"] = "confirmat" if verified else "declarat"
        a["dsti"] = round((a["monthly_payment"] + a["existing_debt_payment"]) / max(basis / 12, 1), 4)
        if a["collateral_appraised"]:
            haircut = POLICY_V2["collateral_haircut"].get(a["collateral_type"], 0.0)
            a["ltv_appraised"] = round(a["loan_amnt"] / a["collateral_value_appraised"], 4)
            a["collateral_coverage"] = round(a["collateral_value_appraised"] * (1 - haircut) / a["loan_amnt"], 4)
        else:
            a["ltv_appraised"] = a["collateral_coverage"] = None
        a["dossier_completeness"] = round((int(verified) + int(a["collateral_appraised"] or not has_coll)
                                           + int(bool(bureau)) + int(a.get("person_emp_length") is not None)) / 4, 2)
        a["flag_online_application"] = a["channel"] == "online"
        a["flag_recent_refusal"] = bool(a.get("flag_recent_refusal")) or (a.get("refusals_12m") or 0) > 0
        a["fraud_score"] = int(sum(bool(a.get(f)) for f in FLAG_COLS))
        a["assumptions"] = assumptions
        a["imputed"] = imputed
        a["marginal"] = marginal
        for c in IN["NUMERIC"] + IN["BOOLEAN"] + IN["CATEGORICAL"]:   # dosarul complet, cu necunoscutele explicite (None)
            a.setdefault(c, None)
        return a

    @staticmethod
    def validate(a: dict) -> list[str]:
        """Verificarea se face in complete(); aici ramane doar controlul campurilor derivate."""
        errs = []
        for c in ("monthly_payment", "dsti"):
            if not math.isfinite(float(a[c])) or a[c] < 0:
                errs.append(f"{_label(c)}: valoare calculata invalida")
        return errs

    def knockouts(self, a: dict) -> list[dict]:
        P = POLICY
        partial = "dsti_basis" in a
        income_basis = a["income_confirmed"] if not partial or a["income_verified"] else a["person_income"]
        rules = [
            ("KO1", "Lista neagra", a["is_blacklisted"]),
            ("KO2", "Varsta minima", a["person_age"] < P["min_age"]),
            ("KO3", "Varsta la scadenta peste limita", a["person_age"] + a["term_months"] / 12 > P["max_age_at_maturity"]),
            ("KO4", "Suspiciune de frauda (scor antifrauda)", a["fraud_score"] >= P["fraud_score_ko"]),
            ("KO5", "Intarziere 30+ zile in ultimele 12 luni",
             a.get("ext_max_dpd_12m") in ("31-60", "60+") or a.get("prev_max_dpd_internal") in ("31-60", "60+")),
            ("KO6", "Restructurare in 24 luni sau istoric Stage 2/3", a["restructured_24m"] or a["ever_stage23"]),
            ("KO7", "Venit confirmat sub prag" if not partial else f"Venit {a['dsti_basis']} sub prag",
             income_basis < P["min_confirmed_income"]),
            ("KO8", "Grad de indatorare (DSTI) peste plafon", a["dsti"] > P["dsti_cap"]),
        ]
        if partial:
            cap = POLICY_V2["max_ltv"].get(a["product"])
            rules.append(("KO9", "LTV evaluat peste plafonul produsului",
                          bool(a["collateral_appraised"] and cap and a["ltv_appraised"] > cap)))
        return [{"code": c, "rule": r, "failed": bool(f)} for c, r, f in rules]

    # --------------------------------------------------------------- scorare
    def _predict(self, rows: list[dict]):
        """Probabilitatile modelelor si ale ansamblului. Pentru campurile din a["marginal"] (necunoscute, fara valoare
        neutra), fiecare rand se evalueaza pe toate valorile campului, iar probabilitatile se mediaza cu frecventele lor."""
        self._activate()
        X = prepare(pd.DataFrame(rows))
        if not any(r.get("marginal") for r in rows):
            comps = self.ensemble.component_probas(X)
            return X, comps, self.ensemble.combine(comps)
        exp, owner, w = [], [], []
        for i, r in enumerate(rows):
            combos = [({}, 1.0)]
            for c in r.get("marginal") or []:
                combos = [({**d, c: v}, q * f) for d, q in combos for v, f in MARGINAL_V2[c].items()]
            tot = sum(q for _, q in combos)
            for d, q in combos:
                exp.append({**r, **d}); owner.append(i); w.append(q / tot)
        Xe = prepare(pd.DataFrame(exp))
        ce = self.ensemble.component_probas(Xe)
        ce["__ens"] = np.asarray(self.ensemble.combine(ce))
        owner, w = np.asarray(owner), np.asarray(w)
        agg = {k: np.bincount(owner, weights=np.asarray(v) * w, minlength=len(rows)) for k, v in ce.items()}
        ens = agg.pop("__ens")
        return X, agg, ens

    def decide_pd(self, pd_: float, ko_failed: bool) -> str:
        if ko_failed:
            return "Refuzat"
        if pd_ <= self.approve_below:
            return "Aprobat"
        if pd_ <= self.refer_below:
            return "Examinare manuala"
        return "Refuzat"

    def missing_documents(self, a: dict) -> list[dict]:
        """Documentele critice care lipsesc din dosar si conditia pe care trebuie sa o indeplineasca (setul v2)."""
        if "dsti_basis" not in a:
            return []
        docs = []
        cur = a.get("currency", "MDL")
        if not a["income_verified"]:
            need_dsti = 12 * (a["monthly_payment"] + a["existing_debt_payment"]) / POLICY["dsti_cap"]
            need = max(POLICY_V2["min_confirmed_share"] * a["person_income"], POLICY["min_confirmed_income"], need_dsti)
            docs.append({"code": "venit", "document": "Confirmarea venitului: date CNAS sau SFS, adeverinta de salariu "
                                                       "ori extras de cont",
                         "condition": f"venitul confirmat trebuie sa fie de cel putin {_money(need)} {cur} pe an "
                                      f"(din {_money(a['person_income'])} declarat)",
                         "min_confirmed_income": round(need, 0)})
        if a["has_collateral"] and not a["collateral_appraised"]:
            cap = POLICY_V2["max_ltv"].get(a["product"])
            need = a["loan_amnt"] / cap if cap else None
            docs.append({"code": "gaj", "document": "Raportul de evaluare a gajului, de la un evaluator autorizat",
                         "condition": (f"valoarea evaluata trebuie sa fie de cel putin {_money(need)} {cur} "
                                       f"(LTV maxim {cap:.0%} pentru {a['product']})") if need else "",
                         "min_appraised_value": round(need, -2) if need else None})
        key = [c for c in KEY_IMPUTED if c in (a.get("imputed") or [])]
        if key:
            docs.append({"code": "date", "document": "Completarea datelor clientului: " + ", ".join(_label(c) for c in key),
                         "condition": "decizia se reconfirma cu datele reale; valorile folosite acum sunt cele tipice",
                         "fields": key})
        return docs

    def final_decision(self, a: dict, pd_: float, ko_failed: bool) -> tuple[str, list[dict]]:
        """Decizia finala si documentele lipsa. In setul v2, o aprobare cu dosar incomplet devine conditionata;
        un refuz ramane refuz, iar examinarea manuala ramane examinare (cu documentele cerute)."""
        dec = self.decide_pd(pd_, ko_failed)
        docs = self.missing_documents(a) if dec != "Refuzat" else []
        if dec == "Aprobat" and docs:
            dec = "Aprobat conditionat"
        return dec, docs

    def reasons(self, X: pd.DataFrame, a: dict, top: int = 5) -> dict:
        feat, mlp_term, base = self.ensemble.contributions(X.iloc[[0]])
        c = feat[0]
        order = np.argsort(-np.abs(c))
        items = []
        for j in order:
            f = FEATURES[j]
            if abs(c[j]) < 1e-4:
                continue
            v = a.get(f)
            items.append({"feature": f, "label": LABELS_RO.get(f, f), "value": v,
                          "impact": round(float(c[j]), 4), "direction": "creste riscul" if c[j] > 0 else "scade riscul"})
        up = [i for i in items if i["impact"] > 0][:top]
        down = [i for i in items if i["impact"] < 0][:3]
        return {"increase": up, "decrease": down, "neural_term": round(float(mlp_term[0]), 4),
                "base_logodds": round(float(base[0]), 4), "all": items[:15]}

    def score(self, app: dict, explain: bool = True, alternatives: bool = True) -> dict:
        a = self.complete(app)
        errs = self.validate(a)
        if errs:
            raise ValueError("; ".join(errs))
        kos = self.knockouts(a)
        ko_failed = any(k["failed"] for k in kos)
        X, comps, p = self._predict([a])
        pd_ = float(p[0])
        decision, docs = self.final_decision(a, pd_, ko_failed)
        rec_rate = float(risk_based_rate(np.array([pd_]))[0])
        derived = ["monthly_payment", "dsti", "loan_percent_income", "income_confirmed_ratio", "fraud_score"]
        if self.partial:
            derived += ["dsti_basis", "existing_debt_payment", "ltv_appraised", "collateral_coverage",
                        "dossier_completeness"]
        res = {
            "model_version": self.version, "feature_set": self.feature_set, "partial": self.partial,
            "pd": round(pd_, 6), "score": int(pd_to_score(np.array([pd_]))[0]),
            "grade": str(pd_to_grade(np.array([pd_]))[0]), "decision": decision,
            "knockouts": kos, "knockout_failed": ko_failed,
            "thresholds": {"approve_below": self.approve_below, "refer_below": self.refer_below},
            "components": {k: round(float(v[0]), 6) for k, v in comps.items()},
            "weights": self.ensemble.weights,
            "derived": {k: a.get(k) for k in derived},
            "pricing": {"recommended_rate": rec_rate,
                        "expected_loss": round(pd_ * ECON["ead_ratio"] * ECON["lgd"] * a["loan_amnt"], 2),
                        "expected_profit_12m": round(float(expected_profit(
                            pd_, a["loan_amnt"], a.get("loan_int_rate") or rec_rate, a["term_months"])), 2)},
            "input": a,
        }
        if self.partial:
            res["missing_documents"] = docs
            res["preliminary"] = bool(docs) or not a["bureau_report_available"]
            res["assumptions"] = a["assumptions"]
            if decision == "Aprobat conditionat":
                res["conditions"] = {"title": "Aprobat conditionat: necesita documente", "documents": docs,
                                     "note": "Dupa primirea documentelor, cererea se scoreaza din nou cu datele confirmate."}
        if explain:
            res["reasons"] = self.reasons(X, a)
        if alternatives:
            res["alternatives"] = self.alternatives(a, ko_failed)
        return res

    # --------------------------------------------------------------- contrafactuale si limita
    def alternatives(self, a: dict, ko_failed: bool) -> dict:
        variants = []
        for f in (0.8, 0.6, 0.4):
            variants.append((f"Suma redusa la {int(f * 100)}%", {"loan_amnt": round(a["loan_amnt"] * f, -1)}))
        terms = [t for t in PRODUCT_TERMS.get(a["product"], []) if t > a["term_months"]]
        for t in terms[:2]:
            variants.append((f"Termen extins la {t} luni", {"term_months": t}))
        if not a["has_guarantor"] and a["product"] != "Online Cash":
            variants.append(("Adaugarea unui garant", {"has_guarantor": True}))
        if not a["has_collateral"] and a["product"] in ("Auto", "HIL", "Business", "Refinantare", "Consum"):
            change = {"has_collateral": True}
            if self.partial:
                change["collateral_type"] = PRODUCT_COLLATERAL[a["product"]]
            variants.append(("Adaugarea unui gaj", change))
        if self.partial:
            if not a["income_verified"] or a["income_confirmed"] < a["person_income"]:
                variants.append(("Confirmarea integrala a venitului",
                                 {"income_confirmed": a["person_income"], "income_verified": True,
                                  "income_confirmation_method": "adeverinta"}))
        elif a["income_confirmed"] < a["person_income"]:
            variants.append(("Confirmarea integrala a venitului", {"income_confirmed": a["person_income"]}))
        grid = [round(a["loan_amnt"] * f, -1) for f in np.linspace(1.0, 0.1, 10)]
        rows, meta = [], []
        candidates = [("variant", label, change, {**a, **change}) for label, change in variants]
        candidates += [("limit", amt, None, {**a, "loan_amnt": amt}) for amt in grid]
        for kind, label, change, app in candidates:
            try:
                rows.append(self.complete(app))
            except ValueError:  # varianta iese din limitele produsului (ex. suma sub minim): nu se propune
                continue
            meta.append((kind, label, change))
        if not rows:
            return {"counterfactuals": [], "max_approvable_amount": None}
        _X, _c, p = self._predict(rows)
        out, max_amount = [], None
        for (kind, label, change), row, pv in zip(meta, rows, p):
            kos_fail = any(k["failed"] for k in self.knockouts(row))
            dec, _docs = self.final_decision(row, float(pv), kos_fail)
            if kind == "variant":
                out.append({"change": label, "fields": change, "pd": round(float(pv), 6), "decision": dec})
            elif dec.startswith("Aprobat") and max_amount is None:
                max_amount = label
        return {"counterfactuals": out, "max_approvable_amount": max_amount}

    # --------------------------------------------------------------- lot
    def score_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """Scoreaza un lot. Un rand invalid nu opreste lotul: primeste decizia "Eroare date" si motivul.
        Granularitate: un rand de iesire = un rand de intrare, in aceeasi ordine."""
        rows, errors = [], []
        for r in df.to_dict(orient="records"):
            try:
                a = self.complete(r)
                err = self.validate(a)
            except (TypeError, ValueError, KeyError, ZeroDivisionError, OverflowError) as e:
                a, err = None, [str(e)]
            rows.append(a)
            errors.append("; ".join(err))
        ok = [i for i, e in enumerate(errors) if not e]
        n = len(rows)
        p = np.full(n, np.nan)
        ko_codes = [""] * n
        if ok:
            _X, _c, pv = self._predict([rows[i] for i in ok])
            p[ok] = pv
            for i in ok:
                ko_codes[i] = ",".join(k["code"] for k in self.knockouts(rows[i]) if k["failed"])
        out = df.copy()
        valid = ~np.isnan(p)
        out["pd"] = np.round(p, 6)
        out["score"] = pd.array([int(s) if v else None for s, v in zip(pd_to_score(np.nan_to_num(p, nan=0.5)), valid)], dtype="Int64")
        out["grade"] = [g if v else None for g, v in zip(pd_to_grade(np.nan_to_num(p, nan=0.5)), valid)]
        out["knockout"] = ko_codes
        decisions, documents = [], []
        for i in range(n):
            if not valid[i]:
                decisions.append("Eroare date")
                documents.append("")
                continue
            dec, docs = self.final_decision(rows[i], float(p[i]), bool(ko_codes[i]))
            decisions.append(dec)
            documents.append(",".join(d["code"] for d in docs))
        out["decision"] = decisions
        if self.partial:
            out["missing_documents"] = documents
        out["recommended_rate"] = [float(r) if v else None for r, v in zip(risk_based_rate(np.nan_to_num(p, nan=0.5)), valid)]
        out["error"] = errors
        return out


@lru_cache(maxsize=1)
def get_engine() -> DecisionEngine:
    return DecisionEngine()

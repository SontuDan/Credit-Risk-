"""Motorul decizional: reguli de eliminare -> ansamblu ML -> PD -> scor -> clasa -> decizie -> motive."""
from __future__ import annotations

import json
import math
from functools import lru_cache

import numpy as np
import pandas as pd

from .ml.ensemble import Ensemble
from .ml.features import BOOLEAN, CATEGORICAL, CATEGORY_VALUES, FEATURES, LABELS_RO, NUMERIC, prepare
from .ml.scoring import ECON, expected_profit, pd_to_grade, pd_to_score, risk_based_rate
from .settings import MODELS_DIR, POLICY

PRODUCT_TERMS = {
    "Online Cash": [3, 6, 9, 12], "Consum": [12, 18, 24, 36, 48], "Auto": [24, 36, 48, 60],
    "HIL": [24, 36, 48, 60, 84], "Business": [12, 24, 36, 48, 60], "Refinantare": [12, 24, 36, 48, 60],
}
FLAG_COLS = ["flag_shared_phone", "flag_shared_guarantor", "flag_multi_approvals_3d", "flag_partner_complaints",
             "flag_holiday_application", "flag_recent_refusal", "flag_online_application"]

# Valori implicite pentru campurile nefurnizate (cerere tipica)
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


# Intervalele admise pentru campurile numerice introduse de utilizator (valori in afara lor sunt erori de date).
NUM_RANGES = {
    "loan_amnt": (100, 10_000_000), "term_months": (1, 360), "loan_int_rate": (0, 100), "person_age": (18, 100),
    "person_income": (1, 1_000_000_000), "income_confirmed": (0, 1_000_000_000), "person_emp_length": (0, 70),
    "cb_person_cred_hist_length": (0, 80), "bureau_inquiries_6m": (0, 100), "bureau_active_loans": (0, 100),
    "existing_debt_payment": (0, 100_000_000), "prev_applications_internal": (0, 1000), "refusals_12m": (0, 365),
    "own_contribution_pct": (0, 1), "dependents_under18": (0, 20), "dependents_over18": (0, 20),
}
INTEGER_FIELDS = {"term_months", "person_age", "bureau_inquiries_6m", "bureau_active_loans",
                  "prev_applications_internal", "refusals_12m", "dependents_under18", "dependents_over18"}
TRUE_WORDS, FALSE_WORDS = {"1", "true", "da", "yes", "y"}, {"0", "false", "nu", "no", "n", ""}


def _label(c: str) -> str:
    return LABELS_RO.get(c, c)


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


class DecisionEngine:
    def __init__(self, version: str | None = None):
        reg = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))
        self.version = version or reg["active"]
        d = MODELS_DIR / self.version
        self.ensemble = Ensemble.load(d)
        self.metrics = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
        self.approve_below = self.metrics["cutoff"]["approve_below"]
        self.refer_below = self.metrics["cutoff"]["refer_below"]
        self.grade_rates = {g["grade"]: g for g in self.metrics.get("grades_test", [])}

    # --------------------------------------------------------------- pregatirea cererii
    @staticmethod
    def complete(app: dict) -> dict:
        """Completeaza valorile implicite, verifica fiecare camp si calculeaza campurile derivate.

        Ridica ValueError cu toate problemele gasite (mesaje in romana), inainte de orice calcul, ca o valoare
        imposibila (termen 0, datorii negative, venit confirmat peste cel declarat) sa nu ocoleasca regulile.
        """
        def missing(v):
            return v is None or (isinstance(v, str) and v.strip() == "") or (isinstance(v, float) and math.isnan(v))
        if not isinstance(app, dict):
            raise ValueError("cererea trebuie sa fie un obiect cu campuri")
        a = {**DEFAULTS, **{k: v for k, v in app.items() if not missing(v)}}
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
        rate = a["loan_int_rate"] if a.get("loan_int_rate") is not None else 11.0
        a["monthly_payment"] = round(annuity(a["loan_amnt"], rate, a["term_months"]), 2)
        a["dsti"] = round((a["monthly_payment"] + a["existing_debt_payment"]) / max(a["income_confirmed"] / 12, 1), 4)
        a["flag_online_application"] = a["channel"] == "online"
        a["flag_recent_refusal"] = bool(a.get("flag_recent_refusal")) or a["refusals_12m"] > 0
        a["fraud_score"] = int(sum(bool(a[f]) for f in FLAG_COLS))
        return a

    @staticmethod
    def validate(a: dict) -> list[str]:
        """Verificarea se face in complete(); aici ramane doar controlul campurilor derivate."""
        errs = []
        for c in ("monthly_payment", "dsti"):
            if not math.isfinite(float(a[c])) or a[c] < 0:
                errs.append(f"{_label(c)}: valoare calculata invalida")
        return errs

    @staticmethod
    def knockouts(a: dict) -> list[dict]:
        P = POLICY
        rules = [
            ("KO1", "Lista neagra", a["is_blacklisted"]),
            ("KO2", "Varsta minima", a["person_age"] < P["min_age"]),
            ("KO3", "Varsta la scadenta peste limita", a["person_age"] + a["term_months"] / 12 > P["max_age_at_maturity"]),
            ("KO4", "Suspiciune de frauda (scor antifrauda)", a["fraud_score"] >= P["fraud_score_ko"]),
            ("KO5", "Intarziere 30+ zile in ultimele 12 luni",
             a["ext_max_dpd_12m"] in ("31-60", "60+") or a["prev_max_dpd_internal"] in ("31-60", "60+")),
            ("KO6", "Restructurare in 24 luni sau istoric Stage 2/3", a["restructured_24m"] or a["ever_stage23"]),
            ("KO7", "Venit confirmat sub prag", a["income_confirmed"] < P["min_confirmed_income"]),
            ("KO8", "Grad de indatorare (DSTI) peste plafon", a["dsti"] > P["dsti_cap"]),
        ]
        return [{"code": c, "rule": r, "failed": bool(f)} for c, r, f in rules]

    # --------------------------------------------------------------- scorare
    def _predict(self, rows: list[dict]):
        X = prepare(pd.DataFrame(rows))
        comps = self.ensemble.component_probas(X)
        return X, comps, self.ensemble.combine(comps)

    def decide_pd(self, pd_: float, ko_failed: bool) -> str:
        if ko_failed:
            return "Refuzat"
        if pd_ <= self.approve_below:
            return "Aprobat"
        if pd_ <= self.refer_below:
            return "Examinare manuala"
        return "Refuzat"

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
        decision = self.decide_pd(pd_, ko_failed)
        rec_rate = float(risk_based_rate(np.array([pd_]))[0])
        res = {
            "model_version": self.version,
            "pd": round(pd_, 6), "score": int(pd_to_score(np.array([pd_]))[0]),
            "grade": str(pd_to_grade(np.array([pd_]))[0]), "decision": decision,
            "knockouts": kos, "knockout_failed": ko_failed,
            "thresholds": {"approve_below": self.approve_below, "refer_below": self.refer_below},
            "components": {k: round(float(v[0]), 6) for k, v in comps.items()},
            "weights": self.ensemble.weights,
            "derived": {k: a[k] for k in ["monthly_payment", "dsti", "loan_percent_income", "income_confirmed_ratio",
                                          "fraud_score"]},
            "pricing": {"recommended_rate": rec_rate,
                        "expected_loss": round(pd_ * ECON["ead_ratio"] * ECON["lgd"] * a["loan_amnt"], 2),
                        "expected_profit_12m": round(float(expected_profit(
                            pd_, a["loan_amnt"], a["loan_int_rate"] or rec_rate, a["term_months"])), 2)},
            "input": a,
        }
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
            variants.append(("Adaugarea unui gaj", {"has_collateral": True}))
        if a["income_confirmed"] < a["person_income"]:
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
            dec = self.decide_pd(float(pv), kos_fail)
            if kind == "variant":
                out.append({"change": label, "fields": change, "pd": round(float(pv), 6), "decision": dec})
            elif dec == "Aprobat" and max_amount is None:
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
        out["decision"] = [self.decide_pd(float(p[i]), bool(ko_codes[i])) if valid[i] else "Eroare date" for i in range(n)]
        out["recommended_rate"] = [float(r) if v else None for r, v in zip(risk_based_rate(np.nan_to_num(p, nan=0.5)), valid)]
        out["error"] = errors
        return out


@lru_cache(maxsize=1)
def get_engine() -> DecisionEngine:
    return DecisionEngine()

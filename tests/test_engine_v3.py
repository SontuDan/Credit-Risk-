"""Teste pentru motorul decizional cu modelul crs-v3 (setul de variabile v2: dosar partial, gaj, istoric intern).

Rulare: .venv\\Scripts\\python.exe -m pytest tests -q
Modelul activ al platformei nu se schimba: testele incarca crs-v3 direct si, pentru API, il folosesc doar in
interiorul testului. Testele se sar daca artefactele crs-v3 sau datele v2 lipsesc.
"""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CRS_APP_DB", str(Path(tempfile.mkdtemp()) / "test_app.db"))
os.environ.setdefault("CRS_OLLAMA_URL", "http://127.0.0.1:9")

from crs.ml import features as F  # noqa: E402

V3 = ROOT / "artifacts" / "models" / "crs-v3"
V2_DATA = ROOT / "data" / "synthetic" / "v2" / "model_dataset.parquet"
pytestmark = pytest.mark.skipif(not (V3 / "ensemble.json").exists(), reason="artefactele crs-v3 lipsesc")

MIN = {"product": "Consum", "loan_amnt": 6000, "term_months": 24, "person_age": 41, "person_income": 96000}
GOOD = {**MIN, "income_confirmed": 96000, "employment_type": "salariat", "person_emp_length": 12,
        "loan_intent": "EDUCATION", "loan_grade": "A", "loan_int_rate": 7.5, "cb_person_cred_hist_length": 12,
        "ext_max_dpd_12m": "0", "cb_person_default_on_file": "N", "bureau_inquiries_6m": 0, "bureau_active_loans": 1,
        "person_home_ownership": "MORTGAGE"}
AUTO = {**GOOD, "product": "Auto", "term_months": 36, "loan_amnt": 12000, "collateral_type": "I"}


@pytest.fixture(scope="module")
def eng():
    from crs.engine import DecisionEngine
    before = F.ACTIVE["name"]
    e = DecisionEngine("crs-v3")
    yield e
    F.use(before)          # celelalte teste lucreaza cu setul modelului activ


def test_v3_uses_partial_dossier(eng):
    assert eng.feature_set == "v2" and eng.partial
    assert eng.required == ["product", "loan_amnt", "term_months", "person_age", "person_income"]
    assert "person_income" not in eng.defaults and "income_confirmed" not in eng.defaults


def test_required_fields(eng):
    with pytest.raises(ValueError, match="obligatorii lipsa"):
        eng.complete({k: v for k, v in MIN.items() if k != "person_income"})


def test_minimal_application_keeps_unknowns(eng):
    a = eng.complete(MIN)
    assert a["income_verified"] is False and a["income_confirmed"] is None and a["income_confirmed_ratio"] is None
    assert a["bureau_report_available"] is False and a["ext_max_dpd_12m"] == "necunoscut"
    assert a["bureau_inquiries_6m"] is None and a["person_emp_length"] is None
    assert a["dsti_basis"] == "declarat" and a["dossier_completeness"] == 0.25
    assert a["client_relationship"] == "nou" and a["internal_loans_count"] == 0
    # istoricul intern, datoriile externe nedeclarate si cate o presupunere pentru fiecare camp completat tipic
    assert len(a["assumptions"]) == 2 + len(a["imputed"])
    assert a["loan_grade"] == "B" and a["employment_type"] == "salariat" and a["income_source_main"] == "salariu"
    assert a["is_resident"] is True


def test_unknown_never_missing_fields_are_completed(eng):
    """Campurile care nu lipsesc niciodata in setul de antrenare nu ajung la model ca None (training-serving skew)."""
    a = eng.complete(MIN)
    real_gaps = {"person_emp_length", "cb_person_cred_hist_length", "bureau_inquiries_6m", "bureau_active_loans",
                 "loan_int_rate", "income_confirmed", "income_confirmed_ratio", "collateral_value_declared",
                 "guarantor_income", "collateral_value_appraised", "ltv_appraised", "collateral_coverage",
                 "months_since_last_loan", "prev_max_dpd_internal", "internal_ontime_share"}
    assert [c for c in F.FEATURES if a[c] is None and c not in real_gaps] == []


def test_grade_from_rate_and_key_fields_make_approval_conditional(eng):
    a = eng.complete({**MIN, "loan_int_rate": 15.4})
    assert a["loan_grade"] == "D" and "loan_grade" in a["imputed"]
    r = eng.score({k: v for k, v in GOOD.items() if k != "person_home_ownership"}, alternatives=False)
    assert r["decision"] == "Aprobat conditionat"
    assert [d["code"] for d in r["missing_documents"]] == ["date"] and r["missing_documents"][0]["fields"] == ["person_home_ownership"]


def test_conditional_approval_lists_documents(eng):
    r = eng.score({k: v for k, v in GOOD.items() if k != "income_confirmed"}, alternatives=False)
    assert r["decision"] == "Aprobat conditionat" and r["preliminary"]
    doc = r["conditions"]["documents"][0]
    assert doc["code"] == "venit" and doc["min_confirmed_income"] >= 0.6 * GOOD["person_income"]
    full = eng.score(GOOD, alternatives=False)
    assert full["decision"] == "Aprobat" and full["missing_documents"] == [] and not full["preliminary"]


def test_unappraised_collateral_needs_appraisal(eng):
    r = eng.score({**AUTO, "collateral_value_declared": 20000}, alternatives=False)
    assert r["decision"] == "Aprobat conditionat"
    doc = [d for d in r["missing_documents"] if d["code"] == "gaj"][0]
    assert doc["min_appraised_value"] == round(AUTO["loan_amnt"] / 0.85, -2)


def test_ltv_cap_refuses(eng):
    r = eng.score({**AUTO, "collateral_value_appraised": 13000}, alternatives=False)   # LTV 0,92 > 0,85
    assert r["decision"] == "Refuzat"
    assert [k["code"] for k in r["knockouts"] if k["failed"]] == ["KO9"]
    ok = eng.score({**AUTO, "collateral_value_appraised": 20000}, alternatives=False)
    assert ok["decision"] == "Aprobat" and ok["derived"]["ltv_appraised"] == 0.6
    assert ok["derived"]["collateral_coverage"] == round(20000 * 0.65 / 12000, 4)


@pytest.mark.parametrize("app, msg", [
    ({**MIN, "has_collateral": False, "collateral_type": "E"}, "fara gaj"),
    ({**MIN, "income_verified": True}, "obligatoriu cand venitul"),
    ({**MIN, "bureau_report_available": False, "bureau_inquiries_6m": 2}, "biroul de credit"),
    ({**MIN, "client_relationship": "nou", "internal_loans_count": 2}, "client nou"),
    ({**MIN, "product": "Online Cash", "term_months": 6, "collateral_type": "H"}, "nu se acorda cu gaj"),
])
def test_contradictions_are_errors(eng, app, msg):
    with pytest.raises(ValueError, match=msg):
        eng.complete(app)


def test_collateral_type_inferred_from_product(eng):
    a = eng.complete({**AUTO, "collateral_type": None, "has_collateral": True})
    assert a["collateral_type"] == "I" and any("Tipul gajului" in x for x in a["assumptions"])


def test_internal_debt_is_added_once(eng):
    a = eng.complete({**GOOD, "client_relationship": "activ", "internal_loans_count": 1, "internal_active_loans": 1,
                      "internal_monthly_payment": 300, "external_debt_payment": 200})
    assert a["existing_debt_payment"] == 500
    again = eng.complete(a)                  # recompletarea (alternativele) nu dubleaza ratele interne
    assert again["existing_debt_payment"] == 500 and again["dsti"] == a["dsti"]


def test_batch_has_documents_column(eng):
    out = eng.score_batch(pd.DataFrame([GOOD, {k: v for k, v in GOOD.items() if k != "income_confirmed"},
                                        {**MIN, "person_income": None}]))
    assert list(out["decision"]) == ["Aprobat", "Aprobat conditionat", "Eroare date"]
    assert list(out["missing_documents"]) == ["", "venit", ""]


@pytest.mark.skipif(not V2_DATA.exists(), reason="datele v2 lipsesc")
def test_training_serving_consistency(eng):
    """Motorul primeste doar campurile introduse de om si calculeaza restul ca generatorul v2: PD-ul trebuie sa fie
    practic acelasi cu cel calculat pe randul din setul de date (diferente doar din rotunjirea raportului venitului)."""
    md = pd.read_parquet(V2_DATA)
    md = md[md["is_disbursed"] & (pd.to_datetime(md["application_date"]).dt.year == 2025)].sample(400, random_state=3)
    raw = sorted((eng.accepted_fields - {"is_blacklisted", "existing_debt_payment", "income_verified",
                                         "collateral_appraised", "bureau_report_available", "has_collateral"}) & set(md.columns))
    rows = []
    for r in md.to_dict(orient="records"):
        x = {k: r[k] for k in raw}
        x["external_debt_payment"] = r["existing_debt_payment"] - (r["internal_monthly_payment"] or 0)
        rows.append(eng.complete(x))
    A = pd.DataFrame(rows, index=md.index)
    for c in ["dsti", "existing_debt_payment", "ltv_appraised", "collateral_coverage", "dossier_completeness", "fraud_score"]:
        assert np.allclose(pd.to_numeric(A[c]).astype(float), md[c].astype(float), atol=2e-3, equal_nan=True), c
    F.use("v2")
    d = np.abs(eng.ensemble.predict_proba(F.prepare(A)) - eng.ensemble.predict_proba(F.prepare(md)))
    assert d.mean() < 5e-4 and d.max() < 0.03


def test_api_with_v3(eng, monkeypatch):
    from fastapi.testclient import TestClient

    import crs.api as api
    monkeypatch.setattr(api, "get_engine", lambda: eng)
    with TestClient(api.app) as c:
        tok = c.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin#2026"}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        meta = c.get("/api/v1/meta", headers=h).json()
        assert meta["feature_set"] == "v2" and meta["required"] == eng.required
        r = c.post("/api/v1/score", json={"application": MIN}, headers=h).json()
        assert r["decision"] in ("Aprobat conditionat", "Examinare manuala", "Refuzat") and "missing_documents" in r
        bad = c.post("/api/v1/score", json={"application": {"product": "Consum"}}, headers=h)
        assert bad.status_code == 422 and "obligatorii" in bad.json()["detail"]
        tpl = c.get("/api/v1/batch/template", headers=h).text.splitlines()[0].split(",")
        assert set(eng.required) <= set(tpl) and "collateral_value_appraised" in tpl
        prof = c.get("/api/v1/clients/XXXXXXXXXXXXX/profile", headers=h).json()
        assert prof["prefill"]["client_relationship"] == "nou" and prof["prefill"]["internal_loans_count"] == 0


def test_unknown_home_ownership_is_marginalized(eng):
    """Situatia locativa necunoscuta: PD-ul este media PD-urilor pe fiecare situatie, ponderata cu frecventa ei."""
    from crs.engine import MARGINAL_V2
    app = {k: v for k, v in GOOD.items() if k != "person_home_ownership"}
    pd_unknown = eng.score(app, alternatives=False)["pd"]
    expected = sum(f * eng.score({**app, "person_home_ownership": v}, alternatives=False)["pd"]
                   for v, f in MARGINAL_V2["person_home_ownership"].items())
    assert abs(pd_unknown - expected / sum(MARGINAL_V2["person_home_ownership"].values())) < 1e-4

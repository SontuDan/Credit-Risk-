"""Teste pentru motorul decizional cu modelul crs-v4 (setul de variabile v3: v2 curatat, cu monotonie).

Testele incarca crs-v4 direct; se sar daca artefactele lipsesc.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
V4 = ROOT / "artifacts" / "models" / "crs-v4"
pytestmark = pytest.mark.skipif(not (V4 / "ensemble.json").exists(), reason="artefactele crs-v4 lipsesc")

BASE = {"product": "Consum", "loan_amnt": 20000, "term_months": 24, "person_age": 35, "person_income": 120000,
        "person_home_ownership": "RENT", "loan_grade": "C"}


@pytest.fixture(scope="module")
def eng():
    from crs.engine import DecisionEngine
    return DecisionEngine("crs-v4")


def test_v4_uses_v3_set_and_partial_dossier(eng):
    from crs.ml import features as F
    assert eng.feature_set == "v3" and eng.partial
    # schema de intrare ramane v2: campurile scoase din model sunt acceptate in continuare
    for c in ["client_relationship", "income_confirmation_method", "income_sources_count", "collateral_appraised"]:
        assert c in eng.accepted_fields
    eng._activate()
    assert len(F.FEATURES) == 55


def test_pd_does_not_decrease_when_rate_or_debt_increases(eng):
    pds = [eng.score({**BASE, "loan_int_rate": r}, explain=False, alternatives=False)["pd"] for r in (8, 11, 14, 17, 20)]
    assert all(b >= a - 1e-6 for a, b in zip(pds, pds[1:])), pds
    pds = [eng.score({**BASE, "external_debt_payment": d}, explain=False, alternatives=False)["pd"]
           for d in (0, 1000, 2000, 4000)]
    assert all(b >= a - 1e-6 for a, b in zip(pds, pds[1:])), pds


def test_v2_only_fields_do_not_change_pd(eng):
    a = eng.score({**BASE, "income_sources_count": 1}, explain=False, alternatives=False)["pd"]
    b = eng.score({**BASE, "income_sources_count": 3}, explain=False, alternatives=False)["pd"]
    assert a == b


def test_scenarios_give_expected_decisions(eng):
    from crs import scenarios
    wrong = []
    for s in scenarios.SCENARIOS:
        r = eng.score(s["application"], explain=False, alternatives=False)
        if r["decision"] != s["expected"]:
            wrong.append((s["id"], s["expected"], r["decision"], r["pd"]))
    assert not wrong, wrong

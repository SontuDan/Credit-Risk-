"""Setul de variabile v3 (v2 curatat): structura, monotonia si compatibilitatea cu schema de intrare v2."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from crs.ml import features as F  # noqa: E402


def _cols(name):
    s = F.FEATURE_SETS[name]
    return s["NUMERIC"] + s["BOOLEAN"] + s["CATEGORICAL"]


def test_v3_is_v1_plus_causal_v2_fields():
    v1, v2, v3 = _cols("v1"), _cols("v2"), _cols("v3")
    assert len(v3) == 55 and len(set(v3)) == 55
    assert set(v1) <= set(v3) <= set(v2)
    dropped = set(v2) - set(v3)
    for c in ["client_relationship", "months_since_last_loan", "dossier_completeness", "collateral_appraised",
              "income_sources_count", "income_confirmation_method", "bureau_report_available",
              "internal_balance", "internal_ever_default"]:
        assert c in dropped
    for c in ["collateral_coverage", "ltv_appraised", "guarantor_income", "income_verified", "income_source_main"]:
        assert c in v3


def test_monotone_only_on_numeric_v3_features_and_only_in_v3():
    mono = F.FEATURE_SETS["v3"]["MONOTONE"]
    assert set(mono) <= set(F.FEATURE_SETS["v3"]["NUMERIC"])
    assert set(mono.values()) <= {-1, 1}
    before = F.ACTIVE["name"]
    try:
        F.use("v2")
        assert F.monotone() == {}
        F.use("v3")
        assert F.monotone() == mono
    finally:
        F.use(before)


def test_prepare_v3_ignores_v2_only_fields():
    before = F.ACTIVE["name"]
    try:
        F.use("v3")
        row = {c: None for c in _cols("v2")}
        row.update(product="Consum", loan_amnt=10000, client_relationship="revenit", income_confirmation_method="CNAS")
        X = F.prepare(pd.DataFrame([row]))
        assert list(X.columns) == _cols("v3")
        assert "client_relationship" not in X.columns
    finally:
        F.use(before)

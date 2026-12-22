"""Monitorizarea stabilitatii (PSI) si testarea la stres a portofoliului."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import data
from .ml.metrics import psi

DRIFT_NUMERIC = ["loan_amnt", "person_income", "income_confirmed_ratio", "dsti", "loan_percent_income",
                 "bureau_inquiries_6m", "person_age", "loan_int_rate", "fraud_score"]
DRIFT_CATEGORICAL = ["product", "channel", "loan_grade", "ext_max_dpd_12m", "employment_type"]


def psi_categorical(ref: pd.Series, cur: pd.Series) -> float:
    e = ref.value_counts(normalize=True)
    a = cur.value_counts(normalize=True).reindex(e.index, fill_value=0)
    e, a = e.clip(lower=1e-6), a.clip(lower=1e-6)
    return float(((a - e) * np.log(a / e)).sum())


@lru_cache(maxsize=1)
def drift() -> dict:
    cols = ", ".join(f"md.{c}" for c in DRIFT_NUMERIC + DRIFT_CATEGORICAL)
    df = data.q(f"""SELECT md.application_date, {cols}, s.pd_ensemble
                    FROM model_dataset md JOIN scores s USING (application_id)
                    WHERE md.application_date >= DATE '2024-07-01'""")
    df["month"] = pd.to_datetime(df["application_date"]).dt.to_period("M").astype(str)
    ref = df[df["month"] <= "2024-12"]
    out = []
    for mo in sorted(m for m in df["month"].unique() if m >= "2025-01"):
        cur = df[df["month"] == mo]
        row = {"month": mo, "score_psi": round(psi(ref["pd_ensemble"], cur["pd_ensemble"]), 5)}
        for c in DRIFT_NUMERIC:
            row[c] = round(psi(ref[c].dropna(), cur[c].dropna()), 5)
        for c in DRIFT_CATEGORICAL:
            row[c] = round(psi_categorical(ref[c].astype(str), cur[c].astype(str)), 5)
        out.append(row)
    return {"reference": "cereri 2024-07..2024-12", "months": out,
            "thresholds": {"stabil": 0.10, "atentie": 0.25},
            "features": DRIFT_NUMERIC + DRIFT_CATEGORICAL}


def stress(snapshot: str, shock_logodds: float, lgd: float, lgd_mult: float) -> dict:
    df = data.q("""
        SELECT p.balance, p.ifrs_stage, md.product, s.pd_ensemble pd
        FROM performance p JOIN loans l USING (loan_id) JOIN model_dataset md USING (application_id)
        JOIN scores s USING (application_id)
        WHERE p.snapshot_date = CAST(? AS DATE) AND p.balance > 0""", [snapshot])
    if df.empty:
        return {"snapshot": snapshot, "rows": 0}
    p = np.clip(df["pd"].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
    stressed = 1 / (1 + np.exp(-(np.log(p / (1 - p)) + shock_logodds)))
    s3 = df["ifrs_stage"].to_numpy() == 3
    base_pd = np.where(s3, 1.0, p)
    st_pd = np.where(s3, 1.0, stressed)
    bal = df["balance"].to_numpy(dtype=float)
    el_base = bal * base_pd * lgd
    el_st = bal * st_pd * min(lgd * lgd_mult, 1.0)
    by_prod = pd.DataFrame({"product": df["product"], "balance": bal, "el_base": el_base, "el_stress": el_st}) \
        .groupby("product").sum().reset_index()
    return {
        "snapshot": snapshot, "rows": int(len(df)), "balance": round(float(bal.sum()), 2),
        "mean_pd_base": round(float(p.mean()), 5), "mean_pd_stress": round(float(stressed.mean()), 5),
        "el_base": round(float(el_base.sum()), 2), "el_stress": round(float(el_st.sum()), 2),
        "el_ratio_base": round(float(el_base.sum() / bal.sum()), 5),
        "el_ratio_stress": round(float(el_st.sum() / bal.sum()), 5),
        "by_product": data.records(by_prod.round(2)),
        "params": {"shock_logodds": shock_logodds, "lgd": lgd, "lgd_mult": lgd_mult},
    }

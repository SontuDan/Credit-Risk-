"""Jurnalul sintetic al analistilor de credit: cine a examinat fiecare cerere din zona manuala si cum.

Rulare (din radacina proiectului, dupa generate.py si score_all.py):
    .venv\\Scripts\\python.exe src\\synth\\analysts.py

Granularitate:
  analysts.parquet         un rand = un analist (fictiv)
  analyst_reviews.parquet  un rand = o examinare manuala a unei cereri (toate cererile cu review_type = Manual)

Logica. Deciziile si rezultatele din setul de date (implicit v2, CRS_DATA_DIR) raman neschimbate: jurnalul doar atribuie fiecare cerere unui
analist din regiunea ei, activ la data cererii. Atribuirea foloseste regula lui Bayes:
    P(analist | decizie, neplata reala) ~ P(analist) * P(decizie | analist, neplata reala)
unde fiecare analist are o rata proprie de aprobare (severitate) si o abilitate de a separa clientii buni de
cei rai. Astfel analistii diferiti au, in mod consecvent cu datele, rate diferite de aprobare si de neplata.
Durata examinarii, asteptarea in coada si cererea de documente suplimentare se simuleaza din profilul
fiecarui analist si din complexitatea cererii. Numele sunt fictive.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("CRS_DATA_DIR", ROOT / "data" / "synthetic" / "v2"))   # setul folosit de platforma
MODELS = ROOT / "artifacts" / "models"
SEED = 2026

# id, nume (fictiv), regiune, angajat, plecat, rata de aprobare, abilitate, minute/dosar, ore asteptare, documente
ANALYSTS = [
    ("AN01", "Elena Rotaru", "Chisinau", "2019-03-01", None, 0.38, 0.95, 22, 3.0, 0.10),
    ("AN02", "Victor Ciobanu", "Chisinau", "2020-09-01", None, 0.50, 0.25, 15, 2.0, 0.06),
    ("AN03", "Mariana Lungu", "Chisinau", "2023-02-01", None, 0.42, 0.55, 34, 5.0, 0.22),
    ("AN04", "Ion Moraru", "Nord", "2018-05-01", None, 0.30, 0.70, 28, 4.0, 0.15),
    ("AN05", "Tatiana Cojocaru", "Nord", "2021-01-01", "2024-06-30", 0.47, 0.10, 18, 6.0, 0.08),
    ("AN06", "Andrei Popa", "Nord", "2024-07-01", None, 0.40, 0.50, 30, 4.5, 0.18),
    ("AN07", "Natalia Ursu", "Centru", "2017-11-01", None, 0.36, 0.85, 25, 2.5, 0.12),
    ("AN08", "Sergiu Rusu", "Centru", "2020-04-01", None, 0.44, 0.35, 20, 3.5, 0.09),
    ("AN09", "Olga Munteanu", "Centru", "2019-08-01", None, 0.33, 0.60, 40, 7.0, 0.25),
    ("AN10", "Dorin Sandu", "Sud", "2018-02-01", None, 0.41, 0.65, 24, 3.0, 0.11),
    ("AN11", "Irina Balan", "Sud", "2022-03-01", None, 0.48, 0.30, 19, 5.5, 0.07),
    ("AN12", "Mihail Gaidarji", "UTA Gagauzia", "2016-06-01", None, 0.39, 0.75, 26, 4.0, 0.13),
]
COLS = ["analyst_id", "analyst_name", "region", "hired", "left", "approval_propensity", "skill",
        "median_minutes", "median_wait_hours", "docs_rate"]


def main() -> None:
    rng = np.random.default_rng(SEED)
    an = pd.DataFrame(ANALYSTS, columns=COLS)
    an["hired"] = pd.to_datetime(an["hired"])
    an["left"] = pd.to_datetime(an["left"])

    md = pd.read_parquet(DATA / "model_dataset.parquet",
                         columns=["application_id", "application_date", "region", "product", "loan_amnt",
                                  "fraud_score", "review_type", "decision", "is_disbursed",
                                  "target_default_12m", "gt_true_default_12m"])
    md = md[md["review_type"] == "Manual"].reset_index(drop=True)
    reg = json.loads((MODELS / "registry.json").read_text(encoding="utf-8"))
    version = reg["active"]
    sc = pd.read_parquet(MODELS / f"scores_{version}.parquet", columns=["application_id", "pd_ensemble"])
    cut = json.loads((MODELS / version / "metrics.json").read_text(encoding="utf-8"))["cutoff"]
    n_before = len(md)
    md = md.merge(sc, on="application_id", how="left", validate="one_to_one")
    assert len(md) == n_before, "join-ul cu scorurile a schimbat numarul de randuri"

    date = pd.to_datetime(md["application_date"])
    approved = (md["decision"] != "Refuzat").to_numpy()
    bad = md["gt_true_default_12m"].astype(bool).to_numpy()
    analyst_idx = np.full(len(md), -1)
    for region, g in md.groupby("region").groups.items():
        cand = an.index[an["region"] == region].to_numpy()
        rows = np.asarray(g)
        d = date.iloc[rows].to_numpy()
        # activ la data cererii
        act = np.column_stack([(an.loc[j, "hired"] <= d) & (pd.isna(an.loc[j, "left"]) | (d <= an.loc[j, "left"]))
                               for j in cand]).astype(float)
        base = an.loc[cand, "approval_propensity"].to_numpy()
        skill = an.loc[cand, "skill"].to_numpy()
        z = np.log(base / (1 - base))[None, :] + skill[None, :] * np.where(bad[rows], -1.0, 1.0)[:, None]
        p_app = 1 / (1 + np.exp(-z))
        lik = np.where(approved[rows][:, None], p_app, 1 - p_app)
        w = act * lik
        w_sum = w.sum(axis=1, keepdims=True)
        assert (w_sum > 0).all(), f"nicio persoana activa in {region} pentru unele date"
        cum = np.cumsum(w / w_sum, axis=1)
        pick = (rng.random(len(rows))[:, None] > cum).sum(axis=1)
        analyst_idx[rows] = cand[np.minimum(pick, len(cand) - 1)]
    assert (analyst_idx >= 0).all()

    a = an.iloc[analyst_idx].reset_index(drop=True)
    complexity = 1 + 0.35 * (md["loan_amnt"] > 15000) + 0.15 * md["fraud_score"].clip(0, 3) \
        + 0.25 * md["product"].isin(["Business", "HIL"])
    minutes = np.round(a["median_minutes"].to_numpy() * complexity.to_numpy() * rng.lognormal(0, 0.40, len(md)), 1)
    docs = rng.random(len(md)) < a["docs_rate"].to_numpy()
    wait_h = a["median_wait_hours"].to_numpy() * rng.lognormal(0, 0.80, len(md)) + docs * rng.uniform(24, 72, len(md))
    received = date + pd.to_timedelta(9 * 60 + rng.integers(0, 8 * 60, len(md)), unit="m")
    decided = received + pd.to_timedelta(wait_h * 60 + minutes, unit="m")
    pd_m = md["pd_ensemble"].to_numpy()
    model_rec = np.where(pd_m <= cut["approve_below"], "Aprobat",
                         np.where(pd_m <= cut["refer_below"], "Examinare manuala", "Refuzat"))
    analyst_dec = np.where(approved, "Aprobat", "Refuzat")
    override = ((analyst_dec == "Aprobat") & (model_rec == "Refuzat")) | ((analyst_dec == "Refuzat") & (model_rec == "Aprobat"))

    out = pd.DataFrame({
        "review_id": [f"R{i + 1:06d}" for i in range(len(md))],
        "application_id": md["application_id"], "analyst_id": a["analyst_id"], "region": md["region"],
        "product": md["product"], "loan_amnt": md["loan_amnt"],
        "received_ts": received.dt.floor("min"), "decided_ts": decided.dt.floor("min"),
        "handling_minutes": minutes, "turnaround_hours": np.round((decided - received).dt.total_seconds() / 3600, 2),
        "docs_requested": docs, "analyst_decision": analyst_dec, "dataset_decision": md["decision"],
        "is_disbursed": md["is_disbursed"], "observed_default_12m": md["target_default_12m"],
        "true_default_12m": md["gt_true_default_12m"].astype(bool), "model_pd": np.round(pd_m, 6),
        "model_recommendation": model_rec, "override": override,
    }).sort_values("received_ts").reset_index(drop=True)
    out["review_id"] = [f"R{i + 1:06d}" for i in range(len(out))]
    assert out["application_id"].is_unique and len(out) == n_before

    an_out = an.copy()
    an_out["hired"] = an_out["hired"].dt.date
    an_out["left"] = an_out["left"].dt.date
    an_out = an_out.rename(columns={"hired": "hired_date", "left": "left_date"})  # "left" e cuvant rezervat SQL
    an_out.to_parquet(DATA / "analysts.parquet", index=False)
    out.to_parquet(DATA / "analyst_reviews.parquet", index=False)
    s = out.groupby("analyst_id").agg(n=("review_id", "size"), aprobare=("analyst_decision", lambda x: (x == "Aprobat").mean()))
    print(f"analyst_reviews: {len(out):,} randuri (= cereri manuale), {out['analyst_id'].nunique()} analisti")
    print(s.round(3).to_string())


if __name__ == "__main__":
    sys.exit(main())

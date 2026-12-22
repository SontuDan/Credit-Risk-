"""Scorarea tuturor cererilor cu modelul activ si scorul de anomalie (antifrauda).

Rezultat: artifacts/models/scores_<versiune>.parquet (un rand = o cerere).
Rulare: .venv\\Scripts\\python.exe src\\crs\\ml\\score_all.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.ml.ensemble import Ensemble  # noqa: E402
from crs.ml.features import FEATURES, prepare  # noqa: E402
from crs.ml.scoring import pd_to_grade, pd_to_score  # noqa: E402
from crs.settings import DATA_DIR, MODELS_DIR  # noqa: E402

ANOMALY_COLS = ["loan_amnt", "loan_percent_income", "income_confirmed_ratio", "dsti", "bureau_inquiries_6m",
                "bureau_active_loans", "refusals_12m", "fraud_score", "person_age", "person_emp_length",
                "cb_person_cred_hist_length"]


def main() -> None:
    t0 = time.time()
    version = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))["active"]
    ens = Ensemble.load(MODELS_DIR / version)
    md = pd.read_parquet(DATA_DIR / "model_dataset.parquet", columns=["application_id"] + FEATURES)
    X = prepare(md)
    parts = []
    for i in range(0, len(X), 200_000):
        xb = X.iloc[i:i + 200_000]
        comps = ens.component_probas(xb)
        p = ens.combine(comps)
        parts.append(pd.DataFrame({"pd_ensemble": p, **{f"pd_{k}": v for k, v in comps.items()}}, index=xb.index))
        print(f"  scorat {min(i + 200_000, len(X)):,}/{len(X):,}", flush=True)
    sc = pd.concat(parts)
    out = pd.DataFrame({"application_id": md["application_id"]})
    out = out.join(sc.astype("float32"))
    out["score"] = pd_to_score(out["pd_ensemble"].to_numpy()).astype("int16")
    out["grade"] = pd_to_grade(out["pd_ensemble"].to_numpy())

    A = md[ANOMALY_COLS].astype("float64")
    A = A.fillna(A.median())
    iso = IsolationForest(n_estimators=200, max_samples=4096, contamination="auto", random_state=42, n_jobs=-1)
    iso.fit(A.sample(200_000, random_state=0))
    out["anomaly_score"] = (-iso.score_samples(A)).astype("float32")      # mai mare = mai neobisnuit
    thr = float(np.quantile(out["anomaly_score"], 0.99))
    out["anomaly_flag"] = out["anomaly_score"] >= thr
    path = MODELS_DIR / f"scores_{version}.parquet"
    out.to_parquet(path, index=False)
    print(f"Scris {path} ({len(out):,} randuri) in {time.time() - t0:.1f} s; prag anomalie (top 1%) = {thr:.4f}")


if __name__ == "__main__":
    main()

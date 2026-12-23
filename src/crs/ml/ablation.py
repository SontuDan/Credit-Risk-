"""Ablatia care a dus la setul de variabile v3 (vezi reports/curatare_variabile_v3.md).

Un rand = o cerere acordata din setul v2. Un singur model LightGBM pe varianta: antrenare 2021-2023, oprire timpurie
pe 2024 S1, masurare pe 2024 S2 si pe 2025; fiecare varianta cu trei seminte. Scrie reports/ablatie_v3_rerulare.json
(raportul salvat, reports/ablatie_v3.json, ramane neschimbat). Durata: circa 10 minute.

Rulare (din radacina proiectului): .venv\\Scripts\\python.exe src\\crs\\ml\\ablation.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

SRC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SRC))
from crs.ml import features as F  # noqa: E402

ROOT = SRC.parent
SEEDS = (42, 7, 2025)


def cols(name: str) -> list[str]:
    s = F.FEATURE_SETS[name]
    return s["NUMERIC"] + s["BOOLEAN"] + s["CATEGORICAL"]


def main() -> None:
    P = json.loads((ROOT / "artifacts/models/tuned_params.json").read_text(encoding="utf-8"))["lightgbm"]
    P3 = json.loads((ROOT / "artifacts/models/tuned_params_v3.json").read_text(encoding="utf-8"))["lightgbm"]
    v1, v2, v3 = cols("v1"), cols("v2"), cols("v3")
    mono = F.FEATURE_SETS["v3"]["MONOTONE"]
    F.use("v2")   # pregatirea pe schema completa; fiecare varianta isi alege apoi coloanele
    df = pd.read_parquet(ROOT / "data/synthetic/v2/model_dataset.parquet")
    df = df[df["is_disbursed"]].reset_index(drop=True)
    d = pd.to_datetime(df["application_date"])
    X, y = F.prepare(df), F.to_target(df)
    S = {"train": d.dt.year <= 2023, "valid_a": (d.dt.year == 2024) & (d.dt.month <= 6),
         "valid_b": (d.dt.year == 2024) & (d.dt.month >= 7), "test": d.dt.year == 2025}
    S = {k: v.to_numpy() for k, v in S.items()}
    variants = {
        "v2_complet": (v2, P), "doar_v1": (v1, P), "v3": (v3, P), "v3_reg_moderata": (v3, P3),
        "v3_reg_moderata_monotonie": (v3, {**P3, "monotone_constraints": [mono.get(c, 0) for c in v3],
                                          "monotone_constraints_method": "advanced"}),
    }
    out = {}
    for name, (cc, params) in variants.items():
        runs = []
        for seed in SEEDS:
            m = lgb.LGBMClassifier(n_estimators=5000, subsample_freq=1, random_state=seed, verbose=-1, **params)
            m.fit(X.loc[S["train"], cc], y[S["train"]], eval_set=[(X.loc[S["valid_a"], cc], y[S["valid_a"]])],
                  eval_metric="auc", callbacks=[lgb.early_stopping(150, verbose=False)])
            r = {k: float(roc_auc_score(y[v], m.predict_proba(X.loc[v, cc])[:, 1])) for k, v in S.items()}
            r["trees"] = int(m.best_iteration_ or 0)
            runs.append(r)
        agg = {k: round(float(np.mean([r[k] for r in runs])), 5) for k in runs[0]}
        agg.update(test_sd=round(float(np.std([r["test"] for r in runs])), 5),
                   gap_train_test=round(agg["train"] - agg["test"], 5), n_features=len(cc))
        out[name] = agg
        print(name, agg, flush=True)
    (ROOT / "reports/ablatie_v3_rerulare.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

"""Verificarea setului sintetic. Fiecare criteriu tipareste "Gx PASS" sau "Gx FAIL".

Rulare: .venv\\Scripts\\python.exe src\\synth\\validate.py [--version v1] [--gate G1]
Raportul complet se scrie in reports/validare_<versiune>.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
from load_kaggle import clean, load_raw  # noqa: E402
from synth.generate import CAT_COLS, CORE_FEATURES, GRADES, dictionary_path, encode  # noqa: E402
from synth.schema import SCHEMA  # noqa: E402

ROOT = SRC.parent


def load(version: str) -> dict[str, pd.DataFrame]:
    d = ROOT / "data" / "synthetic" / version
    return {name: pd.read_parquet(d / f"{name}.parquet") for name in SCHEMA}


def gates(t: dict[str, pd.DataFrame], kag: pd.DataFrame, expected_n: int,
          version: str) -> list[tuple[str, bool, str]]:
    app, gt, ln, perf, col, ev, cl, md = (t[k] for k in ["applications", "ground_truth", "loans", "performance",
                                                         "collateral", "events", "clients", "model_dataset"])
    out = []

    ok = len(app) == expected_n and app["application_id"].is_unique and len(md) == expected_n
    out.append(("G1", ok, f"cereri={len(app):,}, model_dataset={len(md):,}, id unic={app['application_id'].is_unique}"))

    fk = {
        "applications.client_id": app["client_id"].isin(cl["client_id"]).all(),
        "ground_truth.application_id": gt["application_id"].isin(app["application_id"]).all() and len(gt) == len(app),
        "loans.application_id": ln["application_id"].isin(app["application_id"]).all(),
        "loans = cereri acordate": len(ln) == (app["decision"] == "Aprobat si acordat").sum(),
        "collateral.loan_id": col["loan_id"].isin(ln["loan_id"]).all(),
        "performance.loan_id": perf["loan_id"].isin(ln["loan_id"]).all(),
        "performance cheie unica": not perf.duplicated(["loan_id", "mob"]).any(),
        "events.loan_id": ev["loan_id"].isin(ln["loan_id"]).all(),
        "client_id unic": cl["client_id"].is_unique, "loan_id unic": ln["loan_id"].is_unique,
    }
    bad = [k for k, v in fk.items() if not v]
    out.append(("G2", not bad, "toate cheile valide" if not bad else f"esuate: {bad}"))

    rate = gt["true_default_12m"].mean()
    out.append(("G3", 0.20 <= rate <= 0.24, f"rata reala de neplata la solicitanti={rate:.4f} (interval 0,20-0,24)"))

    appr = app["decision"].ne("Refuzat").mean()
    m = app.merge(gt, on="application_id")
    booked = ln["default_12m"].mean()
    refused = m.loc[m["decision"] == "Refuzat", "true_default_12m"].mean()
    out.append(("G4", 0.50 <= appr <= 0.75 and booked < refused,
                f"rata de aprobare={appr:.4f}; neplata acordati={booked:.4f} < neplata reala refuzati={refused:.4f}"))

    cats = {c: sorted(kag[c].dropna().unique().tolist()) for c in CAT_COLS}
    params = dict(max_iter=300, learning_rate=0.05, categorical_features=[CORE_FEATURES.index(c) for c in CAT_COLS],
                  random_state=0)
    s = m.sample(min(len(m), 300_000), random_state=0)
    tstr = HistGradientBoostingClassifier(**params).fit(encode(s, cats), s["true_default_12m"])
    auc_tstr = roc_auc_score(kag["loan_status"], tstr.predict_proba(encode(kag, cats))[:, 1])
    cv = cross_val_predict(HistGradientBoostingClassifier(**params), encode(kag, cats), kag["loan_status"],
                           cv=StratifiedKFold(5, shuffle=True, random_state=0), method="predict_proba")[:, 1]
    auc_real = roc_auc_score(kag["loan_status"], cv)
    out.append(("G5", auc_tstr >= 0.80,
                f"TSTR AUC pe Kaggle={auc_tstr:.4f} (prag 0,80); referinta Kaggle CV AUC={auc_real:.4f}"))

    diffs = {c: abs(app[c].isna().mean() - kag[c].isna().mean()) for c in ["person_emp_length", "loan_int_rate"]}
    out.append(("G6", all(v <= 0.01 for v in diffs.values()),
                "diferente lipsa: " + ", ".join(f"{k}={v:.4f}" for k, v in diffs.items())))

    mx = perf.groupby("loan_id")["dpd"].max()
    lv = ln.set_index("loan_id")
    over90 = (mx.reindex(lv.index).fillna(0) > 90)
    consistent = (over90 == lv["default_12m"]).all()
    first90 = perf[perf["dpd"] > 90].groupby("loan_id")["mob"].min()
    month_ok = (first90 == lv.loc[first90.index, "default_month"]).all()
    out.append(("G7", bool(consistent and month_ok and perf["mob"].between(1, 12).all()),
                f"default_12m = (max dpd > 90): {consistent}; default_month = prima luna >90: {month_ok}"))

    miss = {}
    for name, cols in SCHEMA.items():
        exp = [c for c, _t, _d in cols]
        if list(t[name].columns) != exp:
            miss[name] = set(exp) ^ set(t[name].columns)
    dict_path = dictionary_path(version)
    text = dict_path.read_text(encoding="utf-8") if dict_path.exists() else ""
    undocumented = [c for name in SCHEMA for c in t[name].columns if f"`{c}`" not in text]
    out.append(("G8", not miss and not undocumented,
                f"tabele cu nepotriviri: {miss or 'niciuna'}; coloane nedocumentate: {undocumented or 'niciuna'}"))

    by_grade = gt.merge(app[["application_id", "loan_grade"]]).groupby("loan_grade")["true_default_12m"].mean()
    vals = by_grade.reindex(GRADES).to_numpy()
    mono = bool(np.all(np.diff(vals) > 0))
    out.append(("G9", mono, "neplata pe clase A-G: " + ", ".join(f"{g}={v:.3f}" for g, v in zip(GRADES, vals))))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--n", type=int, default=1_000_000)
    ap.add_argument("--gate")
    a = ap.parse_args()
    kag = clean(load_raw())
    res = gates(load(a.version), kag, a.n, a.version)
    lines = [f"# Validarea setului sintetic {a.version}", "", "| Criteriu | Rezultat | Detalii |", "|---|---|---|"]
    for g, ok, det in res:
        if a.gate in (None, g):
            print(f"{g} {'PASS' if ok else 'FAIL'} - {det}")
        lines.append(f"| {g} | {'PASS' if ok else 'FAIL'} | {det} |")
    if all(ok for _g, ok, _d in res):
        print("ALL GATES PASS")
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"validare_{a.version}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

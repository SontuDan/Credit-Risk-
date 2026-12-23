"""Pipeline multi-model pe doua niveluri: modele generale, experti pe domenii si un meta-model care le combina.

Rulare (din radacina proiectului):
  .venv\\Scripts\\python.exe src\\crs\\ml\\multimodel.py
Variabile de mediu optionale:
  CRS_MM_BASE     versiunea cu modelele de baza (implicit crs-v3); "none" = doar expertii
  CRS_DATA        setul model_dataset (implicit data/synthetic/v2/model_dataset.parquet)
  CRS_EXTRA_DATA  seturi suplimentare separate prin ';' (doar 2021-2024, ca la train.py)
  CRS_SAMPLE      test rapid pe un esantion (numar de randuri pe set)

Un rand = o cerere de credit acordata; tinta = neplata 90+ zile in primele 12 luni.

Nivelul 0a: cele 5 modele de baza ale versiunii (scorecard, LightGBM, XGBoost, CatBoost, MLP), antrenate pe toate
variabilele. Nivelul 0b: sase experti LightGBM, fiecare antrenat doar pe un bloc de variabile (cererea, capacitatea
de plata, biroul de credit, istoricul intern, gajul, frauda). Toate modelele de nivel 0 sunt antrenate pe 2021-2023,
cu oprire timpurie pe validarea A (2024 S1).

Nivelul 1 se antreneaza pe validarea B (2024 S2), pe log-sansele modelelor de nivel 0:
  - stacking_baza:    ansamblul existent al versiunii (regresie logistica cu ponderi nenegative pe 5 modele);
  - stacking_extins:  aceeasi regresie, pe 5 modele + 6 experti;
  - meta_gbm:         LightGBM mic peste log-sanse si contextul dosarului (raport de birou, venit confirmat, gaj
                      evaluat, relatia cu clientul, completitudinea dosarului, produsul). Log-sansele au restrictie
                      monotona crescatoare, deci meta-modelul invata doar cat de mult sa creada fiecare model in
                      fiecare situatie, nu sa le inverseze. Numarul de arbori se alege pe iul-oct -> nov-dec, apoi
                      modelul se reantreneaza pe toata validarea B.
Testul (2025) nu este folosit la nicio alegere. Rezultatul: reports/multimodel_<versiune>.md si .json, iar modelele
in artifacts/models/<versiune>/multimodel/.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.ml import features as F  # noqa: E402
from crs.ml import metrics as M  # noqa: E402
from crs.ml.ensemble import Ensemble, logit, sigmoid  # noqa: E402

ROOT = SRC.parent
ART = ROOT / "artifacts" / "models"
BASE = os.environ.get("CRS_MM_BASE", "crs-v3")
DATA = Path(os.environ.get("CRS_DATA") or ROOT / "data" / "synthetic" / "v2" / "model_dataset.parquet").resolve()
EXTRA = [Path(p) for p in os.environ.get("CRS_EXTRA_DATA", "").split(";") if p.strip()]
SAMPLE = int(os.environ.get("CRS_SAMPLE", "0"))
SEED = 42

# Blocurile de variabile ale expertilor. O variabila poate aparea in mai multe blocuri cand are sens in ambele
# (de exemplu rata lunara pentru cerere si pentru capacitatea de plata).
BLOCKS = {
    "cerere": ["loan_amnt", "term_months", "loan_int_rate", "monthly_payment", "loan_percent_income",
               "own_contribution_pct", "product", "loan_intent", "loan_grade", "channel", "currency",
               "interest_type", "flag_online_application", "flag_holiday_application"],
    "capacitate": ["person_age", "person_income", "income_confirmed", "income_confirmed_ratio", "person_emp_length",
                   "employment_type", "dsti", "existing_debt_payment", "monthly_payment", "loan_percent_income",
                   "dependents_under18", "dependents_over18", "marital_status", "person_home_ownership", "region",
                   "locality_type", "is_resident", "income_verified", "income_source_main",
                   "income_confirmation_method", "income_sources_count"],
    "birou": ["cb_person_cred_hist_length", "bureau_inquiries_6m", "bureau_active_loans", "cb_person_default_on_file",
              "ext_max_dpd_12m", "bureau_report_available", "existing_debt_payment"],
    "intern": ["prev_applications_internal", "refusals_12m", "prev_max_dpd_internal", "restructured_24m",
               "ever_stage23", "flag_recent_refusal", "internal_loans_count", "internal_active_loans",
               "internal_balance", "internal_monthly_payment", "internal_ontime_share", "months_since_last_loan",
               "internal_ever_default", "client_relationship"],
    "gaj": ["has_collateral", "has_guarantor", "collateral_type", "collateral_value_declared",
            "collateral_value_appraised", "ltv_appraised", "collateral_coverage", "collateral_appraised",
            "guarantor_income", "loan_amnt", "dossier_completeness"],
    "frauda": ["fraud_score", "flag_shared_phone", "flag_shared_guarantor", "flag_multi_approvals_3d",
               "flag_partner_complaints", "channel", "flag_online_application"],
}
BLOCK_LABELS = {"cerere": "Cererea si produsul", "capacitate": "Capacitatea de plata", "birou": "Biroul de credit",
                "intern": "Istoricul intern", "gaj": "Gajul si garantia", "frauda": "Semnale de frauda"}
CONTEXT = ["bureau_report_available", "income_verified", "collateral_appraised", "has_collateral",
           "client_relationship", "dossier_completeness", "product"]
SEGMENTS = {
    "client_relationship": "Relatia cu clientul",
    "income_verified": "Venit confirmat la decizie",
    "collateral_appraised": "Gaj evaluat la decizie (doar cererile cu gaj)",
    "bureau_report_available": "Raport de birou disponibil",
}
EXPERT_PARAMS = dict(learning_rate=0.05, num_leaves=31, min_child_samples=200, subsample=0.8, subsample_freq=1,
                     colsample_bytree=0.8, reg_lambda=1.0)
META_PARAMS = dict(learning_rate=0.03, num_leaves=15, max_depth=4, min_child_samples=500, subsample=0.8,
                   subsample_freq=1, colsample_bytree=0.9, reg_lambda=5.0)


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def load_splits() -> dict[str, pd.DataFrame]:
    cols = list(dict.fromkeys(F.FEATURES + [F.TARGET, "application_date", "is_disbursed", "gt_true_pd",
                                            "gt_is_fraud"]))
    parts = []
    for i, f in enumerate([DATA] + EXTRA):
        p = pd.read_parquet(f, columns=cols)
        p = p[p["is_disbursed"]]
        if i:  # seturile suplimentare nu intra in test
            p = p[pd.to_datetime(p["application_date"]).dt.year <= 2024]
        parts.append(p)
    df = pd.concat(parts, ignore_index=True)
    d = pd.to_datetime(df["application_date"])
    S = {"train": df[d.dt.year <= 2023], "valid_a": df[(d.dt.year == 2024) & (d.dt.month <= 6)],
         "valid_b": df[(d.dt.year == 2024) & (d.dt.month >= 7)], "test": df[d.dt.year == 2025]}
    if SAMPLE:
        S = {k: v.sample(min(SAMPLE, len(v)), random_state=0) for k, v in S.items()}
    return {k: v.sort_values("application_date").reset_index(drop=True) for k, v in S.items()}


def fit_nonneg_stacker(Z: np.ndarray, y: np.ndarray, l2: float = 1e-3) -> tuple[float, np.ndarray]:
    """Regresie logistica cu ponderi nenegative (aceeasi metoda ca in train.py)."""
    from scipy.optimize import minimize

    def loss(theta):
        p = 1 / (1 + np.exp(-(theta[0] + Z @ theta[1:])))
        eps = 1e-9
        ll = -np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)) + l2 * np.sum(theta[1:] ** 2)
        return ll, np.r_[np.mean(p - y), Z.T @ (p - y) / len(y) + 2 * l2 * theta[1:]]

    k = Z.shape[1]
    res = minimize(loss, np.r_[0.0, np.full(k, 1.0 / k)], jac=True, method="L-BFGS-B",
                   bounds=[(None, None)] + [(0, None)] * k)
    return float(res.x[0]), res.x[1:]


def fit_expert(cols, X, Y):
    import lightgbm as lgb
    m = lgb.LGBMClassifier(n_estimators=4000, random_state=SEED, verbose=-1, **EXPERT_PARAMS)
    m.fit(X["train"][cols], Y["train"], eval_set=[(X["valid_a"][cols], Y["valid_a"])], eval_metric="auc",
          callbacks=[lgb.early_stopping(100, verbose=False)])
    return m


def meta_frame(Z: dict[str, np.ndarray], Xs: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    out = pd.DataFrame({f"z_{n}": Z[n] for n in names}, index=Xs.index)
    for c in CONTEXT:
        out[c] = Xs[c]
    return out


def fit_meta_gbm(Mb: pd.DataFrame, yb: np.ndarray, dates: pd.Series, names: list[str]):
    """Alege numarul de arbori pe iul-oct -> nov-dec, apoi reantreneaza pe toata validarea B."""
    import lightgbm as lgb
    mono = [1 if c.startswith("z_") else 0 for c in Mb.columns]
    early = (pd.to_datetime(dates).dt.month <= 10).to_numpy()
    probe = lgb.LGBMClassifier(n_estimators=3000, random_state=SEED, verbose=-1, monotone_constraints=mono,
                               **META_PARAMS)
    probe.fit(Mb[early], yb[early], eval_set=[(Mb[~early], yb[~early])], eval_metric="binary_logloss",
              callbacks=[lgb.early_stopping(100, verbose=False)])
    n = max(50, int(round((probe.best_iteration_ or 300) * 1.15)))
    final = lgb.LGBMClassifier(n_estimators=n, random_state=SEED, verbose=-1, monotone_constraints=mono,
                               **META_PARAMS).fit(Mb, yb)
    return final, n


def measures(y, p) -> dict:
    if not 0 < y.sum() < len(y):
        return {"n": int(len(y)), "default_rate": round(float(y.mean()), 5), "auc": None, "gini": None, "ks": None,
                "brier": None}
    s = M.summary(y, p)
    return {"n": int(len(y)), "default_rate": round(float(y.mean()), 5), "auc": s["auc"], "gini": s["gini"],
            "ks": s["ks"], "brier": s["brier"], "mean_pd": round(float(p.mean()), 5)}


def main() -> None:
    t0 = time.time()
    base = None
    if BASE != "none":
        base = Ensemble.load(ART / BASE)  # activeaza setul de variabile al versiunii
    else:
        F.use("v2")
    if F.ACTIVE["name"] != "v2":
        raise SystemExit(f"{BASE} foloseste setul {F.ACTIVE['name']}; pipeline-ul cere setul v2")
    missing = sorted({c for cols in BLOCKS.values() for c in cols} - set(F.FEATURES))
    if missing:
        raise SystemExit(f"variabile din blocuri care nu sunt in setul v2: {missing}")
    uncovered = sorted(set(F.FEATURES) - {c for cols in BLOCKS.values() for c in cols})

    log(f"Incarc datele (baza: {BASE})...")
    S = load_splits()
    X = {k: F.prepare(v) for k, v in S.items()}
    Y = {k: F.to_target(v) for k, v in S.items()}
    for k in S:
        log(f"  {k}: {len(S[k]):,} randuri, neplata {Y[k].mean():.4f}")

    P: dict[str, dict[str, np.ndarray]] = {"valid_b": {}, "test": {}}
    base_names: list[str] = []
    if base is not None:
        base_names = list(base.weights)
        for s in P:
            P[s].update(base.component_probas(X[s]))
        log(f"  modele de baza {BASE}: {base_names}")

    out_dir = ART / (BASE if BASE != "none" else "_multimodel_test") / "multimodel"
    out_dir.mkdir(parents=True, exist_ok=True)
    experts, timings = {}, {}
    for b, cols in BLOCKS.items():
        t = time.time()
        log(f"Expert „{BLOCK_LABELS[b]}” ({len(cols)} variabile)...")
        m = fit_expert(cols, X, Y)
        experts[b] = m
        timings[b] = round(time.time() - t, 1)
        for s in P:
            P[s][f"expert_{b}"] = m.predict_proba(X[s][cols])[:, 1]
        joblib.dump(m, out_dir / f"expert_{b}.joblib")
        log(f"  gata in {timings[b]} s, {m.best_iteration_} arbori, AUC validare B "
            f"{M.summary(Y['valid_b'], P['valid_b'][f'expert_{b}'])['auc']:.4f}")

    names = base_names + [f"expert_{b}" for b in BLOCKS]
    Z = {s: {n: logit(np.clip(P[s][n], 1e-6, 1 - 1e-6)) for n in names} for s in P}
    final: dict[str, np.ndarray] = {}
    if base is not None:
        final["stacking_baza"] = base.combine({n: P["test"][n] for n in base_names})

    log("Nivelul 1: stacking extins (ponderi nenegative)...")
    Zb = np.column_stack([Z["valid_b"][n] for n in names])
    b0, w = fit_nonneg_stacker(Zb, Y["valid_b"])
    final["stacking_extins"] = sigmoid(b0 + np.column_stack([Z["test"][n] for n in names]) @ w)
    ext_weights = {n: round(float(v), 4) for n, v in zip(names, w)}

    log("Nivelul 1: meta-model LightGBM cu contextul dosarului...")
    Mb = meta_frame(Z["valid_b"], X["valid_b"], names)
    Mt = meta_frame(Z["test"], X["test"], names)
    meta, n_trees = fit_meta_gbm(Mb, Y["valid_b"], S["valid_b"]["application_date"], names)
    final["meta_gbm"] = meta.predict_proba(Mt)[:, 1]
    joblib.dump(meta, out_dir / "meta_gbm.joblib")
    gain = pd.Series(meta.booster_.feature_importance("gain"), index=Mb.columns)
    gain = (gain / gain.sum()).sort_values(ascending=False)

    yt, te = Y["test"], S["test"]
    ceiling = np.where(te["gt_is_fraud"].astype(bool), 1.0, te["gt_true_pd"]).astype(float)
    level0 = {n: measures(yt, P["test"][n]) for n in names}
    overall = {k: measures(yt, p) for k, p in final.items()} | {"plafon_teoretic": measures(yt, ceiling)}
    seg = {}
    preds_all = final | {"plafon_teoretic": ceiling}
    for col, title in SEGMENTS.items():
        mask_all = te["has_collateral"].astype(bool).to_numpy() if col == "collateral_appraised" \
            else np.ones(len(te), bool)
        vals = te[col].astype(str).where(te[col].notna(), "lipsa")
        rows = []
        for val in sorted(vals[mask_all].unique()):
            m = mask_all & (vals == val).to_numpy()
            rows.append({"value": val, **{k: measures(yt[m], p[m]) for k, p in preds_all.items()}})
        seg[col] = {"title": title, "rows": rows}

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"), "base_version": BASE,
        "data": str(DATA.relative_to(ROOT)) if DATA.is_relative_to(ROOT) else str(DATA),
        "extra_files": len(EXTRA), "sample": SAMPLE, "rows": {k: len(v) for k, v in S.items()},
        "blocks": BLOCKS, "uncovered_features": uncovered, "context": CONTEXT,
        "expert_trees": {b: int(m.best_iteration_ or 0) for b, m in experts.items()}, "expert_seconds": timings,
        "level0_test": level0, "stacking_extins_weights": ext_weights, "meta_gbm_trees": n_trees,
        "meta_gbm_gain": {k: round(float(v), 4) for k, v in gain.items()},
        "overall_test": overall, "segments_test": seg, "total_seconds": round(time.time() - t0, 1),
    }
    name = f"multimodel_{BASE}" + (f"_sample{SAMPLE}" if SAMPLE else "")
    (out_dir / "multimodel.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "reports" / f"{name}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(ROOT / "reports" / f"{name}.md", report, names)
    log("REZULTATE TEST (2025):")
    for k, o in overall.items():
        log(f"  {k:16s} AUC={o['auc']:.4f} Gini={o['gini']:.4f} KS={o['ks']:.4f} Brier={o['brier']:.5f}")
    log(f"Total {report['total_seconds']} s. Raport: reports/{name}.md")


def write_report(path: Path, r: dict, names: list[str]) -> None:
    def f(x, d=4):
        return "–" if x is None else f"{x:.{d}f}".replace(".", ",")

    def nice(n):
        return BLOCK_LABELS.get(n.removeprefix("expert_"), n) + (" (expert)" if n.startswith("expert_") else "")

    keys = list(r["overall_test"])
    L = [f"# Pipeline multi-model peste {r['base_version']}", "",
         f"Generat {r['generated_at'].replace('T', ' ')} de `src/crs/ml/multimodel.py`. Date: `{r['data']}`"
         + (f" plus {r['extra_files']} seturi suplimentare (doar 2021-2024)" if r["extra_files"] else "")
         + (f"; esantion de {r['sample']} randuri pe set" if r["sample"] else "") + ".", "",
         "Randuri: " + "; ".join(f"{k} {v:,}".replace(",", ".") for k, v in r["rows"].items()) + ".", "",
         "## Cum functioneaza", "",
         "Nivelul 0 are doua feluri de modele. Modelele generale ale versiunii vad toate variabilele. Expertii vad "
         "doar un bloc de variabile, deci fiecare invata bine o singura parte a dosarului. Nivelul 1 este antrenat pe "
         "validarea B (2024 S2) si combina log-sansele modelelor de nivel 0. Testul (2025) nu este folosit la nicio "
         "alegere.", "",
         "- `stacking_baza`: ansamblul existent al versiunii (5 modele, ponderi nenegative).",
         "- `stacking_extins`: aceeasi metoda, pe modelele generale si pe cei 6 experti.",
         "- `meta_gbm`: LightGBM mic peste log-sanse si contextul dosarului (" + ", ".join(f"`{c}`" for c in r["context"])
         + "). Log-sansele au restrictie monotona crescatoare, asa ca meta-modelul decide doar cat crede fiecare "
         "model in fiecare situatie.", "",
         "## Rezultatul pe testul din 2025", "",
         "| Model | AUC | Gini | KS | Brier | PD mediu |", "|---|---|---|---|---|---|"]
    for k in keys:
        o = r["overall_test"][k]
        L.append(f"| {k} | {f(o['auc'])} | {f(o['gini'])} | {f(o['ks'])} | {f(o['brier'], 5)} | {f(o.get('mean_pd'))} |")
    ov = r["overall_test"]
    if "stacking_baza" in ov:
        best = max((k for k in ov if k != "plafon_teoretic"), key=lambda k: ov[k]["auc"])
        gain_auc = ov[best]["auc"] - ov["stacking_baza"]["auc"]
        gap = ov["plafon_teoretic"]["auc"] - ov["stacking_baza"]["auc"]
        if gain_auc < 0.002:
            verdict = (f"Combinatiile mai complexe nu imbunatatesc ansamblul de baza: cel mai bun castig de AUC este "
                       f"{f(gain_auc)} ({best}), sub pragul de 0,002 pe care il consideram relevant. Modelele generale pe "
                       "arbori vad deja toate variabilele si interactiunile dintre blocuri, asa ca expertii nu aduc "
                       "informatie noua, iar meta-modelul le da pondere aproape nula. Distanta de "
                       f"{f(gap)} pana la plafonul teoretic vine din factorii pe care datele cererii nu ii contin, nu din "
                       "felul in care sunt combinate modelele. Se pastreaza ansamblul de baza, care este mai simplu.")
        else:
            verdict = (f"Cea mai buna combinatie este {best}, cu un castig de AUC de {f(gain_auc)} fata de ansamblul de "
                       f"baza. Distanta ramasa pana la plafonul teoretic este {f(ov['plafon_teoretic']['auc'] - ov[best]['auc'])}.")
        L += ["", "## Concluzie", "", verdict]
    L += ["", "## Modelele de nivel 0, fiecare singur, pe test", "",
          "| Model | AUC | Gini | Pondere in stacking extins |", "|---|---|---|---|"]
    for n in names:
        o = r["level0_test"][n]
        L.append(f"| {nice(n)} | {f(o['auc'])} | {f(o['gini'])} | {f(r['stacking_extins_weights'][n], 3)} |")
    L += ["", "## Ce foloseste meta-modelul (ponderea castigului)", "", "| Intrare | Pondere |", "|---|---|"]
    for k, v in list(r["meta_gbm_gain"].items())[:15]:
        L.append(f"| {nice(k.removeprefix('z_')) if k.startswith('z_') else '`' + k + '` (context)'} | {f(v, 3)} |")
    for col, s in r["segments_test"].items():
        L += ["", f"## {s['title']}", "", "| Valoare | N | Neplata | " + " | ".join(f"AUC {k}" for k in keys) + " |",
              "|---|---|---|" + "---|" * len(keys)]
        for row in s["rows"]:
            a = row[keys[0]]
            n_txt = f"{a['n']:,}".replace(",", ".")
            L.append(f"| {row['value']} | {n_txt} | {f(a['default_rate'])} | "
                     + " | ".join(f(row[k]["auc"]) for k in keys) + " |")
    if r["uncovered_features"]:
        L += ["", "Variabile care nu sunt in niciun bloc de expert (le vad doar modelele generale): "
              + ", ".join(f"`{c}`" for c in r["uncovered_features"]) + "."]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

"""Antrenarea motorului ML (5 modele de baza + stacking) si evaluarea pe perioade.

Rulare: .venv\\Scripts\\python.exe -m crs.ml.train   (din folderul src)
   sau: .venv\\Scripts\\python.exe src\\crs\\ml\\train.py

Impartirea pe perioade (out-of-time), doar cererile acordate:
  antrenare  = cereri 2021-2023
  validare A = 2024 ian-iun  (oprire timpurie a modelelor de baza)
  validare B = 2024 iul-dec  (meta-modelul de stacking si pragul de decizie)
  test       = 2025          (evaluare finala, neatins pana la sfarsit)
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.ml import features as _FS  # noqa: E402
from crs.ml import metrics as M  # noqa: E402
from crs.ml.ensemble import Ensemble, logit  # noqa: E402
from crs.ml.features import FEATURES, LABELS_RO, TARGET, prepare, to_target  # noqa: E402
from crs.ml.models import BASE_MODELS, save_model  # noqa: E402
from crs.ml.scoring import ECON, expected_profit, pd_to_grade, realized_profit  # noqa: E402

ROOT = SRC.parent
import os  # noqa: E402
# CRS_DATA: setul model_dataset folosit (implicit v1); CRS_FEATURE_SET: setul de variabile, "v1" (implicit) sau
# "v2" (dosar partial, gaj, istoric intern). Setul se activeaza inainte de citire si se salveaza in meta.json.
DATA = Path(os.environ["CRS_DATA"]).resolve() if os.environ.get("CRS_DATA") else ROOT / "data" / "synthetic" / "v1" / "model_dataset.parquet"
if os.environ.get("CRS_FEATURE_SET"):
    from crs.ml import features as _F  # noqa: E402
    _F.use(os.environ["CRS_FEATURE_SET"])
ART = ROOT / "artifacts" / "models"
# Test rapid: CRS_SAMPLE=20000 antreneaza pe un esantion si scrie versiunea "crs-smoke".
SAMPLE = int(os.environ.get("CRS_SAMPLE", "0"))
# CRS_VERSION: numele versiunii noi (ex. crs-v2); CRS_PARAMS: fisier JSON cu hiperparametri pe model
# (rezultatul lui crs.ml.tune); CRS_ACTIVATE=0: versiunea se inregistreaza ca "challenger", fara activare.
VERSION = os.environ.get("CRS_VERSION") or ("crs-smoke" if SAMPLE else "crs-v1")
PARAMS_FILE = os.environ.get("CRS_PARAMS")
ACTIVATE = os.environ.get("CRS_ACTIVATE", "1") != "0"
# CRS_EXTRA_DATA: fisiere model_dataset suplimentare (separate prin ';'), generate cu acelasi proces si alte
# seminte. Ele se folosesc doar pentru antrenare si validare (2021-2024); testul ramane 2025 din setul principal (CRS_DATA),
# ca rezultatele sa fie comparabile intre versiuni.
EXTRA = [Path(p) for p in os.environ.get("CRS_EXTRA_DATA", "").split(";") if p.strip()]


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def load_splits() -> dict[str, pd.DataFrame]:
    cols = FEATURES + [TARGET, "application_date", "is_disbursed", "incumbent_pd", "gender",
                       "loan_amnt", "loan_int_rate", "term_months", "loan_grade", "application_id", "gt_true_pd"]
    cols = list(dict.fromkeys(cols))
    parts = []
    for i, f in enumerate([DATA] + EXTRA):
        p = pd.read_parquet(f, columns=cols)
        p = p[p["is_disbursed"]]
        if i:  # seturile suplimentare: fara anul de test, care ramane cel din v1
            p = p[pd.to_datetime(p["application_date"]).dt.year <= 2024]
        parts.append(p)
    df = pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0].copy()
    if SAMPLE:
        df = df.sample(min(SAMPLE * 3, len(df)), random_state=0)
    d = pd.to_datetime(df["application_date"])
    return {
        "train": df[d.dt.year <= 2023],
        "valid_a": df[(d.dt.year == 2024) & (d.dt.month <= 6)],
        "valid_b": df[(d.dt.year == 2024) & (d.dt.month >= 7)],
        "test": df[d.dt.year == 2025],
    }


def fit_nonneg_stacker(Z: np.ndarray, y: np.ndarray, l2: float = 1e-3) -> tuple[float, np.ndarray]:
    """Regresie logistica cu ponderi nenegative (L-BFGS-B), ca fiecare model sa contribuie in acelasi sens."""
    from scipy.optimize import minimize

    def loss(theta):
        z = theta[0] + Z @ theta[1:]
        p = 1 / (1 + np.exp(-z))
        eps = 1e-9
        ll = -np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)) + l2 * np.sum(theta[1:] ** 2)
        g0 = np.mean(p - y)
        g = Z.T @ (p - y) / len(y) + 2 * l2 * theta[1:]
        return ll, np.r_[g0, g]

    k = Z.shape[1]
    res = minimize(loss, np.r_[0.0, np.full(k, 1.0 / k)], jac=True, method="L-BFGS-B",
                   bounds=[(None, None)] + [(0, None)] * k)
    return float(res.x[0]), res.x[1:]


def optimal_cutoff(pd_, y, amount, rate, term) -> dict:
    grid = np.unique(np.quantile(pd_, np.linspace(0.30, 1.0, 141)))
    rate = np.where(np.isnan(rate), np.nanmedian(rate), rate)
    prof = realized_profit(y, amount, rate, term)
    best = max(grid, key=lambda t: prof[pd_ <= t].sum())
    curve = [{"cutoff": round(float(t), 5), "approval": round(float((pd_ <= t).mean()), 4),
              "profit": round(float(prof[pd_ <= t].sum()), 0),
              "bad_rate": round(float(y[pd_ <= t].mean()), 5)} for t in grid[::5]]
    return {"approve_below": round(float(best), 5), "refer_below": round(float(min(best * 1.5, 0.99)), 5),
            "approval_at_cutoff": round(float((pd_ <= best).mean()), 4), "curve": curve}


def fairness(df: pd.DataFrame, p: np.ndarray, cutoff: float) -> dict:
    y = to_target(df)
    age = pd.cut(df["person_age"], [0, 24, 34, 49, 200], labels=["<25", "25-34", "35-49", "50+"])
    out = {}
    for name, grp in [("gender", df["gender"].astype(str)), ("age_band", age.astype(str))]:
        rows = []
        for g in sorted(grp.unique()):
            m = (grp == g).to_numpy()
            rows.append({"group": g, "n": int(m.sum()), "default_rate": round(float(y[m].mean()), 5),
                         "mean_pd": round(float(p[m].mean()), 5),
                         "approval_rate": round(float((p[m] <= cutoff).mean()), 4),
                         "auc": round(float(roc_auc_score(y[m], p[m])), 4) if 0 < y[m].sum() < m.sum() else None})
        rates = [r["approval_rate"] for r in rows]
        out[name] = {"groups": rows, "disparate_impact": round(min(rates) / max(rates), 4)}
    return out


def main() -> None:
    t_all = time.time()
    log("Incarc datele...")
    S = load_splits()
    X = {k: prepare(v) for k, v in S.items()}
    Y = {k: to_target(v) for k, v in S.items()}
    for k in S:
        log(f"  {k}: {len(S[k]):,} randuri, rata neplata {Y[k].mean():.4f}")

    out_dir = ART / VERSION
    out_dir.mkdir(parents=True, exist_ok=True)
    tuned = json.loads(Path(PARAMS_FILE).read_text(encoding="utf-8")) if PARAMS_FILE else {}
    if tuned:
        log(f"Hiperparametri din {PARAMS_FILE}: {sorted(tuned)}")
    models, timings, preds = {}, {}, {"valid_b": {}, "test": {}}
    for cls in BASE_MODELS:
        log(f"Antrenez {cls.label}...")
        t0 = time.time()
        m = cls(tuned.get(cls.name)).fit(X["train"], Y["train"], X["valid_a"], Y["valid_a"])
        timings[cls.name] = round(time.time() - t0, 1)
        for split in preds:
            preds[split][cls.name] = m.predict_proba(X[split])
        models[cls.name] = m
        save_model(m, out_dir)
        log(f"  gata in {timings[cls.name]} s; AUC validare B = {roc_auc_score(Y['valid_b'], preds['valid_b'][cls.name]):.4f}")

    log("Meta-modelul de stacking (validare B)...")
    names = [c.name for c in BASE_MODELS]
    Zb = np.column_stack([logit(preds["valid_b"][n]) for n in names])
    intercept, coef = fit_nonneg_stacker(Zb, Y["valid_b"])
    weights = {n: round(float(w), 6) for n, w in zip(names, coef)}
    mlp_ref = float(np.mean(logit(models["mlp"].predict_proba(X["train"].sample(min(50_000, len(X["train"])), random_state=0)))))
    ens = Ensemble(models, intercept, weights, mlp_ref, VERSION)
    ens.save_meta(out_dir)
    p_ens = {s: ens.combine(preds[s]) for s in preds}

    log("Evaluare pe setul de test (2025)...")
    yt = Y["test"]
    results = {n: M.summary(yt, preds["test"][n]) for n in names}
    results["ensemble"] = M.summary(yt, p_ens["test"])
    results["incumbent"] = M.summary(yt, S["test"]["incumbent_pd"].to_numpy())
    results["oracle_true_pd"] = M.summary(yt, S["test"]["gt_true_pd"].to_numpy())  # plafon teoretic
    for n in names:
        results[n]["train_seconds"] = timings[n]

    vb = S["valid_b"]
    cut = optimal_cutoff(p_ens["valid_b"], Y["valid_b"], vb["loan_amnt"].to_numpy(),
                         vb["loan_int_rate"].to_numpy(), vb["term_months"].to_numpy())
    te = S["test"]
    rate_t = te["loan_int_rate"].fillna(te["loan_int_rate"].median()).to_numpy()
    prof_t = realized_profit(yt, te["loan_amnt"].to_numpy(), rate_t, te["term_months"].to_numpy())
    approve_t = p_ens["test"] <= cut["approve_below"]
    business = {
        "approval_rate_test": round(float(approve_t.mean()), 4),
        "bad_rate_approved_test": round(float(yt[approve_t].mean()), 5),
        "bad_rate_all_test": round(float(yt.mean()), 5),
        "profit_with_model_test": round(float(prof_t[approve_t].sum()), 0),
        "profit_all_booked_test": round(float(prof_t.sum()), 0),
        "econ_assumptions": ECON,
    }

    log("Curbe, calibrare, importanta variabilelor, stabilitate...")
    curves = {
        "roc": {n: M.roc_points(yt, preds["test"][n]) for n in names}
        | {"ensemble": M.roc_points(yt, p_ens["test"]), "incumbent": M.roc_points(yt, te["incumbent_pd"].to_numpy())},
        "pr": {"ensemble": M.pr_points(yt, p_ens["test"])},
        "calibration": {n: M.calibration_table(yt, preds["test"][n]) for n in names}
        | {"ensemble": M.calibration_table(yt, p_ens["test"])},
        "profit": cut["curve"],
    }
    grades = pd_to_grade(p_ens["test"])
    grade_table = pd.DataFrame({"grade": grades, "y": yt, "pd": p_ens["test"]}).groupby("grade") \
        .agg(n=("y", "size"), default_rate=("y", "mean"), mean_pd=("pd", "mean")).round(5).reset_index()

    sample = X["test"].sample(min(20_000, len(X["test"])), random_state=0)
    feat, mlp_term, _base = ens.contributions(sample)
    imp = pd.Series(np.abs(feat).mean(axis=0), index=FEATURES).sort_values(ascending=False)
    importance = [{"feature": f, "label": LABELS_RO.get(f, f), "mean_abs_logodds": round(float(v), 5)}
                  for f, v in imp.items()] + [{"feature": "_mlp", "label": "Retea neuronala (efect global)",
                                                "mean_abs_logodds": round(float(np.abs(mlp_term).mean()), 5)}]
    months = pd.to_datetime(te["application_date"]).dt.to_period("M").astype(str).to_numpy()
    stability = []
    for mo in sorted(set(months)):
        m = months == mo
        stability.append({"month": mo, "psi": round(M.psi(p_ens["valid_b"], p_ens["test"][m]), 5),
                          "auc": round(float(roc_auc_score(yt[m], p_ens["test"][m])), 4),
                          "default_rate": round(float(yt[m].mean()), 5), "n": int(m.sum())})

    report = {
        "version": VERSION, "trained_at": datetime.now().isoformat(timespec="seconds"),
        "data": {"file": str(DATA.relative_to(ROOT)), "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
                 "extra_files": [{"file": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
                                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in EXTRA],
                 "rows": {k: len(v) for k, v in S.items()}, "features": FEATURES},
        "results_test": results, "ensemble": {"intercept": ens.intercept, "weights": weights},
        "cutoff": {k: v for k, v in cut.items() if k != "curve"}, "business_test": business,
        "fairness_test": fairness(te, p_ens["test"], cut["approve_below"]),
        "grades_test": grade_table.to_dict(orient="records"), "importance": importance[:30],
        "stability_test": stability, "total_seconds": round(time.time() - t_all, 1),
        "hyperparameters": {n: getattr(m, "params", None) for n, m in models.items()},
        "feature_set": _FS.ACTIVE["name"], "monotone_constraints": _FS.monotone(),
    }
    (out_dir / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "curves.json").write_text(json.dumps(curves), encoding="utf-8")
    models["scorecard"].points_table().to_csv(out_dir / "scorecard_points.csv", index=False)
    write_model_card(out_dir, report)
    reg_path = ART / "registry.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {"versions": []}
    reg["versions"] = [v for v in reg["versions"] if v["version"] != VERSION] + [{
        "version": VERSION, "trained_at": report["trained_at"], "auc_test": results["ensemble"]["auc"],
        "role": "champion" if ACTIVATE else "challenger"}]
    if ACTIVATE:
        for v in reg["versions"]:
            if v["version"] != VERSION and v.get("role") == "champion":
                v["role"] = "retras"
        reg["active"] = VERSION
    reg_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")

    log("REZULTATE TEST (2025):")
    for n, r in results.items():
        log(f"  {n:10s} AUC={r['auc']:.4f} Gini={r['gini']:.4f} KS={r['ks']:.4f} Brier={r['brier']:.5f}")
    log(f"  ponderi stacking: {weights}")
    log(f"  prag aprobare PD<={cut['approve_below']}  aprobare test={business['approval_rate_test']}  "
        f"neplata aprobati={business['bad_rate_approved_test']}")
    log(f"Total {report['total_seconds']} s. Artefacte: {out_dir}")


CARD_NAMES = {"scorecard": "Scorecard (WoE + LR)", "lightgbm": "LightGBM", "xgboost": "XGBoost", "catboost": "CatBoost",
              "mlp": "Retea neuronala (MLP)", "ensemble": "Ansamblu (stacking)", "incumbent": "Scorul actual al institutiei",
              "oracle_true_pd": "Plafon teoretic (PD real)"}
CARD_SPLITS = {"train": "antrenare", "valid_a": "validare A", "valid_b": "validare B", "test": "test"}
CARD_FAIR = {"gender": "gen", "age_band": "grupa de varsta"}


def _ro(x, d: int = 4) -> str:
    """Numar in format romanesc: separator de mii punct, zecimale cu virgula."""
    if isinstance(x, int):
        return f"{x:,}".replace(",", ".")
    return f"{x:.{d}f}".replace(".", ",")


def _pct(x, d: int = 2) -> str:
    return f"{x * 100:.{d}f}%".replace(".", ",")


def write_model_card(d: Path, r: dict) -> None:
    res = r["results_test"]
    rows = r["data"]["rows"]
    rows_txt = "; ".join(f"{CARD_SPLITS.get(k, k)} {_ro(int(v))}" for k, v in rows.items()) if isinstance(rows, dict) else _ro(int(rows))
    set_v = "v2" if "v2" in Path(str(r["data"]["file"]).replace("\\", "/")).parts else "v1"
    weights_txt = ", ".join(f"{CARD_NAMES.get(k, k)} {_ro(float(v), 3)}" for k, v in r["ensemble"]["weights"].items())
    lines = [
        f"# Fisa modelului – {r['version']}", "",
        f"Data antrenarii: {r['trained_at']}", "",
        "## Scop", "",
        "Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit",
        "ale persoanelor fizice, ca sprijin pentru decizia ofiterului de credit. Conform EU AI Act (Anexa III 5(b)),",
        "un astfel de sistem este cu risc ridicat; decizia finala in zona gri apartine unui om (coada manuala).", "",
        "## Date", "",
        f"Set sintetic {set_v} calibrat pe Kaggle credit_risk_dataset; fisier `{r['data']['file']}`, SHA-256 `{r['data']['sha256'][:16]}...`.",
        f"Randuri: {rows_txt}. Impartire pe perioade: antrenare 2021-2023, validare 2024, test 2025.",
        f"Variabile folosite de modele: {len(r['data'].get('features', []))}.",
        *(["Setul v2 adauga dosarul incomplet (venit confirmat sau doar declarat, raport de birou lipsa), garantiile",
           "(tip, valoare declarata si evaluata, LTV, acoperire), istoricul intern detaliat si fidejusorul; valorile",
           "necunoscute raman lipsa in date, iar modelele le trateaza ca informatie (vezi docs/DICTIONAR_DATE_v2.md)."]
          if set_v == "v2" else []),
        *(["Setul de variabile v3 este setul v2 curatat dupa ablatie (reports/curatare_variabile_v3.md): raman doar",
           "variabilele cu mecanism de risc real (gajul, fidejusorul, confirmarea si sursa venitului), iar LightGBM,",
           "XGBoost si CatBoost respecta constrangeri de monotonie pentru " + str(len(r.get("monotone_constraints") or {}))
           + " variabile (de exemplu, o dobanda sau un DSTI mai mare nu poate scadea riscul)."]
          if r.get("feature_set") == "v3" else []),
        *([f"Antrenarea si validarea folosesc in plus {len(r['data']['extra_files'])} seturi generate cu acelasi proces si alte "
           f"seminte (cate 1 milion de cereri fiecare); testul ramane anul 2025 din setul {set_v} principal."]
          if r["data"].get("extra_files") else []),
        "Genul nu este folosit ca predictor; este folosit doar la analiza echitatii.", "",
        "## Arhitectura", "",
        "Cinci modele de baza (scorecard WoE + regresie logistica, LightGBM, XGBoost, CatBoost, retea neuronala MLP",
        "cu embedding), combinate prin stacking cu un meta-model logistic antrenat pe validarea B.",
        f"Ponderi in ansamblu: {weights_txt}.", "",
        "## Performanta pe test (2025)", "",
        "| Model | AUC | Gini | KS | PR-AUC | Brier |", "|---|---|---|---|---|---|",
    ]
    lines += [f"| {CARD_NAMES.get(n, n)} | {_ro(v['auc'])} | {_ro(v['gini'])} | {_ro(v['ks'])} | {_ro(v['pr_auc'])} | {_ro(v['brier'])} |"
              for n, v in res.items()]
    b = r["business_test"]
    lines += ["", "## Decizie si impact economic", "",
              f"Prag de aprobare (maximizeaza profitul pe validarea B): PD sub {_pct(r['cutoff']['approve_below'])};",
              f"zona de examinare manuala pana la PD {_pct(r['cutoff']['refer_below'])}.",
              f"Pe test: rata de aprobare {_pct(b['approval_rate_test'], 1)}, neplata la aprobati {_pct(b['bad_rate_approved_test'])}",
              f"(fata de {_pct(b['bad_rate_all_test'])} pe tot portofoliul acordat).", "",
              "## Echitate (test)", ""]
    for k, v in r["fairness_test"].items():
        lines.append(f"- {CARD_FAIR.get(k, k)}: raportul ratelor de aprobare (disparate impact) = {_ro(v['disparate_impact'], 3)}"
                     " (pragul regulii 4/5 este 0,8)")
    lines += ["", "## Limite", "",
              "- Datele sunt sintetice; efectele variabilelor noi sunt stabilite prin reguli de business, nu estimate din date reale.",
              "- Modelul este antrenat doar pe cererile acordate (bias de selectie); vezi analiza reject inference.",
              "- Pragurile economice (cost resurse, LGD) sunt presupuneri documentate in `crs/ml/scoring.py`.", ""]
    (d / "MODEL_CARD.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

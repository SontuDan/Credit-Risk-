"""Fine-tuning al hiperparametrilor si curba de invatare (decizia daca setul de date trebuie marit).

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe src\\crs\\ml\\tune.py

Metoda:
  - fiecare configuratie se antreneaza pe 2021-2023, cu oprire timpurie pe validarea A (2024 ian-iun);
  - selectia se face dupa AUC pe validarea B (2024 iul-dec); setul de test 2025 NU se foloseste aici;
  - plafonul teoretic este AUC-ul probabilitatii reale de neplata (gt_true_pd) pe aceeasi validare B:
    niciun model nu il poate depasi sistematic, deci diferenta pana la plafon arata cat se mai poate castiga;
  - curba de invatare: cel mai bun LightGBM pe 5%...100% din setul de antrenare. Daca AUC-ul nu mai creste
    intre 50% si 100%, marirea setului (de exemplu la 5 milioane de randuri) nu ar imbunatati modelul.

Rezultate: artifacts/models/tuned_params.json si reports/tuning/tuning_report.{json,md}.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.ml.features import prepare, to_target  # noqa: E402
from crs.ml.models import CatBoostModel, LGBMModel, MLPModel, XGBModel  # noqa: E402
from crs.ml.train import ART, ROOT, load_splits, log  # noqa: E402

OUT = ROOT / "reports" / "tuning"
RNG = np.random.default_rng(7)

GRIDS = {
    LGBMModel: [LGBMModel.DEFAULTS] + [
        {"learning_rate": float(RNG.choice([0.01, 0.02, 0.03, 0.05])),
         "num_leaves": int(RNG.choice([15, 31, 63, 127, 255])),
         "min_child_samples": int(RNG.choice([50, 100, 200, 400, 800])),
         "subsample": float(RNG.choice([0.6, 0.7, 0.8, 0.9, 1.0])),
         "colsample_bytree": float(RNG.choice([0.5, 0.6, 0.7, 0.8, 1.0])),
         "reg_lambda": float(RNG.choice([0.0, 1.0, 5.0, 10.0, 30.0]))} for _ in range(23)],
    XGBModel: [XGBModel.DEFAULTS] + [
        {"learning_rate": 0.03, "max_depth": 4, "min_child_weight": 10, "subsample": 0.8, "colsample_bytree": 0.7, "reg_lambda": 5.0},
        {"learning_rate": 0.02, "max_depth": 5, "min_child_weight": 20, "subsample": 0.8, "colsample_bytree": 0.6, "reg_lambda": 10.0},
        {"learning_rate": 0.03, "max_depth": 7, "min_child_weight": 50, "subsample": 0.7, "colsample_bytree": 0.7, "reg_lambda": 10.0},
        {"learning_rate": 0.02, "max_depth": 8, "min_child_weight": 100, "subsample": 0.8, "colsample_bytree": 0.5, "reg_lambda": 20.0},
        {"learning_rate": 0.05, "max_depth": 3, "min_child_weight": 5, "subsample": 0.9, "colsample_bytree": 0.8, "reg_lambda": 1.0},
    ],
    CatBoostModel: [CatBoostModel.DEFAULTS,
                    {"iterations": 3000, "learning_rate": 0.05, "depth": 7, "l2_leaf_reg": 5},
                    {"iterations": 3000, "learning_rate": 0.06, "depth": 5, "l2_leaf_reg": 3}],
    MLPModel: [MLPModel.DEFAULTS,
               {**MLPModel.DEFAULTS, "lr": 1e-3, "epochs": 30, "patience": 4},
               {**MLPModel.DEFAULTS, "hidden": [512, 256, 64], "dropout": 0.3, "lr": 1e-3, "epochs": 30, "patience": 4}],
}


def main() -> None:
    t_all = time.time()
    S = load_splits()
    X = {k: prepare(v) for k, v in S.items() if k != "test"}
    Y = {k: to_target(v) for k, v in S.items() if k != "test"}
    oracle = float(roc_auc_score(Y["valid_b"], S["valid_b"]["gt_true_pd"]))
    log(f"Plafon teoretic (PD real) pe validarea B: AUC = {oracle:.4f}")

    trials, best = [], {}
    for cls, grid in GRIDS.items():
        for i, params in enumerate(grid):
            t0 = time.time()
            m = cls(params).fit(X["train"], Y["train"], X["valid_a"], Y["valid_a"])
            auc = float(roc_auc_score(Y["valid_b"], m.predict_proba(X["valid_b"])))
            rec = {"model": cls.name, "trial": i, "baseline": i == 0, "params": m.params,
                   "auc_valid_b": round(auc, 5), "seconds": round(time.time() - t0, 1)}
            trials.append(rec)
            log(f"  {cls.name:9s} #{i:02d} AUC_B={auc:.5f} ({rec['seconds']} s){'  [crs-v1]' if i == 0 else ''}")
            if cls.name not in best or auc > best[cls.name]["auc_valid_b"]:
                best[cls.name] = rec

    log("Curba de invatare (cel mai bun LightGBM)...")
    lp = best["lightgbm"]["params"]
    n = len(X["train"])
    curve = []
    for frac in (0.05, 0.10, 0.25, 0.50, 0.75, 1.00):
        idx = np.random.default_rng(0).permutation(n)[: int(n * frac)]
        m = LGBMModel(lp).fit(X["train"].iloc[idx], Y["train"][idx], X["valid_a"], Y["valid_a"])
        auc = float(roc_auc_score(Y["valid_b"], m.predict_proba(X["valid_b"])))
        curve.append({"fraction": frac, "train_rows": int(len(idx)), "auc_valid_b": round(auc, 5)})
        log(f"  {frac:>5.0%} ({len(idx):,} randuri) AUC_B={auc:.5f}")

    gain_last_half = curve[-1]["auc_valid_b"] - curve[3]["auc_valid_b"]
    gap_to_oracle = oracle - max(b["auc_valid_b"] for b in best.values())
    verdict = ("nu este necesara" if gain_last_half < 0.002 and gap_to_oracle < 0.005 else "poate ajuta")
    report = {
        "oracle_auc_valid_b": round(oracle, 5),
        "best": {k: {"params": v["params"], "auc_valid_b": v["auc_valid_b"],
                     "baseline_auc_valid_b": next(t["auc_valid_b"] for t in trials if t["model"] == k and t["baseline"])}
                 for k, v in best.items()},
        "trials": trials, "learning_curve": curve,
        "gain_from_50_to_100pct": round(gain_last_half, 5), "gap_best_to_oracle": round(gap_to_oracle, 5),
        "dataset_enlargement": verdict, "total_seconds": round(time.time() - t_all, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tuning_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    params = {k: v["params"] for k, v in best.items()}
    (ART / "tuned_params.json").write_text(json.dumps(params, indent=2), encoding="utf-8")
    write_md(report)
    log(f"Gata in {report['total_seconds']} s. Marirea setului de date: {verdict}.")


def write_md(r: dict) -> None:
    lines = ["# Fine-tuning si curba de invatare", "",
             "Selectia s-a facut dupa AUC pe validarea B (2024 iul-dec); setul de test 2025 nu a fost folosit.", "",
             f"Plafonul teoretic (AUC al probabilitatii reale de neplata pe validarea B): **{r['oracle_auc_valid_b']}**.", "",
             "## Cel mai bun model de fiecare tip", "",
             "| Model | AUC crs-v1 | AUC dupa tuning | Castig | Hiperparametri |", "|---|---|---|---|---|"]
    for k, v in r["best"].items():
        lines.append(f"| {k} | {v['baseline_auc_valid_b']} | {v['auc_valid_b']} | "
                     f"{v['auc_valid_b'] - v['baseline_auc_valid_b']:+.5f} | `{json.dumps(v['params'])}` |")
    lines += ["", "## Curba de invatare (LightGBM)", "", "| Cota din antrenare | Randuri | AUC validare B |", "|---|---|---|"]
    lines += [f"| {c['fraction']:.0%} | {c['train_rows']:,} | {c['auc_valid_b']} |" for c in r["learning_curve"]]
    lines += ["", "## Concluzie", "",
              f"Castigul de AUC intre 50% si 100% din date: {r['gain_from_50_to_100pct']:+.5f}. "
              f"Distanta dintre cel mai bun model si plafonul teoretic: {r['gap_best_to_oracle']:+.5f}.",
              f"Marirea setului de date: **{r['dataset_enlargement']}**.", ""]
    (OUT / "tuning_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

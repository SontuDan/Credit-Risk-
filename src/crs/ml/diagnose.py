"""Diagnosticul modelelor: supra-invatare (overfitting), sub-invatare (underfitting) si lucrul pe date noi.

Rulare: .venv\\Scripts\\python.exe src\\crs\\ml\\diagnose.py crs-v2   (setul v1); cu $env:CRS_DATA="data\\synthetic\\v2\\model_dataset.parquet": crs-v3
Optional: CRS_NEW_DATA=data\\synthetic\\_new_s47\\model_dataset.parquet (set generat independent, alta saminta;
se regenereaza cu src\\synth\\generate.py si alta saminta, deoarece nu se pastreaza in proiect).

Ce masoara, pentru fiecare versiune si fiecare model de baza:
1. AUC pe antrenare (esantion de 300 000), validare A, validare B si test 2025. O diferenta mare intre antrenare
   si test inseamna supra-invatare; un AUC mic peste tot (departe de plafonul teoretic) inseamna sub-invatare.
2. Plafonul teoretic: AUC si acuratetea unui model care ar cunoaste probabilitatea reala de neplata (gt_true_pd, cu 1 pentru cererile frauduloase),
   plus acuratetea modelului trivial "toti platesc".
3. Calibrarea pe decile: PD mediu prezis fata de rata observata.
4. Lucrul pe date noi: aceleasi masuri pe un set generat cu alta saminta, pe care modelul nu l-a vazut niciodata.
Rezultatul: reports/diagnostic_modele.md si reports/diagnostic_modele.json.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.ml import metrics as M  # noqa: E402
from crs.ml.ensemble import Ensemble  # noqa: E402
from crs.ml import features as F  # noqa: E402
from crs.ml.features import FEATURES, TARGET, prepare, to_target  # noqa: E402

ROOT = SRC.parent
# CRS_DATA: setul evaluat (implicit v1, pentru crs-v1/crs-v2); pe setul v2 se activeaza variabilele v2 si
# raportul se scrie separat (diagnostic_modele_v2), ca sa nu inlocuiasca diagnosticul versiunilor vechi.
DATA = Path(os.environ.get("CRS_DATA", ROOT / "data" / "synthetic" / "v1" / "model_dataset.parquet"))
SET_V = "v2" if "v2" in Path(str(DATA).replace("\\", "/")).parts else "v1"
SUFFIX = "_v2" if SET_V == "v2" else ""
ART = ROOT / "artifacts" / "models"
NEW = os.environ.get("CRS_NEW_DATA")
TRAIN_SAMPLE = 300_000


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def load(path: Path) -> pd.DataFrame:
    cols = list(dict.fromkeys(FEATURES + [TARGET, "application_date", "is_disbursed", "gt_true_pd", "gt_is_fraud"]))
    df = pd.read_parquet(path, columns=cols)
    df = df[df["is_disbursed"]].reset_index(drop=True)
    # gt_true_pd descrie doar riscul de credit; cererile frauduloase nu se platesc niciodata (rata observata 100%),
    # deci probabilitatea reala completa de neplata este 1 pentru ele.
    df["true_pd_full"] = np.where(df["gt_is_fraud"].astype(bool), 1.0, df["gt_true_pd"])
    return df


def splits(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    d = pd.to_datetime(df["application_date"])
    tr = df[d.dt.year <= 2023]
    return {
        "train": tr.sample(min(TRAIN_SAMPLE, len(tr)), random_state=0),
        "valid_a": df[(d.dt.year == 2024) & (d.dt.month <= 6)],
        "valid_b": df[(d.dt.year == 2024) & (d.dt.month >= 7)],
        "test": df[d.dt.year == 2025],
    }


def accuracy_block(y: np.ndarray, p: np.ndarray, df: pd.DataFrame) -> dict:
    """Acuratetea modelului fata de doua repere.

    oracol_credit: cunoaste riscul real de credit (gt_true_pd), dar nu stie care cereri sunt frauduloase.
    oracol_complet: cunoaste si frauda ascunsa (PD = 1 pentru cererile frauduloase); nu poate fi atins cu
    variabilele disponibile la cerere, pentru ca frauda nedetectata nu lasa urme complete in date.
    """
    credit, full = df["gt_true_pd"].to_numpy(), df["true_pd_full"].to_numpy()
    acc = lambda q: round(float(((q > 0.5) == y).mean()), 5)
    return {
        "acuratete_model_prag_0_5": acc(p),
        "acuratete_trivial_toti_platesc": round(float((y == 0).mean()), 5),
        "acuratete_oracol_credit_prag_0_5": acc(credit),
        "acuratete_oracol_complet_prag_0_5": acc(full),
        "acuratete_plafon_bayes_complet": round(float(np.maximum(full, 1 - full).mean()), 5),
        "auc_oracol_credit": round(float(roc_auc_score(y, credit)), 5),
        "auc_oracol_complet": round(float(roc_auc_score(y, full)), 5),
    }


def evaluate(ens: Ensemble, S: dict[str, pd.DataFrame]) -> dict:
    out = {"auc": {}, "test": {}, "calibrare_test": None, "acuratete_test": None}
    test_ens = None
    for split, df in S.items():
        X, y = prepare(df), to_target(df)
        comps = ens.component_probas(X)
        comps["ensemble"] = ens.combine(comps)
        comps["oracol_credit"] = df["gt_true_pd"].to_numpy()
        comps["oracol_complet"] = df["true_pd_full"].to_numpy()
        for name, p in comps.items():
            out["auc"].setdefault(name, {})[split] = round(float(roc_auc_score(y, p)), 5)
        if split == "test":
            test_ens = comps["ensemble"]
            out["test"] = M.summary(y, test_ens)
            out["calibrare_test"] = M.calibration_table(y, test_ens)
            out["acuratete_test"] = accuracy_block(y, test_ens, df)
    for name, a in out["auc"].items():
        a["diferenta_antrenare_test"] = round(a["train"] - a["test"], 5)
    out["_test_pd"] = test_ens
    return out


def verdict(name: str, auc: dict, credit: dict) -> str:
    """Verdictul pentru un model, comparat cu oracolul riscului de credit.

    Supra-invatare: diferenta antrenare-test a modelului depaseste cu mult diferenta oracolului (care reflecta
    doar schimbarea populatiei intre perioade). Sub-invatare: AUC pe test ramane mult sub oracolul de credit.
    """
    if name.startswith("oracol"):
        return "referinta"
    excess = auc["diferenta_antrenare_test"] - credit["diferenta_antrenare_test"]
    dist = credit["test"] - auc["test"]
    fit = ("peste riscul de credit (prinde si o parte din frauda)" if dist < -0.002 else
           "la nivelul riscului de credit" if dist < 0.005 else
           "aproape de plafon" if dist < 0.02 else "sub-invatare (departe de plafon)")
    over = ("supra-invatare evidenta" if excess > 0.03 else "supra-invatare usoara" if excess > 0.012
            else "fara supra-invatare")
    return f"{fit}; {over}"


def main(versions: list[str]) -> None:
    F.use(SET_V)
    log(f"Incarc setul {SET_V} ({DATA})...")
    S = splits(load(DATA))
    for k, v in S.items():
        log(f"  {k}: {len(v):,} randuri, rata neplata {to_target(v).mean():.4f}")
    S_new = None
    if NEW:
        log(f"Incarc setul nou {NEW}...")
        S_new = splits(load(Path(NEW)))
        S_new = {"test_nou_2025": S_new["test"], "nou_2021_2024": pd.concat(
            [S_new["train"], S_new["valid_a"], S_new["valid_b"]])}

    report = {"generat": datetime.now().isoformat(timespec="seconds"), "versiuni": {}, "date_noi": NEW}
    for ver in versions:
        log(f"Evaluez {ver}...")
        ens = Ensemble.load(ART / ver)
        r = evaluate(ens, S)
        r.pop("_test_pd")
        r["verdict"] = {n: verdict(n, a, r["auc"]["oracol_credit"]) for n, a in r["auc"].items()}
        if S_new:
            nr = {}
            for split, df in S_new.items():
                X, y = prepare(df), to_target(df)
                p = ens.predict_proba(X)
                nr[split] = M.summary(y, p) | accuracy_block(y, p, df)
            r["date_noi"] = nr
        report["versiuni"][ver] = r
        log(f"  ensemble AUC train/test = {r['auc']['ensemble']['train']} / {r['auc']['ensemble']['test']}; "
            f"acuratete test {r['acuratete_test']['acuratete_model_prag_0_5']}")

    report["set_date"] = SET_V
    out = ROOT / "reports" / f"diagnostic_modele{SUFFIX}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    write_md(report, ROOT / "reports" / f"diagnostic_modele{SUFFIX}.md")
    log(f"Scris {out} si diagnostic_modele{SUFFIX}.md")


def write_md(r: dict, path: Path) -> None:
    L = ["# Diagnosticul modelelor: supra-invatare, sub-invatare si date noi", "",
         f"Generat: {r['generat']}.", "",
         "Datele sintetice contin doua surse de neplata: riscul de credit (probabilitatea reala gt_true_pd) si frauda "
         "ascunsa (0,44% din creditele acordate, care nu se platesc niciodata). De aceea raportul foloseste doua repere: "
         "oracolul de credit, care cunoaste riscul real de credit dar nu si frauda, si oracolul complet, care cunoaste "
         "si frauda. Oracolul complet nu poate fi atins cu variabilele disponibile la depunerea cererii, iar un model "
         "bun poate depasi oracolul de credit daca recunoaste o parte din frauda (de exemplu prin scorul antifrauda).", "",
         "Supra-invatarea (overfitting) se vede ca diferenta dintre AUC pe antrenare si AUC pe test, comparata cu "
         "aceeasi diferenta la oracolul de credit, care reflecta doar schimbarea populatiei intre perioade. "
         "Sub-invatarea (underfitting) se vede ca un AUC pe test mult sub oracolul de credit.", ""]
    for ver, v in r["versiuni"].items():
        a = v["acuratete_test"]
        L += [f"## Versiunea {ver}", "",
              "| Model | AUC antrenare | AUC validare A | AUC validare B | AUC test 2025 | Diferenta antrenare-test | Verdict |",
              "|---|---|---|---|---|---|---|"]
        for n, x in v["auc"].items():
            L.append(f"| {n} | {x['train']} | {x['valid_a']} | {x['valid_b']} | {x['test']} | "
                     f"{x['diferenta_antrenare_test']} | {v['verdict'][n]} |")
        L += ["", f"Pe test, AUC al oracolului de credit este {a['auc_oracol_credit']}, iar al oracolului complet "
              f"{a['auc_oracol_complet']}.", "",
              "| Acuratete pe test 2025 | Valoare |", "|---|---|",
              f"| Modelul (prag 0,5) | {a['acuratete_model_prag_0_5']} |",
              f"| Modelul trivial \"toti platesc\" | {a['acuratete_trivial_toti_platesc']} |",
              f"| Oracolul de credit (prag 0,5) | {a['acuratete_oracol_credit_prag_0_5']} |",
              f"| Oracolul complet, cu frauda cunoscuta (prag 0,5) | {a['acuratete_oracol_complet_prag_0_5']} |",
              f"| Plafonul Bayes complet, media max(p, 1-p) | {a['acuratete_plafon_bayes_complet']} |", "",
              "Calibrarea pe decile (PD mediu prezis fata de rata observata):", "",
              "| Decila | Prezis | Observat |", "|---|---|---|"]
        c = v["calibrare_test"]
        L += [f"| {i + 1} | {p} | {o} |" for i, (p, o) in enumerate(zip(c["predicted"], c["observed"]))]
        if v.get("date_noi"):
            L += ["", "Lucrul pe date noi (set generat cu alta saminta, nevazut la antrenare):", "",
                  "| Set | n | Rata neplata | AUC model | AUC oracol credit | AUC oracol complet | Acuratete model | "
                  "Acuratete oracol complet | Acuratete trivial | Brier |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
            for s, x in v["date_noi"].items():
                L.append(f"| {s} | {x['n']:,} | {x['default_rate']} | {x['auc']} | {x['auc_oracol_credit']} | "
                         f"{x['auc_oracol_complet']} | {x['acuratete_model_prag_0_5']} | "
                         f"{x['acuratete_oracol_complet_prag_0_5']} | {x['acuratete_trivial_toti_platesc']} | {x['brier']} |")
        L.append("")
    if len(r["versiuni"]) > 1:
        L += ["## Comparatia versiunilor", "",
              "| Versiune | AUC test 2025 | KS | Brier | Diferenta antrenare-test | AUC date noi 2025 | "
              "AUC date noi 2021-2024 | Acuratete test |", "|---|---|---|---|---|---|---|---|"]
        for ver, v in r["versiuni"].items():
            dn = v.get("date_noi") or {}
            L.append(f"| {ver} | {v['test']['auc']} | {v['test']['ks']} | {v['test']['brier']} | "
                     f"{v['auc']['ensemble']['diferenta_antrenare_test']} | "
                     f"{dn.get('test_nou_2025', {}).get('auc', '-')} | {dn.get('nou_2021_2024', {}).get('auc', '-')} | "
                     f"{v['acuratete_test']['acuratete_model_prag_0_5']} |")
        L.append("")
    path.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:] or (["crs-v3"] if SET_V == "v2" else ["crs-v2"]))

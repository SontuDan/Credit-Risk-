"""Compararea a doua versiuni de model pe acelasi set de test (implicit: crs-v2 si crs-v3 pe datele v2, anul 2025).

Rulare: .venv\\Scripts\\python.exe src\\crs\\ml\\compare_versions.py [crs-v2 crs-v3]
Optional: CRS_DATA=data\\synthetic\\v2\\model_dataset.parquet

Un rand al setului de test = o cerere acordata in 2025 (tinta observata: neplata 90+ zile in 12 luni).
Fiecare versiune isi foloseste propriul set de variabile: crs-v2 vede doar variabilele v1 (fara gaj detaliat,
fara istoricul intern), crs-v3 vede setul v2. Masurile se calculeaza pe tot testul si pe segmentele dosarului:
relatia cu clientul, venitul confirmat sau nu, gajul evaluat sau nu, raportul de birou disponibil sau nu.

Plafonul teoretic este modelul care ar cunoaste probabilitatea reala de neplata (gt_true_pd; 1 la frauda).
Acuratetea se masoara la pragul 0,5 (clasa prezisa = neplata daca PD >= 0,5), ca in reports/diagnostic_modele.md.
Rezultatul: reports/comparatie_<v1>_<v2>.md si .json.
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

from crs.ml import features as F  # noqa: E402
from crs.ml import metrics as M  # noqa: E402
from crs.ml.ensemble import Ensemble  # noqa: E402

ROOT = SRC.parent
ART = ROOT / "artifacts" / "models"
DATA = Path(os.environ.get("CRS_DATA") or ROOT / "data" / "synthetic" / "v2" / "model_dataset.parquet")
SEGMENTS = {
    "client_relationship": "Relatia cu clientul",
    "income_verified": "Venit confirmat la decizie",
    "collateral_appraised": "Gaj evaluat la decizie (doar cererile cu gaj)",
    "bureau_report_available": "Raport de birou disponibil",
}


def measures(y: np.ndarray, p: np.ndarray) -> dict:
    s = M.summary(y, p) if 0 < y.sum() < len(y) else {"auc": None, "gini": None, "ks": None, "brier": None}
    return {"n": int(len(y)), "default_rate": round(float(y.mean()), 5), "auc": s["auc"], "gini": s["gini"],
            "ks": s["ks"], "brier": s.get("brier"), "mean_pd": round(float(p.mean()), 5),
            "accuracy_05": round(float(((p >= 0.5) == y).mean()), 5)}


def main() -> None:
    versions = sys.argv[1:3] if len(sys.argv) >= 3 else ["crs-v2", "crs-v3"]
    all_cols = set()
    for s in F.FEATURE_SETS.values():
        all_cols |= set(s["NUMERIC"] + s["BOOLEAN"] + s["CATEGORICAL"])
    cols = sorted(all_cols | {F.TARGET, "application_date", "is_disbursed", "gt_true_pd", "gt_is_fraud", "has_collateral"})
    df = pd.read_parquet(DATA, columns=cols)
    df = df[df["is_disbursed"] & (pd.to_datetime(df["application_date"]).dt.year == 2025)].reset_index(drop=True)
    y = F.to_target(df)
    notes: dict[str, dict] = {}
    preds = {"plafon_teoretic": np.where(df["gt_is_fraud"].astype(bool), 1.0, df["gt_true_pd"]).astype(float)}
    for v in versions:
        ens = Ensemble.load(ART / v)          # activeaza setul de variabile al versiunii
        X = F.prepare(df)
        # o categorie pe care versiunea nu o cunoaste (ex. "necunoscut" la raportul de birou lipsa, pentru un model
        # antrenat pe dosare complete) se completeaza cu prima valoare admisa, ca valorile implicite ale motorului
        # platformei (ext_max_dpd_12m "0", cb_person_default_on_file "N", prev_max_dpd_internal "nou")
        filled = {}
        for c in F.CATEGORICAL:
            na = X[c].isna()
            if na.any():
                filled[c] = int(na.sum())
                X[c] = X[c].fillna(X[c].cat.categories[0])
        if filled:
            print(f"{v}: categorii necunoscute completate cu valoarea implicita: {filled}", flush=True)
        notes[v] = filled
        preds[v] = ens.predict_proba(X)
        print(f"{v}: setul de variabile {F.ACTIVE['name']}, {len(F.FEATURES)} variabile", flush=True)

    overall = {k: measures(y, p) for k, p in preds.items()}
    seg = {}
    for col, title in SEGMENTS.items():
        mask_all = df["has_collateral"].astype(bool).to_numpy() if col == "collateral_appraised" else np.ones(len(df), bool)
        vals = df[col].astype(str).where(df[col].notna(), "lipsa")
        rows = []
        for val in sorted(vals[mask_all].unique()):
            m = mask_all & (vals == val).to_numpy()
            rows.append({"value": val, **{k: measures(y[m], p[m]) for k, p in preds.items()}})
        seg[col] = {"title": title, "rows": rows}
    out = {"generated_at": datetime.now().isoformat(timespec="seconds"), "data": str(DATA.relative_to(ROOT)),
           "test": "cererile acordate in 2025", "versions": versions, "overall": overall, "segments": seg,
           "filled_unknown_categories": notes}
    name = f"comparatie_{versions[0]}_{versions[1]}"
    (ROOT / "reports" / f"{name}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    def f(x, d=4):
        return "–" if x is None else f"{x:.{d}f}".replace(".", ",")

    keys = versions + ["plafon_teoretic"]
    lines = [f"# Comparatia {versions[0]} si {versions[1]}", "",
             f"Generat {out['generated_at'].replace('T', ' ')} de `src/crs/ml/compare_versions.py`. "
             f"Setul de test: {out['test']} din `{out['data']}` ({f'{len(df):,}'.replace(',', '.')} credite, "
             f"neplata observata {f(y.mean(), 4)}).",
             "", f"Fiecare versiune foloseste propriul set de variabile. {versions[0]} a fost antrenat pe alte date "
             "(v1, dosare complete) si nu vede gajul detaliat si istoricul intern; aici este evaluat pe dosarele v2, "
             "unde unele informatii lipsesc la decizie.", "", "## Pe tot setul de test", "",
             "| Model | AUC | Gini | KS | Brier | PD mediu | Acuratete (prag 0,5) |", "|---|---|---|---|---|---|---|"]
    for k in keys:
        o = overall[k]
        lines.append(f"| {k} | {f(o['auc'])} | {f(o['gini'])} | {f(o['ks'])} | {f(o['brier'], 5)} | {f(o['mean_pd'])} | {f(o['accuracy_05'])} |")
    for v, fl in notes.items():
        if fl:
            lines += ["", f"La {v}, categoriile necunoscute pentru el au fost completate cu valoarea implicita a motorului "
                      "platformei (prima valoare admisa): " + ", ".join(f"`{c}` {n:,} randuri".replace(",", ".") for c, n in fl.items()) + "."]
    trivial = 1 - y.mean()
    lines += ["", f"Acuratetea modelului trivial „toti platesc” este {f(trivial)}. Acuratetea la pragul 0,5 depinde "
              "mult de rata mica de neplata; AUC, Gini si KS arata mai bine puterea de separare.", ""]
    for col, s in seg.items():
        lines += [f"## {s['title']}", "", "| Valoare | N | Neplata | " + " | ".join(f"AUC {k}" for k in keys) + " |",
                  "|---|---|---|" + "---|" * len(keys)]
        for r in s["rows"]:
            a = r[versions[0]]
            n_txt = f"{a['n']:,}".replace(",", ".")
            lines.append(f"| {r['value']} | {n_txt} | {f(a['default_rate'])} | " + " | ".join(f(r[k]['auc']) for k in keys) + " |")
        lines.append("")
    (ROOT / "reports" / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
    for k in keys:
        print(k, overall[k])
    print(f"Raport: reports/{name}.md")


if __name__ == "__main__":
    main()

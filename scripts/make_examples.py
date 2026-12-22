"""Fisiere CSV de exemplu pentru pagina "Evaluare in lot" (folderul exemple/loturi).

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe scripts\\make_examples.py

Fisiere (un rand = o cerere de credit; coloanele sunt cele din sablonul platformei):
  01_scenarii_demonstrative.csv  cele 12 scenarii din crs.scenarios, cu decizia asteptata
  02_cereri_reale_2025.csv       300 de cereri reale din setul sintetic, perioada de test 2025
  03_portofoliu_mixt_150.csv     150 de cereri noi, variatii aleatoare ale scenariilor
  04_stres_venit_minus_30.csv    aceleasi 300 de cereri ca in 02, cu venitul confirmat redus cu 30%
                                 si platile existente marite cu 20% (test de stres al lotului)
  05_lot_cu_erori.csv            10 cereri, dintre care 3 cu date invalide (arata tratarea erorilor)
Fisierele sunt deterministe (aceeasi samanta) si nu contin date reale de persoane.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from crs.engine import DEFAULTS, PRODUCT_TERMS  # noqa: E402
from crs.scenarios import SCENARIOS  # noqa: E402

OUT = ROOT / "exemple" / "loturi"
COLS = [k for k in DEFAULTS if k != "is_blacklisted"]
RNG = np.random.default_rng(11)


def full(app: dict) -> dict:
    return {k: app.get(k, DEFAULTS[k]) for k in COLS}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    s1 = pd.DataFrame([{"scenariu": s["name"], "decizie_asteptata": s["expected"], **full(s["application"])} for s in SCENARIOS])
    s1.to_csv(OUT / "01_scenarii_demonstrative.csv", index=False)

    md = pd.read_parquet(ROOT / "data" / "synthetic" / "v1" / "model_dataset.parquet",
                         columns=["application_id", "application_date"] + COLS)
    md = md[pd.to_datetime(md["application_date"]).dt.year == 2025]
    real = md.sample(300, random_state=11).sort_values("application_date")
    real = real[["application_id"] + COLS].reset_index(drop=True)
    real.to_csv(OUT / "02_cereri_reale_2025.csv", index=False)

    rows = []
    for i in range(150):
        s = SCENARIOS[i % len(SCENARIOS)]
        a = full(s["application"])
        a["loan_amnt"] = float(round(a["loan_amnt"] * RNG.uniform(0.5, 1.6), -2))
        a["person_income"] = float(round(a["person_income"] * RNG.uniform(0.7, 1.4), -2))
        a["income_confirmed"] = float(round(a["person_income"] * RNG.choice([1.0, 1.0, 0.9, 0.75]), -2))
        a["person_age"] = int(np.clip(a["person_age"] + RNG.integers(-4, 5), 18, 75))
        a["term_months"] = int(RNG.choice(PRODUCT_TERMS[a["product"]]))
        a["bureau_inquiries_6m"] = int(RNG.poisson(0.8))
        rows.append({"reference": f"MIX-{i + 1:03d}", **a})
    pd.DataFrame(rows).to_csv(OUT / "03_portofoliu_mixt_150.csv", index=False)

    stress = real.copy()
    stress["income_confirmed"] = (stress["income_confirmed"] * 0.7).round(0)
    stress["existing_debt_payment"] = (stress["existing_debt_payment"] * 1.2).round(2)
    stress.to_csv(OUT / "04_stres_venit_minus_30.csv", index=False)

    err = [{"reference": f"ERR-{i + 1:02d}", **full(SCENARIOS[i]["application"])} for i in range(10)]
    err[2]["product"] = "Leasing"            # produs inexistent
    err[5]["person_age"] = 15                # sub varsta minima a validarii (18)
    err[8]["loan_amnt"] = "zece mii"         # text in loc de numar
    pd.DataFrame(err).to_csv(OUT / "05_lot_cu_erori.csv", index=False)

    for f in sorted(OUT.glob("*.csv")):
        print(f"{f.name}: {len(pd.read_csv(f))} randuri")


if __name__ == "__main__":
    main()

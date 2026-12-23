"""Fisiere CSV de exemplu pentru pagina "Evaluare in lot" (folderul exemple/loturi).

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe scripts\\make_examples.py

Fisiere (un rand = o cerere de credit; coloanele sunt cele din sablonul platformei pentru modelul activ):
  01_scenarii_demonstrative.csv  scenariile din crs.scenarios, cu decizia asteptata
  02_cereri_reale_2025.csv       300 de cereri reale din setul sintetic al platformei, perioada de test 2025
  03_portofoliu_mixt_150.csv     150 de cereri noi, variatii aleatoare ale scenariilor
  04_stres_venit_minus_30.csv    aceleasi 300 de cereri ca in 02, cu venitul redus cu 30% (cel confirmat, iar la
                                 cererile cu venit neconfirmat cel declarat) si platile externe marite cu 20%
  05_lot_cu_erori.csv            10 cereri, dintre care 3 cu date invalide (arata tratarea erorilor)
Cu modelul crs-v3 (dosar partial), campurile necunoscute raman goale, ca in cererile reale; cu un model pe setul v1,
coloanele lipsa primesc valorile implicite din crs.engine.DEFAULTS.
Fisierele sunt deterministe (aceeasi samanta) si nu contin date reale de persoane.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from crs.engine import DEFAULTS, PRODUCT_TERMS, REQUIRED_V2, get_engine  # noqa: E402
from crs.scenarios import SCENARIOS  # noqa: E402
from crs.settings import DATA_DIR  # noqa: E402

OUT = ROOT / "exemple" / "loturi"
ENG = get_engine()
if ENG.partial:
    COLS = REQUIRED_V2 + sorted(ENG.accepted_fields - set(REQUIRED_V2) - {"is_blacklisted", "existing_debt_payment"})
else:
    COLS = [k for k in DEFAULTS if k != "is_blacklisted"]
RNG = np.random.default_rng(11)


def full(app: dict) -> dict:
    if ENG.partial:
        a = dict(app)
        if "existing_debt_payment" in a and "external_debt_payment" not in a:
            a["external_debt_payment"] = a.pop("existing_debt_payment")
        return {k: a.get(k) for k in COLS}
    return {k: app.get(k, DEFAULTS[k]) for k in COLS}


def real_rows() -> pd.DataFrame:
    md = pd.read_parquet(DATA_DIR / "model_dataset.parquet")
    md = md[pd.to_datetime(md["application_date"]).dt.year == 2025]
    real = md.sample(300, random_state=11).sort_values("application_date").reset_index(drop=True)
    if ENG.partial:   # datoriile la alti creditori = datoriile totale minus ratele interne
        real["external_debt_payment"] = (real["existing_debt_payment"] - real["internal_monthly_payment"].fillna(0)).round(2)
    return real[["application_id"] + [c for c in COLS if c in real.columns]]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    s1 = pd.DataFrame([{"scenariu": s["name"], "decizie_asteptata": s["expected"], **full(s["application"])} for s in SCENARIOS])
    s1.to_csv(OUT / "01_scenarii_demonstrative.csv", index=False)

    real = real_rows()
    real.to_csv(OUT / "02_cereri_reale_2025.csv", index=False)

    rows = []
    for i in range(150):
        s = SCENARIOS[i % len(SCENARIOS)]
        a = full(s["application"])
        a["loan_amnt"] = float(round(a["loan_amnt"] * RNG.uniform(0.5, 1.6), -2))
        a["person_income"] = float(round(a["person_income"] * RNG.uniform(0.7, 1.4), -2))
        share = RNG.choice([1.0, 1.0, 0.9, 0.75, np.nan] if ENG.partial else [1.0, 1.0, 0.9, 0.75])
        a["income_confirmed"] = None if np.isnan(share) else float(round(a["person_income"] * share, -2))
        a["person_age"] = int(np.clip(a["person_age"] + RNG.integers(-4, 5), 18, 75))
        a["term_months"] = int(RNG.choice(PRODUCT_TERMS[a["product"]]))
        a["bureau_inquiries_6m"] = int(RNG.poisson(0.8))
        if ENG.partial and a.get("collateral_value_appraised"):
            a["collateral_value_appraised"] = float(round(a["loan_amnt"] / RNG.uniform(0.4, 0.8), -2))
        rows.append({"reference": f"MIX-{i + 1:03d}", **a})
    pd.DataFrame(rows).to_csv(OUT / "03_portofoliu_mixt_150.csv", index=False)

    stress = real.copy()
    stress["income_confirmed"] = (stress["income_confirmed"] * 0.7).round(0)
    debt = "external_debt_payment" if ENG.partial else "existing_debt_payment"
    stress[debt] = (stress[debt] * 1.2).round(2)
    if ENG.partial:   # la venitul neconfirmat, DSTI se calculeaza pe venitul declarat: stresul se aplica pe acesta
        unverified = stress["income_confirmed"].isna()
        stress.loc[unverified, "person_income"] = (stress.loc[unverified, "person_income"] * 0.7).round(0)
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

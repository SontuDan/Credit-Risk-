"""Incarcarea setului Kaggle credit_risk_dataset (oglinda OpenML 43454) din ARFF."""
import io
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_ARFF = ROOT / "data" / "raw" / "credit_risk_dataset.arff"

COLUMNS = [
    "person_age", "person_income", "person_home_ownership", "person_emp_length",
    "loan_intent", "loan_grade", "loan_amnt", "loan_int_rate", "loan_status",
    "loan_percent_income", "cb_person_default_on_file", "cb_person_cred_hist_length",
]


def load_raw() -> pd.DataFrame:
    """Returneaza setul brut, cu numele de coloane din Kaggle si tipuri corecte."""
    lines = RAW_ARFF.read_text(encoding="utf-8").splitlines()
    names = [ln.split()[1] for ln in lines if ln.upper().startswith("@ATTRIBUTE")]
    if names != COLUMNS:
        raise ValueError(f"Coloane neasteptate in ARFF: {names}")
    start = next(i for i, ln in enumerate(lines) if ln.strip().upper() == "@DATA") + 1
    df = pd.read_csv(
        io.StringIO("\n".join(lines[start:])), header=None, names=COLUMNS,
        quotechar="'", na_values=["?"], skipinitialspace=True,
    )
    df["loan_status"] = df["loan_status"].astype(int)
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Curatare minima: elimina duplicatele exacte si valorile imposibile.

    Reguli: varsta intre 18 si 100 de ani; vechimea in munca nu depaseste varsta minus 14.
    Valorile lipsa raman lipsa (sunt tratate la generare si la modelare).
    """
    out = df.drop_duplicates()
    out = out[(out["person_age"] >= 18) & (out["person_age"] <= 100)]
    emp_ok = out["person_emp_length"].isna() | (out["person_emp_length"] <= out["person_age"] - 14)
    return out[emp_ok].reset_index(drop=True)

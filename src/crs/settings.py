"""Setarile platformei (cai, politica de creditare, autentificare)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Setul v2 (dosar partial, gaj, istoric intern) este folosit de modelul crs-v3; setul v1 ramane pentru reproducere.
DATA_DIR = Path(os.environ.get("CRS_DATA_DIR", ROOT / "data" / "synthetic" / "v2"))
MODELS_DIR = Path(os.environ.get("CRS_MODELS_DIR", ROOT / "artifacts" / "models"))
APP_DB = Path(os.environ.get("CRS_APP_DB", ROOT / "artifacts" / "app.db"))
SCORES_FILE = MODELS_DIR / "scores_{version}.parquet"
WEB_DIR = ROOT / "web"

# Politica de creditare (reguli de eliminare). Aceleasi valori ca la generarea datelor; DE VERIFICAT
# cu regulamentul BNM privind creditarea responsabila (HCE 060/2026, anterior Decizia CNPF 20/5/2022).
POLICY = {
    "min_age": 18,
    "max_age_at_maturity": 70,
    "dsti_cap": 0.50,
    "min_confirmed_income": 9_000,
    "fraud_score_ko": 4,
}

# Reguli folosite doar de modelele pe setul de variabile v2 (crs-v3): dosar partial si gaj. Aceleasi valori ca in
# src/synth/config_v2.py (MAX_LTV, HAIRCUT, MIN_CONFIRMED_SHARE_TO_DISBURSE); DE VERIFICAT cu politica de gajuri.
POLICY_V2 = {
    # LTV maxim (suma / valoarea evaluata a gajului) pe produs; Online Cash nu se acorda cu gaj
    "max_ltv": {"Auto": 0.85, "HIL": 0.80, "Business": 0.75, "Consum": 0.70, "Refinantare": 0.75},
    # reducerea aplicata valorii gajului pe tip (E imobil locativ ... K depozit), pentru acoperirea dupa reducere
    "collateral_haircut": {"E": 0.30, "F": 0.40, "G": 0.50, "H": 0.60, "I": 0.35, "J": 0.50, "K": 0.05},
    # dupa o aprobare conditionata, venitul confirmat trebuie sa fie cel putin aceasta parte din cel declarat
    "min_confirmed_share": 0.60,
}

# Asistentul AI (Ollama local, optional)
OLLAMA_URL = os.environ.get("CRS_OLLAMA_URL", "http://127.0.0.1:11434")
# Varianta instruct raspunde direct (fara etapa de rationament) si este potrivita pentru SQL si explicatii.
OLLAMA_MODEL = os.environ.get("CRS_OLLAMA_MODEL", "qwen3:4b-instruct")
LLM_TIMEOUT = float(os.environ.get("CRS_LLM_TIMEOUT", "60"))

# Sesiunile expira dupa 12 ore
SESSION_HOURS = 12

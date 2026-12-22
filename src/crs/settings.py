"""Setarile platformei (cai, politica de creditare, autentificare)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("CRS_DATA_DIR", ROOT / "data" / "synthetic" / "v1"))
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

# Asistentul AI (Ollama local, optional)
OLLAMA_URL = os.environ.get("CRS_OLLAMA_URL", "http://127.0.0.1:11434")
# Varianta instruct raspunde direct (fara etapa de rationament) si este potrivita pentru SQL si explicatii.
OLLAMA_MODEL = os.environ.get("CRS_OLLAMA_MODEL", "qwen3:4b-instruct")
LLM_TIMEOUT = float(os.environ.get("CRS_LLM_TIMEOUT", "60"))

# Sesiunile expira dupa 12 ore
SESSION_HOURS = 12

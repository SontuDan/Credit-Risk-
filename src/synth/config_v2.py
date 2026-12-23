"""Parametrii generatorului v2 (dosare partiale, gaj detaliat, baza de date extinsa).

Se pornesc de la parametrii v1 (src/synth/config.py), care raman neschimbati. Valorile marcate
"DE VERIFICAT" sunt presupuneri de lucru, ca in v1.
"""
import os

from synth.config import *  # noqa: F401,F403  parametrii v1 (volum, perioada, efecte, politica)
from synth import config as _v1

SEED = int(os.environ.get("SYNTH_SEED", "42"))
_TEST_N = os.environ.get("SYNTH_N")
VERSION = os.environ.get("SYNTH_V2_VERSION") or ("_test_v2" if _TEST_N else "v2")
N_APPLICATIONS = int(_TEST_N) if _TEST_N else 1_000_000
if VERSION == "v2" and (SEED != 42 or _TEST_N):
    raise SystemExit("Versiunea v2 se genereaza doar complet si cu samanta 42; folositi SYNTH_V2_VERSION pentru probe.")

# Efectele v1, cu gajul si fidejusiunea inlocuite de efecte care depind de acoperire
EFFECTS = {k: v for k, v in _v1.EFFECTS.items() if k not in ("collateral", "guarantor")}
COLLATERAL_EFFECT = {"base": -0.10, "coverage": -0.45, "high_ltv": 0.25}   # coverage * clip(1 - LTV, 0, 0.7)
GUARANTOR_EFFECT = {"base": -0.08, "income": -0.15}                         # income * min(venit garant / venit, 1)
INCOME_SOURCE_EFFECT = {"salariu": 0.0, "afacere": 0.15, "pensie": -0.05, "remitente": 0.20, "chirie": -0.05,
                        "alte": 0.10}

# Filiale (canalul online are filiala proprie F00) si personal
BRANCHES_PER_REGION = {"Chisinau": 10, "Nord": 7, "Centru": 7, "Sud": 5, "UTA Gagauzia": 2}
OFFICERS_PER_BRANCH = 4
ANALYSTS_PER_BRANCH = 1
ONLINE_OFFICERS = 8
COMMITTEE_MEMBERS = 7
APPRAISERS = 12

# Sursele de venit: sursa principala dupa tipul ocuparii, plus o sursa secundara uneori
MAIN_SOURCE = {
    "salariat": (["salariu", "afacere"], [0.95, 0.05]),
    "independent": (["afacere", "salariu", "chirie"], [0.75, 0.15, 0.10]),
    "pensionar": (["pensie", "chirie"], [0.92, 0.08]),
    "fara_loc_de_munca": (["remitente", "alte", "chirie"], [0.65, 0.25, 0.10]),
}
SECONDARY_SOURCE_PROB = 0.25
SECONDARY_SOURCES = (["remitente", "chirie", "pensie", "salariu", "alte"], [0.35, 0.20, 0.10, 0.15, 0.20])
CONFIRMATION_METHODS = {
    "salariat": (["CNAS", "adeverinta", "extras_cont"], [0.50, 0.35, 0.15]),
    "independent": (["SFS", "extras_cont"], [0.60, 0.40]),
    "pensionar": (["CNAS", "extras_cont"], [0.90, 0.10]),
    "fara_loc_de_munca": (["extras_cont"], [1.0]),
}

# Venit neconfirmat la decizie: log-sansa pe tipul ocuparii, plus canal, produs si selectie adversa
UNVERIFIED_LOGIT = {"salariat": -2.6, "independent": -0.8, "pensionar": -3.2, "fara_loc_de_munca": -0.4}
UNVERIFIED_ONLINE = 1.0
UNVERIFIED_ONLINE_CASH = 0.8
UNVERIFIED_ADVERSE = 3.0           # * max(0,85 - partea confirmabila a venitului, 0)
MIN_CONFIRMED_SHARE_TO_DISBURSE = 0.60

# Gajul: valoarea declarata de client supraestimeaza valoarea reala; evaluarea are o eroare mica
COLLATERAL_DECLARED_BIAS = (0.08, 0.12)    # medie si abatere a log-raportului declarat / real
COLLATERAL_APPRAISAL_SD = 0.05
APPRAISED_AT_DECISION = {"Auto": 0.70, "HIL": 0.55, "Business": 0.50, "Consum": 0.60, "Refinantare": 0.60}
HAIRCUT = {"E": 0.30, "F": 0.40, "G": 0.50, "H": 0.60, "I": 0.35, "J": 0.50, "K": 0.05}   # DE VERIFICAT
MAX_LTV = {"Auto": 0.85, "HIL": 0.80, "Business": 0.75, "Consum": 0.70, "Refinantare": 0.75, "Online Cash": 0.0}
LGD_BY_TYPE = {"E": 0.25, "F": 0.30, "G": 0.40, "H": 0.60, "I": 0.40, "J": 0.50, "K": 0.10}

# Biroul de credit: raport lipsa (fara consimtamant sau eroare tehnica)
BUREAU_UNAVAILABLE = 0.025
BUREAU_UNAVAILABLE_YOUNG = 0.06    # sub 23 de ani
BANK_SHARE_EXTERNAL = 0.60         # restul creditelor externe sunt la OCN-uri

# Produse (tabelul products). Dobanzile sunt intervalele din setul Kaggle, deci aceleasi pentru toate produsele.
PRODUCT_INFO = {
    "Online Cash": {"min": 500, "max": 5_000, "collateral_required": False, "fee_pct": 0.03},
    "Consum": {"min": 500, "max": 35_000, "collateral_required": False, "fee_pct": 0.02},
    "Auto": {"min": 10_000, "max": 35_000, "collateral_required": True, "fee_pct": 0.015},
    "HIL": {"min": 1_000, "max": 35_000, "collateral_required": False, "fee_pct": 0.015},
    "Business": {"min": 1_000, "max": 35_000, "collateral_required": False, "fee_pct": 0.02},
    "Refinantare": {"min": 1_000, "max": 35_000, "collateral_required": False, "fee_pct": 0.01},
}

# Provizioane BNM pe categorii (cota din sold). DE VERIFICAT cu regulamentul BNM/CNPF.
PROVISION_RATE_BNM = {1: 0.02, 2: 0.05, 3: 0.30, 4: 0.60, 5: 1.00}
STAGE2_LIFETIME_MULT = 2.5         # PD pe toata durata ~ 2,5 x PD pe 12 luni (aproximare)

# Istoricul intern (v2): refuzurile la noi se numara din cererile reale ale clientului; la ele se adauga
# refuzurile la alti creditori, pe care institutia le afla din declaratia clientului (Poisson, media de mai jos).
EXTERNAL_REFUSALS_LAMBDA = 0.10

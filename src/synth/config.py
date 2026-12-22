"""Parametrii generatorului de date sintetice (versiunea v1).

Toate valorile marcate cu "DE VERIFICAT" sunt presupuneri de lucru care trebuie confirmate
din regulamentele CNPF/BNM sau cu conducatorul stiintific inainte de redactarea finala.
"""
import os
from datetime import date

SEED = int(os.environ.get("SYNTH_SEED", "42"))
BASE_MODEL_SEED = 42   # modelul de baza calibrat pe Kaggle ramane acelasi indiferent de SYNTH_SEED
# Rulare de proba: SYNTH_N=50000 scrie in data/synthetic/_test, fara sa atinga versiunea v1.
# Seturi suplimentare (marirea setului de antrenare): SYNTH_SEED=43 SYNTH_VERSION=_extra_s43 scrie un alt
# milion de cereri, generat cu acelasi proces, in data/synthetic/_extra_s43. Versiunile cu "_" nu sunt oficiale.
_TEST_N = os.environ.get("SYNTH_N")
VERSION = os.environ.get("SYNTH_VERSION") or ("_test" if _TEST_N else "v1")
if VERSION == "v1" and SEED != 42:
    raise SystemExit("Versiunea v1 se genereaza doar cu samanta 42; folositi SYNTH_VERSION pentru alte seminte.")

# Volum
N_APPLICATIONS = int(_TEST_N) if _TEST_N else 1_000_000
REPEAT_POISSON_LAMBDA = 0.22      # cereri suplimentare per client (medie ~1,22 cereri/client)
MAX_APPS_PER_CLIENT = 5

# Perioada cererilor si fereastra de observatie
APP_START = date(2021, 1, 1)
APP_END = date(2025, 12, 31)
PERFORMANCE_MONTHS = 12          # tinta = 90+ zile de intarziere in primele 12 luni
VOLUME_GROWTH_PER_YEAR = 0.12    # volumul cererilor creste cu ~12% pe an

# Bootstrap netezit peste randurile Kaggle
AGE_JITTER = 2                   # +/- ani
INCOME_LOG_SD = 0.15
AMOUNT_LOG_SD = 0.10
RATE_SD = 0.30                   # puncte procentuale
AMOUNT_MIN, AMOUNT_MAX = 500, 35_000

# Rata medie tinta a neplatii pe toti solicitantii (Kaggle: 0,218)
TARGET_APPLICANT_DEFAULT_RATE = 0.22

# Efecte asupra log-sansei de neplata (log-odds) ale variabilelor noi
EFFECTS = {
    "unconfirmed_income": 1.2,      # * (0,85 - raport venit confirmat), doar daca e pozitiv
    "dsti": 2.0,                    # * (DSTI - 0,30)
    "bureau_inquiries_6m": 0.12,    # per interogare, plafonat la 6
    "ext_dpd": {"0": 0.0, "1-30": 0.4, "31-60": 0.9, "60+": 1.4},
    "internal_good_history": -0.30,
    "internal_bad_history": 0.60,   # intarziere interna anterioara > 30 zile
    "restructured_24m": 0.70,
    "ever_stage23": 0.80,
    "dependents_under18": 0.08,
    "employment": {"salariat": 0.0, "independent": 0.25, "pensionar": -0.10, "fara_loc_de_munca": 0.60},
    "channel": {"filiala": 0.0, "online": 0.15, "partener": 0.05},
    "collateral": -0.25,
    "guarantor": -0.15,
    "currency_eur": 0.15,
    "rural": 0.10,
    "client_random_effect_sd": 0.35,
}

# Efectul ciclului economic pe luna cererii: soc in 2022 (inflatie ridicata) + sezonalitate
MACRO_SHOCK_PEAK = 2022.6
MACRO_SHOCK_WIDTH = 0.35
MACRO_SHOCK_SIZE = 0.35
SEASONALITY_SIZE = 0.05

# Frauda
FRAUD_BASE_RATE = 0.004
FRAUD_ONLINE_MULTIPLIER = 3.0
FRAUD_FLAGS = {  # (probabilitate la clientii obisnuiti, probabilitate la frauda)
    "flag_shared_phone": (0.02, 0.45),
    "flag_shared_guarantor": (0.01, 0.30),
    "flag_multi_approvals_3d": (0.01, 0.35),
    "flag_partner_complaints": (0.02, 0.25),
}
# Indicatori derivati (nu se trag aleator): flag_holiday_application = cerere depusa duminica
# (la frauda, data se muta pe duminica cu probabilitatea de mai jos); flag_recent_refusal =
# refuz in ultimele 12 luni; flag_online_application = canal online.
FRAUD_SUNDAY_SHIFT_PROB = 0.35
FRAUD_FORCED_REFUSAL_PROB = 0.40

# Traiectoria intarzierilor (luni de la acordare)
DEFAULT_START_WEIGHTS = [0.10, 0.14, 0.15, 0.15, 0.13, 0.11, 0.09, 0.07, 0.06]  # luna primei rate neplatite 1..9
CURE_EPISODE_PROB = 0.18
CURE_LENGTH_WEIGHTS = [0.60, 0.28, 0.12]   # 1, 2 sau 3 luni de intarziere urmate de recuperare
EARLY_REPAYMENT_PROB = 0.08
RESTRUCTURING_PROB = 0.25                  # la episoadele de 2+ luni recuperate
COURT_CLAIM_PROB = 0.50                    # la creditele in neplata, in luna urmatoare

# Politica de creditare (reguli de eliminare). DE VERIFICAT: plafonul DSTI si pragul de venit.
POLICY = {
    "max_age_at_maturity": 70,
    "dsti_cap": 0.50,
    "min_confirmed_income": 9_000,      # anual, in unitatile Kaggle
    "fraud_score_ko": 4,
    "incumbent_approve_below": 0.20,    # PD estimat de scorul institutiei
    "incumbent_refuse_above": 0.35,
    "manual_review_approval_rate": 0.40,
    "not_disbursed_rate": 0.08,         # clienti aprobati care renunta
}

# Calitatea scorului institutiei (model "vechi", imperfect)
INCUMBENT_SLOPE = 0.55
INCUMBENT_NOISE_SD = 1.10

# Corespondenta zile de intarziere -> categoria BNM (1..5). DE VERIFICAT cu regulamentul CNPF/BNM.
BNM_DPD_UPPER = [0, 30, 60, 90]   # 0 -> 1 Standard; 1-30 -> 2; 31-60 -> 3; 61-90 -> 4; >90 -> 5

# Produse: (termene posibile in luni)
PRODUCT_TERMS = {
    "Online Cash": [3, 6, 9, 12],
    "Consum": [12, 18, 24, 36, 48],
    "Auto": [24, 36, 48, 60],
    "HIL": [24, 36, 48, 60, 84],
    "Business": [12, 24, 36, 48, 60],
    "Refinantare": [12, 24, 36, 48, 60],
}

REGIONS = {"Chisinau": 0.30, "Nord": 0.25, "Centru": 0.25, "Sud": 0.15, "UTA Gagauzia": 0.05}
URBAN_SHARE = {"Chisinau": 0.90, "Nord": 0.35, "Centru": 0.30, "Sud": 0.30, "UTA Gagauzia": 0.40}

# Gajuri (coduri din raportul BNM, coloana 16)
COLLATERAL_LABELS = {
    "E": "Imobil locativ", "F": "Imobil comercial", "G": "Teren", "H": "Bunuri personale",
    "I": "Mijloace de transport", "J": "Echipamente", "K": "Depozite", "O": "Fidejusiune",
}

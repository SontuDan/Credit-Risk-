"""Transformarea PD in scor, clasa de risc, profit asteptat si pret recomandat."""
from __future__ import annotations

import numpy as np

# Scala scorului: 600 de puncte la sanse bun/rau 50:1, iar la fiecare 20 de puncte sansele se dubleaza.
PDO, BASE_POINTS, BASE_ODDS = 20, 600, 50
SCORE_MIN, SCORE_MAX = 300, 850

# Clasele de risc ale platformei, pe intervale de PD (limita superioara)
GRADE_BANDS = [("A", 0.01), ("B", 0.02), ("C", 0.04), ("D", 0.07), ("E", 0.12), ("F", 0.20), ("G", 1.0)]

# Parametrii economici pentru profitul asteptat si pretul recomandat (presupuneri documentate)
ECON = {
    "funding_rate": 0.05,        # costul resurselor, anual (adaptat nivelului dobanzilor din setul Kaggle)
    "opex_rate": 0.02,           # costuri operationale, anual, raportate la sold
    "avg_balance_ratio": 0.75,   # soldul mediu in primele 12 luni / suma acordata
    "ead_ratio": 0.85,           # expunerea la momentul neplatii / suma acordata
    "lgd": 0.65,                 # pierderea in caz de neplata, medie (estimata din lgd_realized)
    "target_margin": 0.04,       # marja tinta peste costuri, anual
}


def pd_to_score(pd_: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(pd_, dtype=float), 1e-6, 1 - 1e-6)
    odds = (1 - p) / p
    score = BASE_POINTS + PDO / np.log(2) * np.log(odds / BASE_ODDS)
    return np.clip(np.round(score), SCORE_MIN, SCORE_MAX).astype(int)


def pd_to_grade(pd_: np.ndarray) -> np.ndarray:
    p = np.asarray(pd_, dtype=float)
    uppers = np.array([u for _g, u in GRADE_BANDS])
    labels = np.array([g for g, _u in GRADE_BANDS], dtype=object)
    return labels[np.minimum(np.searchsorted(uppers, p, side="left"), len(labels) - 1)]


def expected_profit(pd_, amount, rate_pct, term, econ=ECON):
    """Profitul asteptat pe 12 luni: dobanda neta din creditele bune minus pierderea din cele rele."""
    pd_ = np.asarray(pd_, dtype=float)
    years = np.minimum(np.asarray(term, dtype=float), 12) / 12
    margin = np.asarray(rate_pct, dtype=float) / 100 - econ["funding_rate"] - econ["opex_rate"]
    income = (1 - pd_) * amount * margin * years * econ["avg_balance_ratio"]
    loss = pd_ * amount * econ["ead_ratio"] * econ["lgd"]
    return income - loss


def realized_profit(y, amount, rate_pct, term, econ=ECON):
    y = np.asarray(y, dtype=float)
    years = np.minimum(np.asarray(term, dtype=float), 12) / 12
    margin = np.asarray(rate_pct, dtype=float) / 100 - econ["funding_rate"] - econ["opex_rate"]
    return (1 - y) * amount * margin * years * econ["avg_balance_ratio"] - y * amount * econ["ead_ratio"] * econ["lgd"]


def risk_based_rate(pd_, econ=ECON) -> np.ndarray:
    """Dobanda anuala (%) care acopera costurile, pierderea asteptata si marja tinta."""
    pd_ = np.asarray(pd_, dtype=float)
    el = pd_ * econ["ead_ratio"] * econ["lgd"] / econ["avg_balance_ratio"]
    rate = econ["funding_rate"] + econ["opex_rate"] + econ["target_margin"] + el / np.maximum(1 - pd_, 0.05)
    return np.round(np.clip(rate * 100, 6, 60), 2)

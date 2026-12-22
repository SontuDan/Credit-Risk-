"""Generatorul setului de date sintetice pentru evaluarea riscului de credit (v1).

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe src\\synth\\generate.py

Rezultat: data/synthetic/v1/*.parquet, manifest.json si docs/DICTIONAR_DATE_v1.md.
Logica este descrisa in docs/METODOLOGIE_DATE_v1.md.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

from load_kaggle import RAW_ARFF, clean, load_raw  # noqa: E402
from synth import config as C  # noqa: E402
from synth.schema import SCHEMA, write_dictionary  # noqa: E402

ROOT = SRC.parent
OUT_DIR = ROOT / "data" / "synthetic" / C.VERSION

CAT_COLS = ["person_home_ownership", "loan_intent", "loan_grade", "cb_person_default_on_file"]
NUM_COLS = ["person_age", "person_income", "person_emp_length", "loan_amnt", "loan_int_rate",
            "loan_percent_income", "cb_person_cred_hist_length"]
CORE_FEATURES = NUM_COLS + CAT_COLS
GRADES = ["A", "B", "C", "D", "E", "F", "G"]


# ----------------------------------------------------------------------------- utilitare
def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calibrate_intercept(base_logit: np.ndarray, target_mean: float) -> float:
    """Cauta prin bisectie constanta c pentru care media sigmoid(base_logit + c) = target_mean."""
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if sigmoid(base_logit + mid).mean() < target_mean:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def choice_by_row(rng: np.random.Generator, labels: list, probs: np.ndarray) -> np.ndarray:
    """Alegere categoriala vectorizata: probs are forma (n, len(labels)), fiecare rand insumeaza 1."""
    cum = np.cumsum(probs, axis=1)
    u = rng.random(len(probs))[:, None]
    idx = (u > cum).sum(axis=1)
    return np.asarray(labels, dtype=object)[np.minimum(idx, len(labels) - 1)]


def month_end(dates: np.ndarray, add_months: np.ndarray) -> np.ndarray:
    months = dates.astype("datetime64[M]") + add_months.astype("timedelta64[M]")
    return (months + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(1, "D")


def annuity(amount: np.ndarray, annual_rate_pct: np.ndarray, term: np.ndarray) -> np.ndarray:
    r = annual_rate_pct / 100 / 12
    return amount * r / (1 - (1 + r) ** (-term))


def remaining_balance(amount, annual_rate_pct, term, paid):
    r = annual_rate_pct / 100 / 12
    g = (1 + r)
    paid = np.clip(paid, 0, term)
    return amount * (g ** term - g ** paid) / (g ** term - 1)


# ----------------------------------------------------------------------------- modelul de baza
def encode(df: pd.DataFrame, categories: dict) -> pd.DataFrame:
    x = df[CORE_FEATURES].copy()
    for col in CAT_COLS:
        x[col] = pd.Categorical(x[col], categories=categories[col]).codes.astype("int16")
    return x


def fit_base_model(kag: pd.DataFrame):
    categories = {c: sorted(kag[c].dropna().unique().tolist()) for c in CAT_COLS}
    model = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40,
        l2_regularization=1.0, categorical_features=[CORE_FEATURES.index(c) for c in CAT_COLS],
        random_state=C.BASE_MODEL_SEED,
    )
    model.fit(encode(kag, categories), kag["loan_status"])
    return model, categories


# ----------------------------------------------------------------------------- generare
def build(rng: np.random.Generator, kag: pd.DataFrame, model, categories) -> dict[str, pd.DataFrame]:
    n = C.N_APPLICATIONS
    E = C.EFFECTS

    # --- 1. clienti si numarul de cereri per client
    lam = C.REPEAT_POISSON_LAMBDA
    k = 1 + np.minimum(rng.poisson(lam, int(n / (1 + lam) * 1.1)), C.MAX_APPS_PER_CLIENT - 1)
    cs = np.cumsum(k)
    n_c = int(np.searchsorted(cs, n) + 1)
    k = k[:n_c].copy()
    k[-1] -= cs[n_c - 1] - n
    first_idx = np.r_[0, np.cumsum(k)[:-1]]
    app_client = np.repeat(np.arange(n_c), k)

    # --- 2. datele cererilor (volum crescator in timp), sortate in cadrul clientului
    start, end = np.datetime64(C.APP_START), np.datetime64(C.APP_END)
    days = np.arange(start, end + np.timedelta64(1, "D"), dtype="datetime64[D]")
    years = (days - start).astype(int) / 365.25
    w = (1 + C.VOLUME_GROWTH_PER_YEAR) ** years
    dates = rng.choice(days, size=n, p=w / w.sum())
    dates = dates[np.lexsort((dates, app_client))]
    app_order = np.arange(n) - first_idx[app_client]
    yrs_since_first = (dates - dates[first_idx][app_client]).astype(int) / 365.25

    # --- 3. atributele persoanei (bootstrap netezit, la nivel de client)
    seed = rng.integers(0, len(kag), n_c)
    kg = kag.iloc[seed].reset_index(drop=True)
    age0 = np.clip(kg["person_age"].to_numpy() + rng.integers(-C.AGE_JITTER, C.AGE_JITTER + 1, n_c), 20, 80)
    income0 = np.round(kg["person_income"].to_numpy() * rng.lognormal(0, C.INCOME_LOG_SD, n_c), -2)
    income0 = np.maximum(income0, 4000)
    emp0 = kg["person_emp_length"].to_numpy() + rng.integers(-1, 2, n_c)
    emp0 = np.where(np.isnan(emp0), np.nan, np.clip(emp0, 0, age0 - 16))
    hist0 = np.clip(kg["cb_person_cred_hist_length"].to_numpy() + rng.integers(-1, 2, n_c), 2,
                    np.maximum(age0 - 17, 2))

    gender = rng.choice(np.array(["M", "F"], dtype=object), n_c, p=[0.5, 0.5])
    region = rng.choice(np.array(list(C.REGIONS), dtype=object), n_c, p=list(C.REGIONS.values()))
    urban_p = pd.Series(region).map(C.URBAN_SHARE).to_numpy()
    locality = np.where(rng.random(n_c) < urban_p, "urban", "rural").astype(object)
    p_married = np.clip(0.10 + 0.03 * (age0 - 20), 0.10, 0.70)
    p_div = np.where(age0 > 30, 0.08, 0.01)
    p_wid = np.where(age0 > 55, 0.10, 0.005)
    p_single = np.clip(1 - p_married - p_div - p_wid, 0.02, None)
    mprobs = np.column_stack([p_single, p_married, p_div, p_wid])
    marital = choice_by_row(rng, ["necasatorit", "casatorit", "divortat", "vaduv"], mprobs / mprobs.sum(1, keepdims=True))
    lam_dep = 0.2 + 0.9 * ((marital == "casatorit") & (age0 >= 25) & (age0 <= 50))
    dep_u18 = np.minimum(rng.poisson(lam_dep), 5)
    dep_o18 = np.minimum(rng.poisson(np.where(age0 > 45, 0.4, 0.1)), 3)
    p_pens = np.where(age0 >= 63, 0.80, 0.0)
    p_unemp = np.where(np.isnan(emp0) | (emp0 == 0), 0.30, 0.03) * (1 - p_pens)
    p_indep = 0.15 * (1 - p_pens - p_unemp)
    p_sal = 1 - p_pens - p_unemp - p_indep
    employment = choice_by_row(rng, ["salariat", "independent", "pensionar", "fara_loc_de_munca"],
                               np.column_stack([p_sal, p_indep, p_pens, p_unemp]))
    resident = rng.random(n_c) < 0.98
    blacklist = rng.random(n_c) < 0.004
    u_client = rng.normal(0, E["client_random_effect_sd"], n_c)

    first_dates = dates[first_idx]
    birth_date = first_dates - (age0 * 365.25 + rng.integers(0, 365, n_c)).astype("timedelta64[D]")
    clients = pd.DataFrame({
        "client_id": [f"C{i:07d}" for i in range(1, n_c + 1)],
        "gender": gender, "birth_date": birth_date, "marital_status": marital,
        "dependents_under18": dep_u18, "dependents_over18": dep_o18,
        "region": region, "locality_type": locality,
        "is_resident": resident, "debtor_type": np.where(resident, 21, 22),
        "employment_type": employment, "is_blacklisted": blacklist,
        "first_application_date": first_dates,
    })

    # --- 4. atributele cererii (pe rand de cerere)
    c = app_client
    ka = kag.iloc[seed[c]].reset_index(drop=True)
    age = (age0[c] + np.floor(yrs_since_first)).astype(int)
    income = np.round(income0[c] * 1.03 ** yrs_since_first, -2)
    emp = emp0[c] + np.floor(yrs_since_first)
    hist = (hist0[c] + np.floor(yrs_since_first)).astype(int)
    intent = ka["loan_intent"].to_numpy().astype(object)
    resample = (app_order > 0) & (rng.random(n) < 0.30)
    intent[resample] = rng.choice(kag["loan_intent"].to_numpy(), resample.sum())
    grade = ka["loan_grade"].to_numpy().astype(object)
    amount = np.clip(np.round(ka["loan_amnt"].to_numpy() * rng.lognormal(0, C.AMOUNT_LOG_SD, n) / 25) * 25,
                     C.AMOUNT_MIN, C.AMOUNT_MAX)
    g_rng = kag.groupby("loan_grade")["loan_int_rate"].agg(["min", "max", "median"])
    gmin = g_rng["min"].reindex(grade).to_numpy()
    gmax = g_rng["max"].reindex(grade).to_numpy()
    gmed = g_rng["median"].reindex(grade).to_numpy()
    rate = np.round(np.clip(ka["loan_int_rate"].to_numpy() + rng.normal(0, C.RATE_SD, n), gmin, gmax), 2)
    rate_effective = np.where(np.isnan(rate), gmed, rate)

    # produs, canal, termen, valuta
    product = np.full(n, "Consum", dtype=object)
    product[intent == "VENTURE"] = "Business"
    product[intent == "HOMEIMPROVEMENT"] = "HIL"
    product[intent == "DEBTCONSOLIDATION"] = "Refinantare"
    small = np.isin(intent, ["PERSONAL", "MEDICAL"]) & (amount <= 5000)
    product[small & (rng.random(n) < 0.60)] = "Online Cash"
    product[(intent == "PERSONAL") & (amount >= 10000) & (rng.random(n) < 0.40)] = "Auto"
    channel = np.full(n, "filiala", dtype=object)
    channel[product == "Online Cash"] = "online"
    other_online = (product != "Online Cash") & (rng.random(n) < 0.15)
    channel[other_online] = "online"
    partner = np.isin(intent, ["MEDICAL", "EDUCATION", "HOMEIMPROVEMENT"]) & (channel == "filiala") & (rng.random(n) < 0.20)
    channel[partner] = "partener"
    term = np.zeros(n, dtype=int)
    for prod, terms in C.PRODUCT_TERMS.items():
        m = product == prod
        term[m] = rng.choice(terms, m.sum())
    fx_ok = np.isin(product, ["Auto", "HIL", "Business"])
    currency = np.where(fx_ok & (rng.random(n) < 0.15), "EUR", "MDL").astype(object)
    interest_type = np.where(rng.random(n) < 0.85, "fix", "flotant").astype(object)

    # venit confirmat
    emp_a = employment[c]
    conf = np.empty(n)
    for lbl, (a, b) in {"salariat": (8, 1.5), "independent": (3, 2), "pensionar": (20, 1),
                        "fara_loc_de_munca": (2, 3)}.items():
        m = emp_a == lbl
        conf[m] = rng.beta(a, b, m.sum())
    income_conf = np.round(income * conf, -2)

    # birou de credit si istoric intern
    gidx = pd.Categorical(grade, categories=GRADES).codes
    inquiries = rng.poisson(0.6 + 0.8 * (gidx >= 3))
    active_loans = rng.poisson(0.7, n)
    existing_debt = np.round(active_loans * income / 12 * rng.uniform(0.03, 0.08, n), 2)
    cb_def = ka["cb_person_default_on_file"].to_numpy()
    ext_probs = np.where((cb_def == "Y")[:, None], [0.55, 0.25, 0.12, 0.08], [0.85, 0.10, 0.035, 0.015])
    shift = np.clip(u_client[c], -1, 1)[:, None] * np.array([-0.10, 0.04, 0.04, 0.02])
    ext_probs = np.clip(ext_probs + shift, 0.001, None)
    ext_dpd = choice_by_row(rng, ["0", "1-30", "31-60", "60+"], ext_probs / ext_probs.sum(1, keepdims=True))
    repeat = app_order > 0
    int_probs = np.column_stack([
        np.full(n, 0.78), np.full(n, 0.14), np.full(n, 0.05), np.full(n, 0.03)])
    int_probs = np.clip(int_probs + np.clip(u_client[c], -1, 1)[:, None] * np.array([-0.15, 0.07, 0.05, 0.03]), 0.001, None)
    int_dpd = choice_by_row(rng, ["0", "1-30", "31-60", "60+"], int_probs / int_probs.sum(1, keepdims=True))
    int_dpd = np.where(repeat, int_dpd, None)
    restructured = repeat & (rng.random(n) < sigmoid(-3.8 + 1.5 * u_client[c]))
    stage23 = repeat & (rng.random(n) < sigmoid(-3.5 + 1.5 * u_client[c]))
    refusals = rng.poisson(np.where(repeat, 0.30, 0.10))

    # gaj si garant
    p_coll = pd.Series(product).map({"Auto": 0.90, "HIL": 0.45, "Business": 0.50, "Consum": 0.08,
                                     "Refinantare": 0.20, "Online Cash": 0.0}).to_numpy()
    has_coll = rng.random(n) < p_coll
    has_guar = rng.random(n) < np.where(product == "Business", 0.30, np.where(product == "Online Cash", 0.0, 0.12))
    own_contrib = np.where(np.isin(product, ["Auto", "HIL"]), np.round(rng.uniform(0.10, 0.30, n), 2), 0.0)

    payment = np.round(annuity(amount, rate_effective, term), 2)
    dsti = np.round((payment + existing_debt) / np.maximum(income_conf / 12, 1), 4)
    lpi = np.round(amount / income, 2)

    # frauda si indicatori antifrauda
    is_fraud = rng.random(n) < C.FRAUD_BASE_RATE * np.where(channel == "online", C.FRAUD_ONLINE_MULTIPLIER, 1.0)
    weekday = (dates.astype("datetime64[D]").astype(int) + 3) % 7       # 0 = luni, 6 = duminica
    to_sunday = is_fraud & (rng.random(n) < C.FRAUD_SUNDAY_SHIFT_PROB)
    dates = np.where(to_sunday, np.minimum(dates + (6 - weekday).astype("timedelta64[D]"), end), dates)
    weekday = (dates.astype("datetime64[D]").astype(int) + 3) % 7
    refusals = np.where(is_fraud & (rng.random(n) < C.FRAUD_FORCED_REFUSAL_PROB), np.maximum(refusals, 1), refusals)
    flags = {name: np.where(is_fraud, rng.random(n) < pf, rng.random(n) < pn)
             for name, (pn, pf) in C.FRAUD_FLAGS.items()}
    flags["flag_holiday_application"] = weekday == 6
    flags["flag_recent_refusal"] = refusals > 0
    flags["flag_online_application"] = channel == "online"
    fraud_score = np.sum(np.column_stack(list(flags.values())), axis=1)

    # --- 5. probabilitatea reala de neplata
    core = pd.DataFrame({
        "person_age": age, "person_income": income, "person_emp_length": emp, "loan_amnt": amount,
        "loan_int_rate": rate, "loan_percent_income": lpi, "cb_person_cred_hist_length": hist,
        "person_home_ownership": ka["person_home_ownership"].to_numpy(), "loan_intent": intent,
        "loan_grade": grade, "cb_person_default_on_file": cb_def,
    })
    pd_base = model.predict_proba(encode(core, categories))[:, 1]
    t = 2021 + (dates - np.datetime64("2021-01-01")).astype(int) / 365.25
    macro = (C.MACRO_SHOCK_SIZE * np.exp(-((t - C.MACRO_SHOCK_PEAK) ** 2) / (2 * C.MACRO_SHOCK_WIDTH ** 2))
             + C.SEASONALITY_SIZE * np.sin(2 * np.pi * t))
    extra = (
        E["unconfirmed_income"] * np.maximum(0.85 - conf, 0)
        + E["dsti"] * (np.minimum(dsti, 1.5) - 0.30)
        + E["bureau_inquiries_6m"] * np.minimum(inquiries, 6)
        + pd.Series(ext_dpd).map(E["ext_dpd"]).to_numpy()
        + np.where(repeat & (int_dpd == "0"), E["internal_good_history"], 0)
        + np.where(np.isin(int_dpd, ["31-60", "60+"]), E["internal_bad_history"], 0)
        + E["restructured_24m"] * restructured + E["ever_stage23"] * stage23
        + E["dependents_under18"] * dep_u18[c]
        + pd.Series(emp_a).map(E["employment"]).to_numpy()
        + pd.Series(channel).map(E["channel"]).to_numpy()
        + E["collateral"] * has_coll + E["guarantor"] * has_guar
        + E["currency_eur"] * (currency == "EUR") + E["rural"] * (locality[c] == "rural")
        + macro + u_client[c]
    )
    raw = logit(pd_base) + extra
    a0 = calibrate_intercept(raw, C.TARGET_APPLICANT_DEFAULT_RATE * 0.99)
    true_pd = sigmoid(raw + a0)
    true_default = is_fraud | (rng.random(n) < true_pd)

    # --- 6. decizia de creditare
    inc_logit = C.INCUMBENT_SLOPE * (raw + a0) + rng.normal(0, C.INCUMBENT_NOISE_SD, n)
    inc_logit += calibrate_intercept(inc_logit, C.TARGET_APPLICANT_DEFAULT_RATE)
    pd_inc = sigmoid(inc_logit)
    P = C.POLICY
    ko_rules = [
        ("Lista neagra", blacklist[c]),
        ("Varsta la scadenta", age + term / 12 > P["max_age_at_maturity"]),
        ("Suspiciune frauda", fraud_score >= P["fraud_score_ko"]),
        ("Intarziere 30+ zile in 12 luni", np.isin(ext_dpd, ["31-60", "60+"]) | np.isin(int_dpd, ["31-60", "60+"])),
        ("Restructurare sau Stage 2/3", restructured | stage23),
        ("Venit insuficient", income_conf < P["min_confirmed_income"]),
        ("DSTI peste plafon", dsti > P["dsti_cap"]),
    ]
    reason = np.full(n, None, dtype=object)
    for name, mask in ko_rules:
        reason[(reason == None) & mask] = name  # noqa: E711
    ko = reason != None  # noqa: E711
    review = np.where(ko, "Automat", np.where((pd_inc >= P["incumbent_approve_below"]) & (pd_inc <= P["incumbent_refuse_above"]), "Manual", "Automat")).astype(object)
    approved = ~ko & ((pd_inc < P["incumbent_approve_below"])
                      | ((review == "Manual") & (rng.random(n) < P["manual_review_approval_rate"])))
    reason[~ko & ~approved & (pd_inc > P["incumbent_refuse_above"])] = "Scor insuficient"
    reason[~ko & ~approved & (review == "Manual")] = "Refuz comitet"
    disbursed = approved & (rng.random(n) >= P["not_disbursed_rate"])
    decision = np.where(disbursed, "Aprobat si acordat", np.where(approved, "Aprobat neacordat", "Refuzat")).astype(object)

    # --- 7. ordonare dupa data si identificatori
    order = np.lexsort((app_client, dates))
    app_ids = np.empty(n, dtype=object)
    app_ids[order] = [f"A{i:07d}" for i in range(1, n + 1)]

    applications = pd.DataFrame({
        "application_id": app_ids, "client_id": clients["client_id"].to_numpy()[c],
        "application_date": dates, "application_seq": app_order + 1,
        "channel": channel, "product": product, "loan_intent": intent, "loan_grade": grade,
        "loan_amnt": amount, "term_months": term, "currency": currency, "interest_type": interest_type,
        "loan_int_rate": rate, "person_age": age, "person_income": income,
        "income_confirmed": income_conf, "income_confirmed_ratio": np.round(conf, 4),
        "person_emp_length": emp, "person_home_ownership": core["person_home_ownership"].to_numpy(),
        "cb_person_default_on_file": cb_def, "cb_person_cred_hist_length": hist,
        "loan_percent_income": lpi, "bureau_inquiries_6m": inquiries, "bureau_active_loans": active_loans,
        "existing_debt_payment": existing_debt, "ext_max_dpd_12m": ext_dpd,
        "prev_applications_internal": app_order, "prev_max_dpd_internal": int_dpd,
        "restructured_24m": restructured, "ever_stage23": stage23, "refusals_12m": refusals,
        "has_collateral": has_coll, "has_guarantor": has_guar, "own_contribution_pct": own_contrib,
        "monthly_payment": payment, "dsti": dsti,
        **flags, "fraud_score": fraud_score,
        "incumbent_pd": np.round(pd_inc, 6), "review_type": review,
        "decision": decision, "refusal_reason": reason,
    }).iloc[order].reset_index(drop=True)

    ground_truth = pd.DataFrame({
        "application_id": app_ids, "true_pd": np.round(true_pd, 6),
        "true_default_12m": true_default, "is_fraud": is_fraud,
    }).iloc[order].reset_index(drop=True)

    # --- 8. creditele acordate si evolutia lunara
    li = order[disbursed[order]]  # indicii cererilor acordate, in ordinea datei
    loans, collateral, performance, events = simulate_loans(
        rng, li, app_ids, clients["client_id"].to_numpy()[c], dates, amount, rate_effective, term,
        currency, product, payment, has_coll, has_guar, own_contrib, true_default, is_fraud)

    return {"clients": clients, "applications": applications, "ground_truth": ground_truth,
            "loans": loans, "collateral": collateral, "performance": performance, "events": events}


def simulate_loans(rng, li, app_ids, client_ids, dates, amount, rate, term, currency, product, payment,
                   has_coll, has_guar, own_contrib, true_default, is_fraud):
    m = len(li)
    loan_ids = np.array([f"L{i:07d}" for i in range(1, m + 1)], dtype=object)
    last = np.datetime64(C.APP_END)
    disb = np.minimum(dates[li] + rng.integers(0, 8, m).astype("timedelta64[D]"), last)
    amt, rt, tm = amount[li], rate[li], term[li]
    dflt, frd = true_default[li], is_fraud[li]
    H = C.PERFORMANCE_MONTHS

    # traiectorii: s = luna primei rate neplatite, L = durata episodului (luni)
    w = np.array(C.DEFAULT_START_WEIGHTS)
    s_def = rng.choice(np.arange(1, len(w) + 1), m, p=w / w.sum())
    s_def = np.where(frd, 1, np.minimum(s_def, tm))
    default_month = np.where(dflt, s_def + 3, 0)

    cure = ~dflt & (rng.random(m) < C.CURE_EPISODE_PROB)
    lw = np.array(C.CURE_LENGTH_WEIGHTS)
    L = rng.choice(np.arange(1, len(lw) + 1), m, p=lw / lw.sum())
    horizon = np.minimum(tm, H)
    L = np.where(cure, np.minimum(L, np.maximum(horizon - 1, 1)), 0)
    # creditele lungi pot fi inca in intarziere la luna 12 (episod neincheiat in fereastra);
    # cele scurte isi incheie episodul inainte de scadenta
    n_starts = np.where(tm > H, H - L + 1, horizon - L)
    cure &= n_starts >= 1
    L = np.where(cure, L, 0)
    s_cure = np.where(cure, 1 + (rng.random(m) * np.maximum(n_starts, 1)).astype(int), 0)
    d0 = rng.integers(5, 30, m)

    early = ~dflt & (rng.random(m) < C.EARLY_REPAYMENT_PROB) & (horizon >= 3)
    early_from = np.where(cure, s_cure + L, 2)
    e_month = np.where(early, early_from + (rng.random(m) * np.maximum(horizon - early_from, 1)).astype(int), 0)
    early &= (e_month >= 2) & (e_month < horizon)
    e_month = np.where(early, e_month, 0)

    # luna de inchidere (inclusiv) pentru creditele fara neplata
    close_month = np.where(dflt, H, np.where(early, e_month, np.where(tm <= H, tm, H)))
    n_rows = close_month
    rep = np.repeat(np.arange(m), n_rows)
    mob = np.concatenate([np.arange(1, r + 1) for r in n_rows]) if m else np.array([], int)

    s_d, s_c, Lr, d0r = s_def[rep], s_cure[rep], L[rep], d0[rep]
    dpd = np.zeros(len(rep), dtype=int)
    dm = dflt[rep] & (mob >= s_d)
    dpd[dm] = (mob[dm] - s_d[dm]) * 30 + d0r[dm]
    cm = cure[rep] & (mob >= s_c) & (mob < s_c + Lr)
    dpd[cm] = (mob[cm] - s_c[cm]) * 30 + d0r[cm]
    missed = np.ceil(dpd / 30).astype(int)
    paid = mob - missed
    bal = np.round(remaining_balance(amt[rep], rt[rep], tm[rep], paid), 2)
    early_r, tm_r = early[rep], tm[rep]
    closed_early = early_r & (mob == e_month[rep])
    matured = ~dflt[rep] & (mob >= tm_r)
    bal = np.where(closed_early | matured, 0.0, bal)
    status = np.where(dpd > 90, "Default", np.where(dpd > 0, "Intarziat", "Activ")).astype(object)
    status[matured] = "Rambursat"
    status[closed_early] = "Inchis anticipat"
    bucket = pd.cut(dpd, [-1, 0, 30, 60, 90, 10 ** 6], labels=["0", "1-30", "31-60", "61-90", "91+"]).astype(str)
    ub = C.BNM_DPD_UPPER
    bnm = np.select([dpd <= ub[0], dpd <= ub[1], dpd <= ub[2], dpd <= ub[3]], [1, 2, 3, 4], 5)
    stage = np.select([dpd <= 30, dpd <= 90], [1, 2], 3)

    performance = pd.DataFrame({
        "loan_id": loan_ids[rep], "mob": mob, "snapshot_date": month_end(disb[rep], mob),
        "balance": bal, "dpd": dpd, "dpd_bucket": bucket, "par30": dpd > 30, "par90": dpd > 90,
        "bnm_category": bnm, "ifrs_stage": stage, "status": status,
    })

    # gajuri: gaj real (daca exista) + fidejusiune (daca exista garant)
    prod = product[li]
    hc, hg = has_coll[li], has_guar[li]
    code = np.full(m, None, dtype=object)
    code[prod == "Auto"] = "I"
    hil = prod == "HIL"
    code[hil] = np.where(rng.random(hil.sum()) < 0.8, "E", "G")
    bus = prod == "Business"
    code[bus] = rng.choice(np.array(["F", "J", "E", "G"], dtype=object), bus.sum(), p=[0.35, 0.35, 0.2, 0.1])
    con = prod == "Consum"
    code[con] = rng.choice(np.array(["H", "K"], dtype=object), con.sum(), p=[0.85, 0.15])
    ref = prod == "Refinantare"
    code[ref] = rng.choice(np.array(["E", "I", "K"], dtype=object), ref.sum(), p=[0.6, 0.3, 0.1])
    ltv_target = np.where(code == "I", rng.uniform(0.5, 0.95, m), rng.uniform(0.3, 0.8, m))
    real_val = np.round(amt / ltv_target, -2)
    guar_val = np.round(amt * rng.uniform(0.3, 0.8, m), -2)
    rows = []
    for mask, codes, vals in [(hc, code, real_val), (hg, np.full(m, "O", dtype=object), guar_val)]:
        idx = np.flatnonzero(mask)
        rows.append(pd.DataFrame({"loan_id": loan_ids[idx], "collateral_type": codes[idx], "market_value": vals[idx]}))
    collateral = pd.concat(rows, ignore_index=True)
    collateral["collateral_label"] = collateral["collateral_type"].map(C.COLLATERAL_LABELS)
    collateral["is_main"] = False
    collateral["_real"] = collateral["collateral_type"] != "O"
    main_idx = collateral.sort_values(["loan_id", "_real", "market_value"], ascending=[True, False, False]) \
        .drop_duplicates("loan_id").index
    collateral.loc[main_idx, "is_main"] = True
    collateral = collateral.drop(columns="_real").sort_values(["loan_id", "is_main"], ascending=[True, False])
    collateral.insert(0, "collateral_id", [f"G{i:07d}" for i in range(1, len(collateral) + 1)])
    collateral = collateral.reset_index(drop=True)

    main_code = np.where(hc, code, np.where(hg, "O", None))
    ltv = np.where(hc, np.round(amt / real_val, 4), np.nan)

    # pierderea efectiva in caz de neplata (LGD)
    lgd_mean = np.select([hc & np.isin(code, ["E", "F", "G"]), hc & (code == "I"), hc, hg],
                         [0.30, 0.40, 0.55, 0.60], 0.75)
    conc = 8.0
    lgd = np.where(dflt, np.round(rng.beta(lgd_mean * conc, (1 - lgd_mean) * conc), 4), np.nan)

    end_status = np.where(dflt, "Default", np.where(early, "Inchis anticipat", np.where(tm <= H, "Rambursat", "Activ")))
    loans = pd.DataFrame({
        "loan_id": loan_ids, "application_id": app_ids[li], "client_id": client_ids[li],
        "disbursement_date": disb, "maturity_date": month_end(disb, tm), "product": prod,
        "loan_amnt": amt, "term_months": tm, "interest_rate": rt, "currency": currency[li],
        "monthly_payment": payment[li], "own_contribution_pct": own_contrib[li],
        "has_collateral": hc, "has_guarantor": hg, "main_collateral_type": main_code, "ltv": ltv,
        "default_12m": dflt, "default_month": np.where(dflt, default_month, np.nan),
        "lgd_realized": lgd, "status_end_window": end_status,
    })

    # evenimente
    ev = []
    idx = np.flatnonzero(early)
    ev.append(pd.DataFrame({"loan_id": loan_ids[idx], "event_type": "rambursare_anticipata",
                            "event_date": month_end(disb[idx], e_month[idx])}))
    restr = cure & (L >= 2) & (s_cure + L - 1 < H) & (rng.random(m) < C.RESTRUCTURING_PROB)
    idx = np.flatnonzero(restr)
    ev.append(pd.DataFrame({"loan_id": loan_ids[idx], "event_type": "restructurare",
                            "event_date": month_end(disb[idx], s_cure[idx] + L[idx] - 1)}))
    court = dflt & (default_month + 1 <= H) & (rng.random(m) < C.COURT_CLAIM_PROB)
    idx = np.flatnonzero(court)
    ev.append(pd.DataFrame({"loan_id": loan_ids[idx], "event_type": "actiune_in_instanta",
                            "event_date": month_end(disb[idx], default_month[idx] + 1)}))
    events = pd.concat(ev, ignore_index=True).sort_values(["event_date", "loan_id"]).reset_index(drop=True)
    events.insert(0, "event_id", [f"E{i:07d}" for i in range(1, len(events) + 1)])
    return loans, collateral, performance, events


def dictionary_path(version: str) -> Path:
    """Dictionarul versiunii oficiale sta in docs/; cel al rularilor de proba, langa datele de proba."""
    if version.startswith("_"):
        return ROOT / "data" / "synthetic" / version / "DICTIONAR_DATE.md"
    return ROOT / "docs" / f"DICTIONAR_DATE_{version}.md"


def model_dataset(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    cl = t["clients"][["client_id", "gender", "marital_status", "dependents_under18", "dependents_over18",
                       "region", "locality_type", "is_resident", "employment_type"]]
    ln = t["loans"][["application_id", "loan_id", "default_12m"]].rename(columns={"default_12m": "target_default_12m"})
    gt = t["ground_truth"].rename(columns={"true_pd": "gt_true_pd", "true_default_12m": "gt_true_default_12m",
                                           "is_fraud": "gt_is_fraud"})
    df = t["applications"].merge(cl, on="client_id", how="left").merge(ln, on="application_id", how="left") \
        .merge(gt, on="application_id", how="left")
    df["is_disbursed"] = df["loan_id"].notna()
    df["target_default_12m"] = df["target_default_12m"].astype("boolean")
    return df


def main() -> None:
    t0 = time.time()
    rng = np.random.default_rng(C.SEED)
    kag = clean(load_raw())
    model, categories = fit_base_model(kag)
    tables = build(rng, kag, model, categories)
    tables["model_dataset"] = model_dataset(tables)

    for name, df in tables.items():
        expected = [col for col, _t, _d in SCHEMA[name]]
        if list(df.columns) != expected:
            raise ValueError(f"{name}: coloanele nu corespund schemei.\n  lipsa: {set(expected) - set(df.columns)}"
                             f"\n  in plus: {set(df.columns) - set(expected)}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)
    manifest = {
        "version": C.VERSION, "seed": C.SEED,
        "source": "Kaggle laotse/credit-risk-dataset (oglinda OpenML 43454, CC0)",
        "source_sha256": hashlib.sha256(RAW_ARFF.read_bytes()).hexdigest(),
        "kaggle_rows_after_cleaning": len(kag),
        "rows": {k: len(v) for k, v in tables.items()},
        "seconds": round(time.time() - t0, 1),
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_dictionary(dictionary_path(C.VERSION))
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

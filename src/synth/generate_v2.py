"""Generatorul setului sintetic v2: dosare partiale la decizie, gaj detaliat si baza de date extinsa.

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe src\\synth\\generate_v2.py
Proba rapida: $env:SYNTH_N="50000"; scrie in data/synthetic/_test_v2.

Logica este descrisa in docs/PLAN_DATE_V2.md. Generatorul v1 (generate.py) si datele v1 nu se modifica.
Partea comuna cu v1 (clientii, atributele cererii, frauda, traiectoriile de intarziere) urmeaza aceleasi
reguli; diferentele sunt marcate cu "v2".
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

from load_kaggle import RAW_ARFF, clean, load_raw  # noqa: E402
from synth import config_v2 as C  # noqa: E402
from synth.generate import (GRADES, annuity, calibrate_intercept, choice_by_row, encode,  # noqa: E402
                            fit_base_model, logit, month_end, remaining_balance, sigmoid)
from synth.schema_v2 import SCHEMA, write_dictionary  # noqa: E402

ROOT = SRC.parent
OUT_DIR = ROOT / "data" / "synthetic" / C.VERSION
D = np.timedelta64(1, "D")


def days(x) -> np.ndarray:
    return np.asarray(x).astype(int).astype("timedelta64[D]")


def pick(rng, table: dict, keys: np.ndarray) -> np.ndarray:
    """Alege pentru fiecare cheie o valoare dupa distributia table[cheie] = (valori, probabilitati)."""
    out = np.empty(len(keys), dtype=object)
    for k, (vals, p) in table.items():
        m = keys == k
        out[m] = rng.choice(np.array(vals, dtype=object), m.sum(), p=p)
    return out


def ids(prefix: str, n: int, width: int = 7) -> np.ndarray:
    return np.array([f"{prefix}{i:0{width}d}" for i in range(1, n + 1)], dtype=object)


# ----------------------------------------------------------------------------- dimensiuni
def build_dimensions(rng):
    rows = [("F00", "Canal online", "Chisinau", "urban")]
    i = 1
    for region, k in C.BRANCHES_PER_REGION.items():
        urban_k = max(1, round(k * C.URBAN_SHARE[region]))
        for j in range(k):
            rows.append((f"F{i:02d}", f"Filiala {region} {j + 1}", region, "urban" if j < urban_k else "rural"))
            i += 1
    branches = pd.DataFrame(rows, columns=["branch_id", "branch_name", "region", "locality_type"])

    emp = []
    for b in branches["branch_id"]:
        n_off = C.ONLINE_OFFICERS if b == "F00" else C.OFFICERS_PER_BRANCH
        emp += [("ofiter_credit", b)] * n_off + [("analist_risc", b)] * C.ANALYSTS_PER_BRANCH
    emp += [("membru_comitet", None)] * C.COMMITTEE_MEMBERS + [("evaluator", None)] * C.APPRAISERS
    employees = pd.DataFrame(emp, columns=["role", "branch_id"])
    employees.insert(0, "employee_id", ids("U", len(employees), 4))
    hire0 = np.datetime64("2012-01-01")
    employees["hire_date"] = hire0 + days(rng.integers(0, 365 * 9, len(employees)))
    employees = employees[["employee_id", "role", "branch_id", "hire_date"]]

    products = pd.DataFrame([{
        "product": p, "min_amount": float(v["min"]), "max_amount": float(v["max"]),
        "terms_months": ",".join(map(str, C.PRODUCT_TERMS[p])), "collateral_required": v["collateral_required"],
        "max_ltv": C.MAX_LTV[p], "fee_pct": v["fee_pct"]} for p, v in C.PRODUCT_INFO.items()])
    return products, branches, employees


# ----------------------------------------------------------------------------- traiectorii si istoric intern (v2)
# Fiecare cerere primeste de la inceput traiectoria pe care ar avea-o creditul daca s-ar acorda. Astfel istoricul
# intern al unei cereri ulterioare se poate calcula exact din creditele anterioare, inainte de simularea tabelelor.
TRAJ_DTYPES = {"s_def": int, "default_month": int, "cure": bool, "L": int, "s_cure": int, "d0": int,
               "early": bool, "e_month": int, "close_month": int, "restr": bool}
INTERNAL_DTYPES = {"internal_loans_count": int, "internal_active_loans": int, "internal_balance": float,
                   "internal_monthly_payment": float, "internal_ontime_share": float, "months_since_last_loan": float,
                   "internal_ever_default": bool, "restructured_24m": bool, "ever_stage23": bool}


def trajectory_draws(rng, n: int) -> dict[str, np.ndarray]:
    """Extragerile aleatoare ale traiectoriilor, facute o data pentru toate cererile."""
    w, lw = np.array(C.DEFAULT_START_WEIGHTS), np.array(C.CURE_LENGTH_WEIGHTS)
    return {"s_def": rng.choice(np.arange(1, len(w) + 1), n, p=w / w.sum()), "u_cure": rng.random(n),
            "L": rng.choice(np.arange(1, len(lw) + 1), n, p=lw / lw.sum()), "u_scure": rng.random(n),
            "d0": rng.integers(5, 30, n), "u_early": rng.random(n), "u_emonth": rng.random(n), "u_restr": rng.random(n)}


def trajectory(T: dict, idx: np.ndarray, dflt: np.ndarray, frd: np.ndarray, tm: np.ndarray) -> dict[str, np.ndarray]:
    """Traiectoria lunara a creditului (regulile din v1): luna primei rate neplatite, episodul de intarziere
    recuperata, rambursarea anticipata si restructurarea."""
    H = C.PERFORMANCE_MONTHS
    s_def = np.where(frd, 1, np.minimum(T["s_def"][idx], tm))
    default_month = np.where(dflt, s_def + 3, 0)
    cure = ~dflt & (T["u_cure"][idx] < C.CURE_EPISODE_PROB)
    horizon = np.minimum(tm, H)
    L = np.where(cure, np.minimum(T["L"][idx], np.maximum(horizon - 1, 1)), 0)
    n_starts = np.where(tm > H, H - L + 1, horizon - L)
    cure &= n_starts >= 1
    L = np.where(cure, L, 0)
    s_cure = np.where(cure, 1 + (T["u_scure"][idx] * np.maximum(n_starts, 1)).astype(int), 0)
    early = ~dflt & (T["u_early"][idx] < C.EARLY_REPAYMENT_PROB) & (horizon >= 3)
    early_from = np.where(cure, s_cure + L, 2)
    e_month = np.where(early, early_from + (T["u_emonth"][idx] * np.maximum(horizon - early_from, 1)).astype(int), 0)
    early &= (e_month >= 2) & (e_month < horizon)
    e_month = np.where(early, e_month, 0)
    close_month = np.where(dflt, H, np.where(early, e_month, np.where(tm <= H, tm, H)))
    restr = cure & (L >= 2) & (s_cure + L - 1 < H) & (T["u_restr"][idx] < C.RESTRUCTURING_PROB)
    return {"s_def": s_def, "default_month": default_month, "cure": cure, "L": L, "s_cure": s_cure,
            "d0": T["d0"][idx], "early": early, "e_month": e_month, "close_month": close_month, "restr": restr}


def internal_history(i: np.ndarray, j: int, S: dict, W: dict, T: dict, keep_pairs: bool) -> dict[str, np.ndarray]:
    """Istoricul intern al cererilor i (a j-a cerere a fiecarui client), la data cererii.

    Se folosesc doar creditele din cererile anterioare ale aceluiasi client, acordate inainte de data cererii,
    si doar lunile incheiate inainte de aceasta data (instantaneul de sfarsit de luna < data cererii).
    Dupa luna 12 un credit fara neplata se considera platit la zi; un credit in neplata ramane in neplata.
    """
    k = len(i)
    d_i = S["dates"][i]
    h = {"internal_loans_count": np.zeros(k, int), "internal_active_loans": np.zeros(k, int),
         "internal_balance": np.zeros(k), "internal_monthly_payment": np.zeros(k),
         "internal_ever_default": np.zeros(k, bool), "restructured_24m": np.zeros(k, bool),
         "ever_stage23": np.zeros(k, bool), "refusals_internal": np.zeros(k, int)}
    max12, late_m, obs_m = np.full(k, -1), np.zeros(k), np.zeros(k)
    last = d_i.copy()
    tr = W["tr"]
    for d in range(1, j + 1):
        e_all = i - d                      # cererile unui client sunt consecutive, deci i-d este cererea anterioara
        decided = W["decision_date"][e_all]
        h["refusals_internal"] += (~W["approved"][e_all]) & (decided < d_i) & (decided >= d_i - 365 * D)
        p = np.flatnonzero(W["disbursed"][e_all] & (W["disb_date"][e_all] < d_i))
        if not len(p):
            continue
        e, di = e_all[p], d_i[p]
        disb = W["disb_date"][e]
        m_o = np.maximum((di.astype("datetime64[M]") - disb.astype("datetime64[M]")).astype(int) - 1, 0)
        tm, dflt = S["term"][e], W["true_default"][e]
        s_def, s_cure, L, d0 = tr["s_def"][e], tr["s_cure"][e], tr["L"][e], tr["d0"][e]
        cure, early, e_month = tr["cure"][e], tr["early"][e], tr["e_month"][e]
        closed_early = early & (m_o >= e_month)
        matured = ~dflt & ~closed_early & (m_o >= tm)
        active = ~(closed_early | matured)
        m_eff = np.where(dflt, m_o, np.where(closed_early, e_month, np.minimum(m_o, tm)))
        in_cure_now = cure & active & (m_o >= s_cure) & (m_o < s_cure + L)
        dpd_cur = np.where(dflt & (m_o >= s_def), (m_o - s_def) * 30 + d0,
                           np.where(in_cure_now, (m_o - s_cure) * 30 + d0, 0))
        paid = m_o - np.ceil(dpd_cur / 30).astype(int)   # aceeasi formula ca in performance (remaining_balance limiteaza la termen)
        bal = np.where(active, remaining_balance(S["amount"][e], S["rate"][e], tm, paid), 0.0)
        pay = np.where(active, S["payment"][e], 0.0)
        lo = np.maximum(m_o - 11, 1)
        def_hit = dflt & (m_eff >= s_def)
        up = np.minimum(m_eff, s_cure + L - 1)
        cure_hit = cure & (up >= s_cure)
        ever = np.maximum(np.where(def_hit, (m_eff - s_def) * 30 + d0, 0), np.where(cure_hit, (up - s_cure) * 30 + d0, 0))
        m12 = np.maximum(np.where(def_hit & (m_eff >= lo), (m_eff - s_def) * 30 + d0, 0),
                         np.where(cure & (up >= np.maximum(s_cure, lo)), (up - s_cure) * 30 + d0, 0))
        late = np.where(def_hit, m_eff - s_def + 1, 0) + np.where(cure_hit, up - s_cure + 1, 0)
        r_date = month_end(disb, np.maximum(s_cure + L - 1, 0))
        restr24 = tr["restr"][e] & (r_date < di) & (r_date >= di - 730 * D)

        h["internal_loans_count"][p] += 1
        h["internal_active_loans"][p] += active
        h["internal_balance"][p] += bal
        h["internal_monthly_payment"][p] += pay
        h["internal_ever_default"][p] |= dflt & (m_o >= tr["default_month"][e])
        h["restructured_24m"][p] |= restr24
        h["ever_stage23"][p] |= ever > 30
        max12[p] = np.maximum(max12[p], m12)
        late_m[p] += late
        obs_m[p] += m_eff
        first = h["internal_loans_count"][p] == 1
        last[p] = np.where(first | (disb > last[p]), disb, last[p])
        if keep_pairs:
            status = np.select([closed_early, matured, dpd_cur > 90, dpd_cur > 0],
                               ["inchis_anticipat", "rambursat", "default", "intarziat"], "activ")
            W["pairs"].append({"i": i[p], "e": e, "snapshot": di, "mob": m_o, "status": status, "balance": bal,
                               "payment": pay, "dpd_cur": dpd_cur, "m12": m12, "ever": ever,
                               "ontime": np.where(m_eff > 0, 1 - late / np.maximum(m_eff, 1), np.nan)})
    has = h["internal_loans_count"] > 0
    bucket = np.select([max12 <= 0, max12 <= 30, max12 <= 60], ["0", "1-30", "31-60"], "60+").astype(object)
    h["prev_max_dpd_internal"] = np.where(has, bucket, None)
    h["client_relationship"] = np.where(~has, "nou", np.where(h["internal_active_loans"] > 0, "activ", "revenit")).astype(object)
    h["internal_ontime_share"] = np.where(obs_m > 0, 1 - late_m / np.maximum(obs_m, 1), np.nan)
    h["months_since_last_loan"] = np.where(
        has, (d_i.astype("datetime64[M]") - last.astype("datetime64[M]")).astype(int).astype(float), np.nan)
    return h


def exposure_table(pairs: list[dict], app_ids: np.ndarray, order: np.ndarray, loans: pd.DataFrame) -> pd.DataFrame:
    """Expunerea interna la data cererii: un rand = (cerere, credit anterior al aceluiasi client)."""
    cols = ["application_id", "loan_id", "snapshot_date", "months_on_book", "status_at_application", "balance",
            "monthly_payment", "dpd_current", "max_dpd_12m", "max_dpd_ever", "ontime_share"]
    if not pairs:
        return pd.DataFrame(columns=cols)
    a = {k: np.concatenate([p[k] for p in pairs]) for k in pairs[0]}
    loan_of = pd.Series(loans["loan_id"].to_numpy(), index=loans["application_id"].to_numpy())
    rank = order.argsort()
    df = pd.DataFrame({
        "application_id": app_ids[a["i"]], "loan_id": loan_of.reindex(app_ids[a["e"]]).to_numpy(),
        "snapshot_date": a["snapshot"], "months_on_book": a["mob"], "status_at_application": a["status"],
        "balance": np.round(a["balance"], 2), "monthly_payment": np.round(a["payment"], 2),
        "dpd_current": a["dpd_cur"], "max_dpd_12m": a["m12"], "max_dpd_ever": a["ever"],
        "ontime_share": np.round(a["ontime"], 4), "_k": rank[a["i"]], "_l": rank[a["e"]]})
    return df.sort_values(["_k", "_l"]).drop(columns=["_k", "_l"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- generare
def build(rng, kag, model, categories, products, branches, employees) -> dict[str, pd.DataFrame]:
    n = C.N_APPLICATIONS
    E = C.EFFECTS

    # --- 1. clienti si numarul de cereri per client (ca in v1)
    lam = C.REPEAT_POISSON_LAMBDA
    k = 1 + np.minimum(rng.poisson(lam, int(n / (1 + lam) * 1.1)), C.MAX_APPS_PER_CLIENT - 1)
    cs = np.cumsum(k)
    n_c = int(np.searchsorted(cs, n) + 1)
    k = k[:n_c].copy()
    k[-1] -= cs[n_c - 1] - n
    first_idx = np.r_[0, np.cumsum(k)[:-1]]
    app_client = np.repeat(np.arange(n_c), k)

    start, end = np.datetime64(C.APP_START), np.datetime64(C.APP_END)
    all_days = np.arange(start, end + D, dtype="datetime64[D]")
    years = (all_days - start).astype(int) / 365.25
    w = (1 + C.VOLUME_GROWTH_PER_YEAR) ** years
    dates = rng.choice(all_days, size=n, p=w / w.sum())
    dates = dates[np.lexsort((dates, app_client))]
    app_order = np.arange(n) - first_idx[app_client]
    yrs_since_first = (dates - dates[first_idx][app_client]).astype(int) / 365.25

    seed = rng.integers(0, len(kag), n_c)
    kg = kag.iloc[seed].reset_index(drop=True)
    age0 = np.clip(kg["person_age"].to_numpy() + rng.integers(-C.AGE_JITTER, C.AGE_JITTER + 1, n_c), 20, 80)
    income0 = np.maximum(np.round(kg["person_income"].to_numpy() * rng.lognormal(0, C.INCOME_LOG_SD, n_c), -2), 4000)
    emp0 = kg["person_emp_length"].to_numpy() + rng.integers(-1, 2, n_c)
    emp0 = np.where(np.isnan(emp0), np.nan, np.clip(emp0, 0, age0 - 16))
    hist0 = np.clip(kg["cb_person_cred_hist_length"].to_numpy() + rng.integers(-1, 2, n_c), 2, np.maximum(age0 - 17, 2))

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

    # v2: filiala de baza in regiunea clientului
    phys = branches[branches["branch_id"] != "F00"]
    home_branch = np.empty(n_c, dtype=object)
    for r in C.REGIONS:
        m = region == r
        home_branch[m] = rng.choice(phys.loc[phys["region"] == r, "branch_id"].to_numpy(), m.sum())

    first_dates = dates[first_idx]
    birth_date = first_dates - (age0 * 365.25 + rng.integers(0, 365, n_c)).astype("timedelta64[D]")
    clients = pd.DataFrame({
        "client_id": ids("C", n_c), "gender": gender, "birth_date": birth_date, "marital_status": marital,
        "dependents_under18": dep_u18, "dependents_over18": dep_o18, "region": region, "locality_type": locality,
        "is_resident": resident, "debtor_type": np.where(resident, 21, 22), "employment_type": employment,
        "is_blacklisted": blacklist, "first_application_date": first_dates, "home_branch_id": home_branch,
    })

    # --- 2. atributele cererii (ca in v1)
    c = app_client
    ka = kag.iloc[seed[c]].reset_index(drop=True)
    age = (age0[c] + np.floor(yrs_since_first)).astype(int)
    income = np.round(income0[c] * 1.03 ** yrs_since_first, -2)
    emp = emp0[c] + np.floor(yrs_since_first)
    hist = (hist0[c] + np.floor(yrs_since_first)).astype(float)
    intent = ka["loan_intent"].to_numpy().astype(object)
    resample = (app_order > 0) & (rng.random(n) < 0.30)
    intent[resample] = rng.choice(kag["loan_intent"].to_numpy(), resample.sum())
    grade = ka["loan_grade"].to_numpy().astype(object)
    amount = np.clip(np.round(ka["loan_amnt"].to_numpy() * rng.lognormal(0, C.AMOUNT_LOG_SD, n) / 25) * 25,
                     C.AMOUNT_MIN, C.AMOUNT_MAX)
    g_rng = kag.groupby("loan_grade")["loan_int_rate"].agg(["min", "max", "median"])
    gmin, gmax, gmed = (g_rng[k].reindex(grade).to_numpy() for k in ("min", "max", "median"))
    rate = np.round(np.clip(ka["loan_int_rate"].to_numpy() + rng.normal(0, C.RATE_SD, n), gmin, gmax), 2)
    rate_effective = np.where(np.isnan(rate), gmed, rate)

    product = np.full(n, "Consum", dtype=object)
    product[intent == "VENTURE"] = "Business"
    product[intent == "HOMEIMPROVEMENT"] = "HIL"
    product[intent == "DEBTCONSOLIDATION"] = "Refinantare"
    small = np.isin(intent, ["PERSONAL", "MEDICAL"]) & (amount <= 5000)
    product[small & (rng.random(n) < 0.60)] = "Online Cash"
    product[(intent == "PERSONAL") & (amount >= 10000) & (rng.random(n) < 0.40)] = "Auto"
    channel = np.full(n, "filiala", dtype=object)
    channel[product == "Online Cash"] = "online"
    channel[(product != "Online Cash") & (rng.random(n) < 0.15)] = "online"
    partner = np.isin(intent, ["MEDICAL", "EDUCATION", "HOMEIMPROVEMENT"]) & (channel == "filiala") & (rng.random(n) < 0.20)
    channel[partner] = "partener"
    term = np.zeros(n, dtype=int)
    for prod, terms in C.PRODUCT_TERMS.items():
        m = product == prod
        term[m] = rng.choice(terms, m.sum())
    currency = np.where(np.isin(product, ["Auto", "HIL", "Business"]) & (rng.random(n) < 0.15), "EUR", "MDL").astype(object)
    interest_type = np.where(rng.random(n) < 0.85, "fix", "flotant").astype(object)

    # v2: filiala si ofiterul cererii
    branch_id = np.where(channel == "online", "F00", home_branch[c]).astype(object)
    officers = employees[employees["role"] == "ofiter_credit"]
    off_by_branch = officers.groupby("branch_id")["employee_id"].apply(lambda s: s.to_numpy())
    officer_id = np.empty(n, dtype=object)
    for b, arr in off_by_branch.items():
        m = branch_id == b
        officer_id[m] = rng.choice(arr, m.sum())

    # venitul: partea confirmabila (ca in v1) si, v2, sursele de venit
    emp_a = employment[c]
    conf = np.empty(n)
    for lbl, (a, b) in {"salariat": (8, 1.5), "independent": (3, 2), "pensionar": (20, 1),
                        "fara_loc_de_munca": (2, 3)}.items():
        m = emp_a == lbl
        conf[m] = rng.beta(a, b, m.sum())
    income_conf = np.round(income * conf, -2)
    main_source = pick(rng, C.MAIN_SOURCE, emp_a)
    has_second = rng.random(n) < C.SECONDARY_SOURCE_PROB
    second_source = rng.choice(np.array(C.SECONDARY_SOURCES[0], dtype=object), n, p=C.SECONDARY_SOURCES[1])
    second_source = np.where(second_source == main_source, "alte", second_source)
    main_share = np.where(has_second, rng.uniform(0.65, 0.95, n), 1.0)
    unverified = rng.random(n) < sigmoid(
        pd.Series(emp_a).map(C.UNVERIFIED_LOGIT).to_numpy() + C.UNVERIFIED_ONLINE * (channel == "online")
        + C.UNVERIFIED_ONLINE_CASH * (product == "Online Cash") + C.UNVERIFIED_ADVERSE * np.maximum(0.85 - conf, 0))
    verified = ~unverified
    conf_method = pick(rng, C.CONFIRMATION_METHODS, emp_a)

    # birou de credit (ca in v1) si, v2, raportul lipsa
    gidx = pd.Categorical(grade, categories=GRADES).codes
    inquiries = rng.poisson(0.6 + 0.8 * (gidx >= 3)).astype(float)
    active_loans = rng.poisson(0.7, n).astype(float)
    # ratele la alti creditori; ratele creditelor active la noi se adauga mai jos, din istoricul intern real
    ext_debt = np.round(active_loans * income / 12 * rng.uniform(0.03, 0.08, n), 2)
    cb_def = ka["cb_person_default_on_file"].to_numpy().astype(object)
    ext_probs = np.where((cb_def == "Y")[:, None], [0.55, 0.25, 0.12, 0.08], [0.85, 0.10, 0.035, 0.015])
    shift = np.clip(u_client[c], -1, 1)[:, None] * np.array([-0.10, 0.04, 0.04, 0.02])
    ext_probs = np.clip(ext_probs + shift, 0.001, None)
    ext_dpd = choice_by_row(rng, ["0", "1-30", "31-60", "60+"], ext_probs / ext_probs.sum(1, keepdims=True))
    bureau_ok = rng.random(n) >= np.where(age < 23, C.BUREAU_UNAVAILABLE_YOUNG, C.BUREAU_UNAVAILABLE)
    # v2: istoricul intern (intarzieri, restructurari, Stage 2/3, refuzuri, sold la noi) nu se mai extrage aleator;
    # se calculeaza din creditele reale ale clientului, val cu val (vezi run_waves si internal_history)

    # gaj si garant (proportiile din v1) si, v2, tipul, valorile si evaluarea gajului
    p_coll = pd.Series(product).map({"Auto": 0.90, "HIL": 0.45, "Business": 0.50, "Consum": 0.08,
                                     "Refinantare": 0.20, "Online Cash": 0.0}).to_numpy()
    has_coll = rng.random(n) < p_coll
    has_guar = rng.random(n) < np.where(product == "Business", 0.30, np.where(product == "Online Cash", 0.0, 0.12))
    own_contrib = np.where(np.isin(product, ["Auto", "HIL"]), np.round(rng.uniform(0.10, 0.30, n), 2), 0.0)
    code = np.full(n, "fara", dtype=object)
    code[product == "Auto"] = "I"
    hil = product == "HIL"
    code[hil] = np.where(rng.random(hil.sum()) < 0.8, "E", "G")
    bus = product == "Business"
    code[bus] = rng.choice(np.array(["F", "J", "E", "G"], dtype=object), bus.sum(), p=[0.35, 0.35, 0.2, 0.1])
    con = product == "Consum"
    code[con] = rng.choice(np.array(["H", "K"], dtype=object), con.sum(), p=[0.85, 0.15])
    ref = product == "Refinantare"
    code[ref] = rng.choice(np.array(["E", "I", "K"], dtype=object), ref.sum(), p=[0.6, 0.3, 0.1])
    code = np.where(has_coll, code, "fara").astype(object)
    ltv_true = np.where(code == "I", rng.uniform(0.5, 0.95, n), rng.uniform(0.3, 0.8, n))
    true_val = np.round(amount / ltv_true, -2)
    declared_val = np.round(true_val * rng.lognormal(*C.COLLATERAL_DECLARED_BIAS, n), -2)
    appraised_val = np.round(true_val * rng.lognormal(0, C.COLLATERAL_APPRAISAL_SD, n), -2)
    appraised_now = has_coll & (rng.random(n) < pd.Series(product).map(C.APPRAISED_AT_DECISION).fillna(0).to_numpy())
    haircut = pd.Series(code).map(C.HAIRCUT).to_numpy(dtype=float)
    guar_income = np.where(has_guar, np.maximum(np.round(income * rng.lognormal(-0.2, 0.4, n), -2), 4000), np.nan)

    payment = np.round(annuity(amount, rate_effective, term), 2)
    income_basis = np.where(verified, income_conf, income)
    lpi = np.round(amount / income, 2)

    # frauda si indicatori antifrauda (ca in v1); refuzul recent si scorul de frauda se calculeaza in valuri
    is_fraud = rng.random(n) < C.FRAUD_BASE_RATE * np.where(channel == "online", C.FRAUD_ONLINE_MULTIPLIER, 1.0)
    weekday = (dates.astype("datetime64[D]").astype(int) + 3) % 7
    to_sunday = is_fraud & (rng.random(n) < C.FRAUD_SUNDAY_SHIFT_PROB)
    dates = np.where(to_sunday, np.minimum(dates + (6 - weekday).astype("timedelta64[D]"), end), dates)
    weekday = (dates.astype("datetime64[D]").astype(int) + 3) % 7
    flags = {name: np.where(is_fraud, rng.random(n) < pf, rng.random(n) < pn) for name, (pn, pf) in C.FRAUD_FLAGS.items()}
    flags["flag_holiday_application"] = weekday == 6
    flags["flag_recent_refusal"] = np.zeros(n, dtype=bool)
    flags["flag_online_application"] = channel == "online"

    # --- 3. partea riscului real care nu depinde de istoricul intern
    core = pd.DataFrame({
        "person_age": age, "person_income": income, "person_emp_length": emp, "loan_amnt": amount,
        "loan_int_rate": rate, "loan_percent_income": lpi, "cb_person_cred_hist_length": hist,
        "person_home_ownership": ka["person_home_ownership"].to_numpy(), "loan_intent": intent,
        "loan_grade": grade, "cb_person_default_on_file": cb_def,
    })
    base_logit = logit(model.predict_proba(encode(core, categories))[:, 1])
    t = 2021 + (dates - np.datetime64("2021-01-01")).astype(int) / 365.25
    macro = (C.MACRO_SHOCK_SIZE * np.exp(-((t - C.MACRO_SHOCK_PEAK) ** 2) / (2 * C.MACRO_SHOCK_WIDTH ** 2))
             + C.SEASONALITY_SIZE * np.sin(2 * np.pi * t))
    CE, GE = C.COLLATERAL_EFFECT, C.GUARANTOR_EFFECT
    static = (
        E["unconfirmed_income"] * np.maximum(0.85 - conf, 0)
        + E["bureau_inquiries_6m"] * np.minimum(inquiries, 6)
        + pd.Series(ext_dpd).map(E["ext_dpd"]).to_numpy()
        + E["dependents_under18"] * dep_u18[c]
        + pd.Series(emp_a).map(E["employment"]).to_numpy()
        + pd.Series(channel).map(E["channel"]).to_numpy()
        # v2: gajul conteaza dupa acoperire, fidejusorul dupa venit, plus sursa principala de venit
        + has_coll * (CE["base"] + CE["coverage"] * np.clip(1 - ltv_true, 0, 0.7)) + CE["high_ltv"] * (has_coll & (ltv_true > 0.9))
        + has_guar * (GE["base"] + GE["income"] * np.minimum(np.nan_to_num(guar_income) / income, 1))
        + pd.Series(main_source).map(C.INCOME_SOURCE_EFFECT).to_numpy()
        + E["currency_eur"] * (currency == "EUR") + E["rural"] * (locality[c] == "rural")
        + macro + u_client[c]
    )

    # --- 4. ce vede institutia la decizie (v2): lipsurile dosarului
    obs_inq = np.where(bureau_ok, inquiries, np.nan)
    obs_active = np.where(bureau_ok, active_loans, np.nan)
    obs_hist = np.where(bureau_ok, hist, np.nan)
    obs_ext = np.where(bureau_ok, ext_dpd, "necunoscut").astype(object)
    obs_cb = np.where(bureau_ok, cb_def, "necunoscut").astype(object)
    obs_conf = np.where(verified, income_conf, np.nan)
    obs_ratio = np.where(verified, np.round(conf, 4), np.nan)
    obs_appr = np.where(appraised_now, appraised_val, np.nan)
    ltv_appr = np.where(appraised_now, np.round(amount / appraised_val, 4), np.nan)
    coverage = np.where(appraised_now, np.round(appraised_val * (1 - np.nan_to_num(haircut)) / amount, 4), np.nan)
    completeness = np.round((verified.astype(int) + (appraised_now | ~has_coll).astype(int) + bureau_ok.astype(int)
                             + (~np.isnan(emp)).astype(int)) / 4, 2)
    P = C.POLICY
    max_ltv = pd.Series(product).map(C.MAX_LTV).to_numpy()
    ltv_final = np.round(amount / appraised_val, 4)

    # --- 5. valurile: cererea j a unui client vede creditele reale din cererile 1..j-1 ale aceluiasi client.
    # Extragerile aleatoare se fac o singura data, ca ambele treceri de calibrare sa foloseasca aceleasi numere.
    R = {"u_def": rng.random(n), "inc_noise": rng.normal(0, C.INCUMBENT_NOISE_SD, n), "u_manual": rng.random(n),
         "u_walk": rng.random(n), "dec_off": rng.integers(0, 3, n), "conf_off": rng.integers(0, 2, n),
         "conf_late": rng.integers(1, 6, n), "appr_off": rng.integers(0, 3, n), "appr_late": rng.integers(1, 8, n),
         "disb_off": rng.integers(0, 5, n), "ext_ref": rng.poisson(C.EXTERNAL_REFUSALS_LAMBDA, n), "u_forced": rng.random(n)}
    T = trajectory_draws(rng, n)
    S = dict(dates=dates, amount=amount, rate=rate_effective, term=term, payment=payment, end=end)

    def run_waves(a0: float, inc_b: float, keep_pairs: bool = False) -> dict:
        W = {"approved": np.zeros(n, bool), "disbursed": np.zeros(n, bool), "true_default": np.zeros(n, bool),
             "true_pd": np.zeros(n), "raw": np.zeros(n), "inc_raw": np.zeros(n), "pd_inc": np.zeros(n),
             "decision_date": np.full(n, np.datetime64("NaT", "D")), "disb_date": np.full(n, np.datetime64("NaT", "D")),
             "conf_date": np.full(n, np.datetime64("NaT", "D")), "appr_date": np.full(n, np.datetime64("NaT", "D")),
             "review": np.empty(n, object), "reason": np.full(n, None, object), "outcome": np.full(n, None, object),
             "walk_away": np.zeros(n, bool), "existing_debt": ext_debt.copy(), "dsti": np.zeros(n),
             "refusals": np.zeros(n, int), "fraud_score": np.zeros(n, int), "recent_refusal": np.zeros(n, bool),
             "tr": {k: np.zeros(n, v) for k, v in TRAJ_DTYPES.items()}, "pairs": []}
        for key, dt in INTERNAL_DTYPES.items():
            W[key] = np.full(n, np.nan) if dt == float else np.zeros(n, dt)
        W["prev_max_dpd_internal"] = np.full(n, None, object)
        W["client_relationship"] = np.full(n, "nou", object)
        for j in range(C.MAX_APPS_PER_CLIENT):
            i = np.flatnonzero(app_order == j)
            if not len(i):
                continue
            h = internal_history(i, j, S, W, T, keep_pairs)
            for key in INTERNAL_DTYPES:
                W[key][i] = h[key]
            W["prev_max_dpd_internal"][i] = h["prev_max_dpd_internal"]
            W["client_relationship"][i] = h["client_relationship"]
            restructured, stage23, int_dpd = h["restructured_24m"], h["ever_stage23"], h["prev_max_dpd_internal"]

            refusals = h["refusals_internal"] + R["ext_ref"][i]
            refusals = np.where(is_fraud[i] & (R["u_forced"][i] < C.FRAUD_FORCED_REFUSAL_PROB), np.maximum(refusals, 1), refusals)
            recent = refusals > 0
            fraud_score = sum(f[i].astype(int) for k, f in flags.items() if k != "flag_recent_refusal") + recent
            debt = ext_debt[i] + h["internal_monthly_payment"]
            dsti = np.round((payment[i] + debt) / np.maximum(income_basis[i] / 12, 1), 4)
            dsti_true = np.round((payment[i] + debt) / np.maximum(income_conf[i] / 12, 1), 4)
            W["refusals"][i], W["recent_refusal"][i], W["fraud_score"][i] = refusals, recent, fraud_score
            W["existing_debt"][i], W["dsti"][i] = np.round(debt, 2), dsti

            has_hist = h["internal_loans_count"] > 0
            raw = base_logit[i] + static[i] + (
                E["dsti"] * (np.minimum(dsti_true, 1.5) - 0.30)
                + np.where(has_hist & (int_dpd == "0"), E["internal_good_history"], 0)
                + np.where(np.isin(int_dpd, ["31-60", "60+"]), E["internal_bad_history"], 0)
                + E["restructured_24m"] * restructured + E["ever_stage23"] * stage23)
            true_pd = sigmoid(raw + a0)
            true_default = is_fraud[i] | (R["u_def"][i] < true_pd)
            inc_raw = C.INCUMBENT_SLOPE * (raw + a0) + R["inc_noise"][i]
            pd_inc = sigmoid(inc_raw + inc_b)

            ko_rules = [
                ("Lista neagra", blacklist[c[i]]),
                ("Varsta la scadenta", age[i] + term[i] / 12 > P["max_age_at_maturity"]),
                ("Suspiciune frauda", fraud_score >= P["fraud_score_ko"]),
                ("Intarziere 30+ zile in 12 luni", np.isin(obs_ext[i], ["31-60", "60+"]) | np.isin(int_dpd, ["31-60", "60+"])),
                ("Restructurare sau Stage 2/3", restructured | stage23),
                ("Venit insuficient", income_basis[i] < P["min_confirmed_income"]),
                ("DSTI peste plafon", dsti > P["dsti_cap"]),
                ("LTV peste plafon", appraised_now[i] & (ltv_appr[i] > max_ltv[i])),
            ]
            reason = np.full(len(i), None, dtype=object)
            for name, mask in ko_rules:
                reason[(reason == None) & mask] = name  # noqa: E711
            ko = reason != None  # noqa: E711
            gray = (pd_inc >= P["incumbent_approve_below"]) & (pd_inc <= P["incumbent_refuse_above"])
            review = np.where(ko, "Automat", np.where(gray, "Manual", "Automat")).astype(object)
            approved = ~ko & ((pd_inc < P["incumbent_approve_below"])
                              | ((review == "Manual") & (R["u_manual"][i] < P["manual_review_approval_rate"])))
            reason[~ko & ~approved & (pd_inc > P["incumbent_refuse_above"])] = "Scor insuficient"
            reason[~ko & ~approved & (review == "Manual")] = "Refuz comitet"
            # v2: dupa aprobare, dosarul se completeaza; creditul nu se acorda daca documentele nu sustin cererea
            fail_income = approved & unverified[i] & (conf[i] < C.MIN_CONFIRMED_SHARE_TO_DISBURSE)
            fail_ltv = approved & ~fail_income & has_coll[i] & ~appraised_now[i] & (ltv_final[i] > max_ltv[i])
            walk_away = approved & ~fail_income & ~fail_ltv & (R["u_walk"][i] < P["not_disbursed_rate"])
            disbursed = approved & ~fail_income & ~fail_ltv & ~walk_away
            outcome = np.full(len(i), None, dtype=object)
            outcome[disbursed], outcome[fail_income], outcome[fail_ltv], outcome[walk_away] = (
                "debursat", "anulat_venit", "anulat_ltv", "renuntare")

            d_i = dates[i]
            decision_date = np.minimum(d_i + days(R["dec_off"][i]) + days(np.where(review == "Manual", 2, 0)), end)
            late = approved & ~walk_away
            conf_date = np.where(verified[i], np.minimum(d_i + days(R["conf_off"][i]), decision_date),
                                 np.where(late, decision_date + days(R["conf_late"][i]), np.datetime64("NaT", "D")))
            conf_date = np.minimum(conf_date.astype("datetime64[D]"), end)
            appr_date = np.where(appraised_now[i], np.minimum(d_i + days(R["appr_off"][i]), decision_date),
                                 np.where(has_coll[i] & late, decision_date + days(R["appr_late"][i]), np.datetime64("NaT", "D")))
            appr_date = np.minimum(appr_date.astype("datetime64[D]"), end)
            disb_date = np.maximum(decision_date, np.where(np.isnat(conf_date), decision_date, conf_date))
            disb_date = np.maximum(disb_date, np.where(np.isnat(appr_date), decision_date, appr_date))
            disb_date = np.minimum(disb_date + days(R["disb_off"][i]), end)

            for key, val in [("approved", approved), ("disbursed", disbursed), ("true_default", true_default),
                             ("true_pd", true_pd), ("raw", raw), ("inc_raw", inc_raw), ("pd_inc", pd_inc),
                             ("decision_date", decision_date), ("disb_date", disb_date), ("conf_date", conf_date),
                             ("appr_date", appr_date), ("review", review), ("reason", reason), ("outcome", outcome),
                             ("walk_away", walk_away)]:
                W[key][i] = val
            tr = trajectory(T, i, true_default, is_fraud[i], term[i])
            for key, val in tr.items():
                W["tr"][key][i] = val
        return W

    # calibrare in doua treceri: intai fara istoricul intern, apoi pe riscul complet al primei treceri
    raw0 = base_logit + static + E["dsti"] * (np.minimum((payment + ext_debt) / np.maximum(income_conf / 12, 1), 1.5) - 0.30)
    a0 = calibrate_intercept(raw0, C.TARGET_APPLICANT_DEFAULT_RATE * 0.99)
    inc_b = calibrate_intercept(C.INCUMBENT_SLOPE * (raw0 + a0) + R["inc_noise"], C.TARGET_APPLICANT_DEFAULT_RATE)
    W = run_waves(a0, inc_b)
    a0_old, a0 = a0, calibrate_intercept(W["raw"], C.TARGET_APPLICANT_DEFAULT_RATE * 0.99)
    inc_b = calibrate_intercept(W["inc_raw"] + C.INCUMBENT_SLOPE * (a0 - a0_old), C.TARGET_APPLICANT_DEFAULT_RATE)
    W = run_waves(a0, inc_b, keep_pairs=True)

    approved, disbursed, true_default, true_pd = W["approved"], W["disbursed"], W["true_default"], W["true_pd"]
    review, reason, outcome = W["review"], W["reason"], W["outcome"]
    decision_date, conf_date, appr_date, disb_date = W["decision_date"], W["conf_date"], W["appr_date"], W["disb_date"]
    walk_away = W["walk_away"]
    late = approved & ~walk_away
    flags["flag_recent_refusal"] = W["recent_refusal"]
    decision = np.where(disbursed, "Aprobat si acordat", np.where(approved, "Aprobat neacordat", "Refuzat")).astype(object)

    # --- 6. identificatori in ordinea datei
    order = np.lexsort((app_client, dates))
    app_ids = np.empty(n, dtype=object)
    app_ids[order] = ids("A", n)
    client_ids = clients["client_id"].to_numpy()[c]

    applications = pd.DataFrame({
        "application_id": app_ids, "client_id": client_ids, "application_date": dates, "application_seq": app_order + 1,
        "channel": channel, "product": product, "loan_intent": intent, "loan_grade": grade,
        "loan_amnt": amount, "term_months": term, "currency": currency, "interest_type": interest_type,
        "loan_int_rate": rate, "person_age": age, "person_income": income,
        "income_confirmed": obs_conf, "income_confirmed_ratio": obs_ratio,
        "person_emp_length": emp, "person_home_ownership": core["person_home_ownership"].to_numpy(),
        "cb_person_default_on_file": obs_cb, "cb_person_cred_hist_length": obs_hist,
        "loan_percent_income": lpi, "bureau_inquiries_6m": obs_inq, "bureau_active_loans": obs_active,
        "existing_debt_payment": W["existing_debt"], "ext_max_dpd_12m": obs_ext,
        "prev_applications_internal": app_order, "prev_max_dpd_internal": W["prev_max_dpd_internal"],
        "restructured_24m": W["restructured_24m"], "ever_stage23": W["ever_stage23"], "refusals_12m": W["refusals"],
        "has_collateral": has_coll, "has_guarantor": has_guar, "own_contribution_pct": own_contrib,
        "monthly_payment": payment, "dsti": W["dsti"], **flags, "fraud_score": W["fraud_score"],
        "incumbent_pd": np.round(W["pd_inc"], 6), "review_type": review, "decision": decision, "refusal_reason": reason,
        "branch_id": branch_id, "officer_id": officer_id, "decision_date": decision_date,
        "income_verified": verified, "income_sources_count": 1 + has_second.astype(int),
        "income_source_main": main_source, "income_confirmation_method": np.where(verified, conf_method, "neconfirmat"),
        "dsti_basis": np.where(verified, "confirmat", "declarat"), "collateral_type": code,
        "collateral_value_declared": np.where(has_coll, declared_val, np.nan), "collateral_appraised": appraised_now,
        "collateral_value_appraised": obs_appr, "collateral_haircut": np.where(has_coll, haircut, np.nan),
        "ltv_appraised": ltv_appr, "collateral_coverage": coverage, "guarantor_income": guar_income,
        "bureau_report_available": bureau_ok, "dossier_completeness": completeness, "post_approval_outcome": outcome,
        "client_relationship": W["client_relationship"], "internal_loans_count": W["internal_loans_count"],
        "internal_active_loans": W["internal_active_loans"], "internal_balance": np.round(W["internal_balance"], 2),
        "internal_monthly_payment": np.round(W["internal_monthly_payment"], 2),
        "internal_ontime_share": np.round(W["internal_ontime_share"], 4),
        "months_since_last_loan": W["months_since_last_loan"], "internal_ever_default": W["internal_ever_default"],
    }).iloc[order].reset_index(drop=True)

    ground_truth = pd.DataFrame({"application_id": app_ids, "true_pd": np.round(true_pd, 6),
                                 "true_default_12m": true_default, "is_fraud": is_fraud}).iloc[order].reset_index(drop=True)

    ctx = dict(app_ids=app_ids, client_ids=client_ids, dates=dates, decision_date=decision_date, disb_date=disb_date,
               amount=amount, rate=rate_effective, term=term, currency=currency, product=product, payment=payment,
               has_coll=has_coll, has_guar=has_guar, own_contrib=own_contrib, true_default=true_default, is_fraud=is_fraud,
               true_pd=true_pd, code=code, appraised_val=appraised_val, declared_val=declared_val, income=income,
               income_conf=income_conf, conf=conf, verified=verified, conf_method=conf_method, conf_date=conf_date,
               appr_date=appr_date, appraised_now=appraised_now, haircut=haircut, guar_income=guar_income, age=age,
               main_source=main_source, has_second=has_second, second_source=second_source, main_share=main_share,
               bureau_ok=bureau_ok, inquiries=inquiries, active_loans=active_loans, existing_debt=ext_debt,
               ext_dpd=ext_dpd, cb_def=cb_def, review=review, approved=approved, disbursed=disbursed, outcome=outcome,
               reason=reason, branch_id=branch_id, order=order, late=late, tr=W["tr"],
               relationship=W["client_relationship"])
    tables = {"products": products, "branches": branches, "employees": employees, "clients": clients,
              "applications": applications, "ground_truth": ground_truth}
    tables.update(application_side_tables(rng, ctx, employees))
    tables.update(simulate_loans(rng, ctx))
    tables["internal_exposure"] = exposure_table(W["pairs"], app_ids, order, tables["loans"])
    return tables


# ----------------------------------------------------------------------------- tabelele cererii (v2)
def application_side_tables(rng, x, employees) -> dict[str, pd.DataFrame]:
    n = len(x["app_ids"])
    o = x["order"]
    A = x["app_ids"]
    confirmed_ever = ~np.isnat(x["conf_date"])

    # surse de venit: principala + secundara; venitul confirmat se repartizeaza intai pe sursa principala
    main_decl = np.round(x["income"] * x["main_share"], -2)
    sec_decl = x["income"] - main_decl
    conf_total = np.where(confirmed_ever, x["income_conf"], np.nan)
    main_conf = np.minimum(conf_total, main_decl)
    sec_conf = np.where(x["has_second"], np.maximum(conf_total - main_decl, 0), np.nan)
    method = np.where(confirmed_ever, x["conf_method"], None)
    parts = [pd.DataFrame({"application_id": A, "source_type": x["main_source"], "is_main": True,
                           "declared_annual": main_decl, "confirmed_annual": main_conf,
                           "confirmation_method": method, "confirmed_date": x["conf_date"], "_k": o.argsort()})]
    s = np.flatnonzero(x["has_second"])
    parts.append(pd.DataFrame({"application_id": A[s], "source_type": x["second_source"][s], "is_main": False,
                               "declared_annual": sec_decl[s], "confirmed_annual": sec_conf[s],
                               "confirmation_method": method[s], "confirmed_date": x["conf_date"][s], "_k": o.argsort()[s]}))
    inc = pd.concat(parts, ignore_index=True).sort_values(["_k", "is_main"], ascending=[True, False]).drop(columns="_k")
    inc.insert(0, "income_source_id", ids("V", len(inc)))

    # bunurile propuse in gaj
    appraisers = employees.loc[employees["role"] == "evaluator", "employee_id"].to_numpy()
    g = np.flatnonzero(x["has_coll"])
    ever_appr = ~np.isnat(x["appr_date"][g])
    from synth.config import COLLATERAL_LABELS
    col = pd.DataFrame({
        "application_id": A[g], "collateral_type": x["code"][g],
        "collateral_label": pd.Series(x["code"][g]).map(COLLATERAL_LABELS).to_numpy(),
        "declared_value": x["declared_val"][g], "appraised_value": np.where(ever_appr, x["appraised_val"][g], np.nan),
        "appraisal_date": x["appr_date"][g], "appraiser_id": np.where(ever_appr, rng.choice(appraisers, len(g)), None),
        "haircut": x["haircut"][g], "_k": o.argsort()[g]}).sort_values("_k").drop(columns="_k")
    col.insert(0, "app_collateral_id", ids("B", len(col)))

    # fidejusori
    h = np.flatnonzero(x["has_guar"])
    guar = pd.DataFrame({
        "application_id": A[h],
        "relation": rng.choice(np.array(["ruda", "sot_sotie", "coleg", "prieten"], dtype=object), len(h), p=[0.40, 0.30, 0.15, 0.15]),
        "guarantor_income": x["guar_income"][h], "guarantor_age": np.clip(rng.normal(42, 11, len(h)).round(), 21, 70).astype(int),
        "_k": o.argsort()[h]}).sort_values("_k").drop(columns="_k")
    guar.insert(0, "guarantor_id", ids("J", len(guar)))

    # rapoartele biroului de credit si creditele externe
    ok = x["bureau_ok"]
    rep_ids = np.empty(n, dtype=object)
    rep_ids[o] = ids("R", n)
    br = pd.DataFrame({
        "bureau_report_id": rep_ids, "application_id": A, "report_date": x["dates"], "available": ok,
        "inquiries_6m": np.where(ok, x["inquiries"], np.nan), "active_loans": np.where(ok, x["active_loans"], np.nan),
        "total_monthly_payment": np.where(ok, x["existing_debt"], np.nan),
        "max_dpd_12m": np.where(ok, x["ext_dpd"], None), "default_on_file": np.where(ok, x["cb_def"], None),
    }).iloc[o].reset_index(drop=True)
    k_act = np.where(ok, x["active_loans"], 0).astype(int)
    k_closed = (ok & (k_act == 0) & (x["ext_dpd"] != "0")).astype(int)
    k = k_act + k_closed
    rep = np.repeat(np.arange(n), k)
    first = np.r_[0, np.cumsum(k)[:-1]][rep] == np.arange(len(rep))
    active_row = np.repeat(k_act, k) > 0
    pay_each = np.where(k_act > 0, x["existing_debt"] / np.maximum(k_act, 1), 0)[rep]
    bl = pd.DataFrame({
        "bureau_report_id": rep_ids[rep],
        "creditor_type": np.where(rng.random(len(rep)) < C.BANK_SHARE_EXTERNAL, "banca", "OCN"),
        "open_date": x["dates"][rep] - days(rng.integers(30, 1500, len(rep))),
        "amount": np.round(np.maximum(pay_each, 50) * rng.uniform(15, 40, len(rep)), -2),
        "monthly_payment": np.round(np.where(active_row, pay_each, 0.0), 2),
        "status": np.where(active_row, "activ", "inchis"),
        "max_dpd_12m": np.where(first, x["ext_dpd"][rep], "0"),
        "_k": o.argsort()[rep]}).sort_values("_k", kind="stable").drop(columns="_k")
    bl.insert(0, "bureau_loan_id", ids("X", len(bl)))

    # istoricul statutelor: fiecare pas cu data lui, apoi ordonat in cadrul cererii
    steps = [pd.DataFrame({"i": np.arange(n), "status": "depusa", "status_date": x["dates"], "note": None, "r": 0})]
    steps.append(pd.DataFrame({"i": np.flatnonzero(ok), "status": "raport_birou", "status_date": x["dates"][ok], "note": None, "r": 1}))
    cv = np.flatnonzero(confirmed_ever)
    steps.append(pd.DataFrame({"i": cv, "status": "venit_confirmat", "status_date": x["conf_date"][cv], "note": None, "r": 2}))
    av = np.flatnonzero(~np.isnat(x["appr_date"]))
    steps.append(pd.DataFrame({"i": av, "status": "gaj_evaluat", "status_date": x["appr_date"][av], "note": None, "r": 2}))
    # scorarea se face cu dosarul din momentul deciziei, deci in aceeasi zi cu decizia
    steps.append(pd.DataFrame({"i": np.arange(n), "status": "scorata", "status_date": x["decision_date"], "note": None, "r": 3}))
    man = np.flatnonzero(x["review"] == "Manual")
    steps.append(pd.DataFrame({"i": man, "status": "comitet", "status_date": x["decision_date"][man], "note": None, "r": 4}))
    dec_status = np.where(x["approved"], "aprobata", "refuzata")
    steps.append(pd.DataFrame({"i": np.arange(n), "status": dec_status, "status_date": x["decision_date"],
                               "note": np.where(x["approved"], None, x["reason"]), "r": 5}))
    db = np.flatnonzero(x["disbursed"])
    steps.append(pd.DataFrame({"i": db, "status": "debursata", "status_date": x["disb_date"][db], "note": None, "r": 7}))
    an = np.flatnonzero(x["approved"] & ~x["disbursed"])
    note_map = {"anulat_venit": "venit confirmat sub prag", "anulat_ltv": "LTV evaluat peste plafon", "renuntare": "clientul a renuntat"}
    steps.append(pd.DataFrame({"i": an, "status": "anulata", "status_date": x["disb_date"][an],
                               "note": pd.Series(x["outcome"][an]).map(note_map).to_numpy(), "r": 7}))
    sh = pd.concat(steps, ignore_index=True)
    # pasii dupa decizie (confirmari tarzii) primesc rangul 6, ca ordinea sa urmeze datele
    after = sh["status"].isin(["venit_confirmat", "gaj_evaluat"]) & (sh["status_date"].to_numpy() > x["decision_date"][sh["i"].to_numpy()])
    sh.loc[after, "r"] = 6
    sh["_k"] = o.argsort()[sh["i"].to_numpy()]
    sh = sh.sort_values(["_k", "r", "status_date"], kind="stable")
    sh["application_id"] = A[sh["i"].to_numpy()]
    sh["step"] = sh.groupby("_k").cumcount() + 1
    sh = sh[["application_id", "step", "status", "status_date", "note"]].reset_index(drop=True)

    # protocolul comitetului
    members = 3
    app_ok = x["approved"][man]
    votes = np.where(app_ok, rng.choice([2, 3], len(man), p=[0.4, 0.6]), rng.choice([0, 1], len(man), p=[0.6, 0.4]))
    cp = pd.DataFrame({"application_id": A[man], "meeting_date": x["decision_date"][man], "members": members,
                       "votes_for": votes, "decision": np.where(app_ok, "aprobat", "refuzat"),
                       "_k": o.argsort()[man]}).sort_values("_k").drop(columns="_k")
    cp.insert(0, "protocol_id", ids("P", len(cp)))
    return {"income_sources": inc.reset_index(drop=True), "application_collateral": col.reset_index(drop=True),
            "guarantors": guar.reset_index(drop=True), "bureau_reports": br, "bureau_loans": bl.reset_index(drop=True),
            "application_status_history": sh, "committee_protocol": cp.reset_index(drop=True)}


# ----------------------------------------------------------------------------- creditele si evolutia lor
def simulate_loans(rng, x) -> dict[str, pd.DataFrame]:
    o = x["order"]
    li = o[x["disbursed"][o]]
    m = len(li)
    loan_ids = ids("L", m)
    last = np.datetime64(C.APP_END)
    disb = np.minimum(x["disb_date"][li], last)
    amt, rt, tm = x["amount"][li], x["rate"][li], x["term"][li]
    dflt, frd = x["true_default"][li], x["is_fraud"][li]
    H = C.PERFORMANCE_MONTHS

    # traiectoriile au fost fixate in valuri (aceleasi reguli ca in v1), ca istoricul intern sa fie exact
    tr = {k: v[li] for k, v in x["tr"].items()}
    s_def, default_month, cure, L = tr["s_def"], tr["default_month"], tr["cure"], tr["L"]
    s_cure, d0, early, e_month, close_month = tr["s_cure"], tr["d0"], tr["early"], tr["e_month"], tr["close_month"]
    rep = np.repeat(np.arange(m), close_month)
    mob = np.concatenate([np.arange(1, r + 1) for r in close_month]) if m else np.array([], int)

    s_d, s_c, Lr, d0r = s_def[rep], s_cure[rep], L[rep], d0[rep]
    dpd = np.zeros(len(rep), dtype=int)
    dm = dflt[rep] & (mob >= s_d)
    dpd[dm] = (mob[dm] - s_d[dm]) * 30 + d0r[dm]
    cm = cure[rep] & (mob >= s_c) & (mob < s_c + Lr)
    dpd[cm] = (mob[cm] - s_c[cm]) * 30 + d0r[cm]
    missed = np.ceil(dpd / 30).astype(int)
    paid_cum = mob - missed
    bal = np.round(remaining_balance(amt[rep], rt[rep], tm[rep], paid_cum), 2)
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
    snap = month_end(disb[rep], mob)

    # gajul final (evaluat inainte de debursare) si LGD dupa tip si LTV (v2)
    code = x["code"][li]
    hc, hg = x["has_coll"][li], x["has_guar"][li]
    val = x["appraised_val"][li]
    ltv = np.where(hc, np.round(amt / val, 4), np.nan)
    lgd_mean = np.where(hc, np.clip(pd.Series(code).map(C.LGD_BY_TYPE).fillna(0.75).to_numpy() + 0.4 * (np.nan_to_num(ltv) - 0.6), 0.05, 0.9),
                        np.where(hg, 0.60, 0.75))
    lgd = np.where(dflt, np.round(rng.beta(lgd_mean * 8, (1 - lgd_mean) * 8), 4), np.nan)

    prov_rate = pd.Series(bnm).map(C.PROVISION_RATE_BNM).to_numpy()
    pd12 = x["true_pd"][li][rep]
    lg = lgd_mean[rep]
    ecl = np.round(bal * np.select([stage == 1, stage == 2], [pd12 * lg, np.minimum(1, pd12 * C.STAGE2_LIFETIME_MULT) * lg], lg), 2)
    performance = pd.DataFrame({
        "loan_id": loan_ids[rep], "mob": mob, "snapshot_date": snap, "balance": bal, "dpd": dpd, "dpd_bucket": bucket,
        "par30": dpd > 30, "par90": dpd > 90, "bnm_category": bnm, "ifrs_stage": stage, "status": status,
        "provision_rate_bnm": prov_rate, "provision_bnm": np.round(bal * prov_rate, 2), "ecl_ifrs": ecl,
    })

    # gajurile creditelor (tabelul v1): gajul real evaluat + fidejusiunea
    from synth.config import COLLATERAL_LABELS
    guar_val = np.round(amt * rng.uniform(0.3, 0.8, m), -2)
    rows = []
    for mask, codes, vals in [(hc, code, val), (hg, np.full(m, "O", dtype=object), guar_val)]:
        idx = np.flatnonzero(mask)
        rows.append(pd.DataFrame({"loan_id": loan_ids[idx], "collateral_type": codes[idx], "market_value": vals[idx]}))
    collateral = pd.concat(rows, ignore_index=True)
    collateral["collateral_label"] = collateral["collateral_type"].map(COLLATERAL_LABELS)
    collateral["is_main"] = False
    collateral["_real"] = collateral["collateral_type"] != "O"
    main_idx = collateral.sort_values(["loan_id", "_real", "market_value"], ascending=[True, False, False]).drop_duplicates("loan_id").index
    collateral.loc[main_idx, "is_main"] = True
    collateral = collateral.drop(columns="_real").sort_values(["loan_id", "is_main"], ascending=[True, False])
    collateral.insert(0, "collateral_id", ids("G", len(collateral)))
    collateral = collateral.reset_index(drop=True)

    prod = x["product"][li]
    fee_pct = pd.Series(prod).map({p: v["fee_pct"] for p, v in C.PRODUCT_INFO.items()}).to_numpy()
    fee = np.round(amt * fee_pct, 2)
    # DAE aproximata: dobanda nominala plus comisionul anualizat pe durata medie a creditului
    dae = np.round(rt + fee_pct * 100 * 24 / (tm + 1), 2)
    end_status = np.where(dflt, "Default", np.where(early, "Inchis anticipat", np.where(tm <= H, "Rambursat", "Activ")))
    loans = pd.DataFrame({
        "loan_id": loan_ids, "application_id": x["app_ids"][li], "client_id": x["client_ids"][li],
        "disbursement_date": disb, "maturity_date": month_end(disb, tm), "product": prod,
        "loan_amnt": amt, "term_months": tm, "interest_rate": rt, "currency": x["currency"][li],
        "monthly_payment": x["payment"][li], "own_contribution_pct": x["own_contrib"][li],
        "has_collateral": hc, "has_guarantor": hg, "main_collateral_type": np.where(hc, code, np.where(hg, "O", None)),
        "ltv": ltv, "default_12m": dflt, "default_month": np.where(dflt, default_month, np.nan),
        "lgd_realized": lgd, "status_end_window": end_status,
        "branch_id": x["branch_id"][li], "fee_amount": fee, "dae": dae,
        "income_confirmed_final": x["income_conf"][li], "collateral_value_final": np.where(hc, val, np.nan),
        "client_relationship": x["relationship"][li],
    })

    # graficul ratelor (primele 12 luni) si platile efective
    k_sched = np.minimum(tm, H)
    sr = np.repeat(np.arange(m), k_sched)
    inst = np.concatenate([np.arange(1, kk + 1) for kk in k_sched]) if m else np.array([], int)
    bal_before = remaining_balance(amt[sr], rt[sr], tm[sr], inst - 1)
    interest = np.round(bal_before * rt[sr] / 100 / 12, 2)
    pay_s = x["payment"][li][sr]
    schedule = pd.DataFrame({"loan_id": loan_ids[sr], "installment_no": inst, "due_date": month_end(disb[sr], inst),
                             "principal_due": np.round(pay_s - interest, 2), "interest_due": interest,
                             "installment_amount": pay_s})

    prev_paid = np.r_[0, paid_cum[:-1]]
    prev_paid[np.r_[True, rep[1:] != rep[:-1]]] = 0
    n_paid = paid_cum - prev_paid
    is_payoff = closed_early
    pay_mask = (n_paid > 0) | is_payoff
    pi = np.flatnonzero(pay_mask)
    bal_prev = remaining_balance(amt[rep], rt[rep], tm[rep], prev_paid)
    amount_paid = np.where(is_payoff, np.round(bal_prev, 2), np.round(n_paid * x["payment"][li][rep], 2))
    late_days = np.where(dpd > 0, rng.integers(0, 10, len(rep)), rng.integers(0, 6, len(rep)))
    payments = pd.DataFrame({
        "loan_id": loan_ids[rep][pi], "mob": mob[pi], "payment_date": snap[pi] - days(late_days[pi]),
        "installments_paid": np.where(is_payoff[pi], np.maximum(n_paid[pi], 0), n_paid[pi]),
        "amount_paid": amount_paid[pi], "is_early_repayment": is_payoff[pi]})
    payments.insert(0, "payment_id", ids("Y", len(payments), 8))

    # actiunile de colectare in lunile cu intarziere
    nxt = np.r_[dpd[1:], 0]
    nxt[np.r_[rep[1:] != rep[:-1], True]] = -1
    ci = np.flatnonzero(dpd > 0)
    b = dpd[ci]
    a_type = np.select([b <= 30, b <= 60, b <= 90], ["sms", "apel", "scrisoare"], "preaviz").astype(object)
    extra_call = (b <= 30) & (rng.random(len(ci)) < 0.5)
    visit = (b > 60) & (b <= 90) & (rng.random(len(ci)) < 0.4)
    res = np.where((nxt[ci] >= 0) & (nxt[ci] < b), "plata", np.where(rng.random(len(ci)) < 0.45, "promisiune", "fara_raspuns"))
    act_date = snap[ci] - days(rng.integers(0, 20, len(ci)))
    ca = [pd.DataFrame({"loan_id": loan_ids[rep][ci], "mob": mob[ci], "action_date": act_date, "action_type": a_type,
                        "dpd_at_action": b, "result": res, "_o": 0})]
    for mask, kind in [(extra_call, "apel"), (visit, "vizita")]:
        j = np.flatnonzero(mask)
        ca.append(pd.DataFrame({"loan_id": loan_ids[rep][ci][j], "mob": mob[ci][j], "action_date": act_date[j] + 2 * D,
                                "action_type": kind, "dpd_at_action": b[j], "result": res[j], "_o": 1}))
    collections = pd.concat(ca, ignore_index=True).sort_values(["loan_id", "mob", "_o"]).drop(columns="_o").reset_index(drop=True)
    collections.insert(0, "collection_id", ids("K", len(collections), 8))

    # evenimente (ca in v1) si restructurarile detaliate (v2)
    ev = []
    idx = np.flatnonzero(early)
    ev.append(pd.DataFrame({"loan_id": loan_ids[idx], "event_type": "rambursare_anticipata", "event_date": month_end(disb[idx], e_month[idx])}))
    restr = tr["restr"]
    ridx = np.flatnonzero(restr)
    r_date = month_end(disb[ridx], s_cure[ridx] + L[ridx] - 1)
    ev.append(pd.DataFrame({"loan_id": loan_ids[ridx], "event_type": "restructurare", "event_date": r_date}))
    court = dflt & (default_month + 1 <= H) & (rng.random(m) < C.COURT_CLAIM_PROB)
    idx = np.flatnonzero(court)
    ev.append(pd.DataFrame({"loan_id": loan_ids[idx], "event_type": "actiune_in_instanta", "event_date": month_end(disb[idx], default_month[idx] + 1)}))
    events = pd.concat(ev, ignore_index=True).sort_values(["event_date", "loan_id"]).reset_index(drop=True)
    events.insert(0, "event_id", ids("E", len(events)))
    restructurings = pd.DataFrame({
        "loan_id": loan_ids[ridx], "restructuring_date": r_date,
        "restructuring_type": rng.choice(np.array(["amanare_rate", "prelungire_termen"], dtype=object), len(ridx), p=[0.6, 0.4]),
        "months_deferred": rng.integers(1, 4, len(ridx))}).sort_values(["restructuring_date", "loan_id"]).reset_index(drop=True)
    restructurings.insert(0, "restructuring_id", ids("S", len(restructurings)))
    return {"loans": loans, "collateral": collateral, "repayment_schedule": schedule, "payments": payments,
            "performance": performance, "collection_actions": collections, "restructurings": restructurings, "events": events}


# ----------------------------------------------------------------------------- setul pentru model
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


def dictionary_path(version: str) -> Path:
    if version.startswith("_"):
        return ROOT / "data" / "synthetic" / version / "DICTIONAR_DATE.md"
    return ROOT / "docs" / f"DICTIONAR_DATE_{version}.md"


def main() -> None:
    t0 = time.time()
    rng = np.random.default_rng(C.SEED)
    kag = clean(load_raw())
    model, categories = fit_base_model(kag)
    products, branches, employees = build_dimensions(rng)
    tables = build(rng, kag, model, categories, products, branches, employees)
    tables["model_dataset"] = model_dataset(tables)
    tables = {name: tables[name] for name in SCHEMA}
    for name, df in tables.items():
        expected = [col for col, _t, _d in SCHEMA[name]]
        if list(df.columns) != expected:
            raise ValueError(f"{name}: coloanele nu corespund schemei.\n  lipsa: {set(expected) - set(df.columns)}"
                             f"\n  in plus: {set(df.columns) - set(expected)}\n  ordine: {list(df.columns)}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)
    manifest = {
        "version": C.VERSION, "seed": C.SEED, "generator": "src/synth/generate_v2.py",
        "source": "Kaggle laotse/credit-risk-dataset (oglinda OpenML 43454, CC0)",
        "source_sha256": hashlib.sha256(RAW_ARFF.read_bytes()).hexdigest(),
        "kaggle_rows_after_cleaning": len(kag), "rows": {k: len(v) for k, v in tables.items()},
        "seconds": round(time.time() - t0, 1),
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_dictionary(dictionary_path(C.VERSION))
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

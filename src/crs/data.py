"""Interogari analitice peste fisierele Parquet (DuckDB). Toate valorile utilizatorului merg ca parametri."""
from __future__ import annotations

import json
import threading
from functools import lru_cache

import duckdb
import pandas as pd

from .settings import DATA_DIR, MODELS_DIR

TABLES = ["clients", "applications", "loans", "performance", "events", "collateral", "model_dataset", "ground_truth"]
OPTIONAL_TABLES = ["analysts", "analyst_reviews"]
DIMENSIONS = {"product": "md.product", "region": "md.region", "channel": "md.channel", "grade": "s.grade",
              "loan_grade": "md.loan_grade", "employment_type": "md.employment_type",
              "locality_type": "md.locality_type", "loan_intent": "md.loan_intent", "year": "year(md.application_date)"}
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _base() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    for t in TABLES:
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(DATA_DIR / (t + '.parquet')).as_posix()}')")
    for t in OPTIONAL_TABLES:  # jurnalul analistilor (src/synth/analysts.py); lipseste pana la generare
        if (DATA_DIR / (t + ".parquet")).exists():
            con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(DATA_DIR / (t + '.parquet')).as_posix()}')")
    version = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))["active"]
    scores = MODELS_DIR / f"scores_{version}.parquet"
    if scores.exists():
        con.execute(f"CREATE VIEW scores AS SELECT * FROM read_parquet('{scores.as_posix()}')")
    else:  # fara scoruri precalculate: vedere goala cu aceeasi structura minima
        con.execute("CREATE VIEW scores AS SELECT application_id, CAST(NULL AS FLOAT) pd_ensemble, "
                    "CAST(NULL AS INT) score, CAST(NULL AS VARCHAR) grade, CAST(NULL AS FLOAT) anomaly_score, "
                    "FALSE anomaly_flag FROM applications LIMIT 0")
    return con


def cursor() -> duckdb.DuckDBPyConnection:
    with _lock:
        return _base().cursor()


# Tabelele pe care le poate citi asistentul AI (SQL generat de un model de limbaj, deci nesigur).
SANDBOX_TABLES = ["model_dataset", "applications", "clients", "loans", "performance", "events", "collateral",
                  "analysts", "analyst_reviews",
                  # setul v2: dosarul (birou, surse de venit, fidejusori, garantii propuse); lipsesc in v1 si se sar
                  "bureau_reports", "income_sources", "guarantors", "application_collateral"]


@lru_cache(maxsize=1)
def _sandbox() -> duckdb.DuckDBPyConnection:
    """Conexiune separata si blocata pentru interogarile asistentului.

    Vede doar vederile de mai jos, fara coloanele de adevar sintetic (gt_*). Dupa creare, accesul la orice alt
    fisier, la retea si la extensii este oprit, iar configuratia este blocata: functii ca read_text, read_csv,
    sqlite_scan sau ATTACH nu mai pot citi nimic in afara fisierelor de date permise.
    """
    con = duckdb.connect(database=":memory:")
    paths = []
    for t in SANDBOX_TABLES:
        f = DATA_DIR / (t + ".parquet")
        if not f.exists():
            continue
        p = f.as_posix()
        gt = [c for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").df()["column_name"] if c.startswith("gt_")]
        excl = f" EXCLUDE ({', '.join(gt)})" if gt else ""
        con.execute(f"CREATE VIEW {t} AS SELECT *{excl} FROM read_parquet('{p}')")
        paths.append(p)
    version = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))["active"]
    scores = MODELS_DIR / f"scores_{version}.parquet"
    if scores.exists():
        con.execute(f"CREATE VIEW scores AS SELECT * FROM read_parquet('{scores.as_posix()}')")
        paths.append(scores.as_posix())
    else:
        con.execute("CREATE VIEW scores AS SELECT application_id, CAST(NULL AS FLOAT) pd_ensemble, "
                    "CAST(NULL AS INT) score, CAST(NULL AS VARCHAR) grade, CAST(NULL AS FLOAT) anomaly_score, "
                    "FALSE anomaly_flag FROM applications LIMIT 0")
    con.execute("SET autoinstall_known_extensions = false")
    con.execute("SET autoload_known_extensions = false")
    con.execute("SET memory_limit = '2GB'")
    con.execute("SET allowed_paths = ?", [paths])
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    return con


def q_sandbox(sql: str) -> pd.DataFrame:
    """Executa o interogare a asistentului in conexiunea blocata."""
    with _lock:
        cur = _sandbox().cursor()
    return cur.execute(sql).df()


def q(sql: str, params: list | None = None) -> pd.DataFrame:
    return cursor().execute(sql, params or []).df()


def records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", date_format="iso"))


def where(f: dict) -> tuple[str, list]:
    """Filtre comune pe cereri: date_from, date_to, product, region, channel."""
    cond, args = ["1=1"], []
    if f.get("date_from"):
        cond.append("md.application_date >= CAST(? AS DATE)")
        args.append(f["date_from"])
    if f.get("date_to"):
        cond.append("md.application_date <= CAST(? AS DATE)")
        args.append(f["date_to"])
    for k in ("product", "region", "channel"):
        if f.get(k):
            cond.append(f"md.{k} = ?")
            args.append(f[k])
    return " AND ".join(cond), args


# --------------------------------------------------------------------------- portofoliu
def kpis(f: dict, snapshot: str) -> dict:
    w, a = where(f)
    head = q(f"""
        SELECT COUNT(*) n_applications,
               AVG(CASE WHEN md.decision <> 'Refuzat' THEN 1 ELSE 0 END) approval_rate,
               SUM(CASE WHEN md.is_disbursed THEN 1 ELSE 0 END) n_loans,
               SUM(CASE WHEN md.is_disbursed THEN md.loan_amnt ELSE 0 END) volume,
               AVG(CASE WHEN md.is_disbursed THEN CAST(md.target_default_12m AS INT) END) default_rate_12m,
               AVG(s.pd_ensemble) mean_pd_model,
               AVG(md.incumbent_pd) mean_pd_incumbent
        FROM model_dataset md LEFT JOIN scores s USING (application_id) WHERE {w}""", a)
    port = q(f"""
        SELECT COUNT(*) n_active, SUM(p.balance) balance,
               SUM(CASE WHEN p.par30 THEN p.balance ELSE 0 END) / NULLIF(SUM(p.balance), 0) par30,
               SUM(CASE WHEN p.par90 THEN p.balance ELSE 0 END) / NULLIF(SUM(p.balance), 0) par90,
               SUM(CASE WHEN p.ifrs_stage = 1 THEN p.balance ELSE 0 END) / NULLIF(SUM(p.balance), 0) stage1,
               SUM(CASE WHEN p.ifrs_stage = 2 THEN p.balance ELSE 0 END) / NULLIF(SUM(p.balance), 0) stage2,
               SUM(CASE WHEN p.ifrs_stage = 3 THEN p.balance ELSE 0 END) / NULLIF(SUM(p.balance), 0) stage3,
               SUM(p.balance * CASE WHEN p.ifrs_stage = 3 THEN 1 ELSE COALESCE(s.pd_ensemble, 0) END * 0.65) expected_loss
        FROM performance p JOIN loans l USING (loan_id) JOIN model_dataset md USING (application_id)
        LEFT JOIN scores s USING (application_id)
        WHERE p.snapshot_date = CAST(? AS DATE) AND p.balance > 0 AND {w}""", [snapshot] + a)
    reasons = q(f"""SELECT md.refusal_reason reason, COUNT(*) n FROM model_dataset md
                    WHERE md.decision = 'Refuzat' AND {w} GROUP BY 1 ORDER BY 2 DESC""", a)
    return {"summary": records(head)[0], "portfolio": records(port)[0], "refusal_reasons": records(reasons),
            "snapshot": snapshot}


def timeseries(f: dict) -> list[dict]:
    w, a = where(f)
    return records(q(f"""
        SELECT strftime(date_trunc('month', md.application_date), '%Y-%m') AS "month", COUNT(*) AS applications,
               AVG(CASE WHEN md.decision <> 'Refuzat' THEN 1 ELSE 0 END) approval_rate,
               SUM(CASE WHEN md.is_disbursed THEN md.loan_amnt ELSE 0 END) volume,
               AVG(CASE WHEN md.is_disbursed THEN CAST(md.target_default_12m AS INT) END) default_rate,
               AVG(s.pd_ensemble) mean_pd
        FROM model_dataset md LEFT JOIN scores s USING (application_id) WHERE {w} GROUP BY 1 ORDER BY 1""", a))


def breakdown(f: dict, dim: str) -> list[dict]:
    if dim not in DIMENSIONS:
        raise ValueError(f"dimensiune nepermisa: {dim}")
    w, a = where(f)
    return records(q(f"""
        SELECT CAST({DIMENSIONS[dim]} AS VARCHAR) key, COUNT(*) applications,
               AVG(CASE WHEN md.decision <> 'Refuzat' THEN 1 ELSE 0 END) approval_rate,
               SUM(CASE WHEN md.is_disbursed THEN 1 ELSE 0 END) loans,
               SUM(CASE WHEN md.is_disbursed THEN md.loan_amnt ELSE 0 END) volume,
               AVG(CASE WHEN md.is_disbursed THEN CAST(md.target_default_12m AS INT) END) default_rate,
               AVG(s.pd_ensemble) mean_pd
        FROM model_dataset md LEFT JOIN scores s USING (application_id) WHERE {w} GROUP BY 1 ORDER BY 2 DESC""", a))


def vintage(f: dict) -> dict:
    w, a = where(f)
    df = q(f"""
        WITH c AS (SELECT strftime(date_trunc('quarter', l.disbursement_date), '%Y') || '-T' ||
                          CAST(quarter(l.disbursement_date) AS VARCHAR) cohort, l.default_month
                   FROM loans l JOIN model_dataset md USING (application_id) WHERE {w}),
             m AS (SELECT range AS mob FROM range(1, 13))
        SELECT cohort, mob, AVG(CASE WHEN default_month <= mob THEN 1.0 ELSE 0.0 END) cum_default
        FROM c CROSS JOIN m GROUP BY 1, 2 ORDER BY 1, 2""", a)
    out = {}
    for cohort, g in df.groupby("cohort"):
        out[cohort] = [round(float(v), 5) for v in g.sort_values("mob")["cum_default"]]
    return {"mob": list(range(1, 13)), "cohorts": out}


def rollrate(f: dict) -> dict:
    w, a = where(f)
    df = q(f"""
        SELECT p1.dpd_bucket b_from, p2.dpd_bucket b_to, COUNT(*) n
        FROM performance p1 JOIN performance p2 ON p1.loan_id = p2.loan_id AND p2.mob = p1.mob + 1
        JOIN loans l ON l.loan_id = p1.loan_id JOIN model_dataset md USING (application_id)
        WHERE {w} GROUP BY 1, 2""", a)
    buckets = ["0", "1-30", "31-60", "61-90", "91+"]
    mat = df.pivot_table(index="b_from", columns="b_to", values="n", fill_value=0).reindex(index=buckets, columns=buckets, fill_value=0)
    pct = mat.div(mat.sum(axis=1).replace(0, 1), axis=0)
    return {"buckets": buckets, "matrix": pct.round(5).values.tolist(), "counts": mat.astype(int).values.tolist()}


# --------------------------------------------------------------------------- cautare si client 360
def search(text: str | None, f: dict, decision: str | None, grade: str | None,
           pd_min: float | None, pd_max: float | None, limit: int = 100) -> list[dict]:
    w, a = where(f)
    cond = [w]
    if text:
        cond.append("(md.application_id = ? OR md.client_id = ? OR md.loan_id = ?)")
        a += [text.strip().upper()] * 3
    if decision:
        cond.append("md.decision = ?")
        a.append(decision)
    if grade:
        cond.append("s.grade = ?")
        a.append(grade)
    if pd_min is not None:
        cond.append("s.pd_ensemble >= ?")
        a.append(pd_min)
    if pd_max is not None:
        cond.append("s.pd_ensemble <= ?")
        a.append(pd_max)
    a.append(min(int(limit), 1000))
    return records(q(f"""
        SELECT md.application_id, md.client_id, md.loan_id, md.application_date, md.product, md.channel,
               md.loan_amnt, md.term_months, md.decision, md.refusal_reason, md.target_default_12m,
               s.pd_ensemble, s.score, s.grade, s.anomaly_score
        FROM model_dataset md LEFT JOIN scores s USING (application_id)
        WHERE {' AND '.join(cond)} ORDER BY md.application_date DESC LIMIT ?""", a))


def client360(client_id: str) -> dict | None:
    cid = client_id.strip().upper()
    cl = q("SELECT * FROM clients WHERE client_id = ?", [cid])
    if cl.empty:
        return None
    apps = q("""SELECT a.*, s.pd_ensemble, s.score, s.grade, s.anomaly_score FROM applications a
                LEFT JOIN scores s USING (application_id) WHERE a.client_id = ? ORDER BY a.application_date""", [cid])
    loans = q("SELECT * FROM loans WHERE client_id = ? ORDER BY disbursement_date", [cid])
    ids = loans["loan_id"].tolist()
    perf = q("SELECT * FROM performance WHERE list_contains(?, loan_id) ORDER BY loan_id, mob", [ids]) if ids else pd.DataFrame()
    ev = q("SELECT * FROM events WHERE list_contains(?, loan_id) ORDER BY event_date", [ids]) if ids else pd.DataFrame()
    col = q("SELECT * FROM collateral WHERE list_contains(?, loan_id)", [ids]) if ids else pd.DataFrame()
    return {"client": records(cl)[0], "applications": records(apps), "loans": records(loans),
            "performance": records(perf), "events": records(ev), "collateral": records(col)}


REFERENCE_DATE = "2026-12-31"   # ultima luna observata a portofoliului; "azi" pentru o cerere noua


def _internal_history(loans: pd.DataFrame, active: pd.DataFrame, ids: list, ref: str) -> dict:
    """Istoricul intern la data de referinta, cu aceleasi definitii ca in generatorul v2 (tabelul internal_exposure):
    soldul si ratele creditelor active, ponderea lunilor fara intarziere, lunile de la ultimul credit."""
    if not ids:
        return {"client_relationship": "nou", "internal_loans_count": 0, "internal_active_loans": 0,
                "internal_balance": 0.0, "internal_monthly_payment": 0.0, "internal_ever_default": False}
    act_ids = active["loan_id"].tolist()
    perf = q("""SELECT AVG(CASE WHEN dpd = 0 THEN 1.0 ELSE 0.0 END) ontime FROM performance
                WHERE list_contains(?, loan_id) AND snapshot_date <= CAST(? AS DATE)""", [ids, ref]).iloc[0]
    bal = q("""SELECT SUM(balance) b FROM (SELECT loan_id, arg_max(balance, mob) balance FROM performance
               WHERE list_contains(?, loan_id) AND snapshot_date <= CAST(? AS DATE) GROUP BY loan_id)""",
            [act_ids, ref]).iloc[0]["b"] if act_ids else 0.0
    last = pd.Timestamp(loans["disbursement_date"].max())
    r = pd.Timestamp(ref)
    return {
        "client_relationship": "activ" if act_ids else "revenit",
        "internal_loans_count": len(ids), "internal_active_loans": len(act_ids),
        "internal_balance": round(float(bal or 0.0), 2),
        "internal_monthly_payment": round(float(active["monthly_payment"].sum()), 2) if act_ids else 0.0,
        "internal_ontime_share": None if pd.isna(perf["ontime"]) else round(float(perf["ontime"]), 4),
        "months_since_last_loan": (r.year - last.year) * 12 + r.month - last.month,
        "internal_ever_default": bool(loans["default_12m"].fillna(False).astype(bool).any()),
    }


def client_profile(client_id: str, ref: str = REFERENCE_DATE, partial: bool = False) -> dict:
    """Statutul unui client la data de referinta si istoricul intern, pentru completarea automata a cererii.

    Statut: "nou" (nicio cerere la noi), "cunoscut" (cereri, dar niciun credit acordat), "fost" (credite, toate
    inchise) sau "activ" (cel putin un credit in curs). Granularitate: un rezultat = un client.
    partial=True (model pe setul v2) adauga istoricul intern detaliat (sold, rate, plata la timp, relatia).
    """
    cid = client_id.strip().upper()
    cl = q("SELECT * FROM clients WHERE client_id = ?", [cid])
    if cl.empty:
        prefill = {"prev_applications_internal": 0, "prev_max_dpd_internal": "nou", "refusals_12m": 0,
                   "restructured_24m": False, "ever_stage23": False}
        if partial:
            prefill.update(_internal_history(pd.DataFrame(), pd.DataFrame(), [], ref))
        return {"client_id": cid, "found": False, "status": "nou",
                "status_label": "Client nou: nu are cereri sau credite la noi", "prefill": prefill}
    c = records(cl)[0]
    apps = q("""SELECT COUNT(*) n, SUM(CASE WHEN decision = 'Refuzat' THEN 1 ELSE 0 END) refuzate,
                       SUM(CASE WHEN decision = 'Refuzat' AND application_date > CAST(? AS DATE) - INTERVAL 365 DAY
                                THEN 1 ELSE 0 END) refuzuri_12m, MAX(application_date) ultima_cerere
                FROM applications WHERE client_id = ?""", [ref, cid]).iloc[0]
    loans = q("""SELECT loan_id, product, loan_amnt, disbursement_date, maturity_date, monthly_payment, status_end_window,
                        default_12m, status_end_window = 'Activ' AND maturity_date > CAST(? AS DATE) activ
                 FROM loans WHERE client_id = ? ORDER BY disbursement_date""", [ref, cid])
    ids = loans["loan_id"].tolist()
    if ids:
        perf = q("SELECT MAX(dpd) max_dpd, MAX(ifrs_stage) max_stage FROM performance WHERE list_contains(?, loan_id)", [ids]).iloc[0]
        restr = int(q("""SELECT COUNT(*) n FROM events WHERE list_contains(?, loan_id) AND event_type = 'restructurare'
                         AND event_date > CAST(? AS DATE) - INTERVAL 730 DAY""", [ids, ref]).iloc[0]["n"])
        dpd = float(perf["max_dpd"] or 0)
        dpd_bucket = "0" if dpd <= 0 else "1-30" if dpd <= 30 else "31-60" if dpd <= 60 else "60+"
        stage23 = bool((perf["max_stage"] or 1) >= 2)
    else:
        dpd, dpd_bucket, stage23, restr = 0.0, "nou", False, 0
    active = loans[loans["activ"]]
    n_def = int(loans["default_12m"].sum()) if ids else 0
    if not active.empty:
        status, label = "activ", f"Client activ: {len(active)} credit(e) in curs la noi"
    elif ids:
        status, label = "fost", f"Fost client: {len(ids)} credit(e), toate inchise"
    else:
        status, label = "cunoscut", f"Client cunoscut: {int(apps['n'])} cerere(i) anterioare, niciun credit acordat"
    if n_def:
        label += f"; istoric de neplata la {n_def} credit(e)"
    birth = pd.Timestamp(c["birth_date"])
    age = int((pd.Timestamp(ref) - birth).days // 365.25)
    prefill = {
        "person_age": age, "marital_status": c["marital_status"], "dependents_under18": int(c["dependents_under18"]),
        "dependents_over18": int(c["dependents_over18"]), "region": c["region"], "locality_type": c["locality_type"],
        "is_resident": bool(c["is_resident"]), "employment_type": c["employment_type"],
        "is_blacklisted": bool(c["is_blacklisted"]), "prev_applications_internal": int(apps["n"]),
        "prev_max_dpd_internal": dpd_bucket, "refusals_12m": int(apps["refuzuri_12m"] or 0),
        "restructured_24m": restr > 0, "ever_stage23": stage23,
    }
    if partial:
        # setul v2: istoricul intern separat; motorul aduna ratele interne la datoriile externe
        prefill.update(_internal_history(loans, active, ids, ref))
    elif not active.empty:   # setul v1: ratele creditelor active la noi intra in platile lunare existente
        prefill["existing_debt_payment"] = round(float(active["monthly_payment"].sum()), 2)
    return {
        "client_id": cid, "found": True, "status": status, "status_label": label, "reference_date": ref,
        "summary": {"cereri": int(apps["n"]), "refuzate": int(apps["refuzate"] or 0), "credite": len(ids),
                    "credite_active": int(len(active)), "credite_cu_neplata": n_def, "intarziere_maxima_zile": dpd,
                    "ultima_cerere": None if pd.isna(apps["ultima_cerere"]) else str(apps["ultima_cerere"])[:10],
                    "rate_lunare_active": round(float(active["monthly_payment"].sum()), 2) if not active.empty else 0.0},
        "prefill": prefill,
    }


def application(app_id: str) -> dict | None:
    df = q("SELECT * FROM model_dataset WHERE application_id = ?", [app_id.strip().upper()])
    return records(df)[0] if not df.empty else None


# --------------------------------------------------------------------------- antifrauda si reject inference
def fraud_queue(min_score: int, only_anomaly: bool, limit: int = 200) -> dict:
    cond = ["(md.fraud_score >= ? OR s.anomaly_flag)"] if not only_anomaly else ["s.anomaly_flag"]
    args = [min_score] if not only_anomaly else []
    rows = q(f"""
        SELECT md.application_id, md.client_id, md.application_date, md.channel, md.product, md.loan_amnt,
               md.fraud_score, s.anomaly_score, s.anomaly_flag, s.pd_ensemble, md.decision,
               md.flag_shared_phone, md.flag_shared_guarantor, md.flag_multi_approvals_3d,
               md.flag_partner_complaints, md.flag_holiday_application, md.flag_recent_refusal, md.flag_online_application
        FROM model_dataset md JOIN scores s USING (application_id)
        WHERE {' AND '.join(cond)} ORDER BY s.anomaly_score DESC LIMIT ?""", args + [limit])
    eff = q("""
        SELECT md.fraud_score, COUNT(*) n, AVG(CAST(md.gt_is_fraud AS INT)) fraud_rate,
               AVG(CASE WHEN s.anomaly_flag THEN 1 ELSE 0 END) anomaly_share
        FROM model_dataset md JOIN scores s USING (application_id) GROUP BY 1 ORDER BY 1""")
    det = q("""
        SELECT AVG(CASE WHEN s.anomaly_flag THEN CAST(md.gt_is_fraud AS INT) END) precision_anomaly,
               SUM(CASE WHEN s.anomaly_flag AND md.gt_is_fraud THEN 1 ELSE 0 END) / NULLIF(SUM(CAST(md.gt_is_fraud AS INT)), 0) recall_anomaly,
               AVG(CASE WHEN md.fraud_score >= 4 THEN CAST(md.gt_is_fraud AS INT) END) precision_rules,
               SUM(CASE WHEN md.fraud_score >= 4 AND md.gt_is_fraud THEN 1 ELSE 0 END) / NULLIF(SUM(CAST(md.gt_is_fraud AS INT)), 0) recall_rules
        FROM model_dataset md JOIN scores s USING (application_id)""")
    return {"queue": records(rows), "by_fraud_score": records(eff), "detection": records(det)[0]}


def reject_inference() -> dict:
    """Compara neplata estimata de model la refuzati cu neplata reala (adevarul de baza, disponibil doar sintetic)."""
    df = q("""
        SELECT md.decision, COUNT(*) n, AVG(s.pd_ensemble) model_pd, AVG(md.incumbent_pd) incumbent_pd,
               AVG(CAST(md.gt_true_default_12m AS INT)) true_default, AVG(md.gt_true_pd) true_pd
        FROM model_dataset md JOIN scores s USING (application_id) GROUP BY 1 ORDER BY 1""")
    by_reason = q("""
        SELECT md.refusal_reason reason, COUNT(*) n, AVG(s.pd_ensemble) model_pd,
               AVG(CAST(md.gt_true_default_12m AS INT)) true_default
        FROM model_dataset md JOIN scores s USING (application_id)
        WHERE md.decision = 'Refuzat' GROUP BY 1 ORDER BY 2 DESC""")
    return {"by_decision": records(df), "refused_by_reason": records(by_reason)}

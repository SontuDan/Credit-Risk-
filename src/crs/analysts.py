"""Performanta analistilor: jurnalul istoric (sintetic, din data/synthetic/v2; CRS_DATA_DIR) si activitatea reala din platforma.

Granularitatea sursei istorice: un rand din analyst_reviews = o examinare manuala a unei cereri.
Indicatorii se calculeaza pe analist (si pe luna pentru evolutie). Rata de neplata se masoara doar la
creditele acordate (tinta observata). "Neplata reala la refuzati" foloseste adevarul de
baza al generatorului si exista doar pentru ca datele sunt sintetice; in realitate nu se pot observa.
"Puterea de separare" = neplata reala la refuzati / neplata la aprobati: peste 1, analistul refuza mai ales
clientii care chiar nu ar fi platit; sub 1, refuza clienti buni si aproba clienti rai.
"""
from __future__ import annotations

from . import data, store

METRICS_SQL = """
    COUNT(*) dosare,
    AVG(CASE WHEN r.analyst_decision = 'Aprobat' THEN 1.0 ELSE 0.0 END) rata_aprobare,
    AVG(CASE WHEN r.is_disbursed THEN CAST(r.observed_default_12m AS INT) END) neplata_aprobati,
    AVG(CASE WHEN r.analyst_decision = 'Refuzat' THEN CAST(r.true_default_12m AS INT) END) neplata_reala_refuzati,
    MEDIAN(r.handling_minutes) minute_mediane,
    AVG(r.turnaround_hours) ore_medii_raspuns,
    AVG(CASE WHEN r.turnaround_hours <= 24 THEN 1.0 ELSE 0.0 END) sla_24h,
    AVG(CASE WHEN r.docs_requested THEN 1.0 ELSE 0.0 END) rata_documente,
    AVG(CASE WHEN r.override THEN 1.0 ELSE 0.0 END) rata_abatere_model,
    AVG(r.model_pd) pd_mediu_model
"""


def available() -> bool:
    try:
        data.q("SELECT 1 FROM analyst_reviews LIMIT 1")
        return True
    except Exception:  # vederea lipseste pana la rularea src/synth/analysts.py
        return False


def _where(date_from: str | None, date_to: str | None, region: str | None) -> tuple[str, list]:
    cond, args = ["1=1"], []
    if date_from:
        cond.append("r.received_ts >= CAST(? AS TIMESTAMP)")
        args.append(date_from)
    if date_to:
        cond.append("r.received_ts < CAST(? AS TIMESTAMP) + INTERVAL 1 DAY")
        args.append(date_to)
    if region:
        cond.append("r.region = ?")
        args.append(region)
    return " AND ".join(cond), args


def summary(date_from: str | None = None, date_to: str | None = None, region: str | None = None) -> dict:
    w, a = _where(date_from, date_to, region)
    per = data.q(f"""
        SELECT r.analyst_id, an.analyst_name, an.region, CAST(an.hired_date AS VARCHAR) hired_date, CAST(an.left_date AS VARCHAR) left_date,
               COUNT(DISTINCT strftime(r.received_ts, '%Y-%m')) luni_active, {METRICS_SQL}
        FROM analyst_reviews r JOIN analysts an USING (analyst_id) WHERE {w}
        GROUP BY ALL ORDER BY dosare DESC""", a)
    team = data.q(f"SELECT {METRICS_SQL} FROM analyst_reviews r WHERE {w}", a)
    per["dosare_pe_luna"] = per["dosare"] / per["luni_active"].clip(lower=1)
    # Puterea de separare: de cate ori e mai mare neplata reala la refuzati decat la aprobati (>1 = refuza bine).
    for df in (per, team):
        df["putere_separare"] = df["neplata_reala_refuzati"] / df["neplata_aprobati"]
    return {"analysts": data.records(per.round(5)), "team": data.records(team.round(5))[0]}


def monthly(date_from: str | None = None, date_to: str | None = None, region: str | None = None) -> list[dict]:
    w, a = _where(date_from, date_to, region)
    return data.records(data.q(f"""
        SELECT strftime(r.received_ts, '%Y-%m') luna, r.analyst_id, COUNT(*) dosare,
               AVG(CASE WHEN r.analyst_decision = 'Aprobat' THEN 1.0 ELSE 0.0 END) rata_aprobare,
               MEDIAN(r.handling_minutes) minute_mediane,
               AVG(CASE WHEN r.turnaround_hours <= 24 THEN 1.0 ELSE 0.0 END) sla_24h
        FROM analyst_reviews r WHERE {w} GROUP BY 1, 2 ORDER BY 1, 2""", a).round(5))


def cases(analyst_id: str, limit: int = 100) -> list[dict]:
    return data.records(data.q("""
        SELECT r.review_id, r.application_id, r.received_ts, r.decided_ts, r.product, r.loan_amnt,
               r.handling_minutes, r.turnaround_hours, r.docs_requested, r.model_pd, r.model_recommendation,
               r.analyst_decision, r.override, r.is_disbursed, r.observed_default_12m
        FROM analyst_reviews r WHERE r.analyst_id = ? ORDER BY r.received_ts DESC LIMIT ?""",
                               [analyst_id.upper(), min(int(limit), 1000)]))


def live() -> list[dict]:
    """Activitatea reala a utilizatorilor platformei (baza SQLite a aplicatiei)."""
    return store.user_activity()

"""Asistentul AI: intrebari despre portofoliu (SQL doar de citire) si explicatii ale deciziilor.

Foloseste un model local prin Ollama (gratuit, datele nu parasesc serverul). Daca Ollama nu ruleaza,
asistentul functioneaza in modul de rezerva: intrebari recunoscute dupa cuvinte-cheie si explicatii din sabloane.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from . import data
from .ml.features import VALUE_LABELS_RO
from .settings import LLM_TIMEOUT, OLLAMA_MODEL, OLLAMA_URL

ALLOWED_TABLES = {"model_dataset", "applications", "clients", "loans", "performance", "events", "collateral", "scores",
                  "analysts", "analyst_reviews", "bureau_reports", "income_sources", "guarantors", "application_collateral"}
FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|import|install|load|"
                       r"pragma|call|set|reset|checkpoint|vacuum|use|summarize|describe|glob|getenv|query|query_table|"
                       r"read_\w+|\w+_scan|\w+_attach|parquet_\w+|duckdb_\w+|sniff_csv)\b", re.I)

SCHEMA_HINT = """Tabele DuckDB disponibile (doar citire):
model_dataset(application_id, client_id, application_date, channel, product, loan_intent, loan_grade, loan_amnt,
  term_months, currency, person_age, person_income, income_confirmed, dsti, fraud_score, decision, refusal_reason,
  region, locality_type, employment_type, gender, is_disbursed, target_default_12m, loan_id,
  income_verified, bureau_report_available, has_collateral, collateral_type, collateral_appraised, ltv_appraised,
  collateral_coverage, has_guarantor, dossier_completeness, client_relationship)
  (setul v2: client_relationship in ('nou','activ','revenit'); dossier_completeness intre 0 si 1)
bureau_reports(application_id, report_date, available, inquiries_6m, active_loans, total_monthly_payment, max_dpd_12m,
  default_on_file)
income_sources(application_id, source_type, is_main, declared_annual, confirmed_annual, confirmation_method)
guarantors(application_id, relation, guarantor_income, guarantor_age)
application_collateral(application_id, collateral_type, collateral_label, declared_value, appraised_value, haircut)
scores(application_id, pd_ensemble, score, grade, anomaly_score, anomaly_flag)
loans(loan_id, application_id, client_id, disbursement_date, product, loan_amnt, term_months, interest_rate,
  default_12m, default_month, lgd_realized, status_end_window, main_collateral_type, ltv)
performance(loan_id, mob, snapshot_date, balance, dpd, dpd_bucket, par30, par90, bnm_category, ifrs_stage, status)
analysts(analyst_id, analyst_name, region, hired_date, left_date)
analyst_reviews(review_id, application_id, analyst_id, received_ts, decided_ts, handling_minutes, turnaround_hours,
  docs_requested, analyst_decision, is_disbursed, observed_default_12m, model_pd, model_recommendation, override)
  (o examinare manuala; analyst_decision in ('Aprobat','Refuzat'); numele analistului se ia prin JOIN cu analysts)
Valori: decision in ('Aprobat si acordat','Aprobat neacordat','Refuzat'); product in ('Consum','Online Cash','Auto',
'HIL','Business','Refinantare'); region in ('Chisinau','Nord','Centru','Sud','UTA Gagauzia');
channel in ('filiala','online','partener') (litere mici); employment_type in ('salariat','independent','pensionar',
'fara_loc_de_munca'); locality_type in ('urban','rural'); loan_grade in ('A'..'G'); currency in ('MDL','EUR');
loan_intent in ('EDUCATION','MEDICAL','VENTURE','PERSONAL','HOMEIMPROVEMENT','DEBTCONSOLIDATION').
Valorile text se scriu exact ca mai sus (aceleasi litere mari si mici).
Reguli: rata de aprobare = AVG(CASE WHEN decision <> 'Refuzat' THEN 1.0 ELSE 0.0 END) pe TOATE cererile din
model_dataset (fara filtrul is_disbursed); numarul de dosare ale unui analist = COUNT(*) din analyst_reviews;
rata de neplata = AVG(CAST(target_default_12m AS INT)) din model_dataset WHERE is_disbursed (fara JOIN);
creditele acordate = model_dataset WHERE is_disbursed; foloseste JOIN doar daca este indispensabil si atunci
prefixeaza fiecare coloana cu numele tabelului; anul = year(application_date)."""

FALLBACK_QUERIES = [
    (("aprobare", "produs"), "Rata de aprobare pe produs",
     "SELECT product, COUNT(*) cereri, ROUND(AVG(CASE WHEN decision <> 'Refuzat' THEN 1 ELSE 0 END), 4) rata_aprobare "
     "FROM model_dataset GROUP BY 1 ORDER BY 2 DESC"),
    (("neplat", "produs"), "Rata de neplata pe produs (credite acordate)",
     "SELECT product, COUNT(*) credite, ROUND(AVG(CAST(target_default_12m AS INT)), 4) rata_neplata "
     "FROM model_dataset WHERE is_disbursed GROUP BY 1 ORDER BY 3 DESC"),
    (("neplat", "regiun"), "Rata de neplata pe regiune",
     "SELECT region, COUNT(*) credite, ROUND(AVG(CAST(target_default_12m AS INT)), 4) rata_neplata "
     "FROM model_dataset WHERE is_disbursed GROUP BY 1 ORDER BY 3 DESC"),
    (("neplat", "an"), "Rata de neplata pe an",
     "SELECT year(application_date) an, ROUND(AVG(CAST(target_default_12m AS INT)), 4) rata_neplata "
     "FROM model_dataset WHERE is_disbursed GROUP BY 1 ORDER BY 1"),
    (("motiv", "refuz"), "Motivele refuzului",
     "SELECT refusal_reason, COUNT(*) n FROM model_dataset WHERE decision = 'Refuzat' GROUP BY 1 ORDER BY 2 DESC"),
    (("clas", "risc"), "Distributia pe clase de risc ale modelului",
     "SELECT grade, COUNT(*) n, ROUND(AVG(pd_ensemble), 4) pd_mediu FROM scores GROUP BY 1 ORDER BY 1"),
    (("frauda",), "Cereri cu scor antifrauda ridicat",
     "SELECT fraud_score, COUNT(*) n FROM model_dataset GROUP BY 1 ORDER BY 1"),
    (("analist",), "Activitatea analistilor in examinarea manuala",
     "SELECT a.analyst_name analist, COUNT(*) dosare, ROUND(AVG(CASE WHEN r.analyst_decision = 'Aprobat' THEN 1 ELSE 0 END), 4) rata_aprobare, "
     "ROUND(AVG(CASE WHEN r.is_disbursed THEN CAST(r.observed_default_12m AS INT) END), 4) rata_neplata, "
     "ROUND(MEDIAN(r.handling_minutes), 1) minute_mediane FROM analyst_reviews r JOIN analysts a USING (analyst_id) "
     "GROUP BY 1 ORDER BY 2 DESC"),
    (("volum",), "Volumul creditelor acordate pe an",
     "SELECT year(disbursement_date) an, COUNT(*) credite, ROUND(SUM(loan_amnt), 0) volum FROM loans GROUP BY 1 ORDER BY 1"),
]


def ollama_available() -> bool:
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=2) as r:
            tags = json.loads(r.read())
        wanted = OLLAMA_MODEL if ":" in OLLAMA_MODEL else f"{OLLAMA_MODEL}:latest"
        return any(m.get("name") == wanted for m in tags.get("models", []))
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _generate(prompt: str, system: str, temperature: float = 0.1, max_tokens: int = 400) -> str:
    """Un singur raspuns de la modelul local. Lungimea este limitata, iar eventualul bloc de rationament
    (<think>...</think>) al modelelor care gandesc este eliminat."""
    body = json.dumps({"model": OLLAMA_MODEL, "stream": False, "think": False,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                       "options": {"temperature": temperature, "num_predict": max_tokens}}).encode()
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as r:
        text = json.loads(r.read())["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def extract_sql(text: str) -> str:
    """Scoate interogarea din raspunsul modelului: din blocul ```sql``` daca exista, altfel de la primul SELECT/WITH."""
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    if m:
        text = m.group(1)
    m = re.search(r"\b(select|with)\b.*", text, re.S | re.I)
    return (m.group(0) if m else text).strip().rstrip(";").strip()


def safe_sql(sql: str) -> str:
    s = sql.strip().strip(";").strip()
    s = re.sub(r"^```(sql)?|```$", "", s, flags=re.I).strip()
    if not re.match(r"^(select|with)\b", s, re.I) or ";" in s or FORBIDDEN.search(s):
        raise ValueError("Sunt permise doar interogari SELECT simple asupra tabelelor platformei.")
    if re.search(r"\b(from|join)\s*['\"(]", s, re.I) or re.search(r"\b(from|join)\s+[a-z_]+\s*\(", s, re.I):
        raise ValueError("Nu sunt permise fisiere sau functii-tabel in clauza FROM.")
    # "FROM" din EXTRACT(YEAR FROM data), TRIM(x FROM y), SUBSTRING(x FROM 1) nu desemneaza un tabel;
    # se elimina doar pentru detectarea tabelelor (subinterogarile din aceste functii raman verificate).
    scan = re.sub(r"\b(extract|trim|substring)\s*\(([^()]*?)\bfrom\b", r"\1(\2 ", s, flags=re.I)
    used = {t.lower() for t in re.findall(r"\b(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)", scan, re.I)}
    ctes = {t.lower() for t in re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", s, re.I)}
    bad = used - ALLOWED_TABLES - ctes
    if bad:
        raise ValueError(f"Tabele nepermise: {sorted(bad)}")
    if not re.search(r"\blimit\s+\d+", s, re.I):
        s += " LIMIT 200"
    return s


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def _fmt_value(col: str, v, as_rate: bool) -> str:
    if as_rate:
        return f"{v * 100:.2f}%".replace(".", ",")
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{int(v):,}".replace(",", ".")


def summarize(rows: list[dict]) -> str:
    """Rezumat in romana construit direct din randurile rezultatului (fara model de limbaj)."""
    if not rows:
        return "Interogarea nu a intors niciun rand."
    cols = list(rows[0])
    num_cols = [c for c in cols if all(_is_num(r[c]) or r[c] is None for r in rows) and any(_is_num(r[c]) for r in rows)]
    label_cols = [c for c in cols if c not in num_cols]
    if not num_cols:
        return f"Rezultat: {len(rows)} randuri; vezi tabelul."
    vcol = num_cols[-1]
    vals = [r[vcol] for r in rows if _is_num(r[vcol])]
    as_rate = bool(re.search(r"rat|rate|share|pct|prop", vcol, re.I)) and max(vals) <= 1 and min(vals) >= 0
    if len(rows) == 1:
        return "Rezultat: " + "; ".join(
            f"{c} = {_fmt_value(c, rows[0][c], as_rate and c == vcol) if _is_num(rows[0][c]) else rows[0][c]}" for c in cols) + "."
    # eticheta: o coloana text sau, daca nu exista, prima coloana numerica diferita de valoare (de ex. anul)
    lcol = label_cols[0] if label_cols else next((c for c in cols if c != vcol), None)
    valid = [r for r in rows if _is_num(r[vcol])]
    hi, lo = max(valid, key=lambda r: r[vcol]), min(valid, key=lambda r: r[vcol])
    if lcol is None:
        return (f"{len(rows)} randuri. Pentru {vcol}, valoarea maxima este {_fmt_value(vcol, hi[vcol], as_rate)}, "
                f"iar cea minima {_fmt_value(vcol, lo[vcol], as_rate)}. Valorile complete sunt in tabel.")
    return (f"{len(rows)} randuri. Cea mai mare valoare pentru {vcol}: {hi[lcol]} ({_fmt_value(vcol, hi[vcol], as_rate)}); "
            f"cea mai mica: {lo[lcol]} ({_fmt_value(vcol, lo[vcol], as_rate)}). Valorile complete sunt in tabel.")


def ensure_group_cols(sql: str) -> str:
    """Daca interogarea grupeaza dupa o coloana pe care nu o selecteaza, o adauga la inceputul SELECT,
    ca rezultatul sa poata fi citit (altfel apar valori fara eticheta)."""
    m = re.search(r"^\s*select\s+(distinct\s+)?(.*?)\s+from\s", sql, re.I | re.S)
    g = re.search(r"\bgroup\s+by\s+(.*?)(\border\s+by\b|\bhaving\b|\blimit\b|$)", sql, re.I | re.S)
    if not m or not g:
        return sql
    select_list = m.group(2)
    missing = []
    for expr in (e.strip() for e in g.group(1).split(",")):
        if not expr or expr.isdigit():
            continue
        bare = expr.split(".")[-1]
        if not re.search(rf"\b{re.escape(bare)}\b", select_list, re.I):
            missing.append(expr)
    if not missing:
        return sql
    start = m.start(2)
    return sql[:start] + ", ".join(missing) + ", " + sql[start:]


# Jurnalul analistilor este vizibil doar rolurilor admin si analist (la fel ca pagina Performanta analistilor).
LEAD_TABLES = re.compile(r"\banalyst(s|_reviews)\b", re.I)
LEAD_ROLES = {"admin", "analist"}
NO_LEAD = "Datele despre performanta analistilor sunt disponibile doar rolurilor administrator si analist."


def _run_llm_sql(sql: str, role: str = "admin") -> tuple[list, str | None, str]:
    """Trece interogarea prin filtrul de siguranta si o executa. Intoarce (randuri, eroare, SQL-ul executat).
    Eroarea filtrului este marcata cu RESPINS si nu se trimite modelului pentru corectare."""
    try:
        safe = safe_sql(ensure_group_cols(sql))
    except ValueError as e:
        return [], f"RESPINS: {e}", sql
    if role not in LEAD_ROLES and LEAD_TABLES.search(safe):
        return [], f"RESPINS: {NO_LEAD}", sql
    try:
        return data.records(data.q_sandbox(safe)), None, safe
    except Exception as e:  # eroare a motorului SQL (coloana inexistenta, ambiguitate etc.)
        return [], str(e), safe


def ask(question: str, role: str = "admin") -> dict:
    llm_error = None
    if ollama_available():
        try:
            sql = extract_sql(_generate(
                f"Intrebare: {question}\nScrie o singura interogare SQL DuckDB care raspunde. "
                "Grupeaza dupa dimensiunea ceruta in intrebare. Raspunde doar cu SQL, fara explicatii.",
                "Esti un analist de risc de credit. " + SCHEMA_HINT, max_tokens=300))
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            llm_error = f"Modelul local nu a raspuns ({type(e).__name__}); s-a folosit modul de rezerva."
        else:
            rows, err, sql = _run_llm_sql(sql, role)
            if err and not err.startswith("RESPINS"):
                # o singura incercare de corectare: modelul primeste eroarea motorului SQL
                try:
                    sql = extract_sql(_generate(
                        f"Intrebare: {question}\nInterogarea:\n{sql}\na dat eroarea:\n{err[:400]}\n"
                        "Scrie interogarea corectata. Raspunde doar cu SQL.",
                        "Esti un analist de risc de credit. " + SCHEMA_HINT, max_tokens=300))
                    rows, err, sql = _run_llm_sql(sql, role)
                except (urllib.error.URLError, OSError, ValueError, KeyError):
                    pass
            if err:  # interogare respinsa de filtru sau eronata: o raportam, nu o executam
                return {"mode": "llm", "model": OLLAMA_MODEL, "question": question, "sql": sql,
                        "error": err.removeprefix("RESPINS: "), "rows": []}
            # Modelul traduce doar intrebarea in SQL; rezumatul se construieste determinist din rezultat,
            # deci nicio cifra din raspuns nu provine din text generat.
            return {"mode": "llm", "model": OLLAMA_MODEL, "question": question, "sql": sql, "rows": rows,
                    "answer": summarize(rows)}
    ql = question.lower()
    for keys, title, sql in FALLBACK_QUERIES:
        if all(k in ql for k in keys):
            if role not in LEAD_ROLES and LEAD_TABLES.search(sql):
                return {"mode": "rezerva", "question": question, "rows": [], "error": NO_LEAD}
            rows = data.records(data.q_sandbox(sql))
            return {"mode": "rezerva", "question": question, "title": title, "sql": sql, "llm_error": llm_error,
                    "rows": rows, "answer": f"{title} (interogare predefinita). {summarize(rows)}"}
    return {"mode": "rezerva", "question": question, "rows": [], "llm_error": llm_error,
            "answer": (llm_error or "Modelul AI local nu este pornit.") + " Intrebari recunoscute: " +
                      "; ".join(t for _k, t, _s in FALLBACK_QUERIES) + "."}


def explain_decision(result: dict) -> dict:
    """Text explicativ al deciziei, bazat strict pe motivele SHAP calculate de motor."""
    r = result.get("reasons", {})

    def val(v, feature=None):
        if feature in VALUE_LABELS_RO and str(v) in VALUE_LABELS_RO[feature]:
            return VALUE_LABELS_RO[feature][str(v)]
        if v is None or (isinstance(v, float) and v != v):
            return "necunoscut"
        if isinstance(v, bool):
            return "da" if v else "nu"
        if feature in ("dsti", "own_contribution_pct", "income_confirmed_ratio") and isinstance(v, (int, float)):
            return f"{v * 100:.1f}%".replace(".", ",")
        if feature == "loan_int_rate" and isinstance(v, (int, float)):
            return f"{v:.2f}%".replace(".", ",")
        if isinstance(v, float):
            return f"{v:,.0f}".replace(",", ".") if v.is_integer() else f"{v:.2f}".replace(".", ",")
        return str(v)

    up = ", ".join(f"{i['label']} ({val(i['value'], i.get('feature'))})" for i in r.get("increase", [])[:4]) or "niciun factor major"
    down = ", ".join(f"{i['label']} ({val(i['value'], i.get('feature'))})" for i in r.get("decrease", [])[:3]) or "niciun factor major"
    kos = [k["rule"] for k in result.get("knockouts", []) if k["failed"]]
    docs = [f"{d['document']} ({d['condition']})" if d.get("condition") else d["document"]
            for d in result.get("missing_documents", [])]
    template = (f"Decizie: {result['decision']}. Probabilitatea estimata de neplata este {result['pd'] * 100:.2f}% "
                f"(scor {result['score']}, clasa {result['grade']}). "
                + (f"Reguli de eliminare incalcate: {'; '.join(kos)}. " if kos else "")
                + f"Factorii care cresc riscul: {up}. Factorii care reduc riscul: {down}."
                + (f" Documente necesare: {'; '.join(docs)}." if docs else ""))
    if not ollama_available():
        return {"mode": "sablon", "text": template}
    # modelul primeste valorile deja traduse (chirie, nu RENT), ca sa nu repete codurile interne in text
    def fact(i):
        return {"factor": i["label"], "valoare": val(i["value"], i.get("feature"))}
    facts = json.dumps({"decizie": result["decision"], "probabilitate_neplata": f"{result['pd'] * 100:.2f}%".replace(".", ","),
                        "scor": result["score"], "clasa": result["grade"], "reguli_incalcate": kos,
                        "factori_risc": [fact(i) for i in r.get("increase", [])[:5]],
                        "factori_favorabili": [fact(i) for i in r.get("decrease", [])[:3]], "documente_necesare": docs},
                       ensure_ascii=False, default=str)
    try:
        text = _generate(f"Date: {facts}\nScrie pentru client o explicatie clara in limba romana (3-5 propozitii) "
                         "a deciziei. Mentioneaza NUMAI factorii din listele factori_risc si factori_favorabili, iar daca exista "
                         "documente_necesare, spune ce documente trebuie aduse si conditia lor; "
                         "cu denumirea lor; nu adauga alti factori, presupuneri sau cifre care nu sunt in date.",
                         "Esti ofiter de credit. Explici decizii conform GDPR art. 22.", 0.3, max_tokens=350)
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return {"mode": "sablon", "text": template}
    return {"mode": "llm", "model": OLLAMA_MODEL, "text": text, "facts_template": template}

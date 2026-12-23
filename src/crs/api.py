"""Serverul API al platformei Credit Risk Studio (FastAPI).

Pornire (din radacina proiectului):
    .venv\\Scripts\\python.exe -m uvicorn crs.api:app --app-dir src --host 127.0.0.1 --port 8000
Documentatia interactiva: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import io
import json
import time
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Any

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analysts, assistant, data, monitor, scenarios, store
from .engine import CATEGORY_VALUES, DEFAULTS, INTERNAL_FIELDS, PRODUCT_TERMS, get_engine
from .ml.features import LABELS_RO
from .settings import MODELS_DIR, POLICY, WEB_DIR

DEFAULT_SNAPSHOT = "2026-12-31"   # ultima luna observata a portofoliului (creditele din 2025 au 12 luni de istoric)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    store.init_db()
    get_engine()          # incarca modelele o singura data
    data.cursor()         # pregateste vederile DuckDB
    yield


app = FastAPI(title="Credit Risk Studio API", version="1.0",
              description="Evaluarea riscului de credit: ansamblu ML, explicatii, portofoliu, monitorizare.",
              lifespan=lifespan)


# --------------------------------------------------------------------------- autentificare
def any_client(authorization: Annotated[str | None, Header()] = None,
               x_api_key: Annotated[str | None, Header()] = None) -> dict:
    """Utilizator autentificat prin sesiune sau sistem extern autentificat prin cheie API."""
    if x_api_key:
        name = store.check_api_key(x_api_key)
        if name:
            return {"username": f"api:{name}", "role": "api"}
    if authorization and authorization.lower().startswith("bearer "):
        s = store.session(authorization[7:])
        if s:
            return {**s, "token": authorization[7:]}
    raise HTTPException(401, "Autentificare necesara")


def require(*roles):
    def dep(user: dict = Depends(any_client)) -> dict:
        if user["role"] not in roles:
            if user["role"] == "api":
                raise HTTPException(403, "Cheia API permite doar scorarea cererilor (score, whatif, explain, batch)")
            raise HTTPException(403, "Rolul dumneavoastra nu are acces la aceasta functie")
        return user
    return dep


# Client: oricine autentificat, inclusiv o cheie API (doar endpointurile de scorare).
# User: doar persoane autentificate; cheile API nu vad portofoliul, datele clientilor, coada sau auditul.
Client = Annotated[dict, Depends(any_client)]
User = Annotated[dict, Depends(require("admin", "analist", "ofiter"))]
Admin = Annotated[dict, Depends(require("admin"))]
Officer = Annotated[dict, Depends(require("admin", "ofiter"))]

# Protectie la ghicirea parolei: dupa 5 incercari gresite contul se blocheaza 5 minute.
_FAILED: dict[str, list[float]] = {}
MAX_FAILS, LOCK_SECONDS = 5, 300


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


@app.post("/api/v1/auth/login", tags=["auth"])
def login(body: LoginIn):
    now = time.time()
    key = body.username.strip().lower()
    recent = [t for t in _FAILED.get(key, []) if now - t < LOCK_SECONDS]
    if len(recent) >= MAX_FAILS:
        wait = int(LOCK_SECONDS - (now - recent[0])) // 60 + 1
        raise HTTPException(429, f"Prea multe incercari gresite. Incercati din nou peste {wait} minute.")
    s = store.login(body.username.strip(), body.password)
    if not s:
        _FAILED[key] = recent + [now]
        raise HTTPException(401, "Utilizator sau parola incorecta")
    _FAILED.pop(key, None)
    return s


@app.post("/api/v1/auth/logout", tags=["auth"])
def logout(authorization: Annotated[str | None, Header()] = None):
    if authorization and authorization.lower().startswith("bearer "):
        store.logout(authorization[7:])
    return {"ok": True}


@app.get("/api/v1/auth/me", tags=["auth"])
def me(user: Client):
    return {k: v for k, v in user.items() if k != "token"}


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


@app.post("/api/v1/auth/password", tags=["auth"])
def password(body: PasswordIn, user: User):
    if not store.check_password(user["username"], body.current_password):
        raise HTTPException(400, "Parola curenta este incorecta")
    pw = body.new_password
    if pw != pw.strip() or len(set(pw)) < 4 or not any(c.isdigit() for c in pw) or not any(c.isalpha() for c in pw):
        raise HTTPException(400, "Parola noua trebuie sa aiba cel putin 8 caractere, litere si cifre, fara spatii la capete")
    if pw == body.current_password:
        raise HTTPException(400, "Parola noua trebuie sa fie diferita de cea curenta")
    store.change_password(user["username"], pw, keep_token=user.get("token"))
    return {"ok": True, "note": "Celelalte sesiuni deschise cu vechea parola au fost inchise."}


# --------------------------------------------------------------------------- informatii generale
@app.get("/api/v1/health", tags=["general"])
def health():
    eng = get_engine()
    return {"status": "ok", "model_version": eng.version, "llm_available": assistant.ollama_available()}


@app.get("/api/v1/meta", tags=["general"])
def meta(user: Client):
    eng = get_engine()
    return {"categories": CATEGORY_VALUES, "defaults": eng.defaults, "required": eng.required,
            "feature_set": eng.feature_set, "partial": eng.partial, "product_terms": PRODUCT_TERMS,
            "labels": LABELS_RO, "policy": POLICY, "thresholds": {"approve_below": eng.approve_below,
                                                                    "refer_below": eng.refer_below},
            "model_version": eng.version, "user": {k: v for k, v in user.items() if k != "token"}}


# --------------------------------------------------------------------------- scorare
class ScoreIn(BaseModel):
    application: dict[str, Any] = Field(description=(
        "Campurile cererii. Model pe setul v1 (crs-v2): campurile lipsa primesc valori implicite. Model pe setul v2 "
        "(crs-v3): obligatorii doar product, loan_amnt, term_months, person_age, person_income; celelalte pot lipsi "
        "si raman necunoscute, iar decizia poate fi 'Aprobat conditionat' cu lista missing_documents."))
    reference: str | None = Field(None, description="Referinta externa a cererii (optional)")
    explain_text: bool = False


def with_client_history(app: dict) -> dict:
    """Model pe setul v2: daca cererea are client_id, dar nu are istoricul intern, acesta se ia din baza de date
    (acelasi profil ca butonul „Cod fiscal” din formular). Campurile trimise in cerere au prioritate."""
    cid = app.get("client_id") if isinstance(app, dict) else None
    if not get_engine().partial or not isinstance(cid, str) or any(k in app for k in INTERNAL_FIELDS):
        return app
    cid = cid.strip()
    if not (3 <= len(cid) <= 20) or not cid.replace("-", "").isalnum():
        return app
    prof = data.client_profile(cid, partial=True)
    return {**prof["prefill"], **app} if prof["found"] else app


@app.post("/api/v1/score", tags=["scorare"])
def score(body: ScoreIn, user: Client):
    t0 = time.perf_counter()
    try:
        res = get_engine().score(with_client_history(body.application))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    res["decision_id"] = store.log_decision(user["username"], "api" if user["role"] == "api" else "ui",
                                            body.reference, res)
    if body.explain_text:
        res["explanation"] = assistant.explain_decision(res)
    res["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return res


@app.get("/api/v1/scenarios", tags=["scorare"])
def scenarios_list(user: Client):
    """Cereri de demonstratie, fiecare cu decizia asteptata."""
    return scenarios.public()


@app.post("/api/v1/whatif", tags=["scorare"])
def whatif(body: ScoreIn, user: Client):
    """Ca /score, dar fara jurnalizare si fara alternative (pentru simulatorul interactiv)."""
    try:
        res = get_engine().score(with_client_history(body.application), explain=True, alternatives=False)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return res


@app.post("/api/v1/explain", tags=["scorare"])
def explain(body: ScoreIn, user: Client):
    try:
        res = get_engine().score(with_client_history(body.application), alternatives=False)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return assistant.explain_decision(res)


# Coloanele fara de care o cerere din lot nu poate fi evaluata corect (restul primesc valori implicite).
BATCH_REQUIRED = ["product", "loan_amnt", "term_months", "person_age", "person_income"]


def read_batch_csv(raw: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Citeste CSV-ul unui lot. Separatorul se deduce din antet (',', ';' sau tab); fisierele Excel romanesti
    (';' si virgula zecimala) sunt acceptate. Toate valorile se citesc ca text si sunt validate rand cu rand."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1250")
        except UnicodeDecodeError:
            raise HTTPException(400, "Fisierul nu este un text CSV (codificare necunoscuta)") from None
    if "\x00" in text[:4096]:
        raise HTTPException(400, "Fisierul nu este un CSV (pare fisier binar, de ex. Excel .xlsx: salvati-l ca CSV)")
    header = text.lstrip().split("\n", 1)[0]
    counts = {s: header.count(s) for s in (",", ";", "\t")}
    sep = max(counts, key=counts.get) if max(counts.values()) else ","
    try:
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=True, skipinitialspace=True)
    except Exception as e:
        raise HTTPException(400, f"CSV invalid: {str(e).splitlines()[0]}") from e
    df.columns = [str(c).strip() for c in df.columns]
    known = get_engine().accepted_fields | {"application_id", "reference"}
    unknown = [c for c in df.columns if c not in known]
    missing = [c for c in BATCH_REQUIRED if c not in df.columns]
    if missing:
        raise HTTPException(400, f"Lipsesc coloanele obligatorii: {', '.join(missing)}. "
                                 "Descarcati sablonul CSV pentru structura corecta.")
    return df, unknown


@app.post("/api/v1/batch", tags=["scorare"])
async def batch(file: UploadFile, user: Client, fmt: str = Query("csv", pattern="^(csv|json)$")):
    """Scoreaza un CSV. fmt=csv: fisierul rezultat; fmt=json: rezumat, distributii, primele 500 de randuri si CSV-ul.
    Lotul este o evaluare de portofoliu: se jurnalizeaza ca lot, iar cererile din zona gri nu intra in coada manuala."""
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(413, "Fisier mai mare de 20 MB")
    if not raw.strip():
        raise HTTPException(400, "Fisierul este gol")
    df, unknown = read_batch_csv(raw)
    if df.empty:
        raise HTTPException(400, "Fisierul contine doar antetul, fara randuri de cereri")
    if len(df) > 50_000:
        raise HTTPException(413, "Maximum 50.000 de randuri pe lot")
    t0 = time.perf_counter()
    eng = get_engine()
    out = eng.score_batch(df)
    buf = io.StringIO()
    out.to_csv(buf, index=False)
    summary = out["decision"].value_counts().to_dict()
    store.log_batch(user["username"], file.filename, len(out), eng.version, summary)
    if fmt == "json":
        ok = out[out["decision"] != "Eroare date"]
        bins = [0, 0.01, 0.02, 0.04, 0.07, 0.12, 0.20, 0.35, 0.6, 1.0]
        hist = pd.cut(ok["pd"], bins, include_lowest=True).value_counts(sort=False)
        return {
            "rows_total": len(out), "seconds": round(time.perf_counter() - t0, 2), "summary": summary,
            "by_grade": ok["grade"].value_counts().reindex(list("ABCDEFG"), fill_value=0).to_dict(),
            "pd_hist": [{"from": float(i.left) if k else 0.0, "to": float(i.right), "n": int(v)}
                        for k, (i, v) in enumerate(hist.items())],
            "mean_pd": None if ok.empty else round(float(ok["pd"].mean()), 6),
            "knockouts": ok["knockout"].str.split(",").explode().replace("", np.nan).dropna().value_counts().to_dict(),
            "columns": list(out.columns), "ignored_columns": unknown,
            "rows": json.loads(out.head(500).to_json(orient="records")),
            "csv": buf.getvalue(),
        }
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=rezultat_scorare.csv",
                                      "X-Summary": json.dumps(summary)})


@app.get("/api/v1/batch/template", tags=["scorare"])
def batch_template(user: Client):
    eng = get_engine()
    if eng.partial:
        # obligatoriile completate cu un exemplu; restul coloanelor goale (necunoscute) se pot completa la nevoie
        example = {"product": "Consum", "loan_amnt": 8000, "term_months": 24, "person_age": 30, "person_income": 55000}
        rest = sorted(eng.accepted_fields - set(example) - {"is_blacklisted", "existing_debt_payment"})
        row = {**example, **{k: eng.defaults.get(k, "") for k in rest}}
    else:
        row = {k: DEFAULTS[k] for k in DEFAULTS if k != "is_blacklisted"}
    buf = io.StringIO()
    pd.DataFrame([row]).to_csv(buf, index=False)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=sablon_cereri.csv"})


# --------------------------------------------------------------------------- portofoliu
def check_dates(date_from: str | None, date_to: str | None) -> None:
    parsed = []
    for name, d in (("De la", date_from), ("Pana la", date_to)):
        if d:
            try:
                parsed.append(date.fromisoformat(d))
            except ValueError:
                raise HTTPException(400, f"{name}: data '{d}' nu are formatul AAAA-LL-ZZ") from None
    if len(parsed) == 2 and parsed[0] > parsed[1]:
        raise HTTPException(400, "Data de inceput este dupa data de sfarsit")


def filters(date_from: str | None = None, date_to: str | None = None, product: str | None = None,
            region: str | None = None, channel: str | None = None) -> dict:
    check_dates(date_from, date_to)
    return {"date_from": date_from, "date_to": date_to, "product": product, "region": region, "channel": channel}


def check_snapshot(s: str) -> None:
    try:
        date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, f"Data portofoliului '{s}' nu are formatul AAAA-LL-ZZ") from None


F = Annotated[dict, Depends(filters)]


@app.get("/api/v1/portfolio/kpis", tags=["portofoliu"])
def portfolio_kpis(user: User, f: F, snapshot: str = DEFAULT_SNAPSHOT):
    check_snapshot(snapshot)
    return data.kpis(f, snapshot)


@app.get("/api/v1/portfolio/timeseries", tags=["portofoliu"])
def portfolio_ts(user: User, f: F):
    return data.timeseries(f)


@app.get("/api/v1/portfolio/breakdown", tags=["portofoliu"])
def portfolio_breakdown(user: User, f: F, dim: str = "product"):
    try:
        return data.breakdown(f, dim)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/v1/portfolio/vintage", tags=["portofoliu"])
def portfolio_vintage(user: User, f: F):
    return data.vintage(f)


@app.get("/api/v1/portfolio/rollrate", tags=["portofoliu"])
def portfolio_rollrate(user: User, f: F):
    return data.rollrate(f)


@app.get("/api/v1/portfolio/forecast", tags=["portofoliu"])
def portfolio_forecast(user: User):
    """Prognoza lunara a portofoliului (naiv sezonier, ETS, SARIMA, Prophet), calculata offline de src/crs/forecast.py."""
    p = MODELS_DIR / "forecast_portfolio.json"
    if not p.exists():
        raise HTTPException(404, "Prognoza nu a fost calculata inca. Rulati: python src/crs/forecast.py")
    return json.loads(p.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- cautare si client 360
@app.get("/api/v1/search", tags=["cautare"])
def search(user: User, f: F, q: str | None = None, decision: str | None = None, grade: str | None = None,
           pd_min: float | None = Query(None, ge=0, le=1), pd_max: float | None = Query(None, ge=0, le=1),
           limit: int = Query(100, ge=1, le=1000)):
    if pd_min is not None and pd_max is not None and pd_min > pd_max:
        raise HTTPException(400, "PD minim nu poate fi mai mare decat PD maxim")
    return data.search(q, f, decision, grade, pd_min, pd_max, limit)


@app.get("/api/v1/clients/{client_id}", tags=["cautare"])
def client(client_id: str, user: User):
    c = data.client360(client_id)
    if not c:
        raise HTTPException(404, "Client inexistent")
    return c


@app.get("/api/v1/clients/{client_id}/profile", tags=["cautare"])
def client_profile(client_id: str, user: User):
    """Statutul clientului dupa codul fiscal (nou / cunoscut / fost / activ) si campurile de completat automat."""
    cid = client_id.strip()
    if not (3 <= len(cid) <= 20) or not cid.replace("-", "").isalnum():
        raise HTTPException(400, "Codul fiscal contine caractere nepermise")
    return data.client_profile(cid, partial=get_engine().partial)


@app.get("/api/v1/applications/{app_id}", tags=["cautare"])
def application(app_id: str, user: User, rescore: bool = False):
    a = data.application(app_id)
    if not a:
        raise HTTPException(404, "Cerere inexistenta")
    out = {"application": a}
    if rescore:
        out["score"] = get_engine().score(a)
    return out


# --------------------------------------------------------------------------- modele si monitorizare
@app.get("/api/v1/models", tags=["modele"])
def models(user: User):
    reg = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))
    eng = get_engine()
    return {"registry": reg, "active": eng.version, "metrics": eng.metrics}


@app.get("/api/v1/models/{version}/curves", tags=["modele"])
def model_curves(version: str, user: User):
    p = (MODELS_DIR / version / "curves.json").resolve()
    if MODELS_DIR.resolve() not in p.parents or not p.exists():
        raise HTTPException(404, "Versiune inexistenta")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/v1/models/{version}/card", tags=["modele"])
def model_card(version: str, user: User):
    p = (MODELS_DIR / version / "MODEL_CARD.md").resolve()
    if MODELS_DIR.resolve() not in p.parents or not p.exists():
        raise HTTPException(404, "Versiune inexistenta")
    return {"markdown": p.read_text(encoding="utf-8")}


@app.get("/api/v1/monitoring/drift", tags=["monitorizare"])
def monitoring_drift(user: User):
    return monitor.drift()


@app.get("/api/v1/monitoring/performance", tags=["monitorizare"])
def monitoring_perf(user: User):
    return get_engine().metrics.get("stability_test", [])


class StressIn(BaseModel):
    snapshot: str = DEFAULT_SNAPSHOT
    shock_logodds: float = Field(0.5, ge=-2, le=3)
    lgd: float = Field(0.65, gt=0, le=1)
    lgd_mult: float = Field(1.0, gt=0, le=2)


@app.post("/api/v1/stress", tags=["monitorizare"])
def stress(body: StressIn, user: User):
    check_snapshot(body.snapshot)
    return monitor.stress(body.snapshot, body.shock_logodds, body.lgd, body.lgd_mult)


@app.get("/api/v1/fraud", tags=["antifrauda"])
def fraud(user: User, min_score: int = Query(3, ge=0, le=7), only_anomaly: bool = False,
          limit: int = Query(200, ge=1, le=1000)):
    return data.fraud_queue(min_score, only_anomaly, limit)


@app.get("/api/v1/reject-inference", tags=["modele"])
def reject_inference(user: User):
    return data.reject_inference()


# --------------------------------------------------------------------------- coada manuala si audit
@app.get("/api/v1/review", tags=["examinare"])
def review(user: User, status: str | None = Query("in_asteptare", pattern="^(in_asteptare|rezolvat)$")):
    return store.review_list(status)


class ReviewIn(BaseModel):
    final_decision: str = Field(pattern="^(Aprobat|Refuzat)$")
    comment: str = Field(max_length=2000)


@app.post("/api/v1/review/{qid}", tags=["examinare"])
def review_resolve(qid: int, body: ReviewIn, user: Officer):
    comment = " ".join(body.comment.split())
    if len(comment) < 10:
        raise HTTPException(422, "Motivarea deciziei este obligatorie: cel putin 10 caractere cu continut")
    res = store.review_resolve(qid, user["username"], body.final_decision, comment)
    if res == "inexistent":
        raise HTTPException(404, "Dosarul nu exista in coada")
    if res == "rezolvat":
        raise HTTPException(409, "Dosarul a fost deja decis de alt ofiter")
    if res == "acelasi_utilizator":
        raise HTTPException(403, "Principiul celor patru ochi: nu puteti decide o cerere trimisa de dumneavoastra")
    return {"ok": True}


@app.get("/api/v1/audit", tags=["audit"])
def audit(user: User, decision: str | None = None, username: str | None = None,
          limit: int = Query(200, ge=1, le=2000)):
    return {"rows": store.audit(limit, decision, username), "stats": store.stats(), "batches": store.batches()}


@app.get("/api/v1/audit/{did}", tags=["audit"])
def audit_detail(did: int, user: User):
    d = store.decision_detail(did)
    if not d:
        raise HTTPException(404, "Decizie inexistenta")
    return d


# --------------------------------------------------------------------------- performanta analistilor
Lead = Annotated[dict, Depends(require("admin", "analist"))]


def _need_log():
    if not analysts.available():
        raise HTTPException(404, "Jurnalul analistilor lipseste: rulati src/synth/analysts.py")


@app.get("/api/v1/analysts/summary", tags=["analisti"])
def analysts_summary(user: Lead, date_from: str | None = None, date_to: str | None = None, region: str | None = None):
    _need_log()
    check_dates(date_from, date_to)
    return analysts.summary(date_from, date_to, region)


@app.get("/api/v1/analysts/monthly", tags=["analisti"])
def analysts_monthly(user: Lead, date_from: str | None = None, date_to: str | None = None, region: str | None = None):
    _need_log()
    check_dates(date_from, date_to)
    return analysts.monthly(date_from, date_to, region)


@app.get("/api/v1/analysts/live", tags=["analisti"])
def analysts_live(user: Lead):
    return analysts.live()


@app.get("/api/v1/analysts/{analyst_id}/cases", tags=["analisti"])
def analysts_cases(analyst_id: str, user: Lead, limit: int = Query(100, ge=1, le=1000)):
    _need_log()
    return analysts.cases(analyst_id, limit)


# --------------------------------------------------------------------------- asistent si administrare
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@app.post("/api/v1/assistant", tags=["asistent"])
def ask(body: AskIn, user: User):
    return assistant.ask(body.question, user["role"])


@app.get("/api/v1/admin/users", tags=["administrare"])
def admin_users(user: Admin):
    return store.list_users()


class KeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)


@app.post("/api/v1/admin/api-keys", tags=["administrare"])
def admin_key(body: KeyIn, user: Admin):
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Numele cheii trebuie sa aiba cel putin 2 caractere")
    try:
        key = store.create_api_key(name)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return {"api_key": key, "note": "Cheia se afiseaza o singura data. Pastrati-o intr-un loc sigur."}


@app.get("/api/v1/admin/api-keys", tags=["administrare"])
def admin_keys(user: Admin):
    return store.list_api_keys()


@app.delete("/api/v1/admin/api-keys/{key_id}", tags=["administrare"])
def admin_key_revoke(key_id: int, user: Admin):
    if not store.revoke_api_key(key_id):
        raise HTTPException(404, "Cheia nu exista sau este deja revocata")
    return {"ok": True}


@app.exception_handler(ValueError)
async def value_error(_req, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


_PYD_RO = {"missing": "camp obligatoriu lipsa", "string_too_short": "text prea scurt", "string_too_long": "text prea lung",
           "string_pattern_mismatch": "valoare nepermisa", "int_parsing": "trebuie sa fie numar intreg",
           "float_parsing": "trebuie sa fie numar", "greater_than_equal": "valoare prea mica",
           "less_than_equal": "valoare prea mare", "greater_than": "valoare prea mica", "less_than": "valoare prea mare",
           "dict_type": "trebuie sa fie un obiect", "bool_parsing": "trebuie sa fie da/nu",
           "json_invalid": "corpul cererii nu este JSON valid", "model_attributes_type": "corpul cererii lipseste"}


@app.exception_handler(RequestValidationError)
async def request_validation(_req, exc: RequestValidationError):
    """Erorile de validare a parametrilor, in romana (in locul mesajelor implicite in engleza)."""
    parts = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", []) if x not in ("body", "query", "path"))
        parts.append(f"{loc or 'cerere'}: {_PYD_RO.get(e.get('type'), 'valoare invalida')}")
    return JSONResponse(status_code=422, content={"detail": "Date invalide: " + "; ".join(parts)})


# --------------------------------------------------------------------------- interfata web
if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(WEB_DIR / "index.html")

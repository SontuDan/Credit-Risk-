"""Teste end-to-end ale API-ului (FastAPI TestClient) pe modelul si datele reale ale platformei.

Rulare: .venv\\Scripts\\python.exe -m pytest tests -q
Foloseste o baza de date a aplicatiei temporara, deci nu modifica artifacts/app.db.
"""
import io
import os
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["CRS_APP_DB"] = str(Path(tempfile.mkdtemp()) / "test_app.db")
os.environ["CRS_OLLAMA_URL"] = "http://127.0.0.1:9"   # fara LLM: testam modul de rezerva

from fastapi.testclient import TestClient  # noqa: E402

from crs.api import app  # noqa: E402
from crs.assistant import safe_sql  # noqa: E402

GOOD = {"person_age": 41, "person_income": 96000, "income_confirmed": 96000, "employment_type": "salariat",
        "person_emp_length": 12, "product": "Consum", "loan_intent": "EDUCATION", "loan_amnt": 6000,
        "term_months": 24, "loan_grade": "A", "loan_int_rate": 7.5, "cb_person_cred_hist_length": 12,
        "person_home_ownership": "MORTGAGE"}
BAD = {**GOOD, "person_age": 23, "person_emp_length": 2, "income_confirmed": 17000, "person_income": 28000, "loan_grade": "D",
       "cb_person_default_on_file": "Y", "bureau_inquiries_6m": 5, "ext_max_dpd_12m": "60+"}


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


@pytest.fixture(scope="module")
def auth(c):
    r = c.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin#2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_auth_required(c):
    assert c.get("/api/v1/meta").status_code == 401
    assert c.post("/api/v1/auth/login", json={"username": "admin", "password": "gresit"}).status_code == 401


def test_score_good_vs_bad(c, auth):
    t0 = time.perf_counter()
    g = c.post("/api/v1/score", json={"application": GOOD}, headers=auth).json()
    elapsed = (time.perf_counter() - t0) * 1000
    b = c.post("/api/v1/score", json={"application": BAD}, headers=auth).json()
    assert 0 < g["pd"] < b["pd"] < 1
    assert g["decision"] == "Aprobat"
    assert b["decision"] == "Refuzat" and b["knockout_failed"]          # KO5: intarziere 60+ zile
    assert set(g["components"]) == {"scorecard", "lightgbm", "xgboost", "catboost", "mlp"}
    assert g["reasons"]["increase"] or g["reasons"]["decrease"]
    assert 300 <= g["score"] <= 850 and g["grade"] in "ABCDEFG"
    assert elapsed < 1500, f"scorare prea lenta: {elapsed:.0f} ms"


def test_explanation_is_exact(c, auth):
    """Suma contributiilor + baza + termenul retelei = log-sansa ansamblului."""
    import numpy as np
    from crs.engine import get_engine
    from crs.ml.features import prepare
    eng = get_engine()
    a = eng.complete(GOOD)
    X = prepare(pd.DataFrame([a]))
    feat, mlp, base = eng.ensemble.contributions(X)
    p = eng.ensemble.predict_proba(X)[0]
    assert abs((feat.sum() + mlp[0] + base[0]) - np.log(p / (1 - p))) < 1e-4


def test_validation_error(c, auth):
    r = c.post("/api/v1/score", json={"application": {**GOOD, "product": "Inexistent"}}, headers=auth)
    assert r.status_code == 422


def test_whatif_and_batch(c, auth):
    assert c.post("/api/v1/whatif", json={"application": GOOD}, headers=auth).status_code == 200
    csv = pd.DataFrame([GOOD, BAD]).to_csv(index=False).encode()
    r = c.post("/api/v1/batch", files={"file": ("lot.csv", io.BytesIO(csv), "text/csv")}, headers=auth)
    assert r.status_code == 200
    out = pd.read_csv(io.StringIO(r.text))
    assert len(out) == 2 and {"pd", "score", "grade", "decision"} <= set(out.columns)


def test_portfolio(c, auth):
    k = c.get("/api/v1/portfolio/kpis", headers=auth).json()
    assert k["summary"]["n_applications"] == 1_000_000
    assert 0 < k["portfolio"]["par30"] < 1
    assert len(c.get("/api/v1/portfolio/timeseries", headers=auth).json()) == 60
    assert c.get("/api/v1/portfolio/breakdown?dim=product", headers=auth).status_code == 200
    assert c.get("/api/v1/portfolio/breakdown?dim=drop_table", headers=auth).status_code == 400
    assert len(c.get("/api/v1/portfolio/vintage", headers=auth).json()["cohorts"]) == 20
    assert len(c.get("/api/v1/portfolio/rollrate", headers=auth).json()["matrix"]) == 5


def test_search_and_client(c, auth):
    rows = c.get("/api/v1/search?product=Auto&limit=5", headers=auth).json()
    assert len(rows) == 5 and all(r["product"] == "Auto" for r in rows)
    cl = c.get(f"/api/v1/clients/{rows[0]['client_id']}", headers=auth).json()
    assert cl["client"]["client_id"] == rows[0]["client_id"] and cl["applications"]
    assert c.get("/api/v1/clients/C9999999", headers=auth).status_code == 404


def test_client_profile_status_and_prefill(c, auth):
    """Codul fiscal decide statutul: client nou, client cunoscut (doar cereri), fost client sau client activ."""
    from crs import data
    ids = dict((k, cid) for cid, k in data.q("""
      (SELECT client_id, 'activ' k FROM loans WHERE status_end_window='Activ' AND maturity_date > DATE '2026-12-31' LIMIT 1)
      UNION ALL (SELECT a.client_id, 'cunoscut' FROM applications a
                 WHERE NOT EXISTS (SELECT 1 FROM loans l WHERE l.client_id = a.client_id) LIMIT 1)
    """).itertuples(index=False))
    nou = c.get("/api/v1/clients/ZZ999999/profile", headers=auth).json()
    assert nou["found"] is False and nou["status"] == "nou" and nou["status_label"].startswith("Client nou")
    act = c.get(f"/api/v1/clients/{ids['activ']}/profile", headers=auth).json()
    assert act["found"] and act["status"] == "activ" and act["summary"]["credite_active"] >= 1
    assert act["prefill"]["prev_applications_internal"] >= 1
    if act["prefill"].get("client_relationship"):     # model pe setul v2: istoricul intern detaliat
        assert act["prefill"]["client_relationship"] == "activ" and act["prefill"]["internal_monthly_payment"] > 0
        assert "existing_debt_payment" not in act["prefill"]   # ratele interne nu se dubleaza in datoriile externe
    else:
        assert act["prefill"]["existing_debt_payment"] > 0
    cun = c.get(f"/api/v1/clients/{ids['cunoscut']}/profile", headers=auth).json()
    assert cun["status"] == "cunoscut" and cun["summary"]["credite"] == 0
    assert cun["prefill"]["prev_max_dpd_internal"] == "nou"
    # cod cu caractere nepermise sau prea scurt: 400, nu 500
    assert c.get("/api/v1/clients/C1%27--/profile", headers=auth).status_code == 400
    assert c.get("/api/v1/clients/C1/profile", headers=auth).status_code == 400
    assert c.get(f"/api/v1/clients/{ids['activ']}/profile").status_code == 401
    # un client_id trimis la scorare nu strica evaluarea si devine referinta in audit
    r = c.post("/api/v1/score", headers=auth, json={"application": {**GOOD, "client_id": ids["activ"]}, "reference": ids["activ"]})
    assert r.status_code == 200, r.text
    if r.json().get("feature_set") == "v2":    # istoricul clientului activ se ia automat din baza de date
        assert r.json()["input"]["client_relationship"] == "activ" and r.json()["input"]["internal_active_loans"] >= 1


def test_models_monitoring_fraud(c, auth):
    m = c.get("/api/v1/models", headers=auth).json()
    assert m["metrics"]["results_test"]["ensemble"]["auc"] > m["metrics"]["results_test"]["incumbent"]["auc"]
    assert c.get(f"/api/v1/models/{m['active']}/curves", headers=auth).status_code == 200
    assert c.get("/api/v1/models/..%2F..%2Fsecret/curves", headers=auth).status_code == 404
    assert len(c.get("/api/v1/monitoring/drift", headers=auth).json()["months"]) == 12
    s = c.post("/api/v1/stress", json={"shock_logodds": 0.5, "lgd_mult": 1.2}, headers=auth).json()
    assert s["el_stress"] > s["el_base"] > 0
    f = c.get("/api/v1/fraud", headers=auth).json()
    assert f["queue"] and f["detection"]["precision_rules"] is not None
    ri = c.get("/api/v1/reject-inference", headers=auth).json()
    assert {r["decision"] for r in ri["by_decision"]} == {"Aprobat si acordat", "Aprobat neacordat", "Refuzat"}


def test_review_flow_and_audit(c, auth):
    from crs import scenarios
    from crs.engine import get_engine
    # scenariul "tanar" este construit pentru zona gri (intre pragul de aprobare si cel de refuz)
    app_ = next(s["application"] for s in scenarios.SCENARIOS if s["id"] == "tanar")
    assert get_engine().score(app_, explain=False, alternatives=False)["decision"] == "Examinare manuala"
    an = c.post("/api/v1/auth/login", json={"username": "analist", "password": "Analist#2026"}).json()
    h_an = {"Authorization": f"Bearer {an['token']}"}
    c.post("/api/v1/score", json={"application": app_}, headers=h_an)          # trimite analistul
    app2 = next(s["application"] for s in scenarios.SCENARIOS if s["id"] == "antreprenor")
    c.post("/api/v1/score", json={"application": app2}, headers=auth)          # trimite adminul (alta cerere gri)
    n_before = len(c.get("/api/v1/review", headers=auth).json())
    c.post("/api/v1/score", json={"application": app_}, headers=h_an)          # reevaluare: fara dosar duplicat
    assert len(c.get("/api/v1/review", headers=auth).json()) == n_before
    q = c.get("/api/v1/review", headers=auth).json()
    mine = next(x for x in q if x["submitted_by"] == "admin")
    other = next(x for x in q if x["submitted_by"] == "analist")
    ok = {"final_decision": "Aprobat", "comment": "Venit verificat suplimentar cu adeverinta"}
    # principiul celor patru ochi: cine a trimis cererea nu o decide
    assert c.post(f"/api/v1/review/{mine['id']}", json=ok, headers=auth).status_code == 403
    # motivarea goala sau din spatii este respinsa
    assert c.post(f"/api/v1/review/{other['id']}", json={**ok, "comment": "   "}, headers=auth).status_code == 422
    assert c.post(f"/api/v1/review/{other['id']}", json=ok, headers=auth).status_code == 200
    assert c.post(f"/api/v1/review/{other['id']}", json=ok, headers=auth).status_code == 409
    assert c.post("/api/v1/review/999999", json=ok, headers=auth).status_code == 404
    # analistul nu decide in coada
    assert c.post(f"/api/v1/review/{mine['id']}", json=ok, headers=h_an).status_code == 403
    a = c.get("/api/v1/audit", headers=auth).json()
    row = next(r for r in a["rows"] if r["reviewer"] == "admin")
    assert row["final_decision"] == "Aprobat" and row["review_comment"].startswith("Venit verificat")
    assert c.get(f"/api/v1/audit/{a['rows'][0]['id']}", headers=auth).status_code == 200


def test_roles_and_api_key(c, auth):
    off = c.post("/api/v1/auth/login", json={"username": "analist", "password": "Analist#2026"}).json()
    h_an = {"Authorization": f"Bearer {off['token']}"}
    assert c.get("/api/v1/admin/users", headers=h_an).status_code == 403
    key = c.post("/api/v1/admin/api-keys", json={"name": "test"}, headers=auth).json()["api_key"]
    r = c.post("/api/v1/score", json={"application": GOOD, "reference": "EXT-1"}, headers={"X-API-Key": key})
    assert r.status_code == 200
    assert c.post("/api/v1/score", json={"application": GOOD}, headers={"X-API-Key": "crs_fals"}).status_code == 401
    # cheia API scoreaza, dar nu vede datele clientilor, portofoliul, coada sau auditul
    for path in ("/api/v1/portfolio/kpis", "/api/v1/clients/C0000001", "/api/v1/review", "/api/v1/audit"):
        assert c.get(path, headers={"X-API-Key": key}).status_code == 403
    # nume duplicat, listare si revocare
    assert c.post("/api/v1/admin/api-keys", json={"name": "test"}, headers=auth).status_code == 409
    kid = next(k["id"] for k in c.get("/api/v1/admin/api-keys", headers=auth).json() if k["name"] == "test")
    assert c.delete(f"/api/v1/admin/api-keys/{kid}", headers=auth).status_code == 200
    assert c.post("/api/v1/score", json={"application": GOOD}, headers={"X-API-Key": key}).status_code == 401


def test_sandbox_blocks_files_and_hidden_tables():
    from crs import data
    for sql in ("SELECT * FROM scores, read_text('C:/Windows/win.ini')",
                "SELECT * FROM read_parquet('data/synthetic/v2/ground_truth.parquet')",
                "SELECT * FROM ground_truth", "ATTACH 'artifacts/app.db' AS x", "SET enable_external_access = true"):
        with pytest.raises(Exception):
            data.q_sandbox(sql)
    cols = data.q_sandbox("DESCRIBE model_dataset")["column_name"].tolist()
    assert cols and not [c for c in cols if c.startswith("gt_")]


@pytest.mark.parametrize("change,needle", [
    ({"term_months": 0}, "Termen"), ({"term_months": 30}, "nu este oferit"), ({"existing_debt_payment": -500}, "Plati"),
    ({"income_confirmed": 200000}, "Venit confirmat"), ({"loan_amnt": [1, 2]}, "numar"), ({"person_age": "zece"}, "numar"),
    ({"has_collateral": "poate"}, "logica"), ({"region": "Paris"}, "nepermisa"), ({"person_age": 17}, "intervalului"),
])
def test_score_rejects_impossible_values(c, auth, change, needle):
    r = c.post("/api/v1/score", json={"application": {**GOOD, **change}}, headers=auth)
    assert r.status_code == 422 and needle.lower() in r.json()["detail"].lower()


def test_portfolio_forecast(c, auth):
    assert c.get("/api/v1/portfolio/forecast").status_code == 401
    r = c.get("/api/v1/portfolio/forecast", headers=auth)
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d["series"]) == {"applications", "volume", "default_rate", "par30"}
    for s in d["series"].values():
        assert set(s["backtest"]) == set(d["models"]) == {"naiv_sezonier", "ets", "sarima", "prophet"}
        assert s["best"] in d["models"] and len(s["forecast_months"]) == d["horizon"] == 12
        assert len(s["months"]) == len(s["values"]) and len(s["test_months"]) == 12
        for f in s["forecast"].values():   # intervalul contine prognoza, iar ratele raman intre 0 si 1
            assert all(lo <= m <= hi for lo, m, hi in zip(f["lo"], f["mean"], f["hi"]))
            if s["kind"] == "rate":
                assert all(0 <= x <= 1 for x in f["lo"] + f["hi"])


def test_bad_params_are_400_not_500(c, auth):
    for path in ("/api/v1/portfolio/kpis?date_from=2024-13-01", "/api/v1/search?date_from=x",
                 "/api/v1/portfolio/timeseries?date_from=2025-01-01&date_to=2024-01-01",
                 "/api/v1/search?limit=-1", "/api/v1/fraud?limit=0", "/api/v1/audit?limit=-1",
                 "/api/v1/search?pd_min=0.5&pd_max=0.1"):
        assert c.get(path, headers=auth).status_code in (400, 422), path


def test_password_change_rules(c):
    s = c.post("/api/v1/auth/login", json={"username": "ofiter", "password": "Ofiter#2026"}).json()
    h = {"Authorization": f"Bearer {s['token']}"}
    assert c.post("/api/v1/auth/password", json={"current_password": "gresit", "new_password": "Nou#2026x"}, headers=h).status_code == 400
    assert c.post("/api/v1/auth/password", json={"current_password": "Ofiter#2026", "new_password": "        "}, headers=h).status_code == 400
    old = c.post("/api/v1/auth/login", json={"username": "ofiter", "password": "Ofiter#2026"}).json()
    assert c.post("/api/v1/auth/password", json={"current_password": "Ofiter#2026", "new_password": "Nou#2026x"}, headers=h).status_code == 200
    assert c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old['token']}"}).status_code == 401   # alta sesiune inchisa
    assert c.get("/api/v1/auth/me", headers=h).status_code == 200                                              # sesiunea curenta ramane
    assert c.post("/api/v1/auth/password", json={"current_password": "Nou#2026x", "new_password": "Ofiter#2026"}, headers=h).status_code == 200


def test_assistant_hides_analyst_data_from_officer(c):
    s = c.post("/api/v1/auth/login", json={"username": "ofiter", "password": "Ofiter#2026"}).json()
    r = c.post("/api/v1/assistant", json={"question": "Arata performanta fiecarui analist"},
               headers={"Authorization": f"Bearer {s['token']}"}).json()
    assert not r["rows"] and "analistilor" in r["error"]


def test_login_lockout_after_failures(c):
    for _ in range(5):
        assert c.post("/api/v1/auth/login", json={"username": "blocat", "password": "x"}).status_code == 401
    assert c.post("/api/v1/auth/login", json={"username": "blocat", "password": "x"}).status_code == 429


def test_assistant_fallback(c, auth):
    r = c.post("/api/v1/assistant", json={"question": "Care este rata de neplata pe produs?"}, headers=auth).json()
    assert r["mode"] == "rezerva" and len(r["rows"]) == 6


@pytest.mark.parametrize("sql", [
    "DELETE FROM loans", "SELECT * FROM loans; DROP TABLE loans", "SELECT * FROM read_parquet('x.parquet')",
    "SELECT * FROM 'C:/secret.csv'", "SELECT * FROM sqlite_master", "COPY loans TO 'x.csv'",
])
def test_sql_guard_rejects(sql):
    with pytest.raises(ValueError):
        safe_sql(sql)


def test_sql_guard_accepts():
    s = safe_sql("SELECT product, COUNT(*) FROM model_dataset GROUP BY 1")
    assert s.endswith("LIMIT 200")


def test_web_index(c):
    r = c.get("/")
    assert r.status_code == 200 and "Credit Risk Studio" in r.text
    assert c.get("/static/js/app.js").status_code == 200

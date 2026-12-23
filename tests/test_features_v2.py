"""Teste pentru scenarii, evaluarea in lot cu fisierele de exemplu, jurnalul analistilor si hiperparametri.

Rulare: .venv\\Scripts\\python.exe -m pytest tests -q
Foloseste o baza de date a aplicatiei temporara (setata in test_api.py / mai jos), deci nu atinge app.db.
"""
import io
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CRS_APP_DB", str(Path(tempfile.mkdtemp()) / "test_app.db"))
os.environ.setdefault("CRS_OLLAMA_URL", "http://127.0.0.1:9")

from fastapi.testclient import TestClient  # noqa: E402

from crs.api import app  # noqa: E402
from crs.scenarios import SCENARIOS  # noqa: E402

EXAMPLES = ROOT / "exemple" / "loturi"
DATA = ROOT / "data" / "synthetic" / "v1"


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


def _login(c, user, pw):
    r = c.post("/api/v1/auth/login", json={"username": user, "password": pw})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def admin(c):
    return _login(c, "admin", "Admin#2026")


# --------------------------------------------------------------------------- scenarii
def test_scenarios_endpoint(c, admin):
    s = c.get("/api/v1/scenarios", headers=admin).json()
    assert len(s) == len(SCENARIOS) >= 10
    assert {x["expected"] for x in s} == {"Aprobat", "Aprobat conditionat", "Examinare manuala", "Refuzat"}
    assert len({x["id"] for x in s}) == len(s)


@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_scenario_decision(c, admin, sc):
    r = c.post("/api/v1/whatif", json={"application": sc["application"]}, headers=admin).json()
    assert r["decision"] == sc["expected"], f"{sc['id']}: PD {r['pd']}"
    if sc.get("knockout"):
        assert sc["knockout"] in [k["code"] for k in r["knockouts"] if k["failed"]]


# --------------------------------------------------------------------------- lot
def _batch(c, h, path, fmt="json"):
    with open(path, "rb") as f:
        return c.post(f"/api/v1/batch?fmt={fmt}", files={"file": (path.name, f, "text/csv")}, headers=h)


@pytest.mark.parametrize("name", ["01_scenarii_demonstrative.csv", "02_cereri_reale_2025.csv",
                                  "03_portofoliu_mixt_150.csv", "04_stres_venit_minus_30.csv"])
def test_example_batches(c, admin, name):
    p = EXAMPLES / name
    assert p.exists(), "rulati scripts/make_examples.py"
    r = _batch(c, admin, p)
    assert r.status_code == 200
    j = r.json()
    n = len(pd.read_csv(p))
    assert j["rows_total"] == n and sum(j["summary"].values()) == n          # niciun rand pierdut
    assert "Eroare date" not in j["summary"]
    assert sum(j["by_grade"].values()) == n and sum(b["n"] for b in j["pd_hist"]) == n
    out = pd.read_csv(io.StringIO(j["csv"]))
    assert len(out) == n and out["pd"].between(0, 1).all()


def test_batch_scenarios_match_expected(c, admin):
    j = _batch(c, admin, EXAMPLES / "01_scenarii_demonstrative.csv").json()
    out = pd.read_csv(io.StringIO(j["csv"]))
    assert (out["decision"] == out["decizie_asteptata"]).all(), out[["scenariu", "decision", "decizie_asteptata"]]


def test_batch_stress_raises_risk(c, admin):
    base = pd.read_csv(io.StringIO(_batch(c, admin, EXAMPLES / "02_cereri_reale_2025.csv").json()["csv"]))
    stress = pd.read_csv(io.StringIO(_batch(c, admin, EXAMPLES / "04_stres_venit_minus_30.csv").json()["csv"]))
    assert (base["application_id"] == stress["application_id"]).all()
    assert stress["pd"].mean() > base["pd"].mean()
    assert (stress["decision"] == "Aprobat").sum() <= (base["decision"] == "Aprobat").sum()


def test_batch_errors_do_not_stop_lot(c, admin):
    j = _batch(c, admin, EXAMPLES / "05_lot_cu_erori.csv").json()
    out = pd.read_csv(io.StringIO(j["csv"]))
    assert len(out) == 10 and j["summary"].get("Eroare date") == 3
    bad = out[out["decision"] == "Eroare date"]
    assert set(bad["reference"]) == {"ERR-03", "ERR-06", "ERR-09"}
    assert bad["error"].str.len().gt(0).all() and bad["pd"].isna().all()
    assert out.loc[out["decision"] != "Eroare date", "pd"].notna().all()


def test_batch_semicolon_csv_and_empty(c, admin):
    df = pd.DataFrame([SCENARIOS[0]["application"]])
    r = c.post("/api/v1/batch?fmt=json", files={"file": ("x.csv", df.to_csv(index=False, sep=";").encode(), "text/csv")}, headers=admin)
    assert r.status_code == 200 and r.json()["summary"] == {"Aprobat": 1}
    r = c.post("/api/v1/batch", files={"file": ("e.csv", b"loan_amnt\n", "text/csv")}, headers=admin)
    assert r.status_code == 400


def _post_csv(c, h, text: str, name="x.csv"):
    return c.post("/api/v1/batch?fmt=json", files={"file": (name, text.encode("utf-8"), "text/csv")}, headers=h)


def test_batch_bad_row_does_not_stop_lot_and_romanian_excel(c, admin):
    ok = SCENARIOS[0]["application"]
    df = pd.DataFrame([ok, {**ok, "term_months": 0}, {**ok, "existing_debt_payment": -100}])
    j = _post_csv(c, admin, df.to_csv(index=False)).json()
    assert j["rows_total"] == 3 and j["summary"].get("Eroare date") == 2 and j["summary"].get("Aprobat") == 1
    # Excel romanesc: separator ';' si virgula zecimala
    ro = df.iloc[[0]].to_csv(index=False, sep=";", decimal=",")
    j = _post_csv(c, admin, ro).json()
    assert j["summary"] == {"Aprobat": 1}


def test_batch_missing_columns_and_binary_rejected(c, admin):
    r = _post_csv(c, admin, "nume,suma\nIon,5000\n")
    assert r.status_code == 400 and "Lipsesc coloanele obligatorii" in r.json()["detail"]
    r = _post_csv(c, admin, "loan_amnt\n5000\n")                 # o singura coloana: nu se mai sparge antetul
    assert r.status_code == 400 and "product" in r.json()["detail"]
    r = c.post("/api/v1/batch?fmt=json", files={"file": ("x.xlsx", b"PK\x03\x04\x00\x00binar", "application/octet-stream")},
               headers=admin)
    assert r.status_code == 400


def test_batch_is_audited_and_unknown_columns_reported(c, admin):
    df = pd.DataFrame([{**SCENARIOS[0]["application"], "coloana_noua": 1}])
    j = _post_csv(c, admin, df.to_csv(index=False), name="lot_audit.csv").json()
    assert j["ignored_columns"] == ["coloana_noua"]
    a = c.get("/api/v1/audit", headers=admin).json()
    assert any(b["file_name"] == "lot_audit.csv" and b["rows"] == 1 for b in a["batches"])


# --------------------------------------------------------------------------- analisti
def test_analyst_log_integrity():
    rev = pd.read_parquet(DATA / "analyst_reviews.parquet")
    md = pd.read_parquet(DATA / "model_dataset.parquet", columns=["application_id", "review_type", "decision"])
    manual = md[md["review_type"] == "Manual"]
    assert len(rev) == len(manual) and rev["application_id"].is_unique
    assert set(rev["application_id"]) == set(manual["application_id"])
    m = rev.merge(manual, on="application_id")
    assert ((m["analyst_decision"] == "Aprobat") == (m["decision"] != "Refuzat")).all()   # deciziile nu s-au schimbat
    assert (rev["handling_minutes"] > 0).all() and (rev["decided_ts"] > rev["received_ts"]).all()
    an = pd.read_parquet(DATA / "analysts.parquet")
    a = rev.merge(an, on="analyst_id")
    assert (a["region_x"] == a["region_y"]).all()                                          # analist din regiunea cererii
    assert (pd.to_datetime(a["received_ts"]).dt.normalize() >= pd.to_datetime(a["hired_date"])).all()


def test_analysts_api(c, admin):
    s = c.get("/api/v1/analysts/summary", headers=admin).json()
    assert len(s["analysts"]) == 12 and s["team"]["dosare"] == sum(a["dosare"] for a in s["analysts"])
    one = c.get("/api/v1/analysts/summary?region=Nord&date_from=2025-01-01&date_to=2025-12-31", headers=admin).json()
    assert {a["region"] for a in one["analysts"]} == {"Nord"} and all(a["left_date"] is None for a in one["analysts"])
    m = c.get("/api/v1/analysts/monthly?date_from=2025-01-01&date_to=2025-12-31", headers=admin).json()
    assert {r["luna"][:4] for r in m} == {"2025"}
    cases = c.get("/api/v1/analysts/AN01/cases?limit=20", headers=admin).json()
    assert len(cases) == 20
    assert c.get("/api/v1/analysts/summary?date_from=nu-e-data", headers=admin).status_code == 400


def test_analysts_roles_and_live(c, admin):
    off = _login(c, "ofiter", "Ofiter#2026")
    assert c.get("/api/v1/analysts/summary", headers=off).status_code == 403
    an = _login(c, "analist", "Analist#2026")
    assert c.get("/api/v1/analysts/summary", headers=an).status_code == 200
    sc = next(s for s in SCENARIOS if s["expected"] == "Examinare manuala")
    c.post("/api/v1/score", json={"application": sc["application"]}, headers=an)
    q = c.get("/api/v1/review", headers=admin).json()
    c.post(f"/api/v1/review/{q[0]['id']}", json={"final_decision": "Refuzat", "comment": "Test jurnal"}, headers=off)
    live = {r["username"]: r for r in c.get("/api/v1/analysts/live", headers=admin).json()}
    assert live["analist"]["evaluari"] >= 1 and live["analist"]["trimise_examinare"] >= 1
    assert live["ofiter"]["dosare_rezolvate"] >= 1


def test_assistant_fallback_analysts(c, admin):
    r = c.post("/api/v1/assistant", json={"question": "Cum au lucrat analistii?"}, headers=admin).json()
    assert r["mode"] == "rezerva" and len(r["rows"]) == 12


# --------------------------------------------------------------------------- modele
def test_tunable_params_and_v1_compat(tmp_path):
    from crs.ml.models import LGBMModel, MLPModel
    assert LGBMModel({"num_leaves": 15}).params["num_leaves"] == 15
    assert LGBMModel().params == LGBMModel.DEFAULTS
    m = MLPModel({"hidden": [32, 16]})
    m.card, m.n_num = [3, 4], 5
    net = m._build(5)
    assert sum(1 for x in net.body if x.__class__.__name__ == "Linear") == 3
    v1 = MLPModel()                     # aceeasi structura ca reteaua salvata in crs-v1
    v1.card, v1.n_num = [3], 5
    assert [type(x).__name__ for x in v1._build(5).body][:4] == ["Linear", "BatchNorm1d", "ReLU", "Dropout"]

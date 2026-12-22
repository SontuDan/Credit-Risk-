"""Teste pentru asistent fara model de limbaj real: extragerea SQL, filtrul de siguranta si revenirea la modul de rezerva."""
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from crs import assistant  # noqa: E402


@pytest.mark.parametrize("raw, expected_start", [
    ("```sql\nSELECT region FROM model_dataset;\n```", "SELECT region"),
    ("Iata interogarea:\nSELECT 1 AS x;", "SELECT 1"),
    ("<think>ignor</think>WITH a AS (SELECT 1) SELECT * FROM a", "WITH a AS"),
])
def test_extract_sql(raw, expected_start):
    raw = raw.replace("<think>ignor</think>", "")  # _generate elimina blocul; aici testam doar extragerea
    assert assistant.extract_sql(raw).startswith(expected_start)


@pytest.mark.parametrize("sql", [
    "DELETE FROM loans",
    "SELECT * FROM read_parquet('x.parquet')",
    "SELECT * FROM 'C:/fisier.csv'",
    "SELECT * FROM sqlite_master",
    "SELECT 1; DROP TABLE loans",
])
def test_safe_sql_rejects(sql):
    with pytest.raises(ValueError):
        assistant.safe_sql(sql)


def test_safe_sql_extract_from_is_not_a_table():
    ok = "SELECT EXTRACT(YEAR FROM application_date) an, COUNT(*) n FROM model_dataset GROUP BY 1"
    assert assistant.safe_sql(ok).endswith("LIMIT 200")
    with pytest.raises(ValueError):   # o subinterogare ascunsa in EXTRACT ramane verificata
        assistant.safe_sql("SELECT EXTRACT(YEAR FROM (SELECT MAX(x) FROM secret_table)) FROM model_dataset")
    with pytest.raises(ValueError):
        assistant.safe_sql("SELECT EXTRACT(YEAR FROM d) FROM model_dataset JOIN sqlite_master ON 1=1")


def test_safe_sql_adds_limit():
    assert assistant.safe_sql("SELECT region FROM model_dataset").endswith("LIMIT 200")


def test_llm_timeout_falls_back(monkeypatch):
    monkeypatch.setattr(assistant, "ollama_available", lambda: True)

    def boom(*_a, **_k):
        raise TimeoutError("timed out")

    monkeypatch.setattr(assistant, "_generate", boom)
    monkeypatch.setattr(assistant.data, "q", lambda sql: None)
    monkeypatch.setattr(assistant.data, "records", lambda _r: [{"region": "Nord", "rata_neplata": 0.05}])
    r = assistant.ask("Care este rata de neplata pe regiune?")
    assert r["mode"] == "rezerva" and r["llm_error"] and r["rows"]


def test_summarize_is_grounded():
    rows = [{"product": "Auto", "rata_neplata": 0.0448}, {"product": "Online Cash", "rata_neplata": 0.08},
            {"product": "Business", "rata_neplata": 0.0271}]
    s = assistant.summarize(rows)
    assert "Online Cash (8,00%)" in s and "Business (2,71%)" in s and s.startswith("3 randuri")
    assert "15.667,51" in assistant.summarize([{"product": "Auto", "avg_loan_amnt": 15667.51}])
    assert "89.683" in assistant.summarize([{"an": 2024, "n": 79522}, {"an": 2025, "n": 89683}])
    assert assistant.summarize([]) == "Interogarea nu a intors niciun rand."


def test_ensure_group_cols():
    sql = "SELECT AVG(CAST(md.target_default_12m AS INT)) AS default_rate\nFROM model_dataset md\nWHERE md.is_disbursed\nGROUP BY md.product"
    out = assistant.ensure_group_cols(sql)
    assert out.startswith("SELECT md.product, AVG(")
    ok = "SELECT region, COUNT(*) n FROM model_dataset GROUP BY region ORDER BY 2"
    assert assistant.ensure_group_cols(ok) == ok
    assert assistant.ensure_group_cols("SELECT COUNT(*) FROM loans") == "SELECT COUNT(*) FROM loans"


def test_summarize_without_label():
    s = assistant.summarize([{"default_rate": 0.08}, {"default_rate": 0.0271}])
    assert "valoarea maxima este 8,00%" in s


def test_explain_falls_back_to_template(monkeypatch):
    monkeypatch.setattr(assistant, "ollama_available", lambda: True)
    monkeypatch.setattr(assistant, "_generate", lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("x")))
    res = {"decision": "Aprobat", "pd": 0.01, "score": 650, "grade": "A", "knockouts": [],
           "reasons": {"increase": [{"feature": "person_home_ownership", "label": "Situatia locativa", "value": "RENT"}],
                       "decrease": [{"feature": "has_collateral", "label": "Gaj real", "value": True}]}}
    out = assistant.explain_decision(res)
    assert out["mode"] == "sablon" and "chirie" in out["text"] and "(da)" in out["text"]


def test_explain_sends_translated_values_to_llm(monkeypatch):
    """Modelul local primeste valorile traduse (chirie, medical), nu codurile interne (RENT, MEDICAL)."""
    seen = {}
    monkeypatch.setattr(assistant, "ollama_available", lambda: True)
    monkeypatch.setattr(assistant, "_generate", lambda prompt, *a, **k: seen.setdefault("p", prompt) and "Text.")
    res = {"decision": "Refuzat", "pd": 0.9766, "score": 379, "grade": "G", "knockouts": [],
           "reasons": {"increase": [{"feature": "person_home_ownership", "label": "Situatia locativa", "value": "RENT"},
                                    {"feature": "loan_intent", "label": "Scopul creditului", "value": "MEDICAL"}],
                       "decrease": [{"feature": "locality_type", "label": "Mediul de resedinta", "value": "urban"}]}}
    out = assistant.explain_decision(res)
    assert out["mode"] == "llm"
    assert "chirie" in seen["p"] and "medical" in seen["p"] and "97,66%" in seen["p"]
    assert "RENT" not in seen["p"] and "MEDICAL" not in seen["p"] and "impact" not in seen["p"]

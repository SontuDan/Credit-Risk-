"""Compara modelele locale Ollama pentru asistent: viteza si corectitudinea cifrelor.

Rulare (Ollama pornit, modelele descarcate cu `ollama pull`):
    .venv\\Scripts\\python.exe scripts\\llm_benchmark.py qwen3:4b-instruct qwen2.5:3b llama3.2:3b gemma3:1b

Metoda. Fiecare model primeste aceleasi 6 intrebari. Raspunsul este corect doar daca valorile numerice din
rezultatul interogarii generate de model coincid (toleranta relativa 0,2%) cu cele ale unei interogari de
referinta scrise manual. Se masoara si explicatia unei decizii: durata, daca apar coduri interne (RENT,
MEDICAL) si daca sunt pomeniti factorii primiti. Rezultat: reports/llm_benchmark.md si .json.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("CRS_APP_DB", str(ROOT / "reports" / "_bench_app.db"))

from crs import assistant, data  # noqa: E402

QUESTIONS = [
    ("Care este rata de neplata pe produs?",
     "SELECT product, AVG(CAST(target_default_12m AS INT)) v FROM model_dataset WHERE is_disbursed GROUP BY 1"),
    ("Cate cereri au fost refuzate in fiecare an?",
     "SELECT year(application_date) a, COUNT(*) v FROM model_dataset WHERE decision = 'Refuzat' GROUP BY 1"),
    ("Care este suma medie a creditelor acordate pe regiune?",
     "SELECT region, AVG(loan_amnt) v FROM model_dataset WHERE is_disbursed GROUP BY 1"),
    ("Care este rata de aprobare pe canal de depunere?",
     "SELECT channel, AVG(CASE WHEN decision <> 'Refuzat' THEN 1.0 ELSE 0.0 END) v FROM model_dataset GROUP BY 1"),
    ("Cate credite au fost acordate pe fiecare produs in anul 2025?",
     "SELECT product, COUNT(*) v FROM model_dataset WHERE is_disbursed AND year(application_date) = 2025 GROUP BY 1"),
    ("Cate dosare a examinat fiecare analist?",
     "SELECT analyst_id, COUNT(*) v FROM analyst_reviews GROUP BY 1"),
]

EXPLAIN_CASE = {"decision": "Refuzat", "pd": 0.9766, "score": 379, "grade": "G", "knockouts": [],
                "reasons": {"increase": [
                    {"feature": "loan_grade", "label": "Clasa de risc a creditorului", "value": "D"},
                    {"feature": "person_home_ownership", "label": "Situatia locativa", "value": "RENT"},
                    {"feature": "loan_int_rate", "label": "Rata dobanzii", "value": 16.5},
                    {"feature": "loan_intent", "label": "Scopul creditului", "value": "MEDICAL"}],
                    "decrease": [{"feature": "locality_type", "label": "Mediul de resedinta", "value": "urban"}]}}


def matches(ref: list[float], rows: list[dict]) -> bool:
    ref = np.sort(np.asarray(ref, dtype=float))
    if not rows:
        return False
    for k in rows[0]:
        vals = [r[k] for r in rows]
        if not all(isinstance(v, (int, float)) and v is not None for v in vals) or len(vals) != len(ref):
            continue
        got = np.sort(np.asarray(vals, dtype=float))
        if np.allclose(got, ref, rtol=2e-3) or np.allclose(got, ref * 100, rtol=2e-3):
            return True
    return False


def bench(model: str) -> dict:
    assistant.OLLAMA_MODEL = model
    if not assistant.ollama_available():
        return {"model": model, "error": "modelul nu este descarcat sau Ollama nu ruleaza"}
    assistant._generate("Raspunde cu OK.", "Esti un asistent.", 0.0, max_tokens=5)   # incarcare in memorie
    qs = []
    for q, ref_sql in QUESTIONS:
        ref = data.q(ref_sql)["v"].tolist()
        t0 = time.perf_counter()
        r = assistant.ask(q)
        dt = time.perf_counter() - t0
        ok = r.get("mode") == "llm" and matches(ref, r.get("rows") or [])
        qs.append({"question": q, "seconds": round(dt, 2), "mode": r.get("mode"), "correct": ok, "sql": r.get("sql")})
        print(f"  {model:18s} {dt:6.2f} s  {'OK ' if ok else 'GRESIT'}  {q}")
    t0 = time.perf_counter()
    e = assistant.explain_decision(EXPLAIN_CASE)
    et = time.perf_counter() - t0
    text = e.get("text", "")
    low = text.lower()
    exp = {"seconds": round(et, 2), "mode": e.get("mode"), "text": text,
           "raw_codes": any(c in text for c in ("RENT", "MEDICAL", "loan_", "person_")),
           "factors_mentioned": sum(w in low for w in ("clasa", "locativ", "dobanz", "scop", "medi")),
           "invented_percent": "%" in text and "97,66" not in text and "97.66" not in text}
    print(f"  {model:18s} explicatie {et:5.2f} s, coduri brute: {exp['raw_codes']}, factori: {exp['factors_mentioned']}/5")
    return {"model": model, "questions": qs, "correct": sum(x["correct"] for x in qs), "n": len(qs),
            "median_seconds": round(float(np.median([x["seconds"] for x in qs])), 2), "explain": exp}


def main() -> None:
    models = sys.argv[1:] or ["qwen3:4b-instruct"]
    res = [bench(m) for m in models]
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "llm_benchmark.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Compararea modelelor locale pentru asistent", "",
             f"{len(QUESTIONS)} intrebari cu raspuns cunoscut; corect = cifrele coincid cu interogarea de referinta.", "",
             "| Model | Raspunsuri corecte | Timp median / intrebare | Explicatie (s) | Coduri brute in explicatie | Factori pomeniti |",
             "|---|---|---|---|---|---|"]
    for r in res:
        if "error" in r:
            lines.append(f"| {r['model']} | {r['error']} | | | | |")
            continue
        e = r["explain"]
        lines.append(f"| {r['model']} | {r['correct']}/{r['n']} | {r['median_seconds']} s | {e['seconds']} | "
                     f"{'da' if e['raw_codes'] else 'nu'} | {e['factors_mentioned']}/5 |")
    lines += ["", "## Explicatiile generate", ""]
    for r in res:
        if "explain" in r:
            lines += [f"**{r['model']}**: {r['explain']['text']}", ""]
    (out / "llm_benchmark.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:6 + len(res)]))


if __name__ == "__main__":
    main()

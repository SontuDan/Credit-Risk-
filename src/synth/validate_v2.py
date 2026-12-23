"""Verificarea setului sintetic v2. Fiecare criteriu tipareste "Gx PASS" sau "Gx FAIL".

Rulare: .venv\\Scripts\\python.exe src\\synth\\validate_v2.py [--version v2] [--n 1000000]
Raportul se scrie in reports/validare_<versiune>.md. Criteriile sunt descrise in docs/PLAN_DATE_V2.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
from synth.generate import GRADES  # noqa: E402
from synth.generate_v2 import dictionary_path  # noqa: E402
from synth.schema_v2 import SCHEMA  # noqa: E402

ROOT = SRC.parent


def load(version: str) -> dict[str, pd.DataFrame]:
    d = ROOT / "data" / "synthetic" / version
    return {name: pd.read_parquet(d / f"{name}.parquet") for name in SCHEMA}


def gates(t: dict[str, pd.DataFrame], expected_n: int, version: str) -> list[tuple[str, bool, str]]:
    app, gt, ln, perf, cl = t["applications"], t["ground_truth"], t["loans"], t["performance"], t["clients"]
    out = []
    out.append(("G1", len(app) == expected_n and app["application_id"].is_unique and len(t["model_dataset"]) == expected_n,
                f"cereri={len(app):,}; id unic={app['application_id'].is_unique}"))

    A = set(app["application_id"])
    L = set(ln["loan_id"])
    emp = set(t["employees"]["employee_id"])
    fk = {
        "applications.client_id": app["client_id"].isin(cl["client_id"]).all(),
        "applications.branch_id": app["branch_id"].isin(t["branches"]["branch_id"]).all(),
        "applications.officer_id": app["officer_id"].isin(emp).all(),
        "applications.product": app["product"].isin(t["products"]["product"]).all(),
        "clients.home_branch_id": cl["home_branch_id"].isin(t["branches"]["branch_id"]).all(),
        "loans = cereri acordate": len(ln) == (app["decision"] == "Aprobat si acordat").sum() and ln["application_id"].isin(A).all(),
        "income_sources": t["income_sources"]["application_id"].isin(A).all(),
        "application_collateral": t["application_collateral"]["application_id"].isin(A).all(),
        "guarantors": t["guarantors"]["application_id"].isin(A).all(),
        "bureau_reports 1 pe cerere": len(t["bureau_reports"]) == len(app) and t["bureau_reports"]["application_id"].is_unique,
        "bureau_loans": t["bureau_loans"]["bureau_report_id"].isin(t["bureau_reports"]["bureau_report_id"]).all(),
        "status_history": t["application_status_history"]["application_id"].isin(A).all(),
        "committee_protocol": t["committee_protocol"]["application_id"].isin(A).all(),
        "evaluatori": t["application_collateral"]["appraiser_id"].dropna().isin(emp).all(),
        "collateral/performance/payments/schedule/collections/restructurings/events": all(
            t[k]["loan_id"].isin(L).all() for k in ["collateral", "performance", "payments", "repayment_schedule",
                                                     "collection_actions", "restructurings", "events"]),
        "chei unice": all(t[k][c].is_unique for k, c in [("loans", "loan_id"), ("clients", "client_id"),
                                                          ("income_sources", "income_source_id"), ("payments", "payment_id"),
                                                          ("collection_actions", "collection_id")]),
        "performance (loan_id, mob) unic": not perf.duplicated(["loan_id", "mob"]).any(),
        "status (application_id, step) unic": not t["application_status_history"].duplicated(["application_id", "step"]).any(),
    }
    bad = [k for k, v in fk.items() if not v]
    out.append(("G2", not bad, "toate cheile valide" if not bad else f"esuate: {bad}"))

    rate = gt["true_default_12m"].mean()
    out.append(("G3", 0.20 <= rate <= 0.24, f"rata reala de neplata la solicitanti={rate:.4f} (0,20-0,24)"))

    appr = app["decision"].ne("Refuzat").mean()
    m = app.merge(gt, on="application_id")
    booked, refused = ln["default_12m"].mean(), m.loc[m["decision"] == "Refuzat", "true_default_12m"].mean()
    out.append(("G4", 0.50 <= appr <= 0.75 and booked < refused,
                f"aprobare={appr:.4f}; neplata acordati={booked:.4f} < neplata reala refuzati={refused:.4f}"))

    unv = (~app["income_verified"]).mean()
    coll = app["has_collateral"]
    unappr = (~app.loc[coll, "collateral_appraised"]).mean()
    nob = (~app["bureau_report_available"]).mean()
    na_ok = (app.loc[~app["income_verified"], "income_confirmed"].isna().all()
             and app.loc[app["income_verified"], "income_confirmed"].notna().all()
             and app.loc[coll & ~app["collateral_appraised"], "collateral_value_appraised"].isna().all()
             and app.loc[~app["bureau_report_available"], "bureau_inquiries_6m"].isna().all())
    out.append(("G5", 0.08 <= unv <= 0.35 and 0.25 <= unappr <= 0.55 and 0.015 <= nob <= 0.06 and na_ok,
                f"venit neconfirmat={unv:.3f} (0,08-0,35); gaj neevaluat={unappr:.3f} (0,25-0,55); "
                f"fara raport birou={nob:.3f} (0,015-0,06); lipsuri coerente={na_ok}"))

    mx = perf.groupby("loan_id")["dpd"].max()
    lv = ln.set_index("loan_id")
    consistent = ((mx.reindex(lv.index).fillna(0) > 90) == lv["default_12m"]).all()
    first90 = perf[perf["dpd"] > 90].groupby("loan_id")["mob"].min()
    month_ok = (first90 == lv.loc[first90.index, "default_month"]).all()
    out.append(("G6", bool(consistent and month_ok), f"default_12m = (max dpd > 90): {consistent}; luna neplatii: {month_ok}"))

    # platile: ratele achitate cumulat = luna - ratele restante, la sfarsitul fiecarei luni
    p = perf[["loan_id", "mob", "dpd"]].copy()
    p["expected"] = p["mob"] - np.ceil(p["dpd"] / 30)
    paid = t["payments"].groupby(["loan_id", "mob"])["installments_paid"].sum()
    p["paid"] = paid.reindex(pd.MultiIndex.from_frame(p[["loan_id", "mob"]])).fillna(0).to_numpy()
    p["cum"] = p.groupby("loan_id")["paid"].cumsum()
    pay_ok = bool((p["cum"] == p["expected"]).all())
    sched_ok = bool(np.allclose(t["repayment_schedule"]["principal_due"] + t["repayment_schedule"]["interest_due"],
                                t["repayment_schedule"]["installment_amount"], atol=0.02))
    out.append(("G7", pay_ok and sched_ok, f"plati coerente cu zilele de intarziere: {pay_ok}; rata = principal + dobanda: {sched_ok}"))

    # creditele acordate au venitul confirmat si gajul evaluat; LTV final sub plafon; datele in ordine
    prod = t["products"].set_index("product")["max_ltv"]
    lnm = ln.merge(app[["application_id", "decision_date", "person_income"]], on="application_id")
    docs_ok = bool(lnm["income_confirmed_final"].notna().all()
                   and lnm.loc[lnm["has_collateral"], "collateral_value_final"].notna().all())
    ltv_ok = bool((lnm.loc[lnm["has_collateral"], "ltv"] <= lnm.loc[lnm["has_collateral"], "product"].map(prod) + 1e-9).all())
    date_ok = bool((pd.to_datetime(lnm["disbursement_date"]) >= pd.to_datetime(lnm["decision_date"])).all())
    out.append(("G8", docs_ok and ltv_ok and date_ok,
                f"acordate cu venit confirmat si gaj evaluat: {docs_ok}; LTV final <= plafon: {ltv_ok}; debursare >= decizie: {date_ok}"))

    sh = t["application_status_history"]
    mono = bool((sh.groupby("application_id")["status_date"].diff().dropna() >= pd.Timedelta(0)).all())
    first_ok = bool((sh.loc[sh["step"] == 1, "status"] == "depusa").all())
    last = sh.sort_values(["application_id", "step"]).groupby("application_id").tail(1).set_index("application_id")["status"]
    exp_last = app.set_index("application_id")["decision"].map(
        {"Aprobat si acordat": "debursata", "Aprobat neacordat": "anulata", "Refuzat": "refuzata"})
    last_ok = bool((last.reindex(exp_last.index) == exp_last).all())
    out.append(("G9", mono and first_ok and last_ok,
                f"datele statutelor in ordine: {mono}; primul pas 'depusa': {first_ok}; ultimul pas = rezultatul cererii: {last_ok}"))

    miss = {}
    for name, cols in SCHEMA.items():
        exp = [c for c, _t, _d in cols]
        if list(t[name].columns) != exp:
            miss[name] = set(exp) ^ set(t[name].columns)
    dp = dictionary_path(version)
    text = dp.read_text(encoding="utf-8") if dp.exists() else ""
    undocumented = [c for name in SCHEMA for c in t[name].columns if f"`{c}`" not in text]
    out.append(("G10", not miss and not undocumented, f"nepotriviri schema: {miss or 'niciuna'}; nedocumentate: {undocumented or 'niciuna'}"))

    by_grade = gt.merge(app[["application_id", "loan_grade"]]).groupby("loan_grade")["true_default_12m"].mean()
    vals = by_grade.reindex(GRADES).to_numpy()
    out.append(("G11", bool(np.all(np.diff(vals) > 0)), "neplata pe clase A-G: " + ", ".join(f"{g}={v:.3f}" for g, v in zip(GRADES, vals))))

    # gajul cu acoperire mare si fidejusorul reduc riscul real (efectele noi exista in date)
    mg = app.merge(gt, on="application_id")
    low_ltv = mg.loc[mg["has_collateral"] & (mg["collateral_value_declared"] > 2 * mg["loan_amnt"]), "true_pd"].mean()
    high_ltv = mg.loc[mg["has_collateral"] & (mg["collateral_value_declared"] < 1.15 * mg["loan_amnt"]), "true_pd"].mean()
    out.append(("G12", bool(low_ltv < high_ltv), f"PD real: gaj cu acoperire mare={low_ltv:.4f} < acoperire mica={high_ltv:.4f}"))

    # G13: istoricul intern al cererii este exact cel din creditele reale ale clientului
    ex = t["internal_exposure"]
    ai = app.set_index("application_id")
    keys_ok = bool(ex["loan_id"].notna().all() and ex["loan_id"].isin(L).all() and ex["application_id"].isin(A).all()
                   and not ex.duplicated(["application_id", "loan_id"]).any())
    exl = ex.merge(ln[["loan_id", "client_id", "disbursement_date"]], on="loan_id") \
            .merge(app[["application_id", "client_id"]].rename(columns={"client_id": "app_client"}), on="application_id")
    same_client = bool((exl["client_id"] == exl["app_client"]).all())
    before = bool((pd.to_datetime(exl["disbursement_date"]) < pd.to_datetime(exl["snapshot_date"])).all())
    agg = ex.groupby("application_id").agg(n=("loan_id", "size"), bal=("balance", "sum"),
                                           act=("status_at_application", lambda s: (~s.isin(["rambursat", "inchis_anticipat"])).sum()))
    cnt = ai["internal_loans_count"]
    sums_ok = bool((agg["n"] == cnt.reindex(agg.index)).all() and (cnt[cnt > 0].index.isin(agg.index)).all()
                   and np.allclose(agg["bal"], ai.loc[agg.index, "internal_balance"], atol=0.05)
                   and (agg["act"] == ai.loc[agg.index, "internal_active_loans"]).all())
    rel = ai["client_relationship"]
    rel_ok = bool(((rel == "nou") == (cnt == 0)).all() and ((rel == "activ") == (ai["internal_active_loans"] > 0)).all())
    debt_ok = bool((ai["existing_debt_payment"] + 0.01 >= ai["internal_monthly_payment"]).all())
    # in fereastra observata, soldul si intarzierea din instantaneu sunt cele din tabelul performance
    win = ex[(ex["months_on_book"] >= 1)].merge(perf[["loan_id", "mob", "balance", "dpd"]],
                                                left_on=["loan_id", "months_on_book"], right_on=["loan_id", "mob"])
    perf_ok = bool(len(win) > 0 and np.allclose(win["balance_x"], win["balance_y"], atol=0.05)
                   and (win["dpd_current"] == win["dpd"]).all())
    loan_rel = ln.merge(app[["application_id", "client_relationship"]], on="application_id", suffixes=("", "_app"))
    loan_rel_ok = bool((loan_rel["client_relationship"] == loan_rel["client_relationship_app"]).all())
    g13 = keys_ok and same_client and before and sums_ok and rel_ok and debt_ok and perf_ok and loan_rel_ok
    out.append(("G13", g13, f"chei={keys_ok}; acelasi client={same_client}; credit inainte de cerere={before}; "
                f"agregate = detaliu={sums_ok}; relatie coerenta={rel_ok}; rata interna in datorii={debt_ok}; "
                f"instantaneu = performance ({len(win):,} randuri)={perf_ok}; relatia pe credit={loan_rel_ok}"))

    # G14: istoricul intern conteaza pentru riscul real (intarzierile anterioare cresc neplata)
    mh = app[["application_id", "prev_max_dpd_internal", "client_relationship"]].merge(gt, on="application_id")
    good = mh.loc[mh["prev_max_dpd_internal"] == "0", "true_default_12m"].mean()
    badh = mh.loc[mh["prev_max_dpd_internal"].isin(["31-60", "60+"]), "true_default_12m"].mean()
    shares = mh["client_relationship"].value_counts(normalize=True)
    out.append(("G14", bool(good < badh), f"neplata reala: istoric intern fara intarzieri={good:.4f} < cu intarzieri 30+={badh:.4f}; "
                + "; ".join(f"{k}={v:.3f}" for k, v in shares.items())))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v2")
    ap.add_argument("--n", type=int, default=1_000_000)
    a = ap.parse_args()
    res = gates(load(a.version), a.n, a.version)
    lines = [f"# Validarea setului sintetic {a.version}", "", "| Criteriu | Rezultat | Detalii |", "|---|---|---|"]
    for g, ok, det in res:
        print(f"{g} {'PASS' if ok else 'FAIL'} - {det}")
        lines.append(f"| {g} | {'PASS' if ok else 'FAIL'} | {det} |")
    if all(ok for _g, ok, _d in res):
        print("ALL GATES PASS")
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"validare_{a.version}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

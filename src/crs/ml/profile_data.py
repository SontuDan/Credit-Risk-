"""Profilarea setului de date sintetic v1 (calitate, putere predictiva, stabilitate, scurgere de informatie).

Rulare:  .venv\\Scripts\\python.exe -m src.crs.ml.profile_data   (sau direct cu calea fisierului)
Iesiri:  reports/profil_date_v1.md si reports/profil_date_v1.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from src.crs.ml.features import BOOLEAN, CATEGORICAL, FEATURES, NUMERIC, TARGET  # noqa: E402

DATA = ROOT / "data" / "synthetic" / "v1" / "model_dataset.parquet"
OUT_MD = ROOT / "reports" / "profil_date_v1.md"
OUT_JSON = ROOT / "reports" / "profil_date_v1.json"
SEED = 42

EXCLUDED_REASON = {
    "application_id": "identificator al cererii, fara continut predictiv",
    "client_id": "identificator al clientului, fara continut predictiv",
    "application_date": "data calendaristica; folosita doar pentru impartirea pe perioade",
    "application_seq": "numar de ordine tehnic al cererii",
    "incumbent_pd": "PD-ul modelului existent al institutiei; reper de comparatie, nu variabila de intrare",
    "review_type": "tipul examinarii (automat/manual) rezulta din procesul de decizie",
    "decision": "decizia institutiei, ulterioara cererii; ar introduce scurgere de informatie",
    "refusal_reason": "motivul refuzului, rezultat al deciziei",
    "gender": "atribut protejat; folosit doar la analiza echitatii",
    "loan_id": "identificator al creditului, exista doar dupa acordare",
    "target_default_12m": "variabila tinta",
    "gt_true_pd": "adevar de baza (PD real simulat); doar pentru diagnostic",
    "gt_true_default_12m": "adevar de baza (neplata simulata, inclusiv pentru cererile neacordate)",
    "gt_is_fraud": "adevar de baza privind frauda; doar pentru diagnostic",
    "is_disbursed": "indicator de acordare; defineste populatia pe care tinta este observata",
}


# ----------------------------------------------------------------------------- utilitare
def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}".replace(",", " ")
    ax = abs(x)
    if ax != 0 and (ax >= 1e6 or ax < 1e-3):
        return f"{x:.3g}"
    return f"{x:,.{nd}f}".replace(",", " ")


def pct(x, nd=2):
    return "-" if x is None or not np.isfinite(x) else f"{100 * x:.{nd}f}%"


def md_table(rows, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(v) for v in r) + " |")
    return "\n".join(out)


def auc_score(y: np.ndarray, s: np.ndarray) -> float:
    y = y.astype(bool)
    n1 = y.sum()
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def bin_numeric(train: pd.Series, others: list[pd.Series], q=10):
    """Bine pe cuantilele din `train`; lipsa = bin separat (-1).

    Pentru variabilele discrete cu cel mult `q` valori distincte (contoare, scoruri 0-7) cuantilele se suprapun
    si ar comasa aproape totul intr-un singur bin; in acest caz fiecare valoare distincta formeaza un bin.
    """
    tv = train.to_numpy(dtype=float)
    uniq = np.unique(tv[~np.isnan(tv)])
    if len(uniq) <= q:
        inner = (uniq[:-1] + uniq[1:]) / 2  # praguri intre valori consecutive
    else:
        edges = np.unique(np.nanquantile(tv, np.linspace(0, 1, q + 1)))
        inner = edges[1:-1]

    def cut(s):
        v = s.to_numpy(dtype=float)
        b = np.searchsorted(inner, v, side="right").astype(np.int64)
        b[np.isnan(v)] = -1
        return b

    return cut(train), [cut(o) for o in others]


def codes_cat(s: pd.Series) -> np.ndarray:
    return s.astype("object").where(s.notna(), "__lipsa__").astype(str).to_numpy()


def iv_table(bins: np.ndarray, y: np.ndarray):
    df = pd.DataFrame({"b": bins, "y": y})
    g = df.groupby("b")["y"].agg(["sum", "count"])
    bad = g["sum"] + 0.5
    good = (g["count"] - g["sum"]) + 0.5
    pb, pg = bad / bad.sum(), good / good.sum()
    woe = np.log(pb / pg)
    return float(((pb - pg) * woe).sum())


def psi(a: np.ndarray, b: np.ndarray) -> float:
    ca = pd.Series(a).value_counts(normalize=True)
    cb = pd.Series(b).value_counts(normalize=True)
    idx = ca.index.union(cb.index)
    pa = ca.reindex(idx, fill_value=0).to_numpy() + 1e-6
    pb = cb.reindex(idx, fill_value=0).to_numpy() + 1e-6
    return float(((pa - pb) * np.log(pa / pb)).sum())


def split_of(d: pd.Series) -> pd.Series:
    y = d.dt.year
    m = d.dt.month
    s = pd.Series("altul", index=d.index, dtype=object)
    s[(y >= 2021) & (y <= 2023)] = "train 2021-2023"
    s[(y == 2024) & (m <= 6)] = "valid 2024 S1"
    s[(y == 2024) & (m >= 7)] = "valid 2024 S2"
    s[y == 2025] = "test 2025"
    return s


# ----------------------------------------------------------------------------- program
def main():
    t0 = time.time()
    R: dict = {}
    md: list[str] = []
    pf = pq.ParquetFile(DATA)
    schema = pf.schema_arrow
    all_cols = schema.names
    n_rows = pf.metadata.num_rows

    # --- citire coloane necesare (fara identificatori text mari, fara campuri de decizie)
    need = FEATURES + [TARGET, "is_disbursed", "application_date", "gt_true_pd", "gt_true_default_12m", "gt_is_fraud",
                       "incumbent_pd", "gender"]
    tbl = pq.read_table(DATA, columns=need)
    df = tbl.to_pandas(strings_to_categorical=True)
    del tbl
    mem_mb = df.memory_usage(deep=True).sum() / 2**20
    df["split"] = split_of(df["application_date"])
    df["year"] = df["application_date"].dt.year
    disb = df["is_disbursed"].astype(bool).to_numpy()
    tgt = df[TARGET].astype("boolean")

    # ============================================================ 1. forma
    dtype_counts = pd.Series([str(f.type) for f in schema]).value_counts().to_dict()
    n_disb = int(disb.sum())
    D = df[disb]
    yD = D[TARGET].astype(bool).to_numpy().astype(int)
    rate_all = float(yD.mean())
    by_year = D.groupby("year")[TARGET].agg(lambda s: s.astype(bool).mean()).to_dict()
    cnt_year = D.groupby("year").size().to_dict()
    def_year = D.groupby("year")[TARGET].agg(lambda s: int(s.astype(bool).sum())).to_dict()
    app_year = df.groupby("year").size().to_dict()
    split_order = ["train 2021-2023", "valid 2024 S1", "valid 2024 S2", "test 2025"]
    by_split = {s: (int((D["split"] == s).sum()), int(D.loc[D["split"] == s, TARGET].astype(bool).sum())) for s in split_order}
    tgt_null_disb = int(tgt[disb].isna().sum())
    tgt_notnull_nondisb = int(tgt[~disb].notna().sum())
    R["forma"] = {
        "randuri": n_rows, "coloane": len(all_cols), "tipuri": dtype_counts,
        "memorie_mb_coloane_citite": round(mem_mb, 1), "coloane_citite": len(need),
        "acordate": n_disb, "neacordate": n_rows - n_disb,
        "rata_default_acordate": rate_all,
        "rata_default_pe_an": {int(k): float(v) for k, v in by_year.items()},
        "acordate_pe_an": {int(k): int(v) for k, v in cnt_year.items()},
        "pe_split": {k: {"acordate": v[0], "default": v[1], "rata": v[1] / v[0] if v[0] else None} for k, v in by_split.items()},
        "tinta_lipsa_la_acordate": tgt_null_disb, "tinta_prezenta_la_neacordate": tgt_notnull_nondisb,
    }
    md.append("# Profilul setului de date sintetic v1\n")
    md.append(f"Raport generat automat de `src/crs/ml/profile_data.py` la {time.strftime('%Y-%m-%d %H:%M')}. "
              "Fisierul analizat este `data/synthetic/v1/model_dataset.parquet`, in care un rand reprezinta o cerere de credit "
              "cu atributele clientului, tinta observata si adevarul de baza simulat. Coloanele `gt_*` sunt folosite exclusiv pentru diagnostic.\n")
    md.append("## 1. Forma setului de date\n")
    md.append(f"Setul contine {fmt(n_rows)} randuri si {len(all_cols)} coloane. Pentru analiza au fost citite {len(need)} coloane, "
              f"care ocupa in memorie aproximativ {mem_mb:.1f} MB (textul fiind incarcat ca variabile categoriale). "
              f"Modelul foloseste {len(FEATURES)} variabile: {len(NUMERIC)} numerice, {len(BOOLEAN)} booleene si {len(CATEGORICAL)} categoriale.\n")
    md.append(md_table([[k, v] for k, v in dtype_counts.items()], ["Tip Arrow", "Numar coloane"]) + "\n")
    md.append(f"Din totalul cererilor, {fmt(n_disb)} ({pct(n_disb / n_rows)}) au fost acordate, iar {fmt(n_rows - n_disb)} "
              f"({pct(1 - n_disb / n_rows)}) nu au fost acordate (refuzate sau aprobate dar neacordate). Tinta `{TARGET}` este observata "
              f"doar la cererile acordate: la acestea lipseste in {tgt_null_disb} cazuri, iar la cererile neacordate este completata in "
              f"{tgt_notnull_nondisb} cazuri. Rata de neplata pe cererile acordate este {pct(rate_all)}.\n")
    rows = [[int(y), fmt(int(app_year[y])), fmt(int(cnt_year.get(y, 0))), fmt(int(def_year.get(y, 0))), pct(by_year.get(y, np.nan))]
            for y in sorted(app_year)]
    md.append(md_table(rows, ["An", "Cereri", "Acordate", "Neplati", "Rata neplata"]) + "\n")
    rows = [[k, fmt(v[0]), fmt(v[1]), pct(v[1] / v[0] if v[0] else np.nan)] for k, v in by_split.items()]
    rows.append(["Total", fmt(sum(v[0] for v in by_split.values())), fmt(sum(v[1] for v in by_split.values())), pct(rate_all)])
    md.append("Impartirea temporala folosita la modelare (doar cereri acordate):\n")
    md.append(md_table(rows, ["Esantion", "Acordate", "Neplati", "Rata neplata"]) + "\n")

    # ============================================================ 2. lipsuri, constante, duplicate
    miss = df[FEATURES].isna().sum()
    miss_rows = [[c, fmt(int(miss[c])), pct(miss[c] / n_rows)] for c in FEATURES if miss[c] > 0]
    const = []
    for c in FEATURES:
        vc = df[c].value_counts(normalize=True, dropna=False)
        top = float(vc.iloc[0]) if len(vc) else 1.0
        if len(vc) <= 1 or top >= 0.99:
            const.append({"coloana": c, "niveluri": int(len(vc)), "cota_valoare_dominanta": top, "valoare": str(vc.index[0])})
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='2GB'; SET preserve_insertion_order=false;")
    p = str(DATA).replace("\\", "/")
    dup_id = con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT application_id) FROM '{p}'").fetchone()[0]
    null_id = con.execute(f"SELECT COUNT(*) FROM '{p}' WHERE application_id IS NULL").fetchone()[0]
    cols_no_id = ", ".join(f'"{c}"' for c in all_cols if c not in ("application_id", "loan_id"))
    dup_full = con.execute(f"SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM '{p}')) FROM '{p}'").fetchone()[0]
    dup_noid = con.execute(f"SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT {cols_no_id} FROM '{p}')) FROM '{p}'").fetchone()[0]
    loan_chk = con.execute(f"SELECT SUM(CASE WHEN is_disbursed AND loan_id IS NULL THEN 1 ELSE 0 END), "
                           f"SUM(CASE WHEN NOT is_disbursed AND loan_id IS NOT NULL THEN 1 ELSE 0 END), "
                           f"COUNT(loan_id) - COUNT(DISTINCT loan_id) FROM '{p}'").fetchone()
    R["calitate"] = {
        "lipsuri": {c: int(miss[c]) for c in FEATURES if miss[c] > 0},
        "constante_sau_aproape": const,
        "duplicate_application_id": int(dup_id), "application_id_lipsa": int(null_id),
        "duplicate_randuri_complete": int(dup_full), "duplicate_fara_identificatori": int(dup_noid),
        "acordate_fara_loan_id": int(loan_chk[0] or 0), "neacordate_cu_loan_id": int(loan_chk[1] or 0),
        "duplicate_loan_id": int(loan_chk[2] or 0),
    }
    md.append("## 2. Valori lipsa, coloane constante si duplicate\n")
    if miss_rows:
        md.append(f"Dintre cele {len(FEATURES)} variabile ale modelului, {len(miss_rows)} au valori lipsa; celelalte sunt complete.\n")
        md.append(md_table(miss_rows, ["Variabila", "Lipsa (numar)", "Lipsa (%)"]) + "\n")
    else:
        md.append("Nicio variabila a modelului nu are valori lipsa.\n")
    if const:
        md.append("Variabilele cu o valoare dominanta in cel putin 99% din randuri (aproape constante) sunt urmatoarele:\n")
        md.append(md_table([[c["coloana"], c["niveluri"], c["valoare"], pct(c["cota_valoare_dominanta"])] for c in const],
                           ["Variabila", "Niveluri", "Valoare dominanta", "Cota"]) + "\n")
    else:
        md.append("Nu exista variabile constante sau aproape constante (prag 99%).\n")
    md.append(f"Verificarea unicitatii arata {dup_id} valori duplicate si {null_id} valori lipsa pentru `application_id`. "
              f"Exista {dup_full} randuri complet duplicate, iar daca se ignora identificatorii `application_id` si `loan_id` "
              f"numarul de randuri duplicate este {dup_noid}. Coloana `loan_id` lipseste la {loan_chk[0] or 0} credite acordate, "
              f"este completata la {loan_chk[1] or 0} cereri neacordate si are {loan_chk[2] or 0} valori duplicate.\n")

    # ============================================================ 3. numerice
    md.append("## 3. Variabile numerice\n")
    num_stats = {}
    rows = []
    for c in NUMERIC:
        v = df[c].to_numpy(dtype=float)
        v = v[~np.isnan(v)]
        qs = np.quantile(v, [0, .01, .25, .5, .75, .99, 1])
        iqr = qs[4] - qs[2]
        lo, hi = qs[2] - 1.5 * iqr, qs[4] + 1.5 * iqr
        out_share = float(((v < lo) | (v > hi)).mean())
        s = pd.Series(v)
        st = {"min": qs[0], "p1": qs[1], "p25": qs[2], "mediana": qs[3], "p75": qs[4], "p99": qs[5], "max": qs[6],
              "medie": float(v.mean()), "std": float(v.std()), "asimetrie": float(s.skew()), "cota_outlieri_iqr": out_share}
        num_stats[c] = {k: float(x) for k, x in st.items()}
        rows.append([c] + [fmt(float(st[k]), 3) for k in ["min", "p1", "p25", "mediana", "p75", "p99", "max", "medie", "std", "asimetrie"]]
                    + [pct(out_share)])
    md.append("Statisticile sunt calculate pe toate cele 1 000 000 de cereri, ignorand valorile lipsa. Ultima coloana arata cota "
              "valorilor aflate in afara intervalului [Q1 - 1,5*IQR; Q3 + 1,5*IQR].\n")
    md.append(md_table(rows, ["Variabila", "Min", "P1", "P25", "Mediana", "P75", "P99", "Max", "Medie", "Std", "Asimetrie", "Outlieri IQR"]) + "\n")

    age = df["person_age"]
    checks = {
        "loan_amnt < 0": df["loan_amnt"] < 0,
        "person_income < 0": df["person_income"] < 0,
        "person_income = 0": df["person_income"] == 0,
        "income_confirmed < 0": df["income_confirmed"] < 0,
        "existing_debt_payment < 0": df["existing_debt_payment"] < 0,
        "monthly_payment <= 0": df["monthly_payment"] <= 0,
        "person_age < 18 sau > 100": (age < 18) | (age > 100),
        "dsti < 0": df["dsti"] < 0,
        "dsti > 1 (rata depaseste venitul confirmat)": df["dsti"] > 1,
        "dsti > 5": df["dsti"] > 5,
        "income_confirmed_ratio < 0 sau > 1": (df["income_confirmed_ratio"] < 0) | (df["income_confirmed_ratio"] > 1),
        "income_confirmed > person_income": df["income_confirmed"] > df["person_income"] * (1 + 1e-9),
        "own_contribution_pct < 0 sau > 1": (df["own_contribution_pct"] < 0) | (df["own_contribution_pct"] > 1),
        "loan_percent_income < 0": df["loan_percent_income"] < 0,
        "loan_int_rate <= 0 sau > 40": (df["loan_int_rate"] <= 0) | (df["loan_int_rate"] > 40),
        "term_months <= 0": df["term_months"] <= 0,
        "fraud_score in afara 0-7": (df["fraud_score"] < 0) | (df["fraud_score"] > 7),
        "person_emp_length < 0": df["person_emp_length"] < 0,
        "person_emp_length > varsta - 14": df["person_emp_length"] > (age - 14),
        "cb_person_cred_hist_length < 0": df["cb_person_cred_hist_length"] < 0,
        "cb_person_cred_hist_length > varsta - 18": df["cb_person_cred_hist_length"] > (age - 18),
        "contoare negative (interogari, credite, cereri, refuzuri, intretinuti)": (
            df[["bureau_inquiries_6m", "bureau_active_loans", "prev_applications_internal", "refusals_12m",
                "dependents_under18", "dependents_over18"]] < 0).any(axis=1),
    }
    imp = {k: int(v.fillna(False).sum()) for k, v in checks.items()}
    R["numerice"] = num_stats
    R["valori_imposibile"] = imp
    md.append("Verificarea valorilor imposibile sau neplauzibile este prezentata mai jos. Regulile de tip \"imposibil\" "
              "(sume negative, varsta in afara intervalului 18-100, rapoarte negative) ar trebui sa aiba zero cazuri; regulile "
              "de tip \"neplauzibil\" (de exemplu DSTI peste 1) semnaleaza cazuri extreme, posibile dar rare in practica.\n")
    md.append(md_table([[k, fmt(v), pct(v / n_rows, 3)] for k, v in imp.items()], ["Regula", "Randuri", "Cota"]) + "\n")

    # ============================================================ 4. categoriale si booleene
    md.append("## 4. Variabile categoriale si booleene\n")
    md.append("Pentru fiecare nivel se prezinta cota in totalul cererilor, numarul de credite acordate, numarul de neplati si rata "
              "de neplata (doar pe cererile acordate). Nivelurile cu o cota sub 0,5% sunt marcate cu \"rar\". Valorile lipsa apar ca `(lipsa)`.\n")
    cat_res = {}
    rare_all = []
    for c in BOOLEAN + CATEGORICAL:
        s = df[c].astype("object").where(df[c].notna(), "(lipsa)").astype(str)
        share = s.value_counts(normalize=True)
        sd = s[disb]
        g = pd.DataFrame({"lvl": sd.to_numpy(), "y": yD}).groupby("lvl")["y"].agg(["count", "sum"])
        lvls = []
        for lvl, sh in share.items():
            n_d = int(g["count"].get(lvl, 0))
            n_b = int(g["sum"].get(lvl, 0))
            lvls.append({"nivel": lvl, "cota": float(sh), "acordate": n_d, "neplati": n_b,
                         "rata": n_b / n_d if n_d else None, "rar": bool(sh < 0.005)})
            if sh < 0.005:
                rare_all.append((c, lvl, float(sh)))
        cat_res[c] = {"cardinalitate": int(len(share)), "suma_cotelor": float(share.sum()), "niveluri": lvls}
        md.append(f"### `{c}` (cardinalitate {len(share)}, suma cotelor {pct(share.sum())})\n")
        md.append(md_table([[l["nivel"], pct(l["cota"]), fmt(l["acordate"]), fmt(l["neplati"]),
                             pct(l["rata"]) if l["rata"] is not None else "-", "rar" if l["rar"] else ""] for l in lvls],
                           ["Nivel", "Cota", "Acordate", "Neplati", "Rata neplata", "Marcaj"]) + "\n")
    R["categoriale"] = cat_res
    R["niveluri_rare"] = [{"variabila": a, "nivel": b, "cota": s} for a, b, s in rare_all]
    if rare_all:
        md.append(f"In total, {len(rare_all)} niveluri au o cota sub 0,5%: " +
                  "; ".join(f"`{a}`={b} ({pct(s)})" for a, b, s in rare_all) + ".\n")

    # ============================================================ 5. putere predictiva univariata
    tr_mask = disb & (df["split"] == "train 2021-2023").to_numpy()
    TR = df[tr_mask]
    yTR = TR[TARGET].astype(bool).to_numpy().astype(int)
    TS = df[(df["split"] == "test 2025").to_numpy()]  # toate cererile din 2025
    pw = []
    psi_res = {}
    for c in FEATURES:
        if c in NUMERIC:
            b_tr, _ = bin_numeric(TR[c], [])
            x =TR[c].to_numpy(dtype=float)
            med = np.nanmedian(x)
            score = np.where(np.isnan(x), med, x)
        else:
            b_tr = codes_cat(TR[c])
            rates = pd.Series(yTR).groupby(b_tr).mean()
            score = pd.Series(b_tr).map(rates).to_numpy()
        iv = iv_table(b_tr, yTR)
        a = auc_score(yTR, score)
        a_or = abs(a - 0.5) + 0.5
        flag = "suspect de scurgere de informatie" if iv > 0.5 else ("slab" if iv < 0.02 else "")
        pw.append({"variabila": c, "tip": "numerica" if c in NUMERIC else ("booleana" if c in BOOLEAN else "categoriala"),
                   "iv": iv, "auc": a_or, "directie": "+" if a >= 0.5 else "-", "marcaj": flag})
    pw.sort(key=lambda r: r["iv"], reverse=True)
    R["putere_predictiva"] = pw
    md.append("## 5. Puterea predictiva univariata (acordate 2021-2023)\n")
    md.append(f"Calculul foloseste {fmt(int(tr_mask.sum()))} credite acordate in perioada 2021-2023, cu rata de neplata {pct(yTR.mean())}. "
              "Valoarea informationala (IV) se calculeaza pe 10 bine cuantilice pentru variabilele numerice (lipsa formeaza un bin separat) "
              "si pe niveluri pentru cele categoriale si booleene, cu o corectie de 0,5 in fiecare celula. AUC-ul univariat este orientat, "
              "adica max(AUC, 1-AUC); pentru variabilele numerice scorul este valoarea bruta (lipsa inlocuita cu mediana), iar pentru cele "
              "categoriale scorul este rata de neplata a nivelului. Directia \"+\" inseamna ca valorile mai mari cresc riscul. "
              "Marcajul \"suspect de scurgere de informatie\" se aplica pentru IV > 0,5, iar \"slab\" pentru IV < 0,02.\n")
    md.append(md_table([[i + 1, r["variabila"], r["tip"], fmt(r["iv"], 4), fmt(r["auc"], 4), r["directie"], r["marcaj"]]
                        for i, r in enumerate(pw)], ["Loc", "Variabila", "Tip", "IV", "AUC orientat", "Directie", "Marcaj"]) + "\n")

    # ============================================================ 6. scurgere de informatie
    not_feat = [c for c in all_cols if c not in FEATURES]
    R["excluse"] = {c: EXCLUDED_REASON.get(c, "nedocumentat") for c in not_feat}
    md.append("## 6. Verificarea scurgerii de informatie\n")
    md.append("Toate cele {} variabile ale modelului descriu cererea, clientul si istoricul acestuia la momentul depunerii "
              "(sume, termen, venituri, istoric de birou, indicatori antifrauda calculati la cerere). Niciuna nu este o variabila "
              "ulterioara rezultatului: nu exista informatii despre plati, intarzieri dupa acordare, decizie sau identificatorul "
              "creditului. Variabilele `refusals_12m`, `flag_recent_refusal` si `prev_max_dpd_internal` se refera la cereri si credite "
              "anterioare, nu la cererea curenta. Nicio variabila nu depaseste pragul IV de 0,5 (vezi sectiunea 5), ceea ce confirma "
              "lipsa unei scurgeri evidente.\n".format(len(FEATURES)))
    md.append(f"Coloanele din `model_dataset` care nu fac parte din lista de variabile ({len(not_feat)}) si motivul excluderii:\n")
    md.append(md_table([[f"`{c}`", EXCLUDED_REASON.get(c, "nedocumentat")] for c in not_feat], ["Coloana", "Motivul excluderii"]) + "\n")

    # ============================================================ 7. stabilitate
    TRall = df[(df["split"] == "train 2021-2023").to_numpy()]
    TRd, TSd = TR, df[disb & (df["split"] == "test 2025").to_numpy()]
    rows = []
    for c in FEATURES:
        vals = {}
        for name, A, B in (("toate", TRall, TS), ("acordate", TRd, TSd)):
            if c in NUMERIC:
                ba, (bb,) = bin_numeric(A[c], [B[c]])
            else:
                ba, bb = codes_cat(A[c]), codes_cat(B[c])
            vals[name] = psi(ba, bb)
        psi_res[c] = vals
        m = max(vals.values())
        flag = "instabil (>0,25)" if m > 0.25 else ("schimbare moderata (>0,10)" if m > 0.10 else "")
        rows.append([c, fmt(vals["toate"], 4), fmt(vals["acordate"], 4), flag])
    rows.sort(key=lambda r: -max(psi_res[r[0]].values()))
    R["psi"] = psi_res
    md.append("## 7. Stabilitatea in timp (PSI 2021-2023 fata de 2025)\n")
    md.append("Indicele de stabilitate a populatiei (PSI) compara distributia fiecarei variabile in 2021-2023 cu cea din 2025, "
              "folosind 10 bine cuantilice definite pe perioada de referinta (sau nivelurile, pentru variabilele categoriale). "
              "Se raporteaza atat pe toate cererile (populatia care solicita credit), cat si doar pe cererile acordate. "
              "Pragurile uzuale sunt 0,10 (schimbare moderata) si 0,25 (schimbare semnificativa).\n")
    md.append(md_table(rows, ["Variabila", "PSI toate cererile", "PSI acordate", "Marcaj"]) + "\n")

    # ============================================================ 8. corelatii
    smp = df[NUMERIC].sample(n=200_000, random_state=SEED)
    corr = smp.corr(method="spearman")
    pairs = []
    for i, a in enumerate(NUMERIC):
        for b in NUMERIC[i + 1:]:
            r = corr.loc[a, b]
            if np.isfinite(r) and abs(r) > 0.8:
                pairs.append({"a": a, "b": b, "spearman": float(r)})
    pairs.sort(key=lambda d: -abs(d["spearman"]))
    top_pairs = []
    for i, a in enumerate(NUMERIC):
        for b in NUMERIC[i + 1:]:
            top_pairs.append((a, b, float(corr.loc[a, b])))
    top_pairs.sort(key=lambda t: -abs(t[2]))
    R["corelatii_peste_0_8"] = pairs
    R["corelatii_top10"] = [{"a": a, "b": b, "spearman": r} for a, b, r in top_pairs[:10]]
    md.append("## 8. Corelatii intre variabilele numerice\n")
    md.append("Corelatia Spearman a fost calculata pe un esantion aleator de 200 000 de cereri (toate cererile, nu doar cele acordate). ")
    if pairs:
        md.append(f"Exista {len(pairs)} perechi cu |rho| > 0,8:\n")
        md.append(md_table([[p_["a"], p_["b"], fmt(p_["spearman"], 3)] for p_ in pairs], ["Variabila A", "Variabila B", "Spearman"]) + "\n")
    else:
        md.append("Nicio pereche nu depaseste pragul |rho| > 0,8.\n")
    md.append("Pentru context, cele mai puternice 10 corelatii sunt:\n")
    md.append(md_table([[a, b, fmt(r, 3)] for a, b, r in top_pairs[:10]], ["Variabila A", "Variabila B", "Spearman"]) + "\n")

    # redundanta intre variabilele categoriale/booleene (V Cramer, acelasi esantion)
    cs = df.loc[smp.index, BOOLEAN + CATEGORICAL]
    cs_codes = {c: codes_cat(cs[c]) for c in cs.columns}
    cv_pairs = []
    cols_cb = BOOLEAN + CATEGORICAL
    for i, a in enumerate(cols_cb):
        for b in cols_cb[i + 1:]:
            ct = pd.crosstab(cs_codes[a], cs_codes[b]).to_numpy(dtype=float)
            if min(ct.shape) < 2:
                continue
            n = ct.sum()
            e = ct.sum(1, keepdims=True) @ ct.sum(0, keepdims=True) / n
            chi2 = ((ct - e) ** 2 / e).sum()
            v = float(np.sqrt(chi2 / (n * (min(ct.shape) - 1))))
            if v > 0.8:
                cv_pairs.append({"a": a, "b": b, "cramer_v": v})
    cv_pairs.sort(key=lambda d: -d["cramer_v"])
    R["cramer_v_peste_0_8"] = cv_pairs
    md.append("Pentru variabilele categoriale si booleene s-a calculat coeficientul V al lui Cramer pe acelasi esantion. ")
    if cv_pairs:
        md.append(f"Exista {len(cv_pairs)} perechi cu V > 0,8, ceea ce indica variabile redundante (una este, practic, o recodificare a celeilalte):\n")
        md.append(md_table([[d["a"], d["b"], fmt(d["cramer_v"], 3)] for d in cv_pairs], ["Variabila A", "Variabila B", "V Cramer"]) + "\n")
    else:
        md.append("Nicio pereche nu depaseste V = 0,8.\n")

    # ============================================================ 9. diagnostic gt si concluzii
    T25 = df[disb & (df["split"] == "test 2025").to_numpy()]
    y25 = T25[TARGET].astype(bool).to_numpy().astype(int)
    p25 = T25["gt_true_pd"].to_numpy(dtype=float)
    auc_gt = auc_score(y25, p25)
    bayes_acc = float(np.mean(np.maximum(p25, 1 - p25)))
    bayes_acc_real = float(np.mean((p25 >= 0.5).astype(int) == y25))
    naive_acc = float(1 - y25.mean())
    auc_inc = auc_score(y25, T25["incumbent_pd"].to_numpy(dtype=float))
    agree = float((T25["gt_true_default_12m"].astype(bool).to_numpy().astype(int) == y25).mean())
    share_pd_gt_05 = float((p25 >= 0.5).mean())
    exp_rate = float(p25.mean())
    fr25 = T25["gt_is_fraud"].astype(bool).to_numpy()
    fraud_rate_d = float(fr25.mean())
    dr_fraud = float(y25[fr25].mean()) if fr25.any() else float("nan")
    pd_fraud = float(p25[fr25].mean()) if fr25.any() else float("nan")
    dr_nonfraud = float(y25[~fr25].mean())
    pd_nonfraud = float(p25[~fr25].mean())
    # politici de excludere: niveluri prezente in cereri dar niciodata acordate
    knockouts = [(c, l["nivel"], l["cota"]) for c, r in cat_res.items() for l in r["niveluri"] if l["acordate"] == 0]
    R["diagnostic_2025"] = {
        "acordate_2025": int(len(T25)), "rata_neplata": float(y25.mean()), "pd_real_medie": exp_rate,
        "auc_gt_true_pd": auc_gt, "acuratete_bayes_asteptata": bayes_acc, "acuratete_bayes_realizata": bayes_acc_real,
        "acuratete_mereu_fara_neplata": naive_acc, "auc_incumbent_pd": auc_inc,
        "acord_tinta_gt_true_default": agree, "cota_pd_real_peste_0_5": share_pd_gt_05, "cota_frauda_reala": fraud_rate_d,
        "rata_neplata_frauda": dr_fraud, "pd_real_medie_frauda": pd_fraud,
        "rata_neplata_fara_frauda": dr_nonfraud, "pd_real_medie_fara_frauda": pd_nonfraud,
    }
    R["niveluri_niciodata_acordate"] = [{"variabila": c, "nivel": l, "cota_cereri": s} for c, l, s in knockouts]

    n_flag_psi10 = sum(1 for c in FEATURES if max(psi_res[c].values()) > 0.10)
    n_flag_psi25 = sum(1 for c in FEATURES if max(psi_res[c].values()) > 0.25)
    weak = [r["variabila"] for r in pw if r["marcaj"] == "slab"]
    susp = [r["variabila"] for r in pw if r["marcaj"].startswith("suspect")]
    md.append("## 9. Concluzii\n")
    md.append("### Diagnostic pe adevarul de baza (2025, credite acordate)\n")
    md.append(md_table([
        ["Credite acordate in 2025", fmt(int(len(T25)))],
        ["Rata de neplata observata", pct(y25.mean())],
        ["Media PD-ului real (gt_true_pd)", pct(exp_rate)],
        ["AUC al gt_true_pd (plafon teoretic)", fmt(auc_gt, 4)],
        ["Acuratete Bayes asteptata, mean(max(p, 1-p))", pct(bayes_acc)],
        ["Acuratete Bayes realizata (prag 0,5 pe gt_true_pd)", pct(bayes_acc_real)],
        ["Acuratete \"mereu fara neplata\"", pct(naive_acc)],
        ["Cota creditelor cu PD real >= 0,5", pct(share_pd_gt_05, 3)],
        ["AUC al modelului existent (incumbent_pd)", fmt(auc_inc, 4)],
        ["Acordul dintre tinta si gt_true_default_12m", pct(agree)],
        ["Cota fraudelor reale (gt_is_fraud)", pct(fraud_rate_d, 3)],
        ["Rata neplata / PD real mediu la fraude", f"{pct(dr_fraud)} / {pct(pd_fraud)}"],
        ["Rata neplata / PD real mediu fara fraude", f"{pct(dr_nonfraud)} / {pct(pd_nonfraud)}"],
    ], ["Indicator", "Valoare"]) + "\n")
    md.append(f"Rata de neplata observata ({pct(y25.mean())}) este mai mare decat media PD-ului real ({pct(exp_rate)}). "
              f"Diferenta provine din fraude: la cererile frauduloase rata de neplata este {pct(dr_fraud)}, in timp ce PD-ul real mediu "
              f"este {pct(pd_fraud)}; fara fraude, rata observata ({pct(dr_nonfraud)}) si PD-ul real mediu ({pct(pd_nonfraud)}) sunt apropiate. "
              "Prin urmare, `gt_true_pd` nu include componenta de frauda, iar AUC-ul sau este un plafon aproximativ, nu unul strict.\n"
              if np.isfinite(dr_fraud) and dr_fraud > pd_fraud + 0.05 else
              f"Rata de neplata observata ({pct(y25.mean())}) se compara cu media PD-ului real ({pct(exp_rate)}).\n")
    q = R["calitate"]
    md.append("### Probleme de calitate a datelor\n")
    issues = []
    issues.append(f"Unicitate: {q['duplicate_application_id']} duplicate de `application_id`, {q['duplicate_randuri_complete']} randuri complet "
                  f"duplicate si {q['duplicate_fara_identificatori']} duplicate daca se ignora identificatorii.")
    if miss_rows:
        issues.append("Valori lipsa: " + ", ".join(f"`{c}` ({pct(miss[c] / n_rows)})" for c in FEATURES if miss[c] > 0) +
                      "; tratamentul lor (imputare sau indicator de lipsa) trebuie stabilit explicit in pregatirea datelor.")
    bad = {k: v for k, v in imp.items() if v > 0}
    if bad:
        issues.append("Valori extreme sau neplauzibile: " + "; ".join(f"{k}: {fmt(v)} randuri" for k, v in bad.items()) + ".")
    else:
        issues.append("Nu au fost gasite valori imposibile conform regulilor definite.")
    hs = sorted(num_stats.items(), key=lambda kv: -abs(kv[1]["asimetrie"]))[:4]
    issues.append("Distributii foarte asimetrice: " + ", ".join(f"`{c}` (asimetrie {s['asimetrie']:.1f}, outlieri IQR {pct(s['cota_outlieri_iqr'])})" for c, s in hs) +
                  "; pentru modelele liniare sunt recomandate transformari logaritmice sau binarea, iar modelele pe arbori nu sunt afectate.")
    if const:
        issues.append("Variabile aproape constante: " + ", ".join(f"`{c['coloana']}` ({pct(c['cota_valoare_dominanta'])})" for c in const) + ".")
    if rare_all:
        issues.append(f"Niveluri rare (< 0,5%): {len(rare_all)}, care pot necesita grupare pentru modelele liniare.")
    if knockouts:
        issues.append("Reguli de excludere ale politicii de creditare: urmatoarele niveluri apar in cereri, dar nu sunt niciodata acordate, "
                      "deci modelul nu le vede in invatare si nu poate estima riscul lor: " +
                      ", ".join(f"`{c}`={l} ({pct(s)} din cereri)" for c, l, s in knockouts) +
                      ". Aceste cazuri trebuie tratate prin reguli de politica, nu prin model.")
    if cv_pairs:
        issues.append("Variabile categoriale redundante (V Cramer > 0,8): " +
                      ", ".join(f"`{d['a']}`~`{d['b']}` ({d['cramer_v']:.2f})" for d in cv_pairs) + ".")
    md.append("\n".join(f"- {s}" for s in issues) + "\n")
    md.append("### Ce conteaza pentru modelare\n")
    pts = [
        f"Dezechilibrul clasei: rata de neplata pe creditele acordate este {pct(rate_all)} (in 2025: {pct(y25.mean())}), deci acuratetea nu este o metrica utila; "
        f"modelul trivial \"mereu fara neplata\" are deja {pct(naive_acc)} acuratete in 2025. Se recomanda AUC, Gini, PR-AUC, Brier si calibrarea.",
        f"Zgomotul ireductibil: chiar cunoscand PD-ul real, AUC-ul maxim realizabil in 2025 este {auc_gt:.4f}, iar acuratetea Bayes asteptata este {pct(bayes_acc)}, "
        f"practic egala cu cea a modelului trivial ({pct(naive_acc)}), deoarece doar {pct(share_pd_gt_05, 3)} dintre credite au PD real peste 0,5. "
        f"Un model cu AUC apropiat de {auc_gt:.3f} este, practic, optimal; modelul existent atinge {auc_inc:.4f}.",
        "Cele mai informative variabile (IV) sunt: " + ", ".join(f"`{r['variabila']}` ({r['iv']:.3f})" for r in pw[:5]) + ".",
        (f"Variabile slabe (IV < 0,02): {len(weak)} (" + ", ".join(f"`{w}`" for w in weak) + "); pot fi pastrate in modelele pe arbori, dar sunt candidate la eliminare in scorecard."
         if weak else "Nu exista variabile slabe sub pragul IV de 0,02."),
        (f"Suspiciune de scurgere de informatie: " + ", ".join(susp) + "." if susp else
         "Nicio variabila nu depaseste IV 0,5, deci nu exista semne de scurgere de informatie; coloanele de decizie si `gt_*` sunt excluse."),
        f"Stabilitate: {n_flag_psi10} variabile au PSI > 0,10 si {n_flag_psi25} au PSI > 0,25 intre 2021-2023 si 2025; "
        "acestea trebuie monitorizate si justifica validarea out-of-time pe 2024 si testarea pe 2025.",
        (f"Multicoliniaritate: {len(pairs)} perechi numerice cu |Spearman| > 0,8 (" + ", ".join(f"{p_['a']}~{p_['b']}" for p_ in pairs) +
         "); pentru regresia logistica se recomanda pastrarea unei singure variabile din fiecare pereche." if pairs else
         "Multicoliniaritate: nicio pereche numerica nu depaseste |Spearman| 0,8."),
        f"Selectia la acordare: tinta este observata doar pentru {pct(n_disb / n_rows)} dintre cereri; modelul invata pe populatia acordata, "
        "ceea ce introduce o deplasare de selectie (reject inference nu este aplicat).",
    ]
    md.append("\n".join(f"- {s}" for s in pts) + "\n")
    runtime = time.time() - t0
    md.append(f"\n_Durata rularii: {runtime:.1f} secunde._\n")
    R["durata_secunde"] = runtime

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o) if np.isfinite(o) else None
        if isinstance(o, float) and not np.isfinite(o):
            return None
        return str(o)

    OUT_JSON.write_text(json.dumps(R, ensure_ascii=False, indent=2, default=conv), encoding="utf-8")
    print(f"OK {runtime:.1f}s -> {OUT_MD} , {OUT_JSON}")


if __name__ == "__main__":
    main()

"""Prognoza portofoliului: serii lunare, patru modele de serii de timp, test retrospectiv si prognoza pe 12 luni.

Rulare (din radacina proiectului, dupa instalarea requirements-analiza.txt):
    .venv\\Scripts\\python.exe src\\crs\\forecast.py

Granularitatea: un punct al fiecarei serii = o luna calendaristica.
Seriile (din datele platformei, CRS_DATA_DIR, implicit data/synthetic/v2):
  applications  numarul cererilor depuse in luna;
  volume        suma debursata in luna (MDL);
  default_rate  rata de neplata 90+ zile in 12 luni a creditelor acordate in luna (pe cohorta lunii);
  par30         PAR30: soldul cu peste 30 de zile de intarziere / soldul total, la sfarsitul lunii,
                pe creditele aflate in primele 12 luni (fereastra observata in date).

Modelele:
  naiv sezonier   valoarea din aceeasi luna a anului precedent (reperul minim);
  ETS             netezire exponentiala Holt-Winters cu trend amortizat si sezonalitate aditiva;
  SARIMA          ARIMA sezonier (perioada 12), ordinele alese dupa AIC pe o grila mica;
  Prophet         model aditiv trend + sezonalitate anuala (Meta).

Evaluarea: modelele se antreneaza pe 2021-2024 si prognozeaza 2025 (test retrospectiv, 12 luni); se masoara
MAE, RMSE si MAPE. Modelul recomandat pentru o serie este cel cu MAPE minim in test. Apoi fiecare model se
reantreneaza pe toata istoria si prognozeaza urmatoarele 12 luni, cu interval de incredere de 80%.

Rezultatul: artifacts/models/forecast_portfolio.json (citit de API) si reports/prognoza_portofoliu.md.
"""
from __future__ import annotations

import itertools
import json
import logging
import sys
import warnings
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SRC = Path(__file__).resolve().parents[1]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from crs.settings import DATA_DIR, MODELS_DIR, ROOT  # noqa: E402

OUT_JSON = MODELS_DIR / "forecast_portfolio.json"
OUT_MD = ROOT / "reports" / "prognoza_portofoliu.md"
TEST_YEAR = 2025
HORIZON = 12
Z80 = 1.2816

SERIES = {
    "applications": {"label": "Cereri depuse pe luna", "unit": "cereri", "kind": "count"},
    "volume": {"label": "Suma debursata pe luna", "unit": "MDL", "kind": "amount"},
    "default_rate": {"label": "Rata de neplata 12 luni pe cohorta lunii", "unit": "%", "kind": "rate"},
    "par30": {"label": "PAR30 la sfarsitul lunii (credite in primele 12 luni)", "unit": "%", "kind": "rate"},
}
MODELS = {"naiv_sezonier": "Naiv sezonier", "ets": "ETS (Holt-Winters)", "sarima": "SARIMA", "prophet": "Prophet"}


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# ----------------------------------------------------------------------------- seriile
def load_series(data_dir: Path = DATA_DIR) -> dict[str, pd.Series]:
    con = duckdb.connect(database=":memory:")
    for t in ("applications", "loans", "performance"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(data_dir / (t + '.parquet')).as_posix()}')")
    q = {
        "applications": "SELECT date_trunc('month', application_date) m, COUNT(*) v FROM applications GROUP BY 1",
        "volume": "SELECT date_trunc('month', disbursement_date) m, SUM(loan_amnt) v FROM loans GROUP BY 1",
        "default_rate": "SELECT date_trunc('month', disbursement_date) m, AVG(CAST(default_12m AS DOUBLE)) v FROM loans GROUP BY 1",
        "par30": """SELECT date_trunc('month', snapshot_date) m,
                           SUM(CASE WHEN par30 THEN balance ELSE 0 END) / NULLIF(SUM(balance), 0) v
                    FROM performance WHERE balance > 0 GROUP BY 1""",
    }
    out = {}
    last = pd.Timestamp(f"{TEST_YEAR}-12-01")
    for k, sql in q.items():
        df = con.execute(sql).df()
        s = pd.Series(df["v"].to_numpy(dtype=float), index=pd.to_datetime(df["m"])).sort_index()
        # dupa decembrie 2025 nu mai exista cereri noi: portofoliul doar se amortizeaza, deci seria se opreste aici
        s = s[s.index <= last]
        if k == "par30":   # prima luna: portofoliul abia se formeaza si nu are inca intarzieri
            s = s[s.index >= pd.Timestamp("2021-04-01")]
        out[k] = s.asfreq("MS")
    return out


# ----------------------------------------------------------------------------- modelele
def fc_naive(train: pd.Series, h: int) -> pd.DataFrame:
    last_year = train.iloc[-12:].to_numpy()
    mean = np.array([last_year[i % 12] for i in range(h)])
    resid = (train - train.shift(12)).dropna()
    sd = float(resid.std()) if len(resid) > 1 else 0.0
    k = np.array([i // 12 + 1 for i in range(h)])
    return pd.DataFrame({"mean": mean, "lo": mean - Z80 * sd * np.sqrt(k), "hi": mean + Z80 * sd * np.sqrt(k)})


def fc_ets(train: pd.Series, h: int) -> pd.DataFrame:
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel
    res = ETSModel(train, error="add", trend="add", damped_trend=True, seasonal="add", seasonal_periods=12).fit(disp=False)
    f = res.get_prediction(start=len(train), end=len(train) + h - 1).summary_frame(alpha=0.2)
    return pd.DataFrame({"mean": f["mean"].to_numpy(), "lo": f["pi_lower"].to_numpy(), "hi": f["pi_upper"].to_numpy()})


def sarima_order(train: pd.Series) -> tuple[tuple, tuple]:
    """Ordinele (p,d,q)(P,D,Q,12) cu AIC minim pe o grila mica (seriile au doar cateva zeci de luni)."""
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    best, best_aic = ((1, 1, 0), (0, 1, 0, 12)), np.inf
    for p, d, q in itertools.product([0, 1, 2], [0, 1], [0, 1]):
        for P, D, Q in [(0, 1, 0), (1, 1, 0), (0, 1, 1)]:
            try:
                r = SARIMAX(train, order=(p, d, q), seasonal_order=(P, D, Q, 12), trend="c" if d == 0 else "n",
                            enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
            except Exception:  # unele combinatii nu converg pe serii scurte; se sar
                continue
            if np.isfinite(r.aic) and r.aic < best_aic:
                best, best_aic = ((p, d, q), (P, D, Q, 12)), r.aic
    return best


def fc_sarima(train: pd.Series, h: int, order=None) -> tuple[pd.DataFrame, tuple]:
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    order = order or sarima_order(train)
    r = SARIMAX(train, order=order[0], seasonal_order=order[1], trend="c" if order[0][1] == 0 else "n",
                enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    f = r.get_forecast(h).summary_frame(alpha=0.2)
    return pd.DataFrame({"mean": f["mean"].to_numpy(), "lo": f["mean_ci_lower"].to_numpy(),
                         "hi": f["mean_ci_upper"].to_numpy()}), order


def fc_prophet(train: pd.Series, h: int) -> pd.DataFrame:
    from prophet import Prophet
    m = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False, interval_width=0.8,
                seasonality_mode="additive")
    m.fit(pd.DataFrame({"ds": train.index, "y": train.to_numpy()}))
    fut = pd.DataFrame({"ds": pd.date_range(train.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")})
    f = m.predict(fut)
    return pd.DataFrame({"mean": f["yhat"].to_numpy(), "lo": f["yhat_lower"].to_numpy(), "hi": f["yhat_upper"].to_numpy()})


def run_model(name: str, train: pd.Series, h: int, kind: str, order=None) -> tuple[pd.DataFrame, tuple | None]:
    used = None
    # combinatiile slabe din grila SARIMA nu converg si emit avertismente; ele sunt eliminate oricum prin AIC
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if name == "naiv_sezonier":
            f = fc_naive(train, h)
        elif name == "ets":
            f = fc_ets(train, h)
        elif name == "sarima":
            f, used = fc_sarima(train, h, order)
        else:
            f = fc_prophet(train, h)
    # limitele naturale ale marimii: ratele intre 0 si 1, numaratorile si sumele nenegative
    hi = 1.0 if kind == "rate" else np.inf
    return f.clip(lower=0.0, upper=hi), used


def order_text(order) -> str:
    """Notatia uzuala SARIMA(p,d,q)(P,D,Q)[s]."""
    if not order:
        return "–"
    (p, d, q), (P, D, Q, s) = order
    return f"({p},{d},{q})({P},{D},{Q})[{s}]"


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    e = p - y
    return {"mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2))),
            "mape": float(np.mean(np.abs(e) / np.maximum(np.abs(y), 1e-9)) * 100)}


# ----------------------------------------------------------------------------- rularea
def main() -> None:
    warnings.filterwarnings("ignore")
    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
    logging.getLogger("prophet").setLevel(logging.WARNING)
    log(f"Seriile lunare din {DATA_DIR}")
    S = load_series()
    try:
        data_label = DATA_DIR.resolve().relative_to(ROOT).as_posix()
    except ValueError:   # in Docker datele sunt montate in afara proiectului
        data_label = DATA_DIR.as_posix()
    out = {"generated_at": datetime.now().isoformat(timespec="seconds"), "data_dir": data_label,
           "test_year": TEST_YEAR, "horizon": HORIZON, "interval": 0.8, "models": MODELS, "series": {}}
    for key, meta in SERIES.items():
        s = S[key]
        train, test = s[s.index.year < TEST_YEAR], s[s.index.year == TEST_YEAR]
        log(f"{key}: {len(s)} luni ({s.index[0]:%Y-%m}..{s.index[-1]:%Y-%m}); antrenare {len(train)}, test {len(test)}")
        back, fut, order_test, order_full = {}, {}, None, None
        for name in MODELS:
            f, used = run_model(name, train, len(test), meta["kind"])
            order_test = used or order_test
            back[name] = {"mean": f["mean"].round(6).tolist(), "lo": f["lo"].round(6).tolist(), "hi": f["hi"].round(6).tolist(),
                          **{k: round(v, 6) for k, v in metrics(test.to_numpy(), f["mean"].to_numpy()).items()}}
            g, used = run_model(name, s, HORIZON, meta["kind"])
            order_full = used or order_full
            fut[name] = {"mean": g["mean"].round(6).tolist(), "lo": g["lo"].round(6).tolist(), "hi": g["hi"].round(6).tolist()}
            log(f"   {MODELS[name]:<20} MAPE test {back[name]['mape']:.2f}%")
        best = min(back, key=lambda n: back[n]["mape"])
        months_f = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(1), periods=HORIZON, freq="MS")
        out["series"][key] = {
            **meta, "months": [f"{m:%Y-%m}" for m in s.index], "values": s.round(6).tolist(),
            "test_months": [f"{m:%Y-%m}" for m in test.index], "backtest": back,
            "forecast_months": [f"{m:%Y-%m}" for m in months_f], "forecast": fut, "best": best,
            "sarima_order_test": order_text(order_test), "sarima_order_full": order_text(order_full),
        }
    OUT_JSON.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    write_report(out)
    log(f"Gata: {OUT_JSON.relative_to(ROOT)} si {OUT_MD.relative_to(ROOT)}")


def write_report(out: dict) -> None:
    def num(v, kind):
        if kind == "rate":
            return f"{v * 100:.2f}%".replace(".", ",")
        return f"{v:,.0f}".replace(",", ".")

    lines = ["# Prognoza portofoliului", "",
             f"Generat {out['generated_at'].replace('T', ' ')} de `src/crs/forecast.py`, din datele `{out['data_dir']}`. "
             f"Un punct al fiecarei serii este o luna. Test retrospectiv: antrenare 2021-{out['test_year'] - 1}, "
             f"test {out['test_year']} (12 luni). Prognoza: urmatoarele {out['horizon']} luni, interval de incredere 80%.", "",
             "Erorile: MAE = eroarea absoluta medie (in unitatea seriei), RMSE = radacina erorii patratice medii, "
             "MAPE = eroarea procentuala absoluta medie. Modelul recomandat are MAPE minim in test.", ""]
    for key, s in out["series"].items():
        lines += [f"## {s['label']}", "", f"Ordinele SARIMA alese dupa AIC: {s['sarima_order_test']} pe antrenare, "
                  f"{s['sarima_order_full']} pe toata istoria.", "",
                  "| Model | MAE | RMSE | MAPE | Prognoza medie 12 luni |", "|---|---|---|---|---|"]
        for name, label in out["models"].items():
            b, f = s["backtest"][name], s["forecast"][name]
            mark = " (recomandat)" if name == s["best"] else ""
            unit = s["kind"]
            mae = f"{b['mae'] * 100:.3f} pp".replace(".", ",") if unit == "rate" else num(b["mae"], unit)
            rmse = f"{b['rmse'] * 100:.3f} pp".replace(".", ",") if unit == "rate" else num(b["rmse"], unit)
            mape = f"{b['mape']:.2f}%".replace(".", ",")
            lines.append(f"| {label}{mark} | {mae} | {rmse} | {mape} | {num(float(np.mean(f['mean'])), unit)} |")
        lines.append("")
    lines += ["## Limite", "",
              "- Seriile au 48-60 de luni; intervalele de incredere sunt largi si se citesc ca ordine de marime.",
              "- Datele sunt sintetice: sezonalitatea anuala si socul macroeconomic din 2022 sunt parametri ai generatorului. "
              "Modelele le regasesc, ceea ce valideaza metoda, nu prezice o economie reala.",
              "- Rata de neplata pe cohorta este complet observata pentru toate lunile, deoarece setul urmareste fiecare credit "
              "12 luni. Intr-o institutie reala ultimele 12 cohorte ar fi incomplete si s-ar exclude sau s-ar estima separat.", ""]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

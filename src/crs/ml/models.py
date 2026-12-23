"""Modelele de baza cu interfata comuna.

Fiecare model expune:
  fit(X_tr, y_tr, X_va, y_va)   - antrenare (X_va/y_va = oprire timpurie, unde e cazul)
  predict_proba(X) -> ndarray   - probabilitatea de neplata
  contributions(X) -> ndarray   - contributii pe variabile in spatiul log-sansei, forma (n, k+1),
                                  ultima coloana = valoarea de baza (doar modelele explicabile)
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .features import BOOLEAN, CATEGORICAL, FEATURES, MISSING_INDICATORS, NUMERIC, monotone

SEED = 42


class _Tunable:
    """Hiperparametrii impliciti (cei din versiunea crs-v1) pot fi suprascrisi la constructie (fine-tuning)."""
    DEFAULTS: dict = {}

    def __init__(self, params: dict | None = None):
        self.params = {**self.DEFAULTS, **(params or {})}


def _as_str_cats(X: pd.DataFrame) -> pd.DataFrame:
    """Categoriile ca text, pentru CatBoost si scorecard. O categorie lipsa (camp necompletat intr-o cerere din
    platforma, setul v2) devine textul "nan": pentru model este o valoare nevazuta la antrenare, deci fara informatie.
    Datele de antrenare nu au categorii lipsa, asa ca antrenarea nu se schimba."""
    X = X.copy()
    for c in CATEGORICAL:
        s = X[c].astype(object)
        X[c] = s.where(s.notna(), "nan").astype(str)
    return X


# ----------------------------------------------------------------------------- scorecard
class ScorecardModel(_Tunable):
    name = "scorecard"
    label = "Scorecard (WoE + regresie logistica)"
    explainable = True

    def fit(self, X, y, X_va=None, y_va=None):
        from optbinning import BinningProcess, Scorecard
        from sklearn.linear_model import LogisticRegression
        bp = BinningProcess(FEATURES, categorical_variables=CATEGORICAL, min_prebin_size=0.02,
                            selection_criteria={"iv": {"min": 0.02}})
        self.sc = Scorecard(binning_process=bp, estimator=LogisticRegression(max_iter=1000),
                            scaling_method="pdo_odds",
                            scaling_method_params={"pdo": 20, "odds": 50, "scorecard_points": 600})
        self.sc.fit(_as_str_cats(X), y)
        return self

    def predict_proba(self, X):
        return self.sc.predict_proba(_as_str_cats(X))[:, 1]

    def contributions(self, X):
        bp = self.sc.binning_process_
        woe = bp.transform(_as_str_cats(X), metric="woe")
        est = self.sc.estimator_
        selected = list(woe.columns)
        coef = dict(zip(selected, est.coef_[0]))
        out = np.zeros((len(X), len(FEATURES) + 1))
        for j, f in enumerate(FEATURES):
            if f in coef:
                out[:, j] = coef[f] * woe[f].to_numpy()
        out[:, -1] = est.intercept_[0]
        return out

    def points_table(self) -> pd.DataFrame:
        return self.sc.table(style="summary")


# ----------------------------------------------------------------------------- LightGBM
class LGBMModel(_Tunable):
    name = "lightgbm"
    label = "LightGBM"
    explainable = True
    DEFAULTS = {"learning_rate": 0.03, "num_leaves": 63, "min_child_samples": 100, "subsample": 0.8,
                "colsample_bytree": 0.8, "reg_lambda": 1.0}

    def fit(self, X, y, X_va, y_va):
        import lightgbm as lgb
        mono = monotone()   # setul v3: directia efectului impusa pentru variabilele cu mecanism economic clar
        extra = ({"monotone_constraints": [mono.get(c, 0) for c in X.columns],
                  "monotone_constraints_method": "advanced"} if mono else {})
        self.m = lgb.LGBMClassifier(
            n_estimators=5000, subsample_freq=1, random_state=SEED, verbose=-1, **self.params, **extra)
        self.m.fit(X, y, eval_set=[(X_va, y_va)], eval_metric="auc",
                   callbacks=[lgb.early_stopping(150, verbose=False)])
        return self

    def predict_proba(self, X):
        return self.m.predict_proba(X)[:, 1]

    def contributions(self, X):
        return self.m.predict(X, pred_contrib=True)


# ----------------------------------------------------------------------------- XGBoost
class XGBModel(_Tunable):
    name = "xgboost"
    label = "XGBoost"
    explainable = True
    DEFAULTS = {"learning_rate": 0.03, "max_depth": 6, "min_child_weight": 5, "subsample": 0.8,
                "colsample_bytree": 0.8, "reg_lambda": 1.0}

    def fit(self, X, y, X_va, y_va):
        import xgboost as xgb
        mono = {c: d for c, d in monotone().items() if c in X.columns}
        extra = {"monotone_constraints": mono} if mono else {}
        self.m = xgb.XGBClassifier(
            n_estimators=5000, **self.params, **extra, tree_method="hist", enable_categorical=True,
            max_cat_to_onehot=8, eval_metric="auc", early_stopping_rounds=150, random_state=SEED, n_jobs=-1)
        self.m.fit(X, y, eval_set=[(X_va, y_va)], verbose=False)
        return self

    def predict_proba(self, X):
        return self.m.predict_proba(X)[:, 1]

    def contributions(self, X):
        import xgboost as xgb
        d = xgb.DMatrix(X, enable_categorical=True)
        # aceeasi plaja de arbori ca predict_proba (pana la iteratia optima a opririi timpurii)
        return self.m.get_booster().predict(d, pred_contribs=True,
                                            iteration_range=(0, self.m.best_iteration + 1))


# ----------------------------------------------------------------------------- CatBoost
class CatBoostModel(_Tunable):
    name = "catboost"
    label = "CatBoost"
    explainable = True
    DEFAULTS = {"iterations": 2000, "learning_rate": 0.08, "depth": 6, "l2_leaf_reg": 3}

    def fit(self, X, y, X_va, y_va):
        from catboost import CatBoostClassifier
        mono = {c: d for c, d in monotone().items() if c in X.columns}
        extra = {"monotone_constraints": mono} if mono else {}
        self.m = CatBoostClassifier(
            **self.params, **extra, eval_metric="AUC",
            od_type="Iter", od_wait=150, random_seed=SEED, verbose=0, thread_count=-1,
            cat_features=CATEGORICAL)
        self.m.fit(_as_str_cats(X), y, eval_set=(_as_str_cats(X_va), y_va), use_best_model=True)
        return self

    def predict_proba(self, X):
        return self.m.predict_proba(_as_str_cats(X))[:, 1]

    def contributions(self, X):
        from catboost import Pool
        pool = Pool(_as_str_cats(X), cat_features=CATEGORICAL)
        return self.m.get_feature_importance(pool, type="ShapValues")


# ----------------------------------------------------------------------------- retea neuronala
class MLPModel(_Tunable):
    """Retea neuronala cu straturi de embedding pentru variabilele categoriale (PyTorch)."""
    name = "mlp"
    label = "Retea neuronala (MLP cu embedding)"
    explainable = False
    DEFAULTS = {"hidden": [256, 128, 64], "dropout": 0.2, "lr": 2e-3, "weight_decay": 1e-4,
                "epochs": 20, "batch": 4096, "patience": 3}
    LOG_COLS = ["loan_amnt", "person_income", "income_confirmed", "existing_debt_payment", "monthly_payment",
                "collateral_value_declared", "collateral_value_appraised", "guarantor_income",
                "internal_balance", "internal_monthly_payment"]
    # indicatorii de lipsa vin din setul de variabile activ (v1: dobanda si vechimea, ca in crs-v1/crs-v2)
    MISSING_COLS = MISSING_INDICATORS

    # --- preprocesare
    def _fit_prep(self, X):
        num = self._num_raw(X)
        self.med = np.nanmedian(num, axis=0)
        filled = np.where(np.isnan(num), self.med, num)
        self.mu = filled.mean(axis=0)
        self.sd = filled.std(axis=0) + 1e-6
        self.card = [len(X[c].cat.categories) + 1 for c in CATEGORICAL]

    def _num_raw(self, X):
        cols = []
        for c in NUMERIC + BOOLEAN:
            v = X[c].to_numpy(dtype="float64")
            if c in self.LOG_COLS:
                v = np.log1p(np.maximum(v, 0))
            cols.append(v)
        for c in self.MISSING_COLS:
            cols.append(X[c].isna().to_numpy().astype("float64"))
        return np.column_stack(cols)

    def _transform(self, X):
        num = self._num_raw(X)
        num = (np.where(np.isnan(num), self.med, num) - self.mu) / self.sd
        cat = np.column_stack([X[c].cat.codes.to_numpy() + 1 for c in CATEGORICAL])  # 0 = necunoscut
        return num.astype("float32"), cat.astype("int64")

    def _build(self, n_num):
        import torch.nn as nn

        hidden, dropout = list(self.params["hidden"]), float(self.params["dropout"])

        class Net(nn.Module):
            def __init__(self, card, n_num):
                super().__init__()
                self.emb = nn.ModuleList([nn.Embedding(k, min(8, (k + 1) // 2)) for k in card])
                d = n_num + sum(min(8, (k + 1) // 2) for k in card)
                layers = []
                # aceeasi structura ca in crs-v1: BatchNorm + Dropout pe toate straturile ascunse, mai putin ultimul
                for i, w in enumerate(hidden):
                    layers.append(nn.Linear(d, w))
                    if i < len(hidden) - 1:
                        layers += [nn.BatchNorm1d(w), nn.ReLU(), nn.Dropout(dropout)]
                    else:
                        layers.append(nn.ReLU())
                    d = w
                layers.append(nn.Linear(d, 1))
                self.body = nn.Sequential(*layers)

            def forward(self, num, cat):
                import torch
                e = [m(cat[:, i]) for i, m in enumerate(self.emb)]
                return self.body(torch.cat([num] + e, dim=1)).squeeze(1)

        return Net(self.card, n_num)

    def fit(self, X, y, X_va, y_va):
        import torch
        from sklearn.metrics import roc_auc_score
        P = self.params
        epochs, batch, patience = int(P["epochs"]), int(P["batch"]), int(P["patience"])
        torch.manual_seed(SEED)
        self._fit_prep(X)
        num, cat = self._transform(X)
        nv, cv = self._transform(X_va)
        self.n_num = num.shape[1]
        self.net = self._build(self.n_num)
        opt = torch.optim.AdamW(self.net.parameters(), lr=float(P["lr"]), weight_decay=float(P["weight_decay"]))
        loss_fn = torch.nn.BCEWithLogitsLoss()
        tn, tc, ty = torch.from_numpy(num), torch.from_numpy(cat), torch.from_numpy(y.astype("float32"))
        best, best_state, bad = -1.0, None, 0
        g = torch.Generator().manual_seed(SEED)
        for ep in range(epochs):
            self.net.train()
            perm = torch.randperm(len(tn), generator=g)
            for i in range(0, len(tn), batch):
                idx = perm[i:i + batch]
                opt.zero_grad()
                loss = loss_fn(self.net(tn[idx], tc[idx]), ty[idx])
                loss.backward()
                opt.step()
            auc = roc_auc_score(y_va, self._predict_arrays(nv, cv))
            if auc > best + 1e-4:
                best, bad = auc, 0
                best_state = {k: v.clone() for k, v in self.net.state_dict().items()}
            else:
                bad += 1
                if bad >= patience:
                    break
        self.net.load_state_dict(best_state)
        self.best_valid_auc = best
        return self

    def _predict_arrays(self, num, cat):
        import torch
        self.net.eval()
        out = []
        with torch.no_grad():
            for i in range(0, len(num), 65536):
                out.append(torch.sigmoid(self.net(torch.from_numpy(num[i:i + 65536]),
                                                  torch.from_numpy(cat[i:i + 65536]))).numpy())
        return np.concatenate(out)

    def predict_proba(self, X):
        return self._predict_arrays(*self._transform(X))

    # --- salvare fara a serializa modulul torch
    def save(self, d: Path):
        import torch
        torch.save(self.net.state_dict(), d / "mlp.pt")
        (d / "mlp_prep.json").write_text(json.dumps({
            "med": self.med.tolist(), "mu": self.mu.tolist(), "sd": self.sd.tolist(),
            "card": self.card, "n_num": self.n_num, "params": self.params}), encoding="utf-8")

    @classmethod
    def load(cls, d: Path):
        import torch
        p = json.loads((d / "mlp_prep.json").read_text(encoding="utf-8"))
        m = cls(p.get("params"))  # crs-v1 nu are "params": se folosesc valorile implicite (aceeasi arhitectura)
        m.med, m.mu, m.sd = (np.array(p[k]) for k in ("med", "mu", "sd"))
        m.card, m.n_num = p["card"], p["n_num"]
        m.net = m._build(m.n_num)
        m.net.load_state_dict(torch.load(d / "mlp.pt", weights_only=True))
        m.net.eval()
        return m


BASE_MODELS = [ScorecardModel, LGBMModel, XGBModel, CatBoostModel, MLPModel]


def save_model(model, d: Path) -> None:
    if isinstance(model, MLPModel):
        model.save(d)
    else:
        joblib.dump(model, d / f"{model.name}.joblib")


def load_model(cls, d: Path):
    if cls is MLPModel:
        return MLPModel.load(d)
    return joblib.load(d / f"{cls.name}.joblib")

"""Metrici de performanta pentru modelele de scoring."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss, roc_auc_score,
                             roc_curve, precision_recall_curve)


def ks_stat(y, p) -> float:
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def summary(y, p) -> dict:
    auc = roc_auc_score(y, p)
    return {
        "auc": round(float(auc), 5), "gini": round(float(2 * auc - 1), 5), "ks": round(ks_stat(y, p), 5),
        "pr_auc": round(float(average_precision_score(y, p)), 5),
        "brier": round(float(brier_score_loss(y, p)), 6),
        "logloss": round(float(log_loss(y, np.clip(p, 1e-7, 1 - 1e-7))), 6),
        "mean_pd": round(float(np.mean(p)), 5), "default_rate": round(float(np.mean(y)), 5), "n": int(len(y)),
    }


def roc_points(y, p, n=120) -> dict:
    fpr, tpr, _ = roc_curve(y, p)
    idx = np.unique(np.linspace(0, len(fpr) - 1, n).astype(int))
    return {"fpr": np.round(fpr[idx], 4).tolist(), "tpr": np.round(tpr[idx], 4).tolist()}


def pr_points(y, p, n=120) -> dict:
    prec, rec, _ = precision_recall_curve(y, p)
    idx = np.unique(np.linspace(0, len(prec) - 1, n).astype(int))
    return {"recall": np.round(rec[idx], 4).tolist(), "precision": np.round(prec[idx], 4).tolist()}


def calibration_table(y, p, bins=10) -> dict:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    pred = [float(p[b == i].mean()) for i in range(bins)]
    obs = [float(y[b == i].mean()) for i in range(bins)]
    return {"predicted": np.round(pred, 5).tolist(), "observed": np.round(obs, 5).tolist()}


def psi(expected, actual, bins=10) -> float:
    """Indicele de stabilitate a populatiei, cu intervale pe cuantilele distributiei de referinta."""
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    edges = np.unique(np.quantile(expected[~np.isnan(expected)], np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / max(len(expected), 1)
    a = np.histogram(actual, edges)[0] / max(len(actual), 1)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))

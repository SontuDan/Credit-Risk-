"""Ansamblul stacking: meta-model logistic peste log-sansele celor 5 modele de baza.

log-sansa(ansamblu) = b0 + sum_i w_i * logit(p_i)

Deoarece combinatia este liniara in log-sanse, explicatia ansamblului se obtine exact ca suma
ponderata a contributiilor SHAP ale modelelor explicabile, plus un termen global al retelei neuronale.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as F
from .features import FEATURES, prepare
from .models import BASE_MODELS, load_model


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


class Ensemble:
    def __init__(self, models: dict, intercept: float, weights: dict, mlp_ref: float, version: str = ""):
        self.models, self.intercept, self.weights, self.mlp_ref, self.version = models, intercept, weights, mlp_ref, version

    # --- predictii
    def component_probas(self, X: pd.DataFrame) -> dict[str, np.ndarray]:
        return {name: m.predict_proba(X) for name, m in self.models.items()}

    def combine(self, comps: dict[str, np.ndarray]) -> np.ndarray:
        z = self.intercept + sum(self.weights[n] * logit(comps[n]) for n in self.weights)
        return sigmoid(z)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.combine(self.component_probas(X))

    # --- explicatii
    def contributions(self, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Returneaza (contributii pe variabile (n, k), termenul retelei neuronale (n,), baza (n,))."""
        k = len(FEATURES)
        feat = np.zeros((len(X), k))
        base = np.full(len(X), self.intercept, dtype=float)
        mlp_term = np.zeros(len(X))
        for name, m in self.models.items():
            w = self.weights[name]
            if m.explainable:
                c = m.contributions(X)
                feat += w * c[:, :k]
                base += w * c[:, k]
            else:
                mlp_term = w * (logit(m.predict_proba(X)) - self.mlp_ref)
                base += w * self.mlp_ref
        return feat, mlp_term, base

    # --- persistenta
    def save_meta(self, d: Path) -> None:
        (d / "ensemble.json").write_text(json.dumps({
            "version": self.version, "intercept": self.intercept, "weights": self.weights,
            "mlp_ref": self.mlp_ref, "features": FEATURES, "feature_set": F.ACTIVE["name"]}, indent=2),
            encoding="utf-8")

    @classmethod
    def load(cls, d: Path) -> "Ensemble":
        meta = json.loads((d / "ensemble.json").read_text(encoding="utf-8"))
        # fiecare versiune isi pastreaza lista de variabile; crs-v1/crs-v2 nu au "feature_set" si sunt setul v1
        F.use(meta.get("feature_set") or F.set_for_features(meta["features"]))
        models = {c.name: load_model(c, d) for c in BASE_MODELS}
        return cls(models, meta["intercept"], meta["weights"], meta["mlp_ref"], meta["version"])


def prepare_input(records: list[dict] | pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(records) if not isinstance(records, pd.DataFrame) else records
    return prepare(df)

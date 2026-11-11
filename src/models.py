"""Logistic Regression and Random Forest builders, proxies and tuning."""
from __future__ import annotations

import itertools
import logging
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .utils import load_config

log = logging.getLogger(__name__)
FAMILIES = ("lr", "rf")


def lr_class_weight(y: np.ndarray) -> str | None:
    """'balanced' if the minority class share is below the configured threshold."""
    thr = float(load_config()["models"]["class_weight_skew_threshold"])
    share = float(np.mean(y))
    return "balanced" if min(share, 1 - share) < thr else None


def build_lr(C: float, class_weight: str | None) -> Pipeline:
    """Median imputer + StandardScaler + LogisticRegression (all fit on train)."""
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("clf", LogisticRegression(C=C, max_iter=int(load_config()["models"]["lr_max_iter"]),
                                   class_weight=class_weight)),
    ])


def build_rf(n_estimators: int, max_depth: int | None, min_samples_leaf: int, seed: int,
             n_jobs: int = 1, max_samples: float | None = None) -> Pipeline:
    """Median imputer + RandomForestClassifier."""
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth,
                                       min_samples_leaf=min_samples_leaf,
                                       max_samples=max_samples, random_state=seed,
                                       n_jobs=n_jobs)),
    ])


def build_proxy(family: str, seed: int, y_train: np.ndarray, n_jobs: int = 1) -> Pipeline:
    """Cheap model used inside selection searches (fixed settings, train-only fit)."""
    s = load_config()["selection"]
    if family == "lr":
        return build_lr(float(s["lr_proxy_C"]), lr_class_weight(y_train))
    return build_rf(int(s["rf_proxy_trees"]), None, 1, seed, n_jobs=n_jobs,
                    max_samples=float(s["rf_proxy_max_samples"]))


def macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro-F1 over both classes (phishing = 1, legitimate = 0)."""
    return float(f1_score(y_true, y_pred, average="macro", labels=[0, 1], zero_division=0))


@dataclass
class TunedModel:
    """A model tuned on validation and refit on train."""

    family: str
    params: dict[str, Any]
    model: Pipeline
    val_macro_f1: float
    train_time_s: float


def param_grid(family: str) -> list[dict[str, Any]]:
    m = load_config()["models"]
    if family == "lr":
        return [{"C": float(c)} for c in m["lr_C_grid"]]
    g = m["rf_grid"]
    return [dict(zip(g, vals)) for vals in itertools.product(*g.values())]


def build(family: str, params: dict[str, Any], seed: int, y_train: np.ndarray,
          n_jobs: int | None = None) -> Pipeline:
    if family == "lr":
        return build_lr(params["C"], lr_class_weight(y_train))
    nj = int(load_config()["models"]["rf_train_n_jobs"]) if n_jobs is None else n_jobs
    return build_rf(int(params["n_estimators"]), params["max_depth"],
                    int(params["min_samples_leaf"]), seed, n_jobs=nj)


def tune(family: str, Xtr: np.ndarray, ytr: np.ndarray, Xva: np.ndarray, yva: np.ndarray,
         seed: int, params: dict[str, Any] | None = None) -> TunedModel:
    """Grid search on validation macro-F1; returns the best model fit on train.

    If `params` is given, skip the search and fit with those settings.
    """
    grid = [params] if params is not None else param_grid(family)
    best: TunedModel | None = None
    for p in grid:
        model = build(family, p, seed, ytr)
        t0 = time.perf_counter()
        model.fit(Xtr, ytr)
        dt = time.perf_counter() - t0
        f1 = macro_f1(yva, model.predict(Xva))
        if best is None or f1 > best.val_macro_f1:
            best = TunedModel(family, dict(p), model, f1, dt)
    assert best is not None
    return best

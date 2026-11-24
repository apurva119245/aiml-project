"""Feature selection: CAFS (cost-aware backward elimination) and baselines.

All selectors are fit on training data only. Validation data is used to score
candidate subsets and to choose subset size and lambda. The test set is never
used here.

Search uses a proxy model per family (see models.build_proxy) on a stratified
training subsample (`selection.search_train_max_rows`) so that the thousands of
fits in the backward search stay tractable on a laptop CPU. Final models are
refit and tuned at full size afterwards.
"""
from __future__ import annotations

import logging
import warnings
from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_selection import RFE, mutual_info_classif
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from .models import build_proxy, lr_class_weight, macro_f1
from .utils import load_config

log = logging.getLogger(__name__)

Subset = tuple[int, ...]
METHODS = ("cafs", "mi", "rfe", "perm", "l1", "random")


def _fit_score(family: str, seed: int, Xtr: np.ndarray, ytr: np.ndarray,
               Xev: np.ndarray, yev: np.ndarray, cols: Subset) -> float:
    model = build_proxy(family, seed, ytr, n_jobs=1)
    c = list(cols)
    model.fit(Xtr[:, c], ytr)
    return macro_f1(yev, model.predict(Xev[:, c]))


class SubsetScorer:
    """Scores feature subsets by proxy-model macro-F1 on an evaluation set.

    Fits always use the given training arrays. Results are cached per subset.
    """

    def __init__(self, family: str, seed: int, Xtr: np.ndarray, ytr: np.ndarray,
                 Xev: np.ndarray, yev: np.ndarray, n_jobs: int = -1) -> None:
        self.family, self.seed = family, seed
        self.Xtr, self.ytr, self.Xev, self.yev = Xtr, ytr, Xev, yev
        self.n_jobs = n_jobs
        self.cache: dict[Subset, float] = {}
        self._pool: Parallel | None = None

    def __enter__(self) -> "SubsetScorer":
        self._pool = Parallel(n_jobs=self.n_jobs, backend="loky")
        self._pool.__enter__()
        return self

    def __exit__(self, *exc) -> None:
        if self._pool is not None:
            self._pool.__exit__(*exc)
            self._pool = None

    def __call__(self, subsets: Sequence[Subset]) -> np.ndarray:
        keys = [tuple(sorted(s)) for s in subsets]
        todo = list(dict.fromkeys(k for k in keys if k not in self.cache))
        if todo:
            args = (self.family, self.seed, self.Xtr, self.ytr, self.Xev, self.yev)
            if self._pool is not None and len(todo) > 1:
                vals = self._pool(delayed(_fit_score)(*args, k) for k in todo)
            else:
                vals = [_fit_score(*args, k) for k in todo]
            self.cache.update(zip(todo, vals))
        return np.array([self.cache[k] for k in keys])


ScoreFn = Callable[[Sequence[Subset]], np.ndarray]


def backward_elimination(score: ScoreFn, n_features: int, min_features: int,
                         objective: Callable[[np.ndarray, list[Subset]], np.ndarray] | None = None
                         ) -> list[dict]:
    """Greedy backward elimination.

    At each step every single-feature removal is scored and the one with the
    largest objective is applied. `objective(f1s, candidates)` defaults to the
    plain validation macro-F1. Ties go to the first candidate (lowest index).
    Returns one record per visited subset, starting with the full set.
    """
    obj = objective or (lambda f1s, cands: f1s)
    S: Subset = tuple(range(n_features))
    f1 = float(score([S])[0])
    path = [{"step": 0, "subset": S, "val_f1": f1, "objective": float(obj(np.array([f1]), [S])[0])}]
    step = 0
    while len(S) > min_features:
        cands = [tuple(x for x in S if x != j) for j in S]
        f1s = score(cands)
        J = obj(f1s, cands)
        b = int(np.argmax(J))
        S = cands[b]
        step += 1
        path.append({"step": step, "subset": S, "val_f1": float(f1s[b]), "objective": float(J[b])})
    return path


def cafs(score: ScoreFn, costs: np.ndarray, lam: float, min_features: int) -> list[dict]:
    """CAFS path for one lambda: maximize J(S) = macroF1_val(S) - lambda * C(S)."""
    total = float(costs.sum())

    def objective(f1s: np.ndarray, cands: list[Subset]) -> np.ndarray:
        c = np.array([costs[list(s)].sum() / total for s in cands])
        return f1s - lam * c

    path = backward_elimination(score, len(costs), min_features, objective)
    for r in path:
        r["lambda"] = lam
        r["cost"] = float(costs[list(r["subset"])].sum() / total)
    return path


def pick_within_tolerance(df: pd.DataFrame, full_f1: float, tol_pp: float) -> tuple[pd.Series, bool]:
    """Lowest-cost row whose val macro-F1 is within `tol_pp` points of full.

    Falls back to the highest val macro-F1 row if none qualifies.
    Returns (row, qualified).
    """
    ok = df[df["val_f1"] >= full_f1 - tol_pp / 100.0]
    if len(ok):
        return ok.sort_values(["cost", "val_f1", "k"], ascending=[True, False, True]).iloc[0], True
    return df.sort_values(["val_f1", "cost"], ascending=[False, True]).iloc[0], False


def pick_smallest_k(df: pd.DataFrame, full_f1: float, tol_pp: float) -> tuple[pd.Series, bool]:
    """Smallest k whose val macro-F1 is within `tol_pp` points of full (baseline rule)."""
    ok = df[df["val_f1"] >= full_f1 - tol_pp / 100.0]
    if len(ok):
        return ok.sort_values(["k", "val_f1"], ascending=[True, False]).iloc[0], True
    return df.sort_values(["val_f1", "k"], ascending=[False, True]).iloc[0], False


# ---------------------------------------------------------------- rankings
def rank_mi(Xtr: np.ndarray, ytr: np.ndarray, seed: int) -> list[int]:
    mi = mutual_info_classif(Xtr, ytr, random_state=seed)
    return list(np.argsort(-mi, kind="stable"))


def rank_rfe(family: str, Xtr: np.ndarray, ytr: np.ndarray, seed: int) -> list[int]:
    if family == "lr":
        Xs = StandardScaler().fit_transform(Xtr)
        cfg = load_config()["selection"]
        est = LogisticRegression(C=float(cfg["lr_proxy_C"]), class_weight=lr_class_weight(ytr),
                                 max_iter=int(load_config()["models"]["lr_max_iter"]))
    else:
        Xs = Xtr
        cfg = load_config()["selection"]
        est = RandomForestClassifier(n_estimators=int(cfg["rf_proxy_trees"]),
                                     max_samples=float(cfg["rf_proxy_max_samples"]),
                                     random_state=seed, n_jobs=int(cfg["n_jobs"]))
    rfe = RFE(est, n_features_to_select=1, step=1).fit(Xs, ytr)
    return list(np.argsort(rfe.ranking_, kind="stable"))


def rank_perm(family: str, Xtr: np.ndarray, ytr: np.ndarray, Xva: np.ndarray,
              yva: np.ndarray, seed: int) -> list[int]:
    cfg = load_config()["selection"]
    model = build_proxy(family, seed, ytr, n_jobs=int(cfg["n_jobs"])).fit(Xtr, ytr)
    pi = permutation_importance(model, Xva, yva, scoring="f1_macro",
                                n_repeats=int(cfg["perm_repeats"]), random_state=seed,
                                n_jobs=int(cfg["n_jobs"]))
    return list(np.argsort(-pi.importances_mean, kind="stable"))


def rank_l1(Xtr: np.ndarray, ytr: np.ndarray) -> list[int]:
    """Order features by the L1 regularization strength at which they enter."""
    cfg = load_config()["selection"]
    Xs = StandardScaler().fit_transform(Xtr)
    Cs = np.logspace(-4, 1, int(cfg["l1_C_grid_size"]))
    p = Xs.shape[1]
    entry = np.full(p, np.inf)
    last = np.zeros(p)
    cw = lr_class_weight(ytr)
    for C in Cs:
        m = LogisticRegression(l1_ratio=1.0, solver="liblinear", C=C, class_weight=cw,
                               max_iter=int(cfg["l1_max_iter"]))
        with warnings.catch_warnings():  # an unconverged fit at large C only affects tie order
            warnings.simplefilter("ignore", ConvergenceWarning)
            coef = m.fit(Xs, ytr).coef_.ravel()
        nz = (np.abs(coef) > 1e-10) & np.isinf(entry)
        entry[nz] = C
        last = np.abs(coef)
    return sorted(range(p), key=lambda j: (entry[j], -last[j]))


# ---------------------------------------------------------------- driver
@dataclass
class SelectionResult:
    """Outcome of one selector for one model family."""

    method: str
    family: str
    subset: Subset                          # chosen subset (feature indices)
    qualified: bool                         # met the tolerance rule on validation
    curve: pd.DataFrame                     # every recorded subset: k, cost, val_f1, ...
    draws: list[Subset] = field(default_factory=list)  # random baseline only


def search_subsample(Xtr: np.ndarray, ytr: np.ndarray, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Stratified training subsample used by the selection searches."""
    n = int(load_config()["selection"]["search_train_max_rows"])
    if len(ytr) <= n:
        return Xtr, ytr
    idx, _ = train_test_split(np.arange(len(ytr)), train_size=n, stratify=ytr, random_state=seed)
    idx = np.sort(idx)
    return Xtr[idx], ytr[idx]


def run_selection(family: str, Xtr: np.ndarray, ytr: np.ndarray, Xva: np.ndarray,
                  yva: np.ndarray, costs: np.ndarray, seed: int,
                  methods: Sequence[str] = METHODS) -> tuple[dict[str, SelectionResult], SubsetScorer]:
    """Run CAFS and all baselines for one family. Returns results and the val scorer."""
    cfg = load_config()["selection"]
    tol = float(cfg["tolerance_pp"])
    p = Xtr.shape[1]
    total = float(costs.sum())
    kgrid = list(range(int(cfg["k_min"]), p + 1))
    Xs, ys = search_subsample(Xtr, ytr, seed)
    results: dict[str, SelectionResult] = {}

    def cost_of(s: Subset) -> float:
        return float(costs[list(s)].sum() / total)

    scorer = SubsetScorer(family, seed, Xs, ys, Xva, yva, n_jobs=int(cfg["n_jobs"]))
    with scorer:
        full_f1 = float(scorer([tuple(range(p))])[0])
        log.info("[%s seed=%d] proxy full-feature val macro-F1 = %.4f", family, seed, full_f1)

        if "cafs" in methods:
            recs = []
            for lam in cfg["lambda_grid"]:
                path = cafs(scorer, costs, float(lam), int(cfg["min_features"]))
                recs += path
                log.info("[%s seed=%d] CAFS lambda=%.3g done (%d cached subsets)",
                         family, seed, lam, len(scorer.cache))
            curve = pd.DataFrame(recs)
            curve["k"] = curve["subset"].map(len)
            row, ok = pick_within_tolerance(curve, full_f1, tol)
            results["cafs"] = SelectionResult("cafs", family, tuple(row["subset"]), ok, curve)

        rankings: dict[str, list[int]] = {}
        if "mi" in methods:
            rankings["mi"] = rank_mi(Xs, ys, seed)
        if "rfe" in methods:
            rankings["rfe"] = rank_rfe(family, Xs, ys, seed)
        if "perm" in methods:
            rankings["perm"] = rank_perm(family, Xs, ys, Xva, yva, seed)
        if "l1" in methods:
            rankings["l1"] = rank_l1(Xs, ys)
        for name, rank in rankings.items():
            subs = [tuple(sorted(rank[:k])) for k in kgrid]
            f1s = scorer(subs)
            curve = pd.DataFrame({"k": kgrid, "subset": subs, "val_f1": f1s,
                                  "cost": [cost_of(s) for s in subs]})
            curve["rank"] = [rank] * len(curve)
            row, ok = pick_smallest_k(curve, full_f1, tol)
            results[name] = SelectionResult(name, family, tuple(row["subset"]), ok, curve)

        if "random" in methods:
            rng = np.random.default_rng(seed)
            n_draws = int(cfg["random_draws"])
            draws = {k: [tuple(sorted(rng.choice(p, size=k, replace=False).tolist()))
                         for _ in range(n_draws)] for k in kgrid}
            allsubs = [s for k in kgrid for s in draws[k]]
            f1_all = scorer(allsubs).reshape(len(kgrid), n_draws)
            curve = pd.DataFrame({
                "k": kgrid,
                "val_f1": f1_all.mean(axis=1),
                "val_f1_std": f1_all.std(axis=1),
                "cost": [np.mean([cost_of(s) for s in draws[k]]) for k in kgrid],
            })
            row, ok = pick_smallest_k(curve, full_f1, tol)
            k = int(row["k"])
            results["random"] = SelectionResult("random", family, draws[k][0], ok, curve,
                                                draws=draws[k])
            results["random"].curve["draws"] = [draws[kk] for kk in kgrid]
    for name, r in results.items():
        log.info("[%s seed=%d] %-6s -> k=%d cost=%.3f qualified=%s",
                 family, seed, name, len(r.subset), cost_of(r.subset), r.qualified)
    return results, scorer

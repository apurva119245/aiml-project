"""Metrics, bootstrap CIs, threshold analysis, paired tests and robustness probes.

Phishing is the positive class (label 1) in every metric computed here.
"""
from __future__ import annotations

import re

import numpy as np
from scipy import stats
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score, roc_curve)

POS = 1  # phishing


def metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    """Macro-F1, phishing precision/recall, false-positive rate and accuracy."""
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, POS]).ravel()
    return {
        "macro_f1": float(f1_score(y, pred, average="macro", labels=[0, POS], zero_division=0)),
        "precision": float(precision_score(y, pred, pos_label=POS, zero_division=0)),
        "recall": float(recall_score(y, pred, pos_label=POS, zero_division=0)),
        "fpr": float(fp / (fp + tn)) if (fp + tn) else 0.0,
        "accuracy": float((tp + tn) / len(y)),
    }


def _vector_metrics(y: np.ndarray, pred: np.ndarray, idx: np.ndarray) -> dict[str, np.ndarray]:
    """Macro-F1, recall and FPR for many bootstrap index sets at once (rows of idx)."""
    yb, pb = y[idx], pred[idx]
    tp = ((yb == 1) & (pb == 1)).sum(1)
    fp = ((yb == 0) & (pb == 1)).sum(1)
    fn = ((yb == 1) & (pb == 0)).sum(1)
    tn = ((yb == 0) & (pb == 0)).sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        f1p = np.where(2 * tp + fp + fn > 0, 2 * tp / (2 * tp + fp + fn), 0.0)
        f1n = np.where(2 * tn + fp + fn > 0, 2 * tn / (2 * tn + fp + fn), 0.0)
        rec = np.where(tp + fn > 0, tp / (tp + fn), 0.0)
        fpr = np.where(fp + tn > 0, fp / (fp + tn), 0.0)
    return {"macro_f1": (f1p + f1n) / 2, "recall": rec, "fpr": fpr}


def bootstrap_ci(y: np.ndarray, pred: np.ndarray, n_resamples: int, seed: int,
                 alpha: float = 0.05) -> dict[str, tuple[float, float, float]]:
    """Percentile bootstrap CI for macro-F1, recall and FPR on one test set."""
    rng = np.random.default_rng(seed)
    n = len(y)
    out: dict[str, list[np.ndarray]] = {"macro_f1": [], "recall": [], "fpr": []}
    for start in range(0, n_resamples, 100):
        idx = rng.integers(0, n, size=(min(100, n_resamples - start), n))
        for k, v in _vector_metrics(y, pred, idx).items():
            out[k].append(v)
    point = metrics(y, pred)
    res = {}
    for k, chunks in out.items():
        v = np.concatenate(chunks)
        res[k] = (point[k], float(np.quantile(v, alpha / 2)), float(np.quantile(v, 1 - alpha / 2)))
    return res


def mean_ci(values: np.ndarray, alpha: float = 0.05) -> tuple[float, float, float, float]:
    """Mean, std and t-based 95% CI across seeds."""
    v = np.asarray(values, dtype=float)
    n = len(v)
    m = float(v.mean())
    sd = float(v.std(ddof=1)) if n > 1 else 0.0
    if n < 2 or sd == 0:
        return m, sd, m, m
    h = float(stats.t.ppf(1 - alpha / 2, n - 1) * sd / np.sqrt(n))
    return m, sd, m - h, m + h


def wilcoxon_paired(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Wilcoxon signed-rank test on paired values, with rank-biserial effect size.

    Effect size r = (W+ - W-) / (W+ + W-) over non-zero differences; r > 0
    means `a` tends to be larger than `b`.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a - b
    nz = d[np.abs(d) > 1e-12]
    out = {"n": len(d), "n_nonzero": len(nz), "median_diff": float(np.median(d))}
    if len(nz) == 0:
        return {**out, "W": float("nan"), "p_value": 1.0, "rank_biserial": 0.0}
    ranks = stats.rankdata(np.abs(nz))
    wp, wm = ranks[nz > 0].sum(), ranks[nz < 0].sum()
    res = stats.wilcoxon(nz, zero_method="wilcox", alternative="two-sided")
    return {**out, "W": float(res.statistic), "p_value": float(res.pvalue),
            "rank_biserial": float((wp - wm) / (wp + wm))}


def mcnemar(y: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> dict[str, float]:
    """McNemar's test on per-URL correctness of two classifiers.

    Exact binomial version if discordant pairs < 25, else chi-square with
    continuity correction.
    """
    ca, cb = pred_a == y, pred_b == y
    b = int((ca & ~cb).sum())
    c = int((~ca & cb).sum())
    if b + c == 0:
        return {"b": b, "c": c, "statistic": 0.0, "p_value": 1.0, "test": "none"}
    if b + c < 25:
        p = stats.binomtest(b, b + c, 0.5).pvalue
        return {"b": b, "c": c, "statistic": float(b), "p_value": float(p), "test": "exact"}
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    return {"b": b, "c": c, "statistic": float(chi2),
            "p_value": float(stats.chi2.sf(chi2, 1)), "test": "chi2_cc"}


def recall_at_fpr(y: np.ndarray, proba: np.ndarray, target: float) -> float:
    """Highest phishing recall achievable with FPR <= target."""
    fpr, tpr, _ = roc_curve(y, proba, pos_label=POS)
    ok = fpr <= target + 1e-12
    return float(tpr[ok].max()) if ok.any() else 0.0


def threshold_for_fpr(y: np.ndarray, proba: np.ndarray, target: float) -> float:
    """Decision threshold (chosen on validation) giving FPR <= target with max recall."""
    fpr, tpr, thr = roc_curve(y, proba, pos_label=POS)
    ok = np.flatnonzero(fpr <= target + 1e-12)
    best = ok[np.argmax(tpr[ok])]
    return float(min(thr[best], 1.0))


def ranking_scores(y: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    return {"roc_auc": float(roc_auc_score(y, proba)),
            "avg_precision": float(average_precision_score(y, proba, pos_label=POS))}


# ---------------------------------------------------------------- robustness
_PREFIX_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.\-]*://)?([^/?#]*)(.*)$", re.S)
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d+)?$")


def _split_host(url: str) -> tuple[str, str, str]:
    m = _PREFIX_RE.match(url)
    return (m.group(1) or "", m.group(2), m.group(3)) if m else ("", url, "")


def perturb(url: str, kind: str) -> str:
    """Label-preserving URL edits for the basic robustness probe.

    - www: add a `www.` prefix to the host (skipped for IP hosts or existing www.)
    - case: uppercase the scheme and host
    - query: append a harmless `utm_source=newsletter` parameter
    """
    scheme, host, rest = _split_host(url)
    if kind == "www":
        if not host or host.lower().startswith("www.") or _IPV4_RE.match(host) or host.startswith("["):
            return url
        return f"{scheme}www.{host}{rest}"
    if kind == "case":
        return f"{scheme.upper()}{host.upper()}{rest}"
    if kind == "query":
        body, hash_, frag = url.partition("#")
        sep = "&" if "?" in body else ("?" if body.count("/") >= 3 or not scheme else "/?")
        return f"{body}{sep}utm_source=newsletter{hash_}{frag}"
    raise ValueError(kind)


PERTURBATIONS = ("www", "case", "query")

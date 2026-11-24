"""Orchestrates every stage of the pipeline.

Usage: python -m src.run_all {data,features,cost,baseline,select,evaluate,bench,report,all}
       [--force]      recompute cached per-seed runs
Set PHISH_SMOKE=1 for the smoke test (5,000 rows, 2 seeds, outputs under */smoke/).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from typing import Any

import joblib
import numpy as np
import pandas as pd

from . import data as D
from .cost import load_costs, run_cost_stage
from .evaluate import (PERTURBATIONS, bootstrap_ci, mcnemar, mean_ci, metrics, perturb,
                       ranking_scores, recall_at_fpr, threshold_for_fpr, wilcoxon_paired)
from .features import FEATURE_NAMES, extract_batch
from .models import FAMILIES, build, tune
from .selection import METHODS, SubsetScorer, run_selection, search_subsample
from .utils import (ROOT, is_ablation, is_smoke, load_config, mode_subdir, models_dir,
                    processed_dir, results_dir, setup_logging, use_project_temp)

log = logging.getLogger("run_all")
_ACTIVE: list[str] | None = None


def active_names() -> list[str]:
    """Feature names this run may use: all 45, or the ablation's kept set."""
    global _ACTIVE
    if _ACTIVE is None:
        if not is_ablation():
            _ACTIVE = list(FEATURE_NAMES)
        else:
            f = processed_dir() / "ablation_drop.json"
            if not f.exists():
                ablation_rule()
            drop = set(json.loads(f.read_text())["dropped"])
            _ACTIVE = [n for n in FEATURE_NAMES if n not in drop]
    return _ACTIVE


def _p() -> int:
    return len(active_names())


def ablation_rule() -> None:
    """Apply the pre-set shortcut rule on the primary seed's grouped train split only."""
    from sklearn.tree import DecisionTreeClassifier
    cfg = load_config()
    thr = float(cfg["ablation"]["stump_train_macro_f1_threshold"])
    seed = int(cfg["seeds"]["primary"])
    df, X = load_matrix(full=True)
    y = df["label"].to_numpy()
    tr = D.grouped_split(df, seed).train
    rows = []
    for j, name in enumerate(FEATURE_NAMES):
        stump = DecisionTreeClassifier(max_depth=1, random_state=seed).fit(X[tr][:, [j]], y[tr])
        f1 = metrics(y[tr], stump.predict(X[tr][:, [j]]))["macro_f1"]
        rows.append({"feature": name, "stump_train_macro_f1": f1, "dropped": f1 > thr})
    rule = pd.DataFrame(rows).sort_values("stump_train_macro_f1", ascending=False)
    rule.to_csv(results_dir() / "ablation_rule.csv", index=False)
    dropped = rule.loc[rule["dropped"], "feature"].tolist()
    (processed_dir() / "ablation_drop.json").write_text(
        json.dumps({"threshold": thr, "seed": seed, "dropped": dropped}, indent=1))
    log.info("Ablation rule (train stump macro-F1 > %.2f) drops %d features: %s",
             thr, len(dropped), ", ".join(dropped))


def load_run_costs() -> np.ndarray:
    """Per-feature costs for the features this run may use."""
    costs, _ = load_costs()
    return costs[[FEATURE_NAMES.index(n) for n in active_names()]]


BASELINES = [m for m in METHODS if m != "cafs"]


# ---------------------------------------------------------------- stage: data
def stage_data() -> None:
    clean_df = D.run_data_stage()
    if is_smoke():
        n = int(load_config()["smoke"]["n_rows"])
        from sklearn.model_selection import train_test_split
        keep, _ = train_test_split(np.arange(len(clean_df)), train_size=n,
                                   stratify=clean_df["label"],
                                   random_state=int(load_config()["seeds"]["primary"]))
        clean_df = clean_df.iloc[np.sort(keep)].reset_index(drop=True)
        clean_df.to_csv(D.clean_path(), index=False)
        log.info("Smoke mode: sampled %d rows", len(clean_df))


# ---------------------------------------------------------------- stage: features
RECOMPUTE_MAP = [  # (our feature, dataset column, transform on ours, abs tolerance)
    ("url_length", "url_length", 1.0, 0.0),
    ("host_is_ip", "has_ip_address", 1.0, 0.0),
    ("count_dots", "dot_count", 1.0, 0.0),
    ("uses_https", "https_flag", 1.0, 0.0),
    ("url_entropy", "url_entropy", 1.0, 1e-6),
    ("token_count", "token_count", 1.0, 0.0),
    ("subdomain_count", "subdomain_count", 1.0, 0.0),
    ("query_param_count", "query_param_count", 1.0, 0.0),
    ("tld_length", "tld_length", 1.0, 0.0),
    ("path_length", "path_length", 1.0, 0.0),
    ("has_hyphen_in_domain", "has_hyphen_in_domain", 1.0, 0.0),
    ("count_digits", "number_of_digits", 1.0, 0.0),
    ("popular_tld", "tld_popularity", 1.0, 0.0),
    ("suspicious_file_extension", "suspicious_file_extension", 1.0, 0.0),
    ("domain_name_length", "domain_name_length", 1.0, 0.0),
    ("digit_ratio", "percentage_numeric_chars", 100.0, 1e-4),
]


def recompute_check(n: int = 5000) -> pd.DataFrame:
    """Compare recomputed features with the dataset's provided columns on a sample."""
    raw = D.load_raw()
    cfg = load_config()
    s = raw.dropna(subset=[cfg["dataset"]["url_column"]]).sample(
        n=min(n, len(raw)), random_state=int(cfg["seeds"]["primary"]))
    ours = extract_batch(s[cfg["dataset"]["url_column"]].astype(str).str.strip())
    rows = []
    for f, col, mult, tol in RECOMPUTE_MAP:
        a = ours[f].to_numpy() * mult
        b = pd.to_numeric(s[col], errors="coerce").to_numpy()
        ok = np.abs(a - b) <= tol + 1e-9 * np.maximum(1, np.abs(b))
        rows.append({"our_feature": f, "dataset_column": col, "n": len(a),
                     "match_rate": float(ok.mean())})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "recompute_check.csv", index=False)
    log.info("Recompute check:\n%s", df.to_string(index=False))
    return df


def features_path():
    return processed_dir() / "features.npy"


def stage_features() -> None:
    df = D.load_clean()
    t0 = time.perf_counter()
    X = extract_batch(df["url"]).to_numpy()
    log.info("Feature matrix %s computed in %.1fs", X.shape, time.perf_counter() - t0)
    assert np.isfinite(X).all(), "non-finite feature values"
    np.save(features_path(), X)
    (processed_dir() / "feature_names.json").write_text(json.dumps(FEATURE_NAMES))
    recompute_check()


def load_matrix(full: bool = False) -> tuple[pd.DataFrame, np.ndarray]:
    """Clean data and feature matrix (columns restricted to active_names() unless full)."""
    df = D.load_clean()
    names = json.loads((processed_dir() / "feature_names.json").read_text())
    assert names == FEATURE_NAMES, "feature order changed since the matrix was built"
    X = np.load(features_path())
    if full or not is_ablation():
        return df, X
    return df, X[:, [FEATURE_NAMES.index(n) for n in active_names()]]


# ---------------------------------------------------------------- stage: cost
def stage_cost() -> None:
    if is_ablation():
        log.info("Ablation run: reusing the main run's feature costs (results/feature_costs.csv)")
        return
    df = D.load_clean()
    seed = int(load_config()["seeds"]["primary"])
    split = D.grouped_split(df, seed)
    run_cost_stage(df["url"].to_numpy()[split.train].tolist(), seed)


# ---------------------------------------------------------------- per-seed pipeline
def _row(seed: int, protocol: str, method: str, family: str, subset, costs: np.ndarray,
         test_m: dict, val_f1: float, qualified: bool, train_time: float, params: dict) -> dict:
    subset = list(subset)
    return {
        "seed": seed, "protocol": protocol, "method": method, "family": family,
        "n_features": len(subset), "reduction_pct": 100.0 * (1 - len(subset) / _p()),
        "cost": float(costs[subset].sum() / costs.sum()), "cost_us": float(costs[subset].sum()),
        **test_m, "val_macro_f1": val_f1, "qualified": qualified,
        "train_time_s": train_time, "params": json.dumps(params),
        "features": ";".join(active_names()[j] for j in subset),
    }


def run_seed(df: pd.DataFrame, X: np.ndarray, costs: np.ndarray, seed: int, protocol: str,
             curves: bool, save_models: bool) -> dict[str, Any]:
    """Full pipeline for one seed: split, tune, select, refit, test once."""
    split = D.make_split(df, protocol, seed)
    y = df["label"].to_numpy()
    Xtr, ytr = X[split.train], y[split.train]
    Xva, yva = X[split.val], y[split.val]
    Xte, yte = X[split.test], y[split.test]
    rows, preds, curve_rows, artifacts = [], {}, [], {}
    allf = list(range(_p()))

    for family in FAMILIES:
        t0 = time.perf_counter()
        full = tune(family, Xtr, ytr, Xva, yva, seed)
        log.info("[%s %s seed=%d] full tuned %s val=%.4f (%.1fs)", protocol, family, seed,
                 full.params, full.val_macro_f1, time.perf_counter() - t0)
        sel, _ = run_selection(family, Xtr, ytr, Xva, yva, costs, seed)
        chosen = {"full": (tuple(allf), True, full)}
        for m, r in sel.items():
            if m != "random":
                cols = list(r.subset)
                chosen[m] = (r.subset, r.qualified,
                             tune(family, Xtr[:, cols], ytr, Xva[:, cols], yva, seed))
        # Test set is touched here, once, for the final models of this seed.
        for m, (subset, qualified, tm) in chosen.items():
            cols = list(subset)
            p_te = tm.model.predict_proba(Xte[:, cols])[:, 1]
            p_va = tm.model.predict_proba(Xva[:, cols])[:, 1]
            rows.append(_row(seed, protocol, m, family, cols, costs,
                             metrics(yte, (p_te >= 0.5).astype(int)), tm.val_macro_f1,
                             qualified, tm.train_time_s, tm.params))
            preds[(m, family)] = {"test": p_te, "val": p_va, "subset": cols}
            if save_models and m in load_config()["models"]["final_methods"]:
                artifacts[(m, family)] = {
                    "model": tm.model, "features": [active_names()[j] for j in cols],
                    "family": family, "method": m, "params": tm.params,
                    "train_medians": np.median(Xtr[:, cols], axis=0).tolist(),
                    "val_macro_f1": tm.val_macro_f1, "train_time_s": tm.train_time_s,
                    "val_threshold_fpr1": threshold_for_fpr(
                        yva, p_va, float(load_config()["evaluation"]["val_threshold_fpr"])),
                    "test_macro_f1": rows[-1]["macro_f1"], "n_features": len(cols),
                    "cost": rows[-1]["cost"], "seed": seed,
                }
        # Random baseline: each draw refit with the full model's tuned settings.
        r = sel["random"]
        draw_m, draw_val, draw_t = [], [], []
        for s in r.draws:
            cols = list(s)
            mdl = build(family, full.params, seed, ytr)
            t0 = time.perf_counter()
            mdl.fit(Xtr[:, cols], ytr)
            draw_t.append(time.perf_counter() - t0)
            draw_m.append(metrics(yte, mdl.predict(Xte[:, cols])))
            draw_val.append(metrics(yva, mdl.predict(Xva[:, cols]))["macro_f1"])
        avg = {k: float(np.mean([d[k] for d in draw_m])) for k in draw_m[0]}
        row = _row(seed, protocol, "random", family, r.subset, costs, avg, float(np.mean(draw_val)),
                   r.qualified, float(np.mean(draw_t)), full.params)
        row["cost"] = float(np.mean([costs[list(s)].sum() / costs.sum() for s in r.draws]))
        row["cost_us"] = float(np.mean([costs[list(s)].sum() for s in r.draws]))
        row["features"] = f"mean over {len(r.draws)} random draws of k={len(r.subset)}"
        rows.append(row)

        if curves:
            curve_rows += _test_curves(family, seed, Xtr, ytr, Xte, yte, sel, chosen, costs)

    out = {"seed": seed, "protocol": protocol, "rows": rows, "preds": preds,
           "y_test": yte, "y_val": yva, "test_idx": split.test, "curves": curve_rows}
    if save_models:
        _save_models(artifacts, rows)
    return out


def _test_curves(family, seed, Xtr, ytr, Xte, yte, sel, chosen, costs) -> list[dict]:
    """Proxy-model test macro-F1 for every recorded subset (reporting only)."""
    Xs, ys = search_subsample(Xtr, ytr, seed)
    tot = costs.sum()
    recs = []
    with SubsetScorer(family, seed, Xs, ys, Xte, yte,
                      n_jobs=int(load_config()["selection"]["n_jobs"])) as test_scorer:
        for m, r in sel.items():
            c = r.curve
            if m == "random":
                flat = [s for ds in c["draws"] for s in ds]
                f1 = test_scorer(flat).reshape(len(c), -1).mean(axis=1)
                for (_, rr), tf in zip(c.iterrows(), f1):
                    recs.append({"method": m, "family": family, "lambda": np.nan, "k": int(rr["k"]),
                                 "val_f1": rr["val_f1"], "test_f1": float(tf), "cost": rr["cost"],
                                 "features": f"mean of {len(rr['draws'])} random draws",
                                 "is_selected": int(rr["k"]) == len(r.subset)})
                continue
            f1 = test_scorer(list(c["subset"]))
            for (_, rr), tf in zip(c.iterrows(), f1):
                s = tuple(rr["subset"])
                recs.append({"method": m, "family": family,
                             "lambda": rr.get("lambda", np.nan), "k": len(s),
                             "val_f1": rr["val_f1"], "test_f1": float(tf),
                             "cost": float(costs[list(s)].sum() / tot),
                             "features": ";".join(active_names()[j] for j in s),
                             "is_selected": s == tuple(sorted(r.subset))})
        full_s = tuple(range(_p()))
        recs.append({"method": "full", "family": family, "lambda": np.nan, "k": _p(),
                     "val_f1": float(sel["cafs"].curve["val_f1"].iloc[0]),
                     "test_f1": float(test_scorer([full_s])[0]), "cost": 1.0,
                     "features": "all", "is_selected": True})
    return recs


def _save_models(artifacts: dict, rows: list[dict]) -> None:
    md = models_dir()
    manifest = {}
    for (m, fam), art in artifacts.items():
        f = md / f"{m}_{fam}.joblib"
        joblib.dump(art, f)
        manifest[f"{m}_{fam}"] = {"file": f.name, "method": m, "family": fam,
                                  "n_features": art["n_features"], "val_macro_f1": art["val_macro_f1"],
                                  "train_time_s": art["train_time_s"]}
    cands = {k: v for k, v in manifest.items() if v["method"] not in ("full", "cafs")}
    best = max(cands, key=lambda k: cands[k]["val_macro_f1"]) if cands else None
    (md / "manifest.json").write_text(json.dumps({"models": manifest, "best_baseline": best}, indent=2))
    log.info("Saved %d models; best baseline-selected by val macro-F1: %s", len(manifest), best)


def seed_run(df, X, costs, seed: int, protocol: str, curves: bool, save_models: bool,
             force: bool) -> dict[str, Any]:
    """Cached wrapper around run_seed (resumable long runs)."""
    cache = processed_dir() / "runs"
    cache.mkdir(exist_ok=True)
    f = cache / f"{protocol}_{seed}.joblib"
    if f.exists() and not force:
        res = joblib.load(f)
        if (not curves or res["curves"]) and (not save_models or (models_dir() / "manifest.json").exists()):
            log.info("Loaded cached run %s", f.name)
            return res
    t0 = time.perf_counter()
    res = run_seed(df, X, costs, seed, protocol, curves, save_models)
    joblib.dump(res, f)
    log.info("Run %s seed=%d finished in %.1f min", protocol, seed, (time.perf_counter() - t0) / 60)
    return res


# ---------------------------------------------------------------- stage: baseline
def stage_baseline() -> None:
    df, X = load_matrix()
    seed = int(load_config()["seeds"]["primary"])
    split = D.grouped_split(df, seed)
    y = df["label"].to_numpy()
    rows = []
    for fam in FAMILIES:
        tm = tune(fam, X[split.train], y[split.train], X[split.val], y[split.val], seed)
        pred = tm.model.predict(X[split.test])
        rows.append({"model": f"full_{fam}", "params": json.dumps(tm.params),
                     "val_macro_f1": tm.val_macro_f1, **metrics(y[split.test], pred),
                     "train_time_s": tm.train_time_s})
    pd.DataFrame(rows).to_csv(results_dir() / "baseline_metrics.csv", index=False)
    log.info("Baseline metrics:\n%s", pd.DataFrame(rows).to_string(index=False))


# ---------------------------------------------------------------- stage: select
def stage_select(force: bool) -> None:
    from .report import plot_pareto
    df, X = load_matrix()
    costs = load_run_costs()
    seed = int(load_config()["seeds"]["primary"])
    res = seed_run(df, X, costs, seed, "grouped", curves=True, save_models=True, force=force)
    sel = pd.DataFrame(res["curves"])
    sel["reduction_pct"] = 100.0 * (1 - sel["k"] / _p())
    sel = sel[["method", "family", "lambda", "k", "reduction_pct", "val_f1", "test_f1",
               "cost", "is_selected", "features"]]
    sel.to_csv(results_dir() / "selection_comparison.csv", index=False)
    plot_pareto(sel, pd.DataFrame(res["rows"]), results_dir() / "pareto_cost_vs_f1.png")
    objective_check(res, sel)
    _write_bench_urls(df, res)


def objective_check(res: dict, sel: pd.DataFrame) -> pd.DataFrame:
    """40% fewer features within 2 pp macro-F1 of full-feature LR (test)."""
    tol = float(load_config()["selection"]["tolerance_pp"]) / 100.0
    rows_df = pd.DataFrame(res["rows"])
    base = float(rows_df.query("method == 'full' and family == 'lr'")["macro_f1"].iloc[0])
    out = []
    for (m, fam), g in rows_df.groupby(["method", "family"], sort=False):
        r = g.iloc[0]
        curve = sel[(sel.method == m) & (sel.family == fam)]
        ok_k = curve[curve["test_f1"] >= base - tol]["k"]
        k_min = int(ok_k.min()) if len(ok_k) else None
        red_curve = 100.0 * (1 - k_min / _p()) if k_min else 0.0
        delta = 100.0 * (r["macro_f1"] - base)
        out.append({
            "method": m, "family": fam, "baseline_full_lr_test_f1": base,
            "smallest_k_within_2pp_on_test_curve": k_min,
            "reduction_pct_at_smallest_k": red_curve,
            "meets_40pct_within_2pp": bool(k_min is not None and red_curve >= 40.0),
            "selected_k": int(r["n_features"]), "selected_reduction_pct": float(r["reduction_pct"]),
            "selected_test_f1": float(r["macro_f1"]), "selected_delta_pp": delta,
            "selected_meets_40pct_within_2pp": bool(r["reduction_pct"] >= 40.0 and delta >= -100 * tol),
        })
    df = pd.DataFrame(out)
    df.to_csv(results_dir() / "objective_check.csv", index=False)
    log.info("Objective check:\n%s", df.to_string(index=False))
    return df


def _write_bench_urls(df: pd.DataFrame, res: dict) -> None:
    n = int(load_config()["benchmark"]["n_urls"])
    urls = df["url"].to_numpy()[res["test_idx"]]
    rng = np.random.default_rng(int(load_config()["seeds"]["primary"]))
    pick = rng.choice(len(urls), size=min(n, len(urls)), replace=False)
    (processed_dir() / "bench_urls.json").write_text(json.dumps(urls[pick].tolist()))


# ---------------------------------------------------------------- stage: evaluate
def stage_evaluate(force: bool) -> None:
    from .report import plot_thresholds
    cfg = load_config()
    df, X = load_matrix()
    costs = load_run_costs()
    primary = int(cfg["seeds"]["primary"])
    out = results_dir()
    runs = []
    for seed in cfg["seeds"]["repeated"]:
        is_p = int(seed) == primary
        runs.append(seed_run(df, X, costs, int(seed), "grouped", curves=is_p, save_models=is_p,
                             force=force and not is_p))
    rep = pd.DataFrame([r for run in runs for r in run["rows"]])
    rep.to_csv(out / "repeated_runs.csv", index=False)
    summarize(rep)
    paired_tests(rep)
    prim = next(r for r in runs if r["seed"] == primary)
    mcnemar_tests(prim)
    bootstrap_table(prim)
    thresholds(prim)
    plot_thresholds(prim, out / "threshold_curves.png")
    robustness(df, prim)
    if cfg["evaluation"]["run_random_protocol"]:
        rnd = seed_run(df, X, costs, primary, "random", curves=False, save_models=False, force=force)
        random_vs_grouped(prim, rnd)


SUMMARY_METRICS = ["macro_f1", "precision", "recall", "fpr", "n_features", "cost"]


def summarize(rep: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (m, fam), g in rep.groupby(["method", "family"], sort=False):
        for k in SUMMARY_METRICS:
            mean, sd, lo, hi = mean_ci(g[k].to_numpy())
            if k in ("macro_f1", "precision", "recall", "fpr", "cost"):
                lo, hi = max(lo, 0.0), min(hi, 1.0)  # rates live in [0, 1]
            rows.append({"method": m, "family": fam, "metric": k, "mean": mean, "std": sd,
                         "ci95_low": lo, "ci95_high": hi, "n_seeds": len(g)})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "summary_stats.csv", index=False)
    return df


def paired_tests(rep: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fam in FAMILIES:
        c = rep[(rep.method == "cafs") & (rep.family == fam)].set_index("seed")
        for b in ["full", *BASELINES]:
            o = rep[(rep.method == b) & (rep.family == fam)].set_index("seed")
            common = c.index.intersection(o.index)
            for k in ("macro_f1", "cost"):
                w = wilcoxon_paired(c.loc[common, k].to_numpy(), o.loc[common, k].to_numpy())
                rows.append({"family": fam, "cafs_vs": b, "metric": k,
                             "cafs_mean": float(c.loc[common, k].mean()),
                             "baseline_mean": float(o.loc[common, k].mean()), **w})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "paired_tests.csv", index=False)
    return df


def mcnemar_tests(prim: dict) -> pd.DataFrame:
    y = prim["y_test"]
    rows = []
    for fam in FAMILIES:
        pc = (prim["preds"][("cafs", fam)]["test"] >= 0.5).astype(int)
        for b in ["full", *[m for m in BASELINES if m != "random"]]:
            pb = (prim["preds"][(b, fam)]["test"] >= 0.5).astype(int)
            rows.append({"family": fam, "cafs_vs": b, **mcnemar(y, pc, pb)})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "mcnemar.csv", index=False)
    return df


def bootstrap_table(prim: dict) -> pd.DataFrame:
    cfg = load_config()
    y = prim["y_test"]
    rows = []
    for (m, fam), p in prim["preds"].items():
        ci = bootstrap_ci(y, (p["test"] >= 0.5).astype(int),
                          int(cfg["evaluation"]["bootstrap_resamples"]), prim["seed"])
        for k, (pt, lo, hi) in ci.items():
            rows.append({"method": m, "family": fam, "metric": k, "point": pt,
                         "ci95_low": lo, "ci95_high": hi})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "bootstrap_ci.csv", index=False)
    return df


PRIMARY_MODELS = [("full", "lr"), ("full", "rf"), ("cafs", "lr"), ("cafs", "rf")]


def thresholds(prim: dict) -> pd.DataFrame:
    cfg = load_config()
    yte, yva = prim["y_test"], prim["y_val"]
    rows = []
    for m, fam in PRIMARY_MODELS:
        p = prim["preds"][(m, fam)]
        row = {"model": f"{m}_{fam}", **ranking_scores(yte, p["test"])}
        for t in cfg["evaluation"]["fpr_targets"]:
            row[f"test_recall_at_fpr_{t:g}"] = recall_at_fpr(yte, p["test"], t)
        tf = float(cfg["evaluation"]["val_threshold_fpr"])
        thr = threshold_for_fpr(yva, p["val"], tf)
        mt = metrics(yte, (p["test"] >= thr).astype(int))
        row.update({f"val_threshold_for_fpr_{tf:g}": thr, "test_fpr_at_val_threshold": mt["fpr"],
                    "test_recall_at_val_threshold": mt["recall"],
                    "test_macro_f1_at_val_threshold": mt["macro_f1"]})
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "threshold_table.csv", index=False)
    return df


def load_artifacts() -> dict[str, dict]:
    md = models_dir()
    man = json.loads((md / "manifest.json").read_text())
    return {k: joblib.load(md / v["file"]) for k, v in man["models"].items()}


def robustness(df: pd.DataFrame, prim: dict) -> pd.DataFrame:
    """Basic robustness probe on the primary seed's test URLs."""
    urls = df["url"].to_numpy()[prim["test_idx"]]
    y = prim["y_test"]
    arts = load_artifacts()
    Xo = extract_batch(urls)
    rows = []
    for kind in PERTURBATIONS:
        pu = [perturb(u, kind) for u in urls]
        changed = int(sum(a != b for a, b in zip(urls, pu)))
        Xp = extract_batch(pu)
        for name, a in arts.items():
            mo = metrics(y, a["model"].predict(Xo[a["features"]].to_numpy()))
            mp = metrics(y, a["model"].predict(Xp[a["features"]].to_numpy()))
            rows.append({"model": name, "perturbation": kind, "n_urls_changed": changed,
                         "macro_f1_orig": mo["macro_f1"], "macro_f1_pert": mp["macro_f1"],
                         "delta_macro_f1": mp["macro_f1"] - mo["macro_f1"],
                         "recall_orig": mo["recall"], "recall_pert": mp["recall"],
                         "delta_recall": mp["recall"] - mo["recall"],
                         "fpr_orig": mo["fpr"], "fpr_pert": mp["fpr"]})
    out = pd.DataFrame(rows)
    out.to_csv(results_dir() / "robustness.csv", index=False)
    return out


def random_vs_grouped(grouped: dict, rnd: dict) -> pd.DataFrame:
    g = pd.DataFrame(grouped["rows"]).set_index(["method", "family"])
    r = pd.DataFrame(rnd["rows"]).set_index(["method", "family"])
    rows = []
    for idx in g.index:
        row = {"method": idx[0], "family": idx[1]}
        for k in ("macro_f1", "recall", "fpr", "n_features"):
            row[f"grouped_{k}"] = float(g.loc[idx, k])
            row[f"random_{k}"] = float(r.loc[idx, k])
        row["inflation_macro_f1_pp"] = 100 * (row["random_macro_f1"] - row["grouped_macro_f1"])
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(results_dir() / "random_vs_grouped.csv", index=False)
    return df


# ---------------------------------------------------------------- stage: bench / report
def stage_bench() -> None:
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    subprocess.run([sys.executable, "-m", "src.benchmark"], cwd=ROOT, env=env, check=True)


def ensure_random_models() -> None:
    """Save one representative random-subset model per family for the benchmark.

    The random baseline is a mean over 20 draws, so it has no single model.
    This rebuilds the primary seed's draws exactly (same generator calls as
    selection.run_selection), checks them against the recorded mean cost, and
    saves draw 0 at the selected k, fit with the full model's tuned settings
    (as in the evaluation).
    """
    md = models_dir()
    man = json.loads((md / "manifest.json").read_text())
    if all(f"random_{f}" in man["models"] for f in FAMILIES):
        return
    cfg = load_config()
    seed = int(cfg["seeds"]["primary"])
    res = joblib.load(processed_dir() / "runs" / f"grouped_{seed}.joblib")
    rows = pd.DataFrame(res["rows"]).set_index(["method", "family"])
    df, X = load_matrix()
    costs = load_run_costs()
    split = D.grouped_split(df, seed)
    y = df["label"].to_numpy()
    kgrid = list(range(int(cfg["selection"]["k_min"]), _p() + 1))
    rng = np.random.default_rng(seed)
    n_draws = int(cfg["selection"]["random_draws"])
    draws = {k: [tuple(sorted(rng.choice(_p(), size=k, replace=False).tolist()))
                 for _ in range(n_draws)] for k in kgrid}
    for fam in FAMILIES:
        r = rows.loc[("random", fam)]
        k = int(r["n_features"])
        mean_cost = float(np.mean([costs[list(s)].sum() / costs.sum() for s in draws[k]]))
        assert abs(mean_cost - float(r["cost"])) < 1e-9, "random draws do not reproduce the run"
        cols = list(draws[k][0])
        params = json.loads(r["params"])
        model = build(fam, params, seed, y[split.train])
        t0 = time.perf_counter()
        model.fit(X[split.train][:, cols], y[split.train])
        tt = time.perf_counter() - t0
        f1 = metrics(y[split.test], model.predict(X[split.test][:, cols]))["macro_f1"]
        art = {"model": model, "features": [active_names()[j] for j in cols], "family": fam,
               "method": "random", "params": params,
               "train_medians": np.median(X[split.train][:, cols], axis=0).tolist(),
               "val_macro_f1": float(r["val_macro_f1"]), "train_time_s": tt,
               "val_threshold_fpr1": float("nan"), "test_macro_f1": f1, "n_features": len(cols),
               "cost": float(costs[cols].sum() / costs.sum()), "seed": seed,
               "note": f"representative draw 1 of {n_draws} at k={k}"}
        f = md / f"random_{fam}.joblib"
        joblib.dump(art, f)
        man["models"][f"random_{fam}"] = {"file": f.name, "method": "random", "family": fam,
                                          "n_features": len(cols), "val_macro_f1": art["val_macro_f1"],
                                          "train_time_s": tt}
    (md / "manifest.json").write_text(json.dumps(man, indent=2))
    log.info("Saved representative random-subset models for the benchmark")


def shortcut_check(df: pd.DataFrame, X: np.ndarray, prim: dict) -> None:
    """Probe for dataset shortcuts (a check the high scores call for).

    1. One-split decision stump per feature: fit on train, macro-F1 on test.
    2. URL-shape shares per class (homepage-only, www., https, query, scheme).
    3. Final models on the test URLs that have a non-trivial path (> 1 char),
       where the homepage-vs-path cue cannot be used.
    """
    from sklearn.tree import DecisionTreeClassifier
    seed = int(prim["seed"])
    split = D.grouped_split(df, seed)
    y = df["label"].to_numpy()
    rows = []
    for j, name in enumerate(FEATURE_NAMES):
        stump = DecisionTreeClassifier(max_depth=1, random_state=seed)
        stump.fit(X[split.train][:, [j]], y[split.train])
        m = metrics(y[split.test], stump.predict(X[split.test][:, [j]]))
        rows.append({"feature": name, "stump_test_macro_f1": m["macro_f1"],
                     "stump_threshold": float(stump.tree_.threshold[0]),
                     "test_recall": m["recall"], "test_fpr": m["fpr"]})
    pd.DataFrame(rows).sort_values("stump_test_macro_f1", ascending=False).to_csv(
        results_dir() / "shortcut_check.csv", index=False)

    F = pd.DataFrame(X, columns=FEATURE_NAMES)
    low = df["url"].str.lower()
    shapes = {
        "path empty or '/'": F["path_length"] <= 1,
        "starts with https://www.": low.str.startswith("https://www."),
        "uses https": F["uses_https"] == 1,
        "has explicit scheme": F["has_scheme"] == 1,
        "has query string": F["query_length"] > 0,
        "host is IP": F["host_is_ip"] == 1,
    }
    pd.DataFrame([{"url_property": k, "phishing_share": float(v[y == 1].mean()),
                   "legitimate_share": float(v[y == 0].mean())} for k, v in shapes.items()]
                 ).to_csv(results_dir() / "url_shape_by_class.csv", index=False)

    te = prim["test_idx"]
    mask = X[te, FEATURE_NAMES.index("path_length")] > 1
    yt = prim["y_test"]
    out = []
    for (m, fam), p in prim["preds"].items():
        if m == "random":
            continue
        pred = (p["test"][mask] >= 0.5).astype(int)
        r = {"method": m, "family": fam, "n_urls": int(mask.sum()),
             "n_phishing": int(yt[mask].sum()), "n_legitimate": int((1 - yt[mask]).sum())}
        r.update(metrics(yt[mask], pred))
        out.append(r)
    pd.DataFrame(out).to_csv(results_dir() / "path_subset_eval.csv", index=False)
    log.info("Wrote shortcut_check.csv, url_shape_by_class.csv, path_subset_eval.csv")


def stage_report() -> None:
    """Redraw every figure from saved files, then generate RESULTS.md."""
    from .report import plot_efficiency, plot_pareto, plot_thresholds, write_results_md
    out = results_dir()
    primary = int(load_config()["seeds"]["primary"])
    run_f = processed_dir() / "runs" / f"grouped_{primary}.joblib"
    if (out / "selection_comparison.csv").exists() and run_f.exists():
        prim = joblib.load(run_f)
        plot_pareto(pd.read_csv(out / "selection_comparison.csv"), pd.DataFrame(prim["rows"]),
                    out / "pareto_cost_vs_f1.png")
        plot_thresholds(prim, out / "threshold_curves.png")
        df, X = load_matrix(full=True)
        shortcut_check(df, X, prim)
    if (out / "efficiency.csv").exists():
        plot_efficiency(pd.read_csv(out / "efficiency.csv"), out / "efficiency.png")
    write_results_md()


def main() -> None:
    use_project_temp()
    setup_logging()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("stage", choices=["data", "features", "cost", "baseline", "select",
                                      "evaluate", "bench", "report", "all"])
    ap.add_argument("--force", action="store_true", help="recompute cached per-seed runs")
    a = ap.parse_args()
    stages = (["data", "features", "cost", "baseline", "select", "evaluate", "bench", "report"]
              if a.stage == "all" else [a.stage])
    for s in stages:
        t0 = time.perf_counter()
        log.info("=== stage %s%s ===", s, f" ({mode_subdir()})" if mode_subdir() else "")
        {"data": stage_data, "features": stage_features, "cost": stage_cost,
         "baseline": stage_baseline, "select": lambda: stage_select(a.force),
         "evaluate": lambda: stage_evaluate(a.force), "bench": stage_bench,
         "report": stage_report}[s]()
        log.info("=== stage %s done in %.1fs ===", s, time.perf_counter() - t0)


if __name__ == "__main__":
    main()

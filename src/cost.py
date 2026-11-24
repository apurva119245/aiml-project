"""Per-feature extraction cost benchmark.

Cost c_j is the median wall time (microseconds) to compute feature j on a
pre-parsed URL. A single call is below the timer resolution on some systems,
so URLs are timed in chunks of `CHUNK` and the per-URL time of each chunk is
taken; the median is over all chunks and repeats. The overhead of calling a
no-op function is measured the same way and subtracted. Garbage collection is
disabled during timing and the process runs single-threaded Python code.
"""
from __future__ import annotations

import gc
import logging
import time
from typing import Callable, Sequence

import numpy as np
import pandas as pd

from .features import FEATURE_NAMES, FEATURES, ParsedURL, parse_url
from .utils import is_ablation, load_config, main_path, results_dir

log = logging.getLogger(__name__)
CHUNK = 50
MIN_COST_US = 1e-3  # floor so no feature is treated as free


def _noop(p: ParsedURL) -> float:
    return 0.0


def _chunk_times(fn: Callable, items: Sequence, repeats: int) -> np.ndarray:
    """Per-item time (us) for each chunk of `CHUNK` items, over `repeats` passes."""
    out = []
    pc = time.perf_counter_ns
    for _ in range(repeats):
        for s in range(0, len(items) - CHUNK + 1, CHUNK):
            chunk = items[s:s + CHUNK]
            t0 = pc()
            for it in chunk:
                fn(it)
            out.append((pc() - t0) / CHUNK / 1000.0)
    return np.asarray(out)


def measure_costs(urls: Sequence[str]) -> tuple[pd.DataFrame, dict[str, float]]:
    """Measure per-feature costs and the shared parse cost on the given URLs."""
    cfg = load_config()["cost"]
    repeats, warmup = int(cfg["repeats"]), int(cfg["warmup"])
    parsed = [parse_url(u) for u in urls]
    gc_was = gc.isenabled()
    gc.disable()
    try:
        for fn in [_noop, *FEATURES.values()]:
            for p in parsed[:warmup]:
                fn(p)
        overhead = float(np.median(_chunk_times(_noop, parsed, repeats)))
        rows = []
        for name in FEATURE_NAMES:
            t = _chunk_times(FEATURES[name], parsed, repeats)
            med = max(float(np.median(t)) - overhead, MIN_COST_US)
            rows.append({"feature": name, "cost_us": med,
                         "p95_us": max(float(np.percentile(t, 95)) - overhead, MIN_COST_US)})
        for u in urls[:warmup]:
            parse_url(u)
        parse_t = _chunk_times(parse_url, list(urls), repeats)
        parse_cost = {"parse_us": max(float(np.median(parse_t)) - overhead, MIN_COST_US),
                      "parse_p95_us": float(np.percentile(parse_t, 95)) - overhead,
                      "call_overhead_us": overhead}
    finally:
        if gc_was:
            gc.enable()
    df = pd.DataFrame(rows)
    df["cost_norm"] = df["cost_us"] / df["cost_us"].sum()
    df = df.sort_values("cost_us", ascending=False).reset_index(drop=True)
    log.info("Feature costs: total %.2f us over %d features; shared parse %.2f us",
             df["cost_us"].sum(), len(df), parse_cost["parse_us"])
    return df, parse_cost


def run_cost_stage(train_urls: Sequence[str], seed: int) -> pd.DataFrame:
    """Sample training URLs, measure costs, write results/feature_costs.csv."""
    n = int(load_config()["cost"]["n_urls"])
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(train_urls), size=min(n, len(train_urls)), replace=False)
    sample = [train_urls[i] for i in pick]
    df, parse_cost = measure_costs(sample)
    out = results_dir()
    df.to_csv(out / "feature_costs.csv", index=False)
    pd.DataFrame([{**parse_cost, "n_urls": len(sample), "chunk": CHUNK,
                   "attribution": "tldextract lookup included in shared parse"}]
                 ).to_csv(out / "parse_cost.csv", index=False)
    return df


def load_costs() -> tuple[np.ndarray, float]:
    """Return (cost vector in FEATURE_NAMES order, shared parse cost in us)."""
    out = results_dir()
    if is_ablation():  # reuse the main run's measured costs so the two runs are comparable
        out = main_path("results_dir")
    df = pd.read_csv(out / "feature_costs.csv").set_index("feature")
    parse = float(pd.read_csv(out / "parse_cost.csv")["parse_us"].iloc[0])
    return df.loc[FEATURE_NAMES, "cost_us"].to_numpy(dtype=float), parse


def subset_cost(mask_or_idx, costs: np.ndarray) -> float:
    """Normalized subset cost C(S) = sum_{j in S} c_j / sum_j c_j."""
    return float(costs[mask_or_idx].sum() / costs.sum())

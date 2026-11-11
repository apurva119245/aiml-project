"""End-to-end efficiency benchmark for every saved final model.

Run as `python -m src.benchmark` (the Makefile does this). Thread counts are
pinned to 1 before numpy/scikit-learn are imported. For each model and each
URL: parse + compute the model's selected features, then predict_proba on one
row; both segments are timed with perf_counter_ns in the same call, so total
= extraction + inference. 200 warm-up calls, then n_calls timed calls,
repeated 5 times; garbage collection is disabled while timing.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import gc  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import tracemalloc  # noqa: E402
from importlib.metadata import version  # noqa: E402

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import psutil  # noqa: E402

from .features import FEATURES, parse_url  # noqa: E402
from .utils import (load_config, models_dir, processed_dir, results_dir,  # noqa: E402
                    setup_logging, use_project_temp)

log = logging.getLogger("benchmark")


def cpu_name() -> str:
    if sys.platform == "win32":
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "(Get-CimInstance Win32_Processor).Name"],
                                 capture_output=True, text=True, timeout=30).stdout.strip()
            if out:
                return out
        except (OSError, subprocess.SubprocessError):
            pass
    elif sys.platform.startswith("linux"):
        try:
            for ln in open("/proc/cpuinfo", encoding="utf-8"):
                if ln.startswith("model name"):
                    return ln.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or "unknown"


def write_environment() -> None:
    libs = ["numpy", "pandas", "scikit-learn", "scipy", "joblib", "tldextract", "psutil",
            "matplotlib", "streamlit"]
    lines = ["# Benchmark environment", "",
             f"- CPU: {cpu_name()}",
             f"- Physical cores: {psutil.cpu_count(logical=False)}; logical cores: {psutil.cpu_count()}",
             f"- RAM: {psutil.virtual_memory().total / 2**30:.1f} GiB",
             f"- OS: {platform.platform()}",
             f"- Python: {platform.python_version()} ({platform.python_implementation()})",
             "- Threads: OMP/OPENBLAS/MKL_NUM_THREADS=1; Random Forest n_jobs=1 at benchmark time",
             "", "| Library | Version |", "|---|---|"]
    lines += [f"| {lib} | {version(lib)} |" for lib in libs]
    (results_dir() / "environment.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def time_model(art: dict, urls: list[str], warmup: int, n_calls: int, repeats: int) -> dict:
    """Per-URL extraction / inference / total timings (us) for one model."""
    model = art["model"]
    fns = [FEATURES[n] for n in art["features"]]
    pc = time.perf_counter_ns
    proba = model.predict_proba
    m = len(urls)

    def one(u: str) -> tuple[int, int]:
        t0 = pc()
        p = parse_url(u)
        x = np.array([[fn(p) for fn in fns]])
        t1 = pc()
        proba(x)
        return t1 - t0, pc() - t1

    for i in range(warmup):
        one(urls[i % m])
    med = {"extract": [], "infer": [], "total": []}
    p95 = {"extract": [], "infer": [], "total": []}
    gc.disable()
    try:
        for r in range(repeats):
            ex = np.empty(n_calls)
            inf = np.empty(n_calls)
            for i in range(n_calls):
                ex[i], inf[i] = one(urls[(r * n_calls + i) % m])
            ex, inf = ex / 1000.0, inf / 1000.0
            for k, v in (("extract", ex), ("infer", inf), ("total", ex + inf)):
                med[k].append(float(np.median(v)))
                p95[k].append(float(np.percentile(v, 95)))
    finally:
        gc.enable()
    out = {}
    for k in med:
        out[f"{k}_median_us"] = float(np.mean(med[k]))
        out[f"{k}_median_std_us"] = float(np.std(med[k], ddof=1)) if repeats > 1 else 0.0
        out[f"{k}_p95_us"] = float(np.mean(p95[k]))
    return out


def memory_probe(path, urls: list[str], n: int = 200) -> tuple[dict, dict]:
    """Model load footprint and peak memory around inference."""
    proc = psutil.Process()
    gc.collect()
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    art = joblib.load(path)
    model_mem = tracemalloc.get_traced_memory()[0] - before
    tracemalloc.stop()
    if hasattr(art["model"][-1], "n_jobs"):
        art["model"][-1].n_jobs = 1
    fns = [FEATURES[f] for f in art["features"]]
    X = np.array([[fn(parse_url(u)) for fn in fns] for u in urls[:n]])
    art["model"].predict_proba(X[:1])
    gc.collect()
    rss0 = proc.memory_info().rss
    tracemalloc.start()
    for i in range(len(X)):
        art["model"].predict_proba(X[i:i + 1])
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss1 = proc.memory_info().rss
    return {"model_mem_kb": model_mem / 1024, "tracemalloc_peak_kb": peak / 1024,
            "rss_delta_kb": (rss1 - rss0) / 1024}, art


def main() -> None:
    use_project_temp()
    setup_logging()
    cfg = load_config()["benchmark"]
    from .run_all import ensure_random_models
    ensure_random_models()
    md = models_dir()
    man = json.loads((md / "manifest.json").read_text())
    urls = json.loads((processed_dir() / "bench_urls.json").read_text())
    write_environment()
    rows = []
    for name, meta in man["models"].items():
        f = md / meta["file"]
        mem, art = memory_probe(f, urls)
        t = time_model(art, urls, int(cfg["warmup"]), int(cfg["n_calls"]), int(cfg["repeats"]))
        rows.append({"model": name, "method": art["method"], "family": art["family"],
                     "n_features": art["n_features"], "cost": art["cost"], **t,
                     "model_size_kb": f.stat().st_size / 1024, **mem,
                     "train_time_s": art["train_time_s"], "params": json.dumps(art["params"])})
        log.info("%-10s total median %.1f us (extract %.1f, infer %.1f), size %.0f KB", name,
                 t["total_median_us"], t["extract_median_us"], t["infer_median_us"],
                 rows[-1]["model_size_kb"])
    eff = pd.DataFrame(rows)
    eff.to_csv(results_dir() / "efficiency.csv", index=False)
    from .report import plot_efficiency
    plot_efficiency(eff, results_dir() / "efficiency.png")


if __name__ == "__main__":
    main()

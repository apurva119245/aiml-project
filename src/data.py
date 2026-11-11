"""Load, clean, deduplicate, group and split the LegitPhish dataset."""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, train_test_split

from .features import registered_domain
from .utils import load_config, path, processed_dir, results_dir

log = logging.getLogger(__name__)

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")


@dataclass
class Split:
    """Row indices (positions into the cleaned frame) for one split."""

    train: np.ndarray
    val: np.ndarray
    test: np.ndarray
    protocol: str
    seed: int


def raw_path():
    cfg = load_config()
    return path("raw_dir") / cfg["paths"]["raw_file"]


def sha256_of(file) -> str:
    h = hashlib.sha256()
    with open(file, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_raw() -> pd.DataFrame:
    """Load the raw CSV. Stops with a clear message if it is missing."""
    f = raw_path()
    if not f.exists():
        raise SystemExit(
            f"Dataset not found at {f}.\nDownload LegitPhish from "
            "https://data.mendeley.com/datasets/hx4m73v2sf/2 and place the CSV "
            "in data/raw/ (see README)."
        )
    df = pd.read_csv(f)
    log.info("Loaded %s: %d rows, columns=%s", f.name, len(df), list(df.columns))
    return df


def normalize_key(url: str) -> str:
    """Lowercase, strip scheme, leading www., fragment and trailing slash."""
    u = url.strip().lower()
    u = _SCHEME_RE.sub("", u)
    if u.startswith("www."):
        u = u[4:]
    u = u.split("#", 1)[0]
    return u.rstrip("/")


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[tuple[str, int, int]]]:
    """Apply the cleaning steps in order. Returns (clean frame, step log)."""
    cfg = load_config()["dataset"]
    ucol, lcol = cfg["url_column"], cfg["label_column"]
    steps: list[tuple[str, int, int]] = []

    def record(name: str, before: int, after: int) -> None:
        steps.append((name, before, after))
        log.info("%-55s %7d -> %7d (removed %d)", name, before, after, before - after)

    n0 = len(df)
    out = df[[ucol, lcol]].rename(columns={ucol: "url", lcol: "raw_label"})
    out = out.dropna(subset=["url", "raw_label"])
    out["url"] = out["url"].astype(str).str.strip()
    out = out[out["url"] != ""]
    record("1. drop missing URL/label, strip whitespace", n0, len(out))

    # Label orientation: phishing must be 1.
    out["label"] = (out["raw_label"].astype(int) == int(cfg["raw_phishing_value"])).astype(int)
    if int(cfg["raw_phishing_value"]) != 1:
        log.info("Label remap applied: raw %s -> phishing (1); everything else -> 0",
                 cfg["raw_phishing_value"])

    n1 = len(out)
    nlab = out.groupby("url")["label"].transform("nunique")
    conflicting = int((nlab > 1).sum())
    out = out[nlab == 1].drop_duplicates(subset="url", keep="first")
    record(f"2. exact duplicate URLs (conflicting-label copies dropped: {conflicting})",
           n1, len(out))

    n2 = len(out)
    out["norm_key"] = out["url"].map(normalize_key)
    klab = out.groupby("norm_key")["label"].transform("nunique")
    key_conflicts = int((klab > 1).sum())
    out = out[klab == 1].drop_duplicates(subset="norm_key", keep="first")
    record(f"3. near-duplicates by normalized key (conflicting-label rows dropped: {key_conflicts})",
           n2, len(out))

    out["group"] = out["url"].map(registered_domain)
    record("4. registered domain extracted (no rows removed)", len(out), len(out))
    out = out[["url", "label", "group"]].reset_index(drop=True)
    return out, steps


def grouped_split(df: pd.DataFrame, seed: int) -> Split:
    """70/15/15 split grouped by registered domain, stratified by label."""
    cfg = load_config()["split"]
    n_folds = int(cfg["n_folds"])
    n_test = round(cfg["test"] * n_folds)
    n_val = round(cfg["val"] * n_folds)
    sgkf = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    fold = np.empty(len(df), dtype=int)
    for k, (_, idx) in enumerate(sgkf.split(df, df["label"], groups=df["group"])):
        fold[idx] = k
    test = np.flatnonzero(fold < n_test)
    val = np.flatnonzero((fold >= n_test) & (fold < n_test + n_val))
    train = np.flatnonzero(fold >= n_test + n_val)
    split = Split(train, val, test, "grouped", seed)
    assert_no_domain_overlap(df, split)
    log_split(df, split)
    return split


def random_split(df: pd.DataFrame, seed: int) -> Split:
    """Ordinary stratified 70/15/15 split (comparison protocol)."""
    cfg = load_config()["split"]
    idx = np.arange(len(df))
    y = df["label"].to_numpy()
    train, rest = train_test_split(idx, train_size=cfg["train"], stratify=y, random_state=seed)
    rel_test = cfg["test"] / (cfg["val"] + cfg["test"])
    val, test = train_test_split(rest, test_size=rel_test, stratify=y[rest], random_state=seed)
    split = Split(np.sort(train), np.sort(val), np.sort(test), "random", seed)
    log_split(df, split)
    return split


def make_split(df: pd.DataFrame, protocol: str, seed: int) -> Split:
    return grouped_split(df, seed) if protocol == "grouped" else random_split(df, seed)


def domain_overlap(df: pd.DataFrame, split: Split) -> dict[str, int]:
    g = df["group"].to_numpy()
    tr, va, te = set(g[split.train]), set(g[split.val]), set(g[split.test])
    return {"train_val": len(tr & va), "train_test": len(tr & te), "val_test": len(va & te)}


def assert_no_domain_overlap(df: pd.DataFrame, split: Split) -> None:
    ov = domain_overlap(df, split)
    assert sum(ov.values()) == 0, f"Domain overlap between splits: {ov}"
    log.info("Domain overlap check passed (seed %d): %s shared domains", split.seed, ov)


def log_split(df: pd.DataFrame, split: Split) -> dict[str, float]:
    y = df["label"].to_numpy()
    n = len(df)
    info = {}
    for name in ("train", "val", "test"):
        idx = getattr(split, name)
        info[f"{name}_frac"] = len(idx) / n
        info[f"{name}_phish_ratio"] = float(y[idx].mean()) if len(idx) else float("nan")
    log.info("[%s seed=%d] sizes train/val/test = %d/%d/%d (%.3f/%.3f/%.3f); "
             "phishing ratio = %.3f/%.3f/%.3f",
             split.protocol, split.seed, len(split.train), len(split.val), len(split.test),
             info["train_frac"], info["val_frac"], info["test_frac"],
             info["train_phish_ratio"], info["val_phish_ratio"], info["test_phish_ratio"])
    return info


def clean_path():
    return processed_dir() / "clean.csv"


def load_clean() -> pd.DataFrame:
    f = clean_path()
    if not f.exists():
        raise SystemExit("Cleaned data not found. Run `make data` first.")
    return pd.read_csv(f, keep_default_na=False, dtype={"url": str, "group": str, "label": int})


def write_reports(raw: pd.DataFrame, clean_df: pd.DataFrame,
                  steps: list[tuple[str, int, int]]) -> None:
    """Write results/dataset_card.md and results/leakage_report.md."""
    cfg = load_config()
    dcfg = cfg["dataset"]
    out = results_dir()
    raw_file = raw_path()
    lab_raw = raw[dcfg["label_column"]].value_counts(dropna=False).to_dict()
    card = [
        "# Dataset card",
        "",
        f"- Name: {dcfg['name']} (version {dcfg['version']})",
        f"- Source: {dcfg['source_url']}",
        f"- DOI: {dcfg['doi']}",
        f"- License: {dcfg['license']}",
        f"- File: `{raw_file.name}`",
        f"- SHA-256: `{sha256_of(raw_file)}`",
        f"- Download date: {dcfg['download_date']}",
        f"- Raw rows: {len(raw)}",
        f"- Raw columns ({len(raw.columns)}): {', '.join(raw.columns)}",
        f"- URL column: `{dcfg['url_column']}`; label column: `{dcfg['label_column']}`",
        f"- Raw label counts: {lab_raw}",
        f"- Label orientation: raw value {dcfg['raw_phishing_value']} = phishing. "
        "Remapped so phishing = 1, legitimate = 0.",
        f"- Rows after cleaning: {len(clean_df)} "
        f"(phishing {int(clean_df['label'].sum())}, legitimate {int((1 - clean_df['label']).sum())})",
        "- Date/time column: none. A temporal split is not supported.",
        "",
        "Citation: R. S. Potpelwar, U. V. Kulkarni and J. M. Waghmare, \"LegitPhish: A large-scale "
        "annotated dataset for URL-based phishing detection,\" Data in Brief, vol. 63, 111972, 2025. "
        "DOI: 10.1016/j.dib.2025.111972.",
    ]
    (out / "dataset_card.md").write_text("\n".join(card) + "\n", encoding="utf-8")

    counts = clean_df["group"].value_counts()
    top1 = max(1, int(np.ceil(0.01 * len(counts))))
    share_top1 = counts.iloc[:top1].sum() / len(clean_df)
    lines = [
        "# Leakage report",
        "",
        "## Cleaning steps",
        "",
        "| Step | Rows before | Rows after | Removed |",
        "|---|---:|---:|---:|",
    ]
    lines += [f"| {s} | {b} | {a} | {b - a} |" for s, b, a in steps]
    lines += [
        "",
        "## Domain concentration",
        "",
        f"- Distinct registered domains: {len(counts)}",
        f"- Top 1% of domains ({top1} domains) hold {share_top1:.1%} of rows",
        "- Registered domain = tldextract domain + public suffix, offline bundled snapshot, "
        "ICANN suffixes only (private suffixes such as hosting platforms are not split off, so "
        "all `*.godaddysites.com` URLs share one group).",
        "",
        "### Top 20 domains",
        "",
        "| Domain | Rows | Phishing share |",
        "|---|---:|---:|",
    ]
    ph = clean_df.groupby("group")["label"].mean()
    lines += [f"| {d} | {c} | {ph[d]:.2f} |" for d, c in counts.iloc[:20].items()]
    lines += [
        "",
        "## Temporal test",
        "",
        "The dataset has no timestamp column, so a temporal (time-ordered) test is not supported. "
        "No time ordering was fabricated.",
        "",
    ]
    (out / "leakage_report.md").write_text("\n".join(lines), encoding="utf-8")
    log.info("Wrote dataset_card.md and leakage_report.md")


def append_split_report(df: pd.DataFrame, split: Split) -> None:
    """Append the primary grouped split's overlap check and ratios to the leakage report."""
    ov = domain_overlap(df, split)
    info = log_split(df, split)
    lines = [
        "",
        f"## Primary split check (protocol={split.protocol}, seed={split.seed})",
        "",
        f"- Shared domains train/val, train/test, val/test: {ov['train_val']}, "
        f"{ov['train_test']}, {ov['val_test']} (asserted zero)",
        f"- Sizes: train {len(split.train)} ({info['train_frac']:.1%}), "
        f"val {len(split.val)} ({info['val_frac']:.1%}), test {len(split.test)} ({info['test_frac']:.1%})",
        f"- Phishing ratio: train {info['train_phish_ratio']:.3f}, val {info['val_phish_ratio']:.3f}, "
        f"test {info['test_phish_ratio']:.3f}",
        "",
    ]
    with open(results_dir() / "leakage_report.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def run_data_stage() -> pd.DataFrame:
    """Stage `make data`: load, clean, group, write cards. Returns the clean frame."""
    raw = load_raw()
    cfg = load_config()["dataset"]
    if cfg.get("date_column"):
        log.warning("A date column is configured but temporal splitting is not implemented.")
    clean_df, steps = clean(raw)
    clean_df.to_csv(clean_path(), index=False)
    write_reports(raw, clean_df, steps)
    split = grouped_split(clean_df, int(load_config()["seeds"]["primary"]))
    append_split_report(clean_df, split)
    return clean_df

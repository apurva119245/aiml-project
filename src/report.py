"""Figures and the auto-generated RESULTS.md (built only from files in results/)."""
from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import precision_recall_curve, roc_curve  # noqa: E402

from .utils import ROOT, is_ablation, is_smoke, load_config, mode_subdir, results_dir  # noqa: E402

log = logging.getLogger(__name__)
DPI = 200

# Validated categorical palette, fixed order; one colour per method everywhere.
METHOD_STYLE = {
    "cafs":   ("#2a78d6", "o", "CAFS (ours)"),
    "mi":     ("#eb6834", "s", "Mutual information"),
    "rfe":    ("#1baf7a", "^", "RFE"),
    "perm":   ("#eda100", "D", "Permutation importance"),
    "l1":     ("#e87ba4", "v", "L1-LR"),
    "random": ("#008300", "x", "Random subsets"),
    "full":   ("#6250d6", "*", "Full feature set"),
}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
FAMILY_NAME = {"lr": "Logistic Regression", "rf": "Random Forest"}


def _style(ax) -> None:
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)


def pareto_front(cost: np.ndarray, f1: np.ndarray) -> np.ndarray:
    """Indices of points not dominated (lower cost and higher F1), sorted by cost."""
    order = np.lexsort((-f1, cost))
    keep, best = [], -np.inf
    for i in order:
        if f1[i] > best + 1e-12:
            keep.append(i)
            best = f1[i]
    return np.array(keep, dtype=int)


def plot_pareto(sel: pd.DataFrame, rows: pd.DataFrame, out: Path) -> None:
    """Test macro-F1 vs normalized extraction cost, per family, with Pareto frontier."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=False)
    for ax, fam in zip(axes, ("lr", "rf")):
        d = sel[sel.family == fam]
        for m, (col, mk, lab) in METHOD_STYLE.items():
            g = d[d.method == m]
            if g.empty:
                continue
            ax.scatter(g["cost"], g["test_f1"], s=14, color=col, marker=mk, alpha=0.35,
                       linewidths=0.8, label=None)
            s = g[g["is_selected"]]
            ax.scatter(s["cost"], s["test_f1"], s=90, color=col, marker=mk, edgecolors="white",
                       linewidths=1.5, zorder=4, label=lab)
        fr = pareto_front(d["cost"].to_numpy(), d["test_f1"].to_numpy())
        ax.step(d["cost"].to_numpy()[fr], d["test_f1"].to_numpy()[fr], where="post",
                color=INK, linewidth=1.5, label="Pareto frontier (all points)", zorder=3)
        lo = np.nanpercentile(d["test_f1"], 5)
        ax.set_ylim(max(lo - 0.02, d["test_f1"].min() - 0.005), min(1.0, d["test_f1"].max() + 0.01))
        ax.set_xlim(0, 1.03)
        ax.set_xlabel("Normalized extraction cost C(S)  (full feature set = 1, unitless)", color=INK)
        ax.set_ylabel("Test macro-F1 (search-proxy model)", color=INK)
        ax.set_title(FAMILY_NAME[fam], color=INK, fontsize=11)
        _style(ax)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, frameon=False, fontsize=8)
    fig.suptitle("Accuracy vs extraction cost (small marks: every recorded subset; large: selected)",
                 fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    log.info("Wrote %s", out.name)


def plot_thresholds(prim: dict, out: Path) -> None:
    """ROC, precision-recall, and recall/FPR vs threshold for the primary models."""
    y = prim["y_test"]
    models = [("full", "lr"), ("full", "rf"), ("cafs", "lr"), ("cafs", "rf")]
    colors = ["#2a78d6", "#eb6834", "#1baf7a", "#e87ba4"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    for (m, fam), col in zip(models, colors):
        p = prim["preds"][(m, fam)]["test"]
        lab = f"{m.upper() if m == 'cafs' else 'Full'} {fam.upper()}"
        fpr, tpr, _ = roc_curve(y, p, pos_label=1)
        axes[0].plot(fpr, tpr, color=col, linewidth=2, label=lab)
        pr, rc, _ = precision_recall_curve(y, p, pos_label=1)
        axes[1].plot(rc, pr, color=col, linewidth=2, label=lab)
        t = np.linspace(0, 1, 201)
        rec = [(p[y == 1] >= x).mean() for x in t]
        fp = [(p[y == 0] >= x).mean() for x in t]
        axes[2].plot(t, rec, color=col, linewidth=2, label=f"{lab} recall")
        axes[2].plot(t, fp, color=col, linewidth=2, linestyle="--", label=f"{lab} FPR")
    for x in load_config()["evaluation"]["fpr_targets"]:
        axes[0].axvline(x, color=MUTED, linewidth=0.8, linestyle=":")
    axes[0].set_xscale("log")
    axes[0].set_xlim(1e-4, 1)
    axes[0].set_xlabel("False-positive rate (log scale, fraction of legitimate URLs)")
    axes[0].set_ylabel("Phishing recall (true-positive rate)")
    axes[0].set_title("ROC (dotted: target FPRs)", fontsize=10)
    axes[1].set_xlabel("Phishing recall")
    axes[1].set_ylabel("Phishing precision")
    axes[1].set_title("Precision-recall", fontsize=10)
    axes[2].set_xlabel("Decision threshold on phishing probability")
    axes[2].set_ylabel("Rate (fraction)")
    axes[2].set_title("Recall (solid) and FPR (dashed) vs threshold", fontsize=10)
    for ax in axes:
        _style(ax)
    axes[0].legend(fontsize=7, frameon=False, loc="lower right")
    axes[1].legend(fontsize=7, frameon=False, loc="lower left")
    axes[2].legend(fontsize=7, frameon=False, ncol=2, loc="upper center",
                   bbox_to_anchor=(0.5, -0.18))
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.33)
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    log.info("Wrote %s", out.name)


def plot_efficiency(eff: pd.DataFrame, out: Path) -> None:
    """Per-URL extraction + inference time (median, us), one panel per family."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, fam in zip(axes, ("lr", "rf")):
        d = eff[eff.family == fam].sort_values("total_median_us")
        yy = np.arange(len(d))
        ax.barh(yy, d["extract_median_us"], color="#2a78d6", height=0.6,
                edgecolor="white", linewidth=2, label="Feature extraction (incl. parse)")
        ax.barh(yy, d["infer_median_us"], left=d["extract_median_us"], color="#eb6834",
                height=0.6, edgecolor="white", linewidth=2, label="Model inference")
        ax.set_yticks(yy, [f"{m} ({k} feat.)" for m, k in zip(d["method"], d["n_features"])])
        for i, v in enumerate(d["total_median_us"]):
            ax.text(v, i, f" {v:,.0f}", va="center", fontsize=7, color=MUTED)
        ax.set_xlabel("Median time per URL (microseconds)")
        ax.set_title(FAMILY_NAME[fam], fontsize=11)
        ax.margins(x=0.15)
        _style(ax)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, fontsize=8)
    fig.suptitle("End-to-end time per URL (single thread, raw string to probability)", fontsize=11)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    log.info("Wrote %s", out.name)


# ---------------------------------------------------------------- RESULTS.md
def md_table(df: pd.DataFrame, digits: int = 4) -> str:
    def fmt(v):
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        if isinstance(v, (float, np.floating)):
            return "" if np.isnan(v) else f"{v:.{digits}f}"
        return str(v)
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def _read(name: str) -> pd.DataFrame | None:
    f = results_dir() / name
    return pd.read_csv(f) if f.exists() else None


def _fmt_p(p: float) -> str:
    return "n/a" if pd.isna(p) else (f"{p:.2e}" if p < 1e-3 else f"{p:.3f}")


def _reading(pt: pd.DataFrame) -> list[str]:
    """Plain-language reading of the paired Wilcoxon tests (alpha = 0.05)."""
    lines = []
    for _, r in pt.iterrows():
        what = "macro-F1" if r.metric == "macro_f1" else "extraction cost"
        if r.p_value < 0.05:
            d = "higher" if r.median_diff > 0 else "lower"
            lines.append(f"- {FAMILY_NAME[r.family]}: CAFS {what} is {d} than {r.cafs_vs} "
                         f"(median diff {r.median_diff:+.4f}, p = {_fmt_p(r.p_value)}).")
        else:
            lines.append(f"- {FAMILY_NAME[r.family]}: no significant {what} difference vs {r.cafs_vs} "
                         f"(median diff {r.median_diff:+.4f}, p = {_fmt_p(r.p_value)}).")
    return lines


def _ablation_section(ab: Path) -> list[str]:
    """Summary of the shortcut-ablation run (results/ablation/), if it has been run."""
    need = ["ablation_rule.csv", "summary_stats.csv", "paired_tests.csv", "repeated_runs.csv"]
    if not all((ab / n).exists() for n in need):
        return []
    rule = pd.read_csv(ab / "ablation_rule.csv")
    drop = rule.loc[rule["dropped"].astype(bool)]
    thr = float(load_config()["ablation"]["stump_train_macro_f1_threshold"])
    ss = pd.read_csv(ab / "summary_stats.csv")
    pt = pd.read_csv(ab / "paired_tests.csv")
    rr = pd.read_csv(ab / "repeated_runs.csv")
    rr = rr[rr.protocol == "grouped"]

    def cell(m, f, metric, d=4):
        r = ss[(ss.method == m) & (ss.family == f) & (ss.metric == metric)]
        if r.empty:
            return ""
        r = r.iloc[0]
        if metric == "macro_f1":
            return f"{r['mean']:.{d}f} [{r.ci95_low:.{d}f}, {min(r.ci95_high, 1.0):.{d}f}]"
        return f"{r['mean']:.{3 if metric == 'cost' else 1}f}"

    rows = [{"method": m, "family": f, "macro_f1 [95% CI]": cell(m, f, "macro_f1"),
             "n_features": cell(m, f, "n_features"), "cost": cell(m, f, "cost")}
            for f in ("lr", "rf") for m in ss[ss.family == f].method.unique()]
    n = int(rr.seed.nunique())
    L = ["## 13. Shortcut ablation: the comparison without the near-separating features", "",
         f"Section 5b shows that a few features nearly separate the classes on their own. To test "
         f"whether the selector comparison holds without them, the whole pipeline was rerun ({n} seeds, "
         f"same splits, same costs) after removing every feature whose one-split stump reaches train "
         f"macro-F1 > {thr:.2f} on the primary seed's domain-grouped training split. The rule was fixed "
         f"before the run and uses no validation or test data. Removed ({len(drop)}): "
         + ", ".join(f"`{f}`" for f in drop.feature) + f". Kept: {len(rule) - len(drop)} features "
         "('full' = all kept features). Full report: [ablation/RESULTS.md](ablation/RESULTS.md).", "",
         md_table(pd.DataFrame(rows)), "", "Paired tests across seeds (alpha = 0.05):", ""]
    L += _reading(pt) + [""]

    for f in ("lr", "rf"):
        p = rr[rr.family == f].pivot_table(index="seed", columns="method", values="macro_f1")
        sel = [m for m in p.columns if m not in ("cafs", "full", "random")]
        if "cafs" not in p.columns or not sel:
            continue
        wins = int((p["cafs"] >= p[sel].max(axis=1)).sum())
        worst = p["cafs"].idxmin()
        feats = rr[(rr.family == f) & (rr.method == "cafs") & (rr.seed == worst)].features.iloc[0]
        L.append(f"- {FAMILY_NAME[f]}: CAFS had the highest test macro-F1 among the selectors on "
                 f"{wins} of {len(p)} seeds. Its lowest seed was {worst} (macro-F1 "
                 f"{p.loc[worst, 'cafs']:.4f}, features: {feats.replace(';', ', ')}).")
    eff = ab / "efficiency.csv"
    if eff.exists():
        e = pd.read_csv(eff)
        for f in ("lr", "rf"):
            d = e[e.family == f].set_index("method")
            if {"full", "cafs"} <= set(d.index):
                a, c = d.loc["full"], d.loc["cafs"]
                L.append(f"- {FAMILY_NAME[f]} end to end: full {a.total_median_us:,.1f} us vs CAFS "
                         f"{c.total_median_us:,.1f} us per URL "
                         f"({100 * (c.total_median_us / a.total_median_us - 1):+.1f}%); inference is "
                         f"{a.infer_median_us / a.total_median_us:.0%} of the full model's time.")
    L += ["", "Caveat: the remaining features still carry part of the homepage-vs-path signal (for "
          "example, bare homepages are short, so `url_length` stays informative). The ablation weakens "
          "the shortcut; it does not remove it.", ""]
    return L


def write_results_md() -> None:
    out = results_dir()
    cfg = load_config()
    L: list[str] = ["# Results", "",
                    "_Generated automatically from the CSV files in `results/` by `src/report.py`. "
                    "Do not edit by hand; rerun `make report`._", ""]
    if is_smoke():
        L += ["> **SMOKE RUN** (5,000-row sample, 2 seeds). Not for the report.", ""]
    if is_ablation():
        rule = pd.read_csv(out / "ablation_rule.csv")
        thr = float(cfg["ablation"]["stump_train_macro_f1_threshold"])
        drop = rule.loc[rule["dropped"].astype(bool)]
        L += ["> **SHORTCUT ABLATION RUN.** The main results are in the top-level `RESULTS.md`. "
              "This run removes every feature that nearly separates the classes on its own, using "
              "a rule fixed before running: a one-split stump on the feature alone reaches train "
              f"macro-F1 > {thr:.2f} on the primary seed's domain-grouped training split "
              "(validation and test data are not used by the rule). Feature costs are the main "
              f"run's. Removed ({len(drop)}): "
              + ", ".join(f"`{f}` ({v:.3f})" for f, v in
                          zip(drop["feature"], drop["stump_train_macro_f1"]))
              + f". Kept: {len(rule) - len(drop)} features; 'full' below means all kept features.",
              ""]

    L += ["## 1. Dataset", ""]
    card = out / "dataset_card.md"
    if card.exists():
        L += [ln for ln in card.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()] + [""]

    L += ["## 2. Leakage control", ""]
    lr = out / "leakage_report.md"
    if lr.exists():
        txt = lr.read_text(encoding="utf-8").split("### Top 20 domains")[0]
        L += [ln for ln in txt.splitlines()[1:]] + [""]
    rvg = _read("random_vs_grouped.csv")
    if rvg is not None:
        L += ["### Random split vs domain-grouped split (primary seed, test set)", "",
              md_table(rvg[["method", "family", "grouped_macro_f1", "random_macro_f1",
                            "inflation_macro_f1_pp", "grouped_recall", "random_recall"]]), ""]
        mean_inf = rvg["inflation_macro_f1_pp"].mean()
        L += [f"Mean macro-F1 difference (random minus grouped) across all models: "
              f"{mean_inf:+.2f} percentage points.", ""]

    rc = _read("recompute_check.csv")
    if rc is not None:
        L += ["## 3. Feature recompute check against the dataset's own columns", "",
              f"{(rc.match_rate == 1).sum()} of {len(rc)} provided attributes are reproduced exactly "
              "on a 5,000-row sample. The rest differ by convention, not by bug: the dataset counts "
              "a query parameter even for empty queries, includes the port in the TLD field, counts "
              "subdomains from raw host dots, splits tokens differently, and does not flag `.sh` as a "
              "suspicious extension. Only our own URL-computed features are used for modelling; "
              "the provided columns are never used.", "", md_table(rc), ""]

    fc = _read("feature_costs.csv")
    pc = _read("parse_cost.csv")
    if fc is not None and pc is not None:
        L += ["## 4. Feature cost model", "",
              f"Shared parse (urlsplit + offline tldextract, paid by every subset): "
              f"{pc.parse_us.iloc[0]:.2f} us median per URL. Sum of all {len(fc)} per-feature costs: "
              f"{fc.cost_us.sum():.2f} us. Timer call overhead subtracted: "
              f"{pc.call_overhead_us.iloc[0]:.3f} us.", "",
              "Five most and least expensive features:", "",
              md_table(pd.concat([fc.head(5), fc.tail(5)])[["feature", "cost_us", "cost_norm"]]), ""]

    ss = _read("summary_stats.csv")
    if ss is not None:
        n = int(ss.n_seeds.max())
        L += [f"## 5. Main comparison ({n} seeds, domain-grouped split, test set)", "",
              "Mean with 95% t-interval across seeds. Final models are tuned on validation and "
              "evaluated once on each seed's untouched test set. `random` = mean over random "
              "subsets of the selected size.", ""]
        piv = []
        for (m, fam), g in ss.groupby(["method", "family"], sort=False):
            g = g.set_index("metric")
            r = {"method": m, "family": fam}
            for k in ("macro_f1", "recall", "fpr", "precision"):
                r[k] = f"{g.loc[k, 'mean']:.4f} [{g.loc[k, 'ci95_low']:.4f}, {g.loc[k, 'ci95_high']:.4f}]"
            r["n_features"] = f"{g.loc['n_features', 'mean']:.1f} ± {g.loc['n_features', 'std']:.1f}"
            r["cost"] = f"{g.loc['cost', 'mean']:.3f} ± {g.loc['cost', 'std']:.3f}"
            piv.append(r)
        L += [md_table(pd.DataFrame(piv)), ""]

    sc, us, ps = _read("shortcut_check.csv"), _read("url_shape_by_class.csv"), _read("path_subset_eval.csv")
    if sc is not None and us is not None:
        top = sc.iloc[0]
        L += ["## 5b. Shortcut check: why the scores are so high", "",
              "The scores above are very high, so we checked for leakage. No dataset column is used, "
              "only features recomputed from the URL text. The high scores instead come from how the "
              "dataset was collected: the two classes differ sharply in URL shape.", "",
              md_table(us, 3), "",
              f"A single one-split decision stump on **{top.feature}** alone, fit on train, scores "
              f"test macro-F1 = {top.stump_test_macro_f1:.4f} on the domain-grouped split. Top single "
              "features:", "", md_table(sc.head(8)[["feature", "stump_test_macro_f1", "stump_threshold",
                                                    "test_recall", "test_fpr"]]), ""]
        if ps is not None and len(ps):
            r = ps.iloc[0]
            L += [f"Final models on the primary-seed test URLs that have a non-trivial path "
                  f"(path length > 1): {int(r.n_urls)} URLs, of which only {int(r.n_legitimate)} are "
                  "legitimate, so these estimates are uncertain. This removes the homepage-vs-path cue:", "",
                  md_table(ps[["method", "family", "n_urls", "n_legitimate", "macro_f1", "recall", "fpr"]]), "",
                  "Consequence: on this dataset every reasonable selector reaches the accuracy target with "
                  "very few features, so differences between selectors are small. Results should not be "
                  "read as performance on real-world traffic, where legitimate URLs often have paths. "
                  "Section 13 repeats the comparison without the near-separating features.", ""]

    pt = _read("paired_tests.csv")
    if pt is not None:
        L += ["## 6. Paired significance tests (CAFS vs each method, across seeds)", "",
              f"Wilcoxon signed-rank, two-sided, n = {int(pt.n.max())} seeds. Effect size: matched-pairs "
              f"rank-biserial correlation (positive = CAFS larger). With {int(pt.n.max())} seeds the test "
              f"has limited power: the smallest attainable two-sided p-value is "
              f"{2 / 2 ** int(pt.n.max()):.4f}. No correction for multiple comparisons is applied. "
              "Rate CIs in section 5 are clipped to [0, 1].", "",
              md_table(pt[["family", "cafs_vs", "metric", "cafs_mean", "baseline_mean", "median_diff",
                           "p_value", "rank_biserial"]]), ""]
        L += ["Reading (alpha = 0.05):", ""] + _reading(pt) + [""]
    mc = _read("mcnemar.csv")
    if mc is not None:
        L += ["McNemar's test on per-URL correctness, primary seed (b = CAFS right / other wrong, "
              "c = the reverse):", "", md_table(mc), ""]

    oc = _read("objective_check.csv")
    if oc is not None:
        L += ["## 7. Original objective: at least 40% fewer features within 2 pp of full-feature LR", "",
              md_table(oc), "",
              "`smallest_k_within_2pp_on_test_curve` scans the proxy-model test curve (reporting "
              "check). `selected_*` columns use the validation-selected final model, which is the "
              "leakage-safe reading.", ""]
        sel_ok = oc[(oc.method != "full") & oc.selected_meets_40pct_within_2pp]
        if len(sel_ok):
            L.append("**Outcome: met.** Validation-selected models meeting the objective on test: "
                     + ", ".join(f"{m}/{f}" for m, f in zip(sel_ok.method, sel_ok.family)) + ".")
        else:
            L.append("**Outcome: not met** by any validation-selected model on the primary seed.")
        L.append("")
    if (out / "pareto_cost_vs_f1.png").exists():
        L += ["## 8. Accuracy vs cost", "", "![Pareto](pareto_cost_vs_f1.png)", ""]

    eff = _read("efficiency.csv")
    if eff is not None:
        L += ["## 9. End-to-end efficiency (single URL, single thread)", "",
              "Times are medians per URL in microseconds (mean ± std of the per-repeat medians). "
              "Extraction includes the shared parse. Hardware: see `environment.md`.", "",
              md_table(eff[["method", "family", "n_features", "extract_median_us", "extract_p95_us",
                            "infer_median_us", "infer_p95_us", "total_median_us", "total_median_std_us",
                            "model_size_kb", "model_mem_kb", "rss_delta_kb", "tracemalloc_peak_kb",
                            "train_time_s"]], 2), ""]
        for fam in ("lr", "rf"):
            d = eff[eff.family == fam].set_index("method")
            if "full" in d.index and "cafs" in d.index:
                f, c = d.loc["full"], d.loc["cafs"]
                share = f.infer_median_us / f.total_median_us
                L.append(f"- {FAMILY_NAME[fam]}: full {f.total_median_us:,.1f} us vs CAFS "
                         f"{c.total_median_us:,.1f} us per URL ({100 * (c.total_median_us / f.total_median_us - 1):+.1f}%); "
                         f"inference is {share:.0%} of the full model's end-to-end time.")
        L += ["", "![Efficiency](efficiency.png)", ""]

    tt = _read("threshold_table.csv")
    if tt is not None:
        L += ["## 10. Threshold analysis (primary seed)", "",
              "Recall at fixed FPR is read off the test ROC curve. The FPR-1% threshold is chosen "
              "on validation and then applied to test.", "", md_table(tt), "",
              "![Thresholds](threshold_curves.png)", ""]
    rb = _read("robustness.csv")
    if rb is not None:
        L += ["## 11. Basic robustness probe (not an adversarial evaluation)", "",
              "Label-preserving edits on the primary-seed test URLs: add `www.`, uppercase scheme and "
              "host, append `utm_source=newsletter`.", "",
              md_table(rb[["model", "perturbation", "n_urls_changed", "macro_f1_orig", "macro_f1_pert",
                           "delta_macro_f1", "delta_recall", "fpr_orig", "fpr_pert"]]), ""]
    bs = _read("bootstrap_ci.csv")
    if bs is not None:
        L += ["## 12. Bootstrap 95% CIs on the primary-seed test set", "",
              f"{cfg['evaluation']['bootstrap_resamples']} resamples.", "",
              md_table(bs), ""]

    if mode_subdir() is None:
        L += _ablation_section(out / "ablation")

    L += ["## Limitations", "",
          "- **Dataset labels and bias.** Labels come from the dataset authors' sources and may be stale or "
          "biased. Legitimate URLs are almost all bare homepages (`https://www.<site>`) while phishing URLs "
          "almost always carry a path (section 5b), so path length alone nearly separates the classes. "
          "Scores therefore reflect how the dataset was collected more than phishing itself, and will "
          "not transfer to real traffic. The robustness probe and the path-subset table show how much "
          "models lean on such cues.",
          "- **Split protocol.** Domain-grouped scores are expected to be at or below random-split scores; "
          "the random-vs-grouped table quantifies the gap measured here. Grouping by registered domain "
          "still lets related domains of one campaign fall on both sides.",
          "- **No temporal test.** The dataset has no timestamps, so performance on future URLs is not measured.",
          "- **Costs are microseconds and machine-dependent.** Per-feature costs are tiny, so their ranking "
          "and the CAFS outcome depend on the measuring machine, Python version and timer resolution.",
          "- **Search proxies.** Selection searches use a proxy model on a training subsample; the curves in "
          "the Pareto plot are proxy-model scores, while the main table uses tuned full-size models.",
          "- **Prototype app.** The Streamlit app is a prototype. Predictions are estimates, not a guarantee "
          "that a website is safe or unsafe. URL-only features can be evaded by attackers.",
          ""]
    main = mode_subdir() is None
    target = (ROOT / "RESULTS.md") if main else (out / "RESULTS.md")
    target.write_text("\n".join(L).replace("](", "](results/" if main else "](")
                      .replace("](results/http", "](http"), encoding="utf-8")
    log.info("Wrote %s", target)

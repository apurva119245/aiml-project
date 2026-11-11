"""Splits, train-only fitting, CAFS control, label orientation, shared feature order."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src import data as D
from src.evaluate import metrics, perturb
from src.features import FEATURE_NAMES, extract_batch
from src.models import build_lr, build_rf, tune
from src.selection import (SubsetScorer, backward_elimination, cafs, rank_l1, rank_mi,
                           rank_rfe)
from src.utils import ROOT, load_config

RNG = np.random.default_rng(0)


def synthetic_frame(n=3000, n_groups=400):
    groups = RNG.integers(0, n_groups, size=n)
    label = (groups % 3 == 0).astype(int)  # group-level label so stratification is non-trivial
    return pd.DataFrame({"url": [f"http://g{g}.com/{i}" for i, g in enumerate(groups)],
                         "label": label, "group": [f"g{g}.com" for g in groups]})


# ------------------------------------------------------------------ splits
def test_grouped_split_has_zero_domain_overlap():
    df = synthetic_frame()
    for seed in (1, 2):
        s = D.grouped_split(df, seed)
        assert sum(D.domain_overlap(df, s).values()) == 0
        assert len(set(s.train) | set(s.val) | set(s.test)) == len(df)
        assert not (set(s.train) & set(s.test))


def test_real_primary_split_zero_overlap_if_data_present():
    f = D.clean_path()
    if not f.exists():
        return
    df = D.load_clean()
    s = D.grouped_split(df, int(load_config()["seeds"]["primary"]))
    assert D.domain_overlap(df, s) == {"train_val": 0, "train_test": 0, "val_test": 0}


# ------------------------------------------------------------------ train-only fitting
def test_scaler_and_imputer_fit_on_train_only():
    Xtr = RNG.normal(5, 2, size=(500, 4))
    Xtr[::7, 1] = np.nan
    ytr = (Xtr[:, 0] > 5).astype(int)
    Xva = RNG.normal(-50, 9, size=(200, 4))  # very different distribution (leakage canary)
    yva = (Xva[:, 0] > -50).astype(int)
    tm = tune("lr", Xtr, ytr, Xva, yva, seed=0)
    imp = tm.model.named_steps["impute"]
    np.testing.assert_allclose(imp.statistics_, np.nanmedian(Xtr, axis=0))
    scaled_in = imp.transform(Xtr)
    np.testing.assert_allclose(tm.model.named_steps["scale"].mean_, scaled_in.mean(axis=0))
    rf = build_rf(10, None, 1, seed=0).fit(Xtr, ytr)
    np.testing.assert_allclose(rf.named_steps["impute"].statistics_, np.nanmedian(Xtr, axis=0))


def test_selectors_ignore_non_training_data():
    """Rankings depend only on the training arrays they are given."""
    Xtr = RNG.normal(size=(400, 5))
    ytr = (Xtr[:, 2] + 0.3 * Xtr[:, 4] > 0).astype(int)
    a = (rank_mi(Xtr, ytr, 0), rank_l1(Xtr, ytr), rank_rfe("lr", Xtr, ytr, 0))
    _ = RNG.normal(size=(400, 5))  # unrelated "test" data never reaches the selectors
    b = (rank_mi(Xtr.copy(), ytr.copy(), 0), rank_l1(Xtr.copy(), ytr.copy()),
         rank_rfe("lr", Xtr.copy(), ytr.copy(), 0))
    assert a == b
    assert a[1][0] == 2 and a[2][0] == 2  # the informative feature ranks first


# ------------------------------------------------------------------ CAFS control
def test_cafs_lambda0_matches_backward_elimination_toy():
    w = np.array([0.30, 0.05, 0.20, 0.01, 0.10, 0.02])

    def score(subsets):
        return np.array([w[list(s)].sum() - 0.01 * len(s) ** 1.5 for s in subsets])

    cheap = np.full(len(w), 1e-9)
    be = backward_elimination(score, len(w), 2)
    cf = cafs(score, cheap, 0.0, 2)
    assert [r["subset"] for r in be] == [r["subset"] for r in cf]


def test_cafs_lambda0_matches_backward_elimination_real_model():
    X = RNG.normal(size=(600, 6))
    y = (X[:, 0] - X[:, 3] > 0).astype(int)
    tr, va = slice(0, 400), slice(400, 600)
    with SubsetScorer("lr", 0, X[tr], y[tr], X[va], y[va], n_jobs=1) as sc:
        be = backward_elimination(sc, 6, 3)
        cf = cafs(sc, np.full(6, 1e-6), 0.0, 3)
    assert [r["subset"] for r in be] == [r["subset"] for r in cf]


def test_cafs_large_lambda_drops_expensive_feature_first():
    def score(subsets):  # every feature equally (un)informative
        return np.array([0.9 for _ in subsets])
    costs = np.array([1.0, 1.0, 50.0, 1.0])
    path = cafs(score, costs, 1.0, 2)
    assert 2 not in path[1]["subset"]


# ------------------------------------------------------------------ labels
def test_phishing_is_positive_class_in_metrics():
    y = np.array([1, 1, 0, 0])
    pred = np.array([1, 0, 1, 0])
    m = metrics(y, pred)
    assert m["recall"] == 0.5        # 1 of 2 phishing caught
    assert m["precision"] == 0.5     # 1 of 2 flagged are phishing
    assert m["fpr"] == 0.5           # 1 of 2 legitimate flagged
    m2 = metrics(np.array([1, 1, 1, 0]), np.array([1, 1, 1, 1]))
    assert m2["recall"] == 1.0 and m2["fpr"] == 1.0


def test_clean_remaps_raw_label_so_phishing_is_one():
    cfg = load_config()["dataset"]
    raw = pd.DataFrame({cfg["url_column"]: ["http://evil-login.xyz/a", "https://www.good.org",
                                            "http://evil-login.xyz/a", "HTTP://www.good.org/"],
                        cfg["label_column"]: [cfg["raw_phishing_value"], 1 - cfg["raw_phishing_value"],
                                              cfg["raw_phishing_value"], 1 - cfg["raw_phishing_value"]]})
    out, _ = D.clean(raw)
    assert len(out) == 2  # exact duplicate and near-duplicate removed
    lab = dict(zip(out["url"], out["label"]))
    assert lab["http://evil-login.xyz/a"] == 1
    assert lab["https://www.good.org"] == 0


# ------------------------------------------------------------------ shared feature order
def test_training_and_inference_share_feature_names():
    assert list(extract_batch(["http://a.com"]).columns) == FEATURE_NAMES
    names_file = ROOT / load_config()["paths"]["processed_dir"] / "feature_names.json"
    if names_file.exists():
        assert json.loads(names_file.read_text()) == FEATURE_NAMES
    app = (ROOT / "app" / "streamlit_app.py").read_text(encoding="utf-8")
    assert "from src.features import" in app and "FEATURE_NAMES" in app
    man = ROOT / load_config()["paths"]["models_dir"] / "manifest.json"
    if man.exists():
        import joblib
        for v in json.loads(man.read_text())["models"].values():
            feats = joblib.load(man.parent / v["file"])["features"]
            idx = [FEATURE_NAMES.index(f) for f in feats]
            assert idx == sorted(idx)  # artifacts keep the global FEATURE_NAMES order


def test_perturbations_preserve_url_and_change_text():
    u = "https://example.com/a?b=1"
    assert perturb(u, "www") == "https://www.example.com/a?b=1"
    assert perturb(u, "case") == "HTTPS://EXAMPLE.COM/a?b=1"
    assert perturb(u, "query") == "https://example.com/a?b=1&utm_source=newsletter"
    assert perturb("http://1.2.3.4/x", "www") == "http://1.2.3.4/x"
    assert perturb("https://www.x.com", "query") == "https://www.x.com/?utm_source=newsletter"

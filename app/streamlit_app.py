"""Streamlit prototype: URL-only phishing prediction with lexical cues.

Run: streamlit run app/streamlit_app.py
The URL is never opened or fetched; only its text is analysed.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.explain import cue_sentence, top_cues  # noqa: E402
from src.features import FEATURE_NAMES, FEATURES, parse_url  # noqa: E402
from src.utils import models_dir, results_dir, use_project_temp  # noqa: E402

use_project_temp()

NOTICE = ("This is a prototype. Predictions are estimates, not a guarantee that a website "
          "is safe or unsafe.")
MODELS_DIR = models_dir()
RESULTS_DIR = results_dir()
LABELS = {"full_lr": "Full-feature Logistic Regression", "full_rf": "Full-feature Random Forest",
          "cafs_lr": "CAFS-selected Logistic Regression", "cafs_rf": "CAFS-selected Random Forest"}
METHOD_NAMES = {"mi": "mutual information", "rfe": "RFE", "perm": "permutation importance",
                "l1": "L1-LR"}


@st.cache_resource
def load_models() -> tuple[dict[str, dict], dict[str, str]]:
    """Load the app's five models once (offline, from models/)."""
    man_f = MODELS_DIR / "manifest.json"
    if not man_f.exists():
        return {}, {}
    man = json.loads(man_f.read_text())
    keys = [k for k in ("full_lr", "full_rf", "cafs_lr", "cafs_rf") if k in man["models"]]
    best = man.get("best_baseline")
    if best:
        keys.append(best)
    arts, names = {}, {}
    for k in keys:
        art = joblib.load(MODELS_DIR / man["models"][k]["file"])
        if hasattr(art["model"][-1], "n_jobs"):
            art["model"][-1].n_jobs = 1
        arts[k] = art
        names[k] = LABELS.get(k) or (f"Best baseline-selected: {METHOD_NAMES[art['method']]} "
                                     f"{'Logistic Regression' if art['family'] == 'lr' else 'Random Forest'}")
    return arts, names


def validate(url: str) -> str | None:
    """Return an error message for unusable input, else None. Never fetches."""
    u = url.strip()
    if not u:
        return "Please enter a URL."
    if len(u) > 8000:
        return "That input is too long to be a URL (over 8,000 characters)."
    if any(ch.isspace() for ch in u):
        return "A URL cannot contain spaces or line breaks."
    p = parse_url(u)
    if not p.host or ("." not in p.host and ":" not in p.host and p.host != "localhost"):
        return "This does not look like a URL with a host name (for example example.com/path)."
    return None


def predict(art: dict, url: str) -> dict:
    """Extract the model's features from the URL text and score it, with timings."""
    fns = [FEATURES[n] for n in art["features"]]
    t0 = time.perf_counter_ns()
    p = parse_url(url.strip())
    x = np.array([[fn(p) for fn in fns]])
    t1 = time.perf_counter_ns()
    proba = float(art["model"].predict_proba(x)[0, 1])
    t2 = time.perf_counter_ns()
    return {"x": x[0], "proba": proba, "extract_us": (t1 - t0) / 1000, "infer_us": (t2 - t1) / 1000}


def predict_tab(arts: dict, names: dict) -> None:
    url = st.text_input("URL to analyse (text only; it is never opened)",
                        placeholder="https://example.com/login")
    c1, c2 = st.columns([2, 1])
    key = c1.selectbox("Model", list(arts), format_func=lambda k: names[k])
    thr = c2.slider("Decision threshold", 0.05, 0.95, 0.5, 0.01,
                    help="Lowering the threshold raises phishing recall and also false positives.")
    st.caption("Lowering the threshold catches more phishing but flags more legitimate URLs.")
    if not st.button("Analyse", type="primary"):
        return
    err = validate(url)
    if err:
        st.warning(err)
        return
    art = arts[key]
    r = predict(art, url)
    is_phish = r["proba"] >= thr
    m1, m2, m3 = st.columns(3)
    m1.metric("Prediction", "Phishing" if is_phish else "Legitimate")
    m2.metric("Phishing probability", f"{r['proba']:.3f}")
    m3.metric("Features used", f"{len(art['features'])} of {len(FEATURE_NAMES)}")
    (st.error if is_phish else st.success)(
        f"{'Phishing' if is_phish else 'Legitimate'} at threshold {thr:.2f}.")
    t1, t2, t3 = st.columns(3)
    t1.metric("Feature extraction", f"{r['extract_us']:,.0f} us")
    t2.metric("Model inference", f"{r['infer_us']:,.0f} us")
    t3.metric("Total", f"{r['extract_us'] + r['infer_us']:,.0f} us")
    st.caption("Timings are for this single request, including Python overhead; see the "
               "Results tab for the controlled benchmark.")

    cues = top_cues(art, r["x"], k=min(5, len(art["features"])))
    how = ("scaled value x coefficient (log-odds)" if art["family"] == "lr"
           else "change in phishing probability when the feature is set to its training median")
    st.subheader("Key lexical cues")
    st.caption(f"Top features that pushed this prediction; measured as {how}.")
    shown = cues[cues["contribution"].abs() > 1e-6]
    if shown.empty:
        st.write("No single feature changes the result on its own when replaced by its training "
                 "median: the decision rests on several overlapping cues.")
    for _, row in shown.iterrows():
        st.write(f"- {cue_sentence(row)} ({row['contribution']:+.3f})")
    with st.expander("All extracted features"):
        st.dataframe(pd.DataFrame({"feature": art["features"], "value": r["x"]}),
                     hide_index=True, width="stretch")


def results_tab() -> None:
    st.write("Generated by the pipeline from files in `results/`.")
    png = RESULTS_DIR / "pareto_cost_vs_f1.png"
    if png.exists():
        st.image(str(png), caption="Test macro-F1 vs normalized extraction cost")
    for title, f in (("Selection comparison", "selection_comparison.csv"),
                     ("Efficiency", "efficiency.csv")):
        p = RESULTS_DIR / f
        if p.exists():
            st.subheader(title)
            df = pd.read_csv(p)
            if f == "selection_comparison.csv":
                only = st.checkbox("Selected subsets only", value=True)
                if only:
                    df = df[df["is_selected"]]
            st.dataframe(df, hide_index=True, width="stretch")
    eff = RESULTS_DIR / "efficiency.png"
    if eff.exists():
        st.image(str(eff), caption="End-to-end time per URL")


def main() -> None:
    st.set_page_config(page_title="URL Phishing Check (prototype)", layout="wide")
    st.title("URL-only phishing check")
    st.info(NOTICE)
    arts, names = load_models()
    tab1, tab2 = st.tabs(["Check a URL", "Results"])
    with tab1:
        if arts:
            predict_tab(arts, names)
        else:
            st.error("No trained models found in models/. Run `make select` first.")
    with tab2:
        results_tab()


if __name__ == "__main__":
    main()

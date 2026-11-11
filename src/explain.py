"""Local feature cues for a single prediction.

- Logistic Regression: contribution_j = scaled value_j * coefficient_j
  (log-odds push toward phishing).
- Random Forest: occlusion. Replace feature j with its training median and
  measure the phishing-probability change: contribution_j = p(x) - p(x_j=median).

Positive contributions push toward phishing, negative toward legitimate.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .features import FEATURE_DESCRIPTIONS


def contributions(artifact: dict[str, Any], x: np.ndarray) -> pd.DataFrame:
    """Per-feature contributions for one feature row `x` (in artifact feature order)."""
    model = artifact["model"]
    names = artifact["features"]
    x = np.asarray(x, dtype=float).reshape(1, -1)
    if artifact["family"] == "lr":
        xs = model.named_steps["scale"].transform(model.named_steps["impute"].transform(x))
        contrib = xs.ravel() * model.named_steps["clf"].coef_.ravel()
        unit = "log-odds"
    else:
        med = np.asarray(artifact["train_medians"], dtype=float)
        base = model.predict_proba(x)[0, 1]
        occl = np.repeat(x, len(names), axis=0)
        occl[np.arange(len(names)), np.arange(len(names))] = med
        contrib = base - model.predict_proba(occl)[:, 1]
        unit = "probability"
    df = pd.DataFrame({
        "feature": names,
        "description": [FEATURE_DESCRIPTIONS[n] for n in names],
        "value": x.ravel(),
        "contribution": contrib,
    })
    df["direction"] = np.where(df["contribution"] >= 0, "toward phishing", "toward legitimate")
    df.attrs["unit"] = unit
    return df


def top_cues(artifact: dict[str, Any], x: np.ndarray, k: int = 5) -> pd.DataFrame:
    """The k features with the largest absolute push on this prediction."""
    df = contributions(artifact, x)
    out = df.reindex(df["contribution"].abs().sort_values(ascending=False).index).head(k)
    out.attrs["unit"] = df.attrs["unit"]
    return out.reset_index(drop=True)


def cue_sentence(row: pd.Series) -> str:
    """Plain-words rendering of one cue row."""
    v = row["value"]
    val = f"{int(v)}" if float(v).is_integer() else f"{v:.3f}"
    return f"{row['description']} = {val} -> pushes {row['direction']}"

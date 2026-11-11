"""Shared helpers: config loading, project paths and logging setup.

Smoke mode (environment variable PHISH_SMOKE=1) applies `smoke.overrides`
from config.yaml and writes every artifact under a `smoke/` subfolder so a
smoke run never overwrites the real results.
"""
from __future__ import annotations

import copy
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


def is_smoke() -> bool:
    return os.environ.get("PHISH_SMOKE") == "1"


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


@lru_cache(maxsize=None)
def _load(cfg_path: str, smoke: bool) -> dict[str, Any]:
    with open(cfg_path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    if smoke:
        cfg = _merge(cfg, cfg.get("smoke", {}).get("overrides", {}))
    return cfg


def load_config(path: str | None = None) -> dict[str, Any]:
    """Load config.yaml from the project root (or a given path)."""
    return _load(str(Path(path) if path else ROOT / "config.yaml"), is_smoke())


def path(key: str) -> Path:
    """Absolute project path for a key under `paths` (dirs are created)."""
    p = ROOT / load_config()["paths"][key]
    if key.endswith("_dir"):
        if is_smoke() and key != "raw_dir":
            p = p / "smoke"
        p.mkdir(parents=True, exist_ok=True)
    return p


def results_dir() -> Path:
    return path("results_dir")


def models_dir() -> Path:
    return path("models_dir")


def processed_dir() -> Path:
    return path("processed_dir")


def use_project_temp() -> Path:
    """Send temp files, joblib memmaps and matplotlib's cache to the project's tmp_dir.

    Keeps every write inside the project folder (nothing in the system temp or
    home directory). Call before importing matplotlib or starting worker pools;
    child processes inherit these variables.
    """
    tmp = ROOT / load_config()["paths"]["tmp_dir"]
    for sub in ("", "joblib", "matplotlib"):
        (tmp / sub).mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = os.environ["TMP"] = os.environ["TMPDIR"] = str(tmp)
    os.environ["JOBLIB_TEMP_FOLDER"] = str(tmp / "joblib")
    os.environ["MPLCONFIGDIR"] = str(tmp / "matplotlib")
    import tempfile
    tempfile.tempdir = str(tmp)
    return tmp


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging once, to stdout."""
    if logging.getLogger().handlers:
        return
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

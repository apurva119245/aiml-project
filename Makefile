# Pipeline targets. On Windows use `mingw32-make <target>` or run
# `python -m src.run_all <stage>` directly.
# Defaults to the project virtual environment (.venv) created by `make venv`.
ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python.exe
else
PYTHON ?= .venv/bin/python
endif
RUN = $(PYTHON) -m src.run_all

venv:
	python -m venv .venv
	PIP_CACHE_DIR=data/tmp/pip $(PYTHON) -m pip install -r requirements.txt

.PHONY: venv all data features cost baseline select evaluate bench report app test smoke ablation

all:
	$(RUN) all

data:
	$(RUN) data

# Feature matrix + recompute check, then per-feature cost benchmark and full-feature baselines
features:
	$(RUN) features
	$(RUN) cost
	$(RUN) baseline

cost:
	$(RUN) cost

baseline:
	$(RUN) baseline

select:
	$(RUN) select

evaluate:
	$(RUN) evaluate
	$(RUN) report

bench:
	$(RUN) bench
	$(RUN) report

report:
	$(RUN) report

app:
	$(PYTHON) -m streamlit run app/streamlit_app.py --server.headless true

test:
	$(PYTHON) -m pytest -q

# 5,000-row sample, 2 seeds; outputs under results/smoke, models/smoke, data/processed/smoke
smoke:
	PHISH_SMOKE=1 $(RUN) all

# Shortcut ablation (drops near-separating features by a fixed rule); outputs under */ablation.
# Then `make report` adds section 13 to RESULTS.md.
ablation:
	PHISH_ABLATION=1 $(RUN) all

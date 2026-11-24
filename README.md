# Cost-Aware Feature Selection for Lightweight URL-Only Phishing Detection

AIML Mini Project, Department of CSE, Ramaiah Institute of Technology.

The system classifies a URL as phishing or legitimate **from its text only**. It never opens,
fetches or resolves a URL. The project tests one hypothesis: a feature selector that trades
validation macro-F1 against *measured* feature-extraction cost (**CAFS**) finds cheaper
detectors than selectors that ignore cost, at equal accuracy. It is tested, not assumed. All
results in [`RESULTS.md`](RESULTS.md) are generated from the files in `results/`.

> **Read this before quoting any number.** On LegitPhish, legitimate URLs are almost all bare
> homepages (`https://www.<site>`) and phishing URLs almost always have a path. Path length
> alone nearly separates the classes (see `RESULTS.md`, section 5b). Scores are therefore very
> high and do not reflect real-world traffic.

## Setup

Python 3.10 or newer, CPU only. Everything (virtual environment, caches, temp files) stays inside
this folder.

```bash
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install -r requirements.txt
# Linux / macOS
.venv/bin/python -m pip install -r requirements.txt
```

### Dataset

Download **LegitPhish** (version 2) from Mendeley Data,
<https://data.mendeley.com/datasets/hx4m73v2sf/2>. Put the CSV (`url_features_extracted1.csv`) in
`data/raw/`. The pipeline stops with a message if the file is missing. The SHA-256 of the file used
here is recorded in `results/dataset_card.md`.

In the raw file `ClassLabel = 0` means phishing. The pipeline remaps so that **phishing = 1**
everywhere and logs the remap (`config.yaml`, `dataset.raw_phishing_value`).

## Run

The Makefile uses `.venv` automatically. On Windows use `mingw32-make` (bundled with MinGW), or call
the stages directly with `.venv\Scripts\python -m src.run_all <stage>`.

| Command | What it does |
|---|---|
| `make smoke` | 5,000-row sample, 2 seeds, all stages; outputs under `*/smoke/` (run this first) |
| `make data` | load, clean, dedupe, group by domain, dataset card, leakage report |
| `make features` | feature matrix + recompute check, per-feature cost benchmark, full-feature baselines |
| `make select` | CAFS and all baselines on the primary seed, Pareto plot, objective check, saves models |
| `make evaluate` | 10 seeds, CIs, paired tests, thresholds, robustness, random-vs-grouped split |
| `make bench` | end-to-end efficiency benchmark (single thread) |
| `make report` | redraws all figures and regenerates `RESULTS.md` from the CSVs |
| `make all` | everything above in order |
| `make ablation` | reruns everything without the shortcut features (fixed rule in `config.yaml`, outputs under `*/ablation/`); then `make report` adds section 13 |
| `make test` | `pytest` suite |
| `make app` | Streamlit app at <http://localhost:8501> |

Per-seed runs are cached in `data/processed/runs/`, so an interrupted `make evaluate` resumes where
it stopped. Add `--force` (for example `python -m src.run_all evaluate --force`) to recompute.

A full run takes a few hours on a laptop CPU. Most of the time goes into the Random Forest CAFS
search over 7 lambdas for each of 10 seeds.

## Viva preparation

One guide per team member, matched to the proposal's responsibilities, is in
[`docs/viva/`](docs/viva/README.md).

## What is where

```
config.yaml          every seed, ratio, grid and path
src/data.py          cleaning, near-duplicate removal, domain-grouped and random splits
src/features.py      45 URL features, one pure function each; FEATURE_NAMES (shared order)
src/cost.py          per-feature cost benchmark -> results/feature_costs.csv
src/selection.py     CAFS (cost-aware backward elimination) + MI, RFE, permutation, L1, random
src/models.py        LR and RF builders, validation tuning
src/evaluate.py      metrics (phishing = 1), bootstrap, Wilcoxon, McNemar, thresholds, perturbations
src/benchmark.py     extraction / inference latency, memory, model size
src/explain.py       per-prediction cues for the app
src/report.py        figures and RESULTS.md
src/run_all.py       orchestration of all stages
app/streamlit_app.py the prototype interface
tests/               pytest suite
```

## Method in brief

- **Leakage control.** Exact duplicates and near-duplicates (same URL after lowercasing and
  stripping scheme, `www.`, fragment and trailing slash) are removed. The split is 70/15/15,
  stratified by label and grouped by registered domain (`tldextract`, offline snapshot). Zero shared
  domains between train, validation and test is asserted on every split. A random split is also run
  for comparison. The dataset has no timestamps, so there is no temporal test.
- **Fitting rules.** Imputers, scalers and selectors are fit on train only. Validation chooses the
  feature count, lambda and model settings. The test set is used once per seed.
- **Cost model.** `c_j` is the median microseconds to compute feature `j` on a pre-parsed URL,
  timed in chunks of 50 over 5,000 training URLs with the call overhead subtracted. The shared parse
  (urlsplit + tldextract) is paid by every subset and is reported separately. The tldextract lookup
  is part of the shared parse because several host features use it.
- **CAFS.** Backward elimination maximizing `J(S) = macroF1_val(S) - lambda * C(S)`, with `C(full) = 1`.
  It is run for lambda in {0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5}; lambda 0 is plain backward
  elimination. The final subset is the cheapest recorded subset within 2 pp of the full-feature
  validation macro-F1.
- **Baselines.** Same split, families and rule (smallest k within 2 pp): mutual information, RFE,
  permutation importance, L1-LR, and random subsets (20 draws per k).
- **Shortcut ablation.** Because a few URL-shape features nearly separate the classes, the whole
  comparison is repeated without them. Features are removed by a rule fixed before the run: a
  one-split stump on the feature alone reaches train macro-F1 above 0.95 (training split only). See
  `RESULTS.md`, section 13.
- **Search proxies.** Searches score subsets with a proxy model (LR with C=1; RF with 100 trees and
  half-size bootstrap) on a 20,000-row stratified training subsample. Selected subsets are then
  re-tuned and refit at full size. Pareto-curve points are proxy scores; the main tables use the
  tuned models.

## The app

`make app`, then enter a URL. It shows:
- the label and phishing probability, with a threshold slider (lowering the threshold raises recall
  and false positives);
- the number of features used;
- the top lexical cues: coefficient times scaled value for LR, or median occlusion for RF;
- the timings for that request.

The second tab shows the Pareto plot and the comparison and efficiency tables. The app works offline
and loads models once.

Example of the output layout (**illustrative values, not measured results**):

```
Prediction: Phishing     Phishing probability: 0.XXX     Features used: N of 45
Key lexical cues
- suspicious keywords (login, verify, ...) = K -> pushes toward phishing (+X.XXX)
- uses HTTPS = 0 -> pushes toward phishing (+X.XXX)
```

Because of the dataset bias above, the models often flag legitimate URLs that have a path. In a check
of five legitimate pages (a Wikipedia article, a GitHub repository, a BBC News section, a Python docs
page and an Amazon cart page), both CAFS models gave every one a phishing probability of 0.94 or
more. The full-feature models were less extreme but still flagged some at threshold 0.5 (LR 2 of 5,
RF 3 of 5). The app opens with the full-feature LR model selected. This is a property of the
training data, not a judgement about the sites.

## Responsible use

This is a prototype for coursework. **Predictions are estimates, not a guarantee that a website is
safe or unsafe.** Do not use it to block, allow or report real websites. URL-only features can be
evaded by attackers, and the training labels may be stale or biased. The pipeline and the app never
visit the URLs they analyse. If you test suspicious links, paste their text; do not open them.

## Dataset attribution

LegitPhish is licensed CC BY 4.0. Please cite:

R. S. Potpelwar, U. V. Kulkarni and J. M. Waghmare, "LegitPhish: A large-scale annotated dataset for
URL-based phishing detection," *Data in Brief*, vol. 63, 111972, 2025.
DOI: [10.1016/j.dib.2025.111972](https://doi.org/10.1016/j.dib.2025.111972).
Data: <https://data.mendeley.com/datasets/hx4m73v2sf/2>.

## References

1. R. S. Potpelwar, U. V. Kulkarni and J. M. Waghmare, "LegitPhish: A large-scale annotated dataset
   for URL-based phishing detection," Data in Brief, vol. 63, 111972, 2025. DOI: 10.1016/j.dib.2025.111972.
2. Y. A. Kustiawan and K. I. Ghauth, "Feature Engineering for Phishing Website Detection Using Machine
   Learning: A Systematic Review," IEEE Access, vol. 13, pp. 192080-192104, 2025.
   DOI: 10.1109/ACCESS.2025.3630334.
3. "Lightweight and Explainable Phishing URL Detection Using Feature Selection and XGBoost," 2025
   International Conference on Intelligent & Innovative Practices in Engineering & Management.
   DOI: 10.1109/IIPEM65914.2025.11548404.

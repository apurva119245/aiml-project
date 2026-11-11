# Cost-Aware Lightweight Phishing URL Detection: Project Specification

This file is the single source of truth for the build. Read all of it before writing code. Build exactly what it describes. Where it says "measure", report whatever the measurement shows, including negative results.

## 0. Context

- Course: AIML Mini Project, Department of CSE, Ramaiah Institute of Technology.
- Original title: Evaluating Lightweight Phishing URL Detection Through Feature Selection.
- Revised title: Cost-Aware Feature Selection for Lightweight URL-Only Phishing Detection.
- The faculty accepted the proposal with major revisions. This spec merges the original proposal with the five required modifications.
- Hardware: ordinary CPU laptop. No GPU. Python 3.
- Hard rules: never open or fetch a live URL. All features come from URL text only. Phishing is the positive class (label 1). Report only measured results. Never assume an improvement in advance.

## 1. What must be delivered

1. A reproducible Python pipeline that runs end to end from one command.
2. A new cost-aware feature selection method (the novelty), with fair comparison against established baselines.
3. A leakage-safe evaluation, repeated over many seeds, with uncertainty estimates and threshold analysis.
4. An end-to-end efficiency benchmark (extraction time, inference latency, memory, model size).
5. A Streamlit app that takes a URL and returns a prediction with key lexical cues.
6. Auto-generated result tables and figures, plus a `RESULTS.md` the students can paste into their report.
7. A `README.md` with setup, run commands, and the attribution and responsible-use notes.

## 2. Mapping: faculty comments to implementation

| Faculty comment | What to build | Output artifact |
|---|---|---|
| 1. Strengthen novelty | Cost-aware feature selection (CAFS), section 6 | `results/pareto_cost_vs_f1.png`, `results/selection_comparison.csv` |
| 2. Stronger baselines | Mutual information, RFE, permutation importance, plus sanity baselines, section 7 | same table, one row per method and k |
| 3. Better splitting | Domain-grouped split, near-duplicate removal, optional temporal test, section 4 | `results/leakage_report.md`, `results/random_vs_grouped.csv` |
| 4. End-to-end efficiency | Extraction time, latency, memory, model size, section 9 | `results/efficiency.csv`, `results/efficiency.png` |
| 5. Statistics and robustness | 10 repeated runs, CIs, paired tests, threshold curves, section 10 | `results/repeated_runs.csv`, `results/threshold_curves.png` |
| Original: 40% fewer features within 2 pp macro-F1 | Explicit pass/fail check, section 8 | `results/objective_check.csv` |
| Original: URL interface | Streamlit app, section 11 | `app/streamlit_app.py` |

## 3. Repository layout

```
phishing-cafs/
  README.md
  PROJECT_SPEC.md
  requirements.txt
  Makefile                      # make data | features | select | evaluate | bench | app | all
  config.yaml                   # seeds, split ratios, lambda grid, k grid, paths
  data/
    raw/                        # user places the LegitPhish CSV here
    processed/
  src/
    data.py                     # load, clean, dedupe, group split
    features.py                 # one function per feature, plus shared parse
    cost.py                     # per-feature cost benchmark
    selection.py                # CAFS and baseline selectors
    models.py                   # LR and RF builders
    evaluate.py                 # metrics, thresholds, bootstrap, paired tests
    benchmark.py                # end-to-end efficiency
    explain.py                  # local feature cues for the app
    run_all.py                  # orchestrates everything
  app/streamlit_app.py
  models/                       # saved joblib artifacts
  results/                      # CSVs, PNGs, markdown
  tests/
```

Use `joblib` for model persistence. Keep every random operation seeded from `config.yaml`.

## 4. Data and splitting (comment 3)

### 4.1 Dataset

- LegitPhish, Mendeley Data, doi/url: https://data.mendeley.com/datasets/hx4m73v2sf/2. Reported as about 101,219 labelled URLs, a raw URL column, 16 lexical/structural attributes, and a binary label. License CC BY 4.0.
- Do not assume column names. Load the CSV, print the schema, identify the URL column and label column, and write the mapping into `config.yaml`. If the file is missing, stop and tell the user to download it into `data/raw/`. Do not invent data.
- Record the dataset version, file hash (SHA-256), row count and download date in `results/dataset_card.md`. Add the full attribution to the README.
- Ensure label 1 means phishing. If the dataset encodes it the other way, remap and log the remap.

### 4.2 Cleaning and leakage control

Apply in this order and log the row count after each step:

1. Drop rows with missing URL or label. Strip whitespace.
2. Remove exact duplicate URLs. If duplicates carry conflicting labels, drop all copies and log the count.
3. Compute a normalized key: lowercase, strip scheme, strip leading `www.`, strip trailing slash, drop fragment. Remove near-duplicates that share the same normalized key.
4. Extract the registered domain with `tldextract` in offline mode (use the bundled snapshot, `suffix_list_urls=()`, so no network is needed). This is the group id.
5. Report in `results/leakage_report.md`: counts removed at each step, number of distinct domains, the top 20 most frequent domains, and the share of rows held by the top 1% of domains.

### 4.3 Splits

- Primary protocol, domain-separated: stratified group split 70/15/15 into train/validation/test, grouped by registered domain, stratified by label. Use `StratifiedGroupKFold` or an equivalent construction. Assert zero domain overlap between the three parts and log the achieved label ratios.
- Comparison protocol, random: ordinary stratified 70/15/15 on the deduplicated data, as in the original proposal. Run the same pipeline on it and save `results/random_vs_grouped.csv` so the leakage inflation is visible.
- Temporal test: check whether the dataset has any date or time column. If yes, add a time-ordered split (train on the oldest, test on the newest) and report it. If no, write one line in `leakage_report.md` stating that the dataset has no timestamp and a temporal test is not supported. Do not fabricate a time ordering.
- Fit imputers, scalers and feature selectors on train only. Use validation for choosing the feature count, lambda, and model settings. Touch the test set once per seed, only at the final evaluation.

## 5. Features (shared by training and inference)

Compute all features from the raw URL string with one code path, used by both training and the app. Parse the URL once per sample (`urllib.parse` plus `tldextract`) and pass the parsed object to each feature function.

Implement at least 30 features, each as its own small pure function so its cost can be measured. Required families:

- Length: URL length, hostname length, path length, query length.
- Counts: dots, hyphens, underscores, slashes, digits, letters, `@`, `?`, `=`, `&`, `%`, `#`, `~`, other special characters.
- Ratios: digit ratio, letter ratio, uppercase ratio, special-character ratio.
- Host: subdomain count, host is an IP address, port present, TLD length, punycode (`xn--`) present, host contains digits ratio.
- Path/query: path depth, query parameter count, double slash in path, hex-encoded character count.
- Entropy: Shannon entropy of the full URL and of the hostname.
- Tokens: longest token length, token count.
- Semantics: count of suspicious keywords (login, verify, secure, account, update, bank, signin, confirm, password, wallet), known URL-shortener domain flag, uses HTTPS.

If the dataset's own 16 attributes can be recomputed from the URL text, include them and verify the recomputed values against the provided columns on a sample. Report the match rate. Never use any column that is not computable from the URL text alone at inference time.

Feature order must be fixed in one list `FEATURE_NAMES`. The app and the training code must import the same list.

## 6. Novelty: cost-aware feature selection (comment 1)

### 6.1 Claim to test

A selector that explicitly trades validation macro-F1 against measured extraction cost finds feature subsets that are cheaper at equal accuracy than selectors that ignore cost. The claim is a hypothesis. Report the result whichever way it goes.

### 6.2 Cost model

- Per-feature cost `c_j` is the median wall time in microseconds to compute feature j on a pre-parsed URL, measured over at least 5,000 random training URLs with warm-up, single thread. Save `results/feature_costs.csv`.
- The shared parse cost `c_parse` is measured separately and is paid by every subset. It is added in the end-to-end report but is a constant in the selector.
- Subset cost: `C(S) = sum of c_j for j in S`, normalized by the full-set cost so `C(full) = 1`.
- Features that are cheap in isolation can still be expensive in practice if they need extra work such as the `tldextract` lookup. Attribute that work to the feature that triggers it, or to the shared parse if several features use it. Document the choice.

### 6.3 Method: CAFS (Cost-Aware Feature Selection)

Backward elimination with a cost-penalized objective.

```
J(S) = macroF1_val(model fit on S) - lambda * C(S)
start with S = all features
repeat:
    for each j in S: compute J(S minus {j})   (fit on train, score on validation)
    remove the j giving the largest J(S minus {j})
    record (S, macroF1_val, C(S), J)
until |S| = min_features (default 3)
```

- Run it for each model family (LR and RF) with the model's own fit inside the loop. For RF use a smaller proxy forest during search (for example 100 trees, `n_jobs=-1`) and refit the final forest at full size.
- Sweep `lambda` over a grid defined in `config.yaml` (for example 0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5). Lambda 0 reduces to plain performance-driven backward elimination, which is a useful internal control.
- Final subset rule, applied on validation only: among all recorded subsets, pick the one with the lowest `C(S)` whose validation macro-F1 is within 2 percentage points of the full-feature model of the same family. If none qualifies, report that and fall back to the highest validation macro-F1.
- Keep a record of every step so the full path can be plotted.

### 6.4 Output

- `results/pareto_cost_vs_f1.png`: test macro-F1 against normalized extraction cost for every method, with the Pareto frontier drawn.
- `results/selection_comparison.csv`: one row per (method, family, subset size) with feature count, reduction percentage, validation macro-F1, test macro-F1, extraction cost, and the chosen feature names.

## 7. Baselines (comment 2)

Compare CAFS against each of these, under the same split, the same model families and the same selection rule (smallest k within 2 pp of full on validation, plus a full sweep over k for curves):

- Full-feature Logistic Regression: the primary baseline from the proposal.
- Full-feature Random Forest.
- Mutual information: `mutual_info_classif` on train, rank, take top k.
- RFE: `RFE` with LR for the LR family and with RF importances for the RF family.
- Permutation importance: fit on train, compute permutation importance on validation, rank, take top k.
- Sanity baselines: L1-regularized LR selection, and a random-subset selector averaged over 20 draws per k.

All selectors are fit on the training portion only. The k grid is in `config.yaml` (for example every integer from 3 to the full count).

## 8. Models and the original objective check

- Logistic Regression: `StandardScaler` fit on train, then `LogisticRegression` (`max_iter` high enough to converge, class weights balanced if the label ratio is skewed). Tune `C` on validation.
- Random Forest: tune `n_estimators`, `max_depth`, `min_samples_leaf` over a small grid on validation. Use `n_jobs=1` at benchmark time.
- Write `results/objective_check.csv`. For each model family and selector, report the smallest feature count whose test macro-F1 is within 2 pp of the full-feature Logistic Regression baseline, the feature reduction percentage, and a boolean `meets_40pct_within_2pp`. State plainly in `RESULTS.md` whether the original objective was met.

## 9. End-to-end efficiency (comment 4)

Create `src/benchmark.py`. For every final model (full and reduced, LR and RF, each selector) measure on the test URLs, single URL at a time, single thread:

- Feature extraction time per URL for the selected features only, including the shared parse. Report median and p95 in microseconds.
- Model inference latency per URL (`predict_proba` on one row). Report median and p95.
- Total end-to-end time per URL (raw string to probability).
- Peak memory: resident memory delta (`psutil`) and `tracemalloc` peak around inference, plus the loaded model's in-memory footprint estimate.
- Model size on disk in KB (`joblib` file size).
- Training time in seconds.

Protocol: 200 warm-up calls, then at least 2,000 timed calls, 5 repeats, report mean and standard deviation of the medians. Use `time.perf_counter_ns`. Disable garbage collection during timed sections. Pin to one thread by setting `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`. Record CPU model, core count, OS, Python and library versions in `results/environment.md`.

Report the result honestly. Per-feature costs are likely tiny and model inference may dominate total time. If reducing features does not reduce end-to-end cost for some model, say so. That is a valid finding and matches the faculty point that fewer features do not automatically mean lower cost.

## 10. Statistics and robustness (comment 5)

- Repeated runs: repeat the whole pipeline (grouped split, tuning, selection, test evaluation) for 10 seeds. Each seed gets its own untouched test set. Save `results/repeated_runs.csv` with one row per seed, method, and family.
- Report mean, standard deviation and a 95% confidence interval across seeds for macro-F1, precision, phishing recall, false-positive rate, feature count, and extraction cost.
- Within a single test set, add a 1,000-resample bootstrap 95% CI for macro-F1, recall and FPR.
- Significance: paired comparison of CAFS against each baseline across seeds using the Wilcoxon signed-rank test on macro-F1 and on cost. Report p-values and effect sizes. Add McNemar's test on predictions for the primary seed. Be clear that 10 seeds give limited power.
- Threshold analysis: for the primary models, plot ROC and precision-recall curves, and recall versus FPR across decision thresholds. Report phishing recall at fixed FPR of 1% and 5%, and the threshold chosen on validation to hit FPR of 1%. Save `results/threshold_curves.png` and `results/threshold_table.csv`.
- Robustness check: evaluate each final model under simple URL perturbations that keep the label (add a `www.` prefix, change case of the scheme and host, append a harmless query parameter). Report the change in macro-F1 and recall. Label this as a basic robustness probe, not an adversarial evaluation.

## 11. Streamlit app (original objective 3)

File: `app/streamlit_app.py`. Run with `streamlit run app/streamlit_app.py`.

- Input: a text box for a URL. Validate it. Never fetch it. Show a clear message for empty or malformed input.
- Model selector: full LR, full RF, CAFS-selected LR, CAFS-selected RF, and the best baseline-selected model.
- Optional threshold slider, default 0.5, with a note that lowering it raises recall and false positives.
- Output: label (Phishing or Legitimate), phishing probability, and the number of features used.
- Key lexical cues: the top 5 features that pushed the prediction, in plain words. For LR use scaled value times coefficient. For RF use occlusion: replace one feature at a time with its training median and measure the probability change. Show the extracted feature table in an expander.
- Show the measured extraction time and inference time for that request.
- Always show this notice: "This is a prototype. Predictions are estimates, not a guarantee that a website is safe or unsafe."
- A second tab shows the Pareto plot, the comparison table and the efficiency table from `results/`.
- Load models once with `st.cache_resource`. The app must work offline.

## 12. Execution order

1. `make data`: load, clean, dedupe, group, write dataset card and leakage report.
2. `make features`: compute the feature matrix with `src/features.py`, run the recompute check against the provided attributes.
3. Cost benchmark, then the baseline pipeline on the primary seed: full LR and full RF, then objective check. This corresponds to the "data and baseline ready" milestone.
4. `make select`: CAFS and all baselines, with Pareto plot. Then wire up the Streamlit app. This corresponds to the "method and interface ready" milestone.
5. `make evaluate` and `make bench`: 10-seed runs, statistics, threshold curves, robustness, efficiency. Generate `RESULTS.md`. This corresponds to the "evaluation report and demo ready" milestone.

Build in this order. Run a small smoke test (a 5,000-row sample, 2 seeds) before the full run.

## 13. Tests

Add `pytest` tests for:

- Feature extractor on a fixed list of URLs with hand-checked values, including an IP-host URL, a punycode URL, a very long URL and a malformed URL (must not crash).
- Training and inference use the same `FEATURE_NAMES` order.
- Zero domain overlap between train, validation and test.
- Scaler, selectors and imputers are fit on train only (assert on fitted attributes or by a leakage canary).
- CAFS with lambda 0 and a trivially cheap cost vector matches plain backward elimination.
- Label orientation: phishing is 1 in every metric call.

## 14. Reporting rules

- `RESULTS.md` is generated from the CSVs, not typed by hand. Include: dataset card summary, leakage report summary, main comparison table with CIs, objective check outcome, Pareto figure, efficiency table, threshold table, robustness table, and a "Limitations" section.
- Limitations must cover: label staleness or bias in the dataset, domain-grouped scores likely lower than random-split scores, absence of a temporal test if no timestamps exist, per-feature costs being microseconds so conclusions depend on the measuring machine, and the prototype status of the app.
- State results as measured. Do not use words like "improves" or "outperforms" unless the paired test supports it, and then give the p-value.
- No fabricated numbers anywhere, including in README examples. Use placeholders marked "illustrative" for sample output.

## 15. Engineering rules

- Python 3.10 or newer. Dependencies in `requirements.txt`: pandas, numpy, scikit-learn, scipy, matplotlib, streamlit, joblib, tldextract, psutil, pyyaml, pytest.
- Type hints and short docstrings on public functions. No dead code.
- Log with the `logging` module. Save every figure at 200 dpi with labelled axes and units.
- Commit in small steps with clear messages. Do not add Co-Authored-By lines to commits.
- Do not hardcode paths or seeds. Everything comes from `config.yaml`.

## 16. Definition of done

- [ ] `make all` runs from a clean clone with the dataset in `data/raw/` and produces every file listed in section 2.
- [ ] Zero domain overlap across splits is asserted and logged.
- [ ] CAFS, MI, RFE, permutation importance, L1 and random baselines all produce rows in `selection_comparison.csv`.
- [ ] `objective_check.csv` states pass or fail for 40% fewer features within 2 pp macro-F1.
- [ ] `efficiency.csv` contains extraction time, latency, memory, model size and training time for every final model.
- [ ] 10-seed results with 95% CIs and paired tests are in `repeated_runs.csv` and `RESULTS.md`.
- [ ] Threshold curves and recall at FPR 1% and 5% are produced.
- [ ] Streamlit app runs offline, shows prediction, cues, timings and the prototype notice.
- [ ] All tests pass.
- [ ] README has setup, run commands, dataset attribution (Potpelwar, Kulkarni and Waghmare, Data in Brief 63, 111972, 2025) and the responsible-use statement.

## 17. Suggested revised novelty statement (for the report)

This project proposes CAFS, a cost-aware backward-elimination selector that maximizes validation macro-F1 minus a penalty on measured per-feature extraction cost. It is compared with mutual information, RFE and permutation importance on a domain-separated split of the LegitPhish dataset, with repeated runs and uncertainty estimates. Efficiency is measured end to end, including extraction time, inference latency, memory and model size. Whether cost-aware selection yields a better accuracy-cost trade-off is tested, not assumed.

## 18. References

[1] R. S. Potpelwar, U. V. Kulkarni and J. M. Waghmare, "LegitPhish: A large-scale annotated dataset for URL-based phishing detection," Data in Brief, vol. 63, 111972, 2025. DOI: 10.1016/j.dib.2025.111972.

[2] Y. A. Kustiawan and K. I. Ghauth, "Feature Engineering for Phishing Website Detection Using Machine Learning: A Systematic Review," IEEE Access, vol. 13, pp. 192080-192104, 2025. DOI: 10.1109/ACCESS.2025.3630334.

[3] "Lightweight and Explainable Phishing URL Detection Using Feature Selection and XGBoost," 2025 International Conference on Intelligent & Innovative Practices in Engineering & Management. DOI: 10.1109/IIPEM65914.2025.11548404.

# Viva guide: Apurva Jha

**Responsibility (from the proposal):** model evaluation, performance comparison, and the Streamlit
interface for URL prediction.

**Review comments that land on your part:**
- **Comment 5, statistics and robustness:** repeated runs, confidence intervals, paired tests,
  thresholds, the robustness probe.
- **Comment 4, end-to-end efficiency:** the latency, memory and size benchmark.
- **The original objective check:** 40% fewer features within 2 points.
- **The app.**

**Code you should be able to open and explain:**
- `src/evaluate.py`;
- `src/benchmark.py`;
- `src/explain.py`;
- `app/streamlit_app.py`;
- the reporting functions in `src/run_all.py` (`summarize`, `paired_tests`, `mcnemar_tests`,
  `thresholds`, `robustness`);
- `src/report.py`, which writes `RESULTS.md`.

---

## 1. Your part in one paragraph

You decide whether the project's claims are believable:
- You made sure every model is judged on the untouched test set, once per seed, across 10 seeds.
- You attached uncertainty to every number and ran paired tests before saying "better".
- You looked at thresholds and simple perturbations, and measured the real end-to-end cost of a
  prediction.
- You built the app that shows the work to a user.

Your sentence in the viva is "we only claim what the tests support".

## 2. The project in two minutes (same in every guide)

- **Task.** Classify a URL as phishing or legitimate using only its text. The system never opens
  the link.
- **Original plan.**
  - Train Logistic Regression (LR) and Random Forest (RF).
  - Drop at least 40% of the features while staying within 2 percentage points of macro-F1.
- **Faculty review.** Accepted with major revisions. They asked for five things:
  1. a real contribution;
  2. stronger baselines;
  3. a leakage-safe split;
  4. end-to-end efficiency;
  5. statistics and robustness.
- **Our contribution: CAFS (Cost-Aware Feature Selection).**
  - It is backward elimination that maximizes J(S) = validation macro-F1 − λ × cost(S).
  - cost(S) is the measured time to compute the features in S, as a share of the time for all 45.
  - It is compared with mutual information, RFE, permutation importance, L1 and random subsets.
  - Everything uses the same domain-grouped 70/15/15 split and is repeated over 10 seeds.
- **Main findings.**
  - Every selector reaches the target with only 3 of 45 features (93% fewer), so the 40% objective
    is met.
  - CAFS always picks the cheapest features. On the full dataset its accuracy matches the other
    selectors.
  - The dataset has a shortcut: legitimate URLs are almost all bare homepages. So we also reran
    everything without the shortcut features (the "ablation"). There, CAFS gave the best
    accuracy-cost trade-off:
    - for LR, significantly better on both accuracy and cost;
    - for RF, significantly cheaper and usually more accurate, but the accuracy lead is not
      significant.
  - End to end, CAFS is only 2-16% faster per URL, because running the model dominates.

> **45 or 38 features?** Both numbers are correct; they belong to two runs.
> - **The main project uses all 45 features.** This is `RESULTS.md` sections 1-12 and every model
>   in the app.
> - **The shortcut ablation is an extra experiment.** It removes 7 shortcut features, so its "full"
>   model has 45 − 7 = **38** features. This is `RESULTS.md` section 13.
>
> When you quote a number, say which run it is from.

## 3. Metrics (phishing = class 1 everywhere)

- **Precision:** of the URLs we flagged, the share that really were phishing.
- **Recall (detection rate):** of the real phishing URLs, the share we caught.
- **False-positive rate (FPR):** of the legitimate URLs, the share we wrongly flagged. Each false
  positive means a real site gets blocked or warned about, so this matters a lot in practice.
- **F1:** the harmonic mean of precision and recall for one class.
- **Macro-F1:** the average of phishing F1 and legitimate F1. The data is 62% phishing, so plain
  accuracy would reward favouring phishing. Macro-F1 weighs both classes equally.
- **ROC-AUC and average precision:** how well the model *ranks* phishing above legitimate across
  every threshold.

`POS = 1` is fixed in `src/evaluate.py`, so every metric is computed with phishing as the positive
class.

## 4. The evaluation protocol

1. **Test once.** For each seed, models are tuned on validation, then evaluated **once** on that
   seed's untouched test set (14,880 URLs).
2. **10 seeds:** 42, 7, 13, 21, 99, 123, 256, 512, 1024 and 2048. Each seed gives a new split, a new
   selection and new models.
3. **Mean and 95% confidence interval across seeds.** We use a t-interval (`mean_ci`). Rate
   intervals are clipped to [0, 1].
4. **Paired Wilcoxon signed-rank test.** It compares CAFS with each method *on the same seeds*.
   - "Paired" means seed 7's CAFS is compared with seed 7's MI, which removes split-to-split noise.
   - The effect size is the rank-biserial correlation, from −1 to +1. Positive means CAFS is larger.
   - With 10 seeds, the smallest possible two-sided p-value is 2/2¹⁰ = 0.002. A p of 0.002 means
     CAFS was on the same side on every seed.
   - No multiple-comparison correction is applied. We say so in the report.
5. **McNemar's test** (primary seed). It compares two models URL by URL:
   - b = CAFS right and the other model wrong; c = the reverse.
   - It uses the exact binomial version if b + c < 25, otherwise chi-square with continuity
     correction.
6. **Bootstrap.** 1,000 resamples of the primary-seed test set give percentile intervals for
   macro-F1, recall and FPR.

## 5. Main results (10 seeds, domain-grouped test sets)

| Model | Macro-F1 [95% CI] | Recall | FPR | Features | Cost |
|---|---|---|---|---|---|
| Full LR | 0.9966 [0.9961, 0.9971] | 0.9958 | 0.0016 | 45 | 1.000 |
| CAFS LR | 0.9940 [0.9927, 0.9952] | 0.9918 | 0.0016 | 3 | 0.004 |
| Full RF | 0.9993 [0.9992, 0.9994] | 1.0000 | 0.0017 | 45 | 1.000 |
| CAFS RF | 0.9976 [0.9973, 0.9979] | 0.9986 | 0.0036 | 3 | 0.003 |

**How to read the paired tests** (section 6 of `RESULTS.md`):
- **Cost:** CAFS is significantly cheaper than every other method (p = 0.002 each time).
- **Accuracy vs MI, RFE and permutation:** no significant difference for either model family.
- **Accuracy vs L1:** no difference for LR; for RF, CAFS is slightly lower (0.9976 vs 0.9980,
  p = 0.010).
- **Against full:** CAFS is significantly lower, by 0.23 points (LR) and 0.18 points (RF).
- **Against random:** CAFS is significantly better than random subsets.

**McNemar, primary seed** (b = CAFS right / other wrong, c = the reverse):
- CAFS LR vs full LR: b = 26, c = 126, p < 0.001.
- CAFS RF vs full RF: b = 2, c = 16, p = 0.001.

So on individual URLs the full models make fewer errors. The 10-seed test says the same thing.

**The original objective** (`objective_check.csv`): **met.** On the primary seed, every
validation-selected model uses 3 of 45 features (93.3% fewer) and is within 2 points of full LR on
test. CAFS LR is 0.71 points below full LR; CAFS RF is 0.05 points *above* it.

**Ablation** (`RESULTS.md` section 13). We reran everything without the 7 shortcut features, so
38 features remain:
- **LR:** CAFS 0.9869 is significantly better than MI 0.9775, RFE 0.9815, permutation 0.9811 and L1
  0.9768, and significantly cheaper.
- **RF:** CAFS 0.9903 vs RFE 0.9909. It is the most accurate selector on 9 of 10 seeds, but seed 1024
  makes the accuracy tests non-significant (p = 0.084).

## 6. Threshold analysis (comment 5)

A model outputs a probability, and the default rule is "phishing if ≥ 0.5". Lowering the threshold
catches more phishing but flags more legitimate sites. We report:
- recall when the FPR is held at 1% and at 5%, read off the test ROC curve;
- a threshold chosen **on validation** to give FPR ≤ 1%, then applied to test. This is the honest
  version, because the threshold is not tuned on test.

| Model | ROC-AUC | Recall at FPR 1% | Recall at FPR 5% | Validation threshold | Test FPR at that threshold |
|---|---|---|---|---|---|
| Full LR | 0.9997 | 0.9988 | 0.9994 | 0.040 | 0.0105 |
| Full RF | 1.0000 | 1.0000 | 1.0000 | 0.460 | 0.0025 |
| CAFS LR | 0.9915 | 0.9917 | 0.9926 | 0.116 | 0.0061 |
| CAFS RF | 0.9994 | 0.9998 | 0.9998 | 0.683 | 0.0046 |

**Reading:**
- Thresholds chosen on validation hold up on test: all test FPRs are close to or below 1%.
- Full LR lands at 1.05%, slightly over the target. That is normal sampling noise between
  validation and test.

## 7. Robustness probe (comment 5): know both failures

These are label-preserving edits on the primary-seed test URLs:
- **www:** add `www.`;
- **case:** uppercase the scheme and host;
- **query:** append `utm_source=newsletter`.

It is a basic probe, not an adversarial evaluation.

**Failure 1: uppercasing breaks full LR.** Macro-F1 goes 0.997 → 0.384 and FPR 0.002 → 0.9996.
- Uppercase letters appear in 22% of phishing URLs but only 0.4% of legitimate ones, so LR gives
  `uppercase_ratio` a positive weight (1.09).
- In training this feature has mean 0.007 and standard deviation 0.025. `HTTPS://WWW.EXAMPLE.COM`
  has an uppercase share of 0.78. That is 31 standard deviations above anything seen in training.
- 31 × 1.09 adds 34 to the log-odds, so the probability becomes 1.0.
- This is a classic linear-model failure on out-of-range input. The 3-feature models and all RF
  models are unaffected (RF splits on thresholds, so extreme values don't explode).

**Failure 2: appending a query breaks CAFS and the RF models.** `https://www.example.com` becomes
`https://www.example.com/?utm_source=newsletter`.

| Model | Macro-F1 before → after | FPR after |
|---|---|---|
| Full LR | 0.997 → 0.989 | 0.0004 |
| CAFS LR | 0.990 → 0.381 | 1.000 |
| Full RF | 0.999 → 0.630 | 0.720 |
| CAFS RF | 0.998 → 0.384 | 1.000 |

**Why:**
- In this dataset legitimate URLs almost never have a path or query.
- The models, especially the cheap 3-feature ones built on slashes, lengths and query counts,
  learned "has a path or query means phishing".
- So every legitimate homepage with a tracking parameter gets flagged.

**How to present it.** "Our robustness probe exposed the dataset shortcut in two different ways.
We report them rather than hide them. Robust URL detection needs training data whose legitimate
URLs look like real traffic."

## 8. End-to-end efficiency (comment 4)

**Method** (`src/benchmark.py`):
- One URL at a time, a single CPU thread (OMP/MKL/OpenBLAS threads = 1, RF `n_jobs` = 1),
  garbage collection off while timing.
- 200 warm-up calls, then 2,000 calls × 5 repeats, timed with `perf_counter_ns`.
- Each call is split into:
  - extraction: parse + compute the model's features;
  - inference: `predict_proba`.
- We also record model file size, model memory (`tracemalloc`) and training time.

| Model | Features | Extract µs | Infer µs | Total µs | Size KB | Train s |
|---|---|---|---|---|---|---|
| Full LR | 45 | 65.8 | 295.3 | 363.3 | 4.7 | 0.38 |
| CAFS LR | 3 | 22.1 | 282.6 | 305.5 | 2.0 | 0.03 |
| Full RF | 45 | 83.8 | 3,936.7 | 4,028.0 | 2,215.8 | 0.63 |
| CAFS RF | 3 | 31.1 | 3,909.7 | 3,944.1 | 1,472.2 | 0.32 |

**The key finding**, exactly what the review predicted ("fewer features do not automatically mean
lower overall cost"):
- Feature extraction drops by 66-63%. But inference is 81% (LR) and 98% (RF) of the full model's
  time.
- So the end-to-end saving is **−15.9% for LR and only −2.1% for RF**.
- Choosing LR instead of RF changes total time about 11-13 times. Choosing features changes it by
  2-16%.

Most of LR's 280-295 µs is scikit-learn's fixed per-call overhead, not the arithmetic. That is why
LR inference barely changes with 3 vs 45 features.

**Memory caveat.** `rss_delta_kb` (operating-system memory change) is noisy and can even be
negative, because the OS reclaims pages. Use `tracemalloc_peak_kb` and the model size, which are
reliable.

## 9. The Streamlit app

**Run it:** `make app`, or `.venv\Scripts\python -m streamlit run app/streamlit_app.py`. Then open
http://localhost:8501.

**What happens when a user enters a URL:**
1. **Validation** (`validate`). The app rejects:
   - empty input;
   - more than 8,000 characters;
   - any spaces or line breaks;
   - a host with no dot (`paypal`, `https://intranet/login`).

   `localhost` and IP addresses are allowed. Nothing is ever fetched.
2. **Prediction** (`predict`). It parses the URL with the same `parse_url` used in training,
   computes the chosen model's features in the shared `FEATURE_NAMES` order, and calls
   `predict_proba`.
3. **Output:**
   - the label and phishing probability;
   - a **threshold slider** (lower it to catch more phishing at more false alarms);
   - features used, "N of 45";
   - timings for this request.
4. **Cues** (`src/explain.py`):
   - **LR:** contribution = scaled value × weight, in log-odds. Positive pushes toward phishing.
   - **RF:** occlusion. Replace one feature with its training median and see how much the phishing
     probability changes.
   - The top cues are shown in plain words, for example "suspicious keywords (login, verify, ...)
     = 5 → pushes toward phishing". If no single feature changes the result, the app says so.
5. **Notice.** A prototype notice is always shown: predictions are estimates, not a guarantee.

**Models offered** (loaded once and cached): full LR (the default), full RF, CAFS LR, CAFS RF, and
the best baseline (L1 RF). A second tab shows the Pareto plot and the comparison and efficiency
tables.

**Demo script (measured behaviour, rehearse it):**

| Input | What happens |
|---|---|
| `https://www.example.com` | Legitimate (full LR) |
| `http://secure-login.example-verify.top/account/update?id=1` | Phishing; cues mention suspicious keywords and slashes |
| `https://en.wikipedia.org/wiki/Phishing` | Full LR: legitimate (0.16). **Switch to CAFS LR or CAFS RF: phishing (≥ 0.99)** |
| `not a url` / `paypal` / empty | Validation warning, no prediction |

The Wikipedia example is your best way to *show* the dataset bias live. We tried five legitimate
pages with paths (Wikipedia, GitHub, BBC, Python docs, Amazon cart):
- both CAFS models gave all five a phishing probability of 0.94 or more;
- full LR flagged 2 of 5, full RF 3 of 5.

**Known gap.** `https://.com` passes validation (the host contains a dot). If an examiner tries it,
say it is a known edge case of the simple host check.

## 10. Likely viva questions and answers

**Why macro-F1 and not accuracy?** The classes are 62/38. Accuracy can look good by favouring the
bigger class. Macro-F1 averages both classes' F1 equally.

**Why is FPR important for phishing detection?** Every false positive blocks or warns about a real
website. Users ignore a detector that cries wolf.

**Why 10 seeds?** One split can be lucky. Ten seeds show the variation and allow a paired test. In
our ablation, one seed looked very different from ten.

**What does a 95% confidence interval mean here?** The range in which the true mean macro-F1 (over
possible splits) plausibly lies, given our 10 seeds.

**Why Wilcoxon and not a t-test?** With 10 differences we can't assume normality. Wilcoxon only uses
ranks and is robust to one outlier seed.

**Why can't p be smaller than 0.002?** With 10 pairs there are only 2¹⁰ sign patterns. The most
extreme two-sided result has probability 2/1024 = 0.002.

**What does McNemar add?** A per-URL comparison on one test set: do the two models make *different*
mistakes, and does one make significantly fewer?

**How did you avoid tuning on test?** All choices are made on validation: the model settings,
features, λ and the FPR threshold. The test set is used once per seed.

**What does the threshold slider do?** It moves the decision cutoff. Lower means more phishing
caught and more false alarms.

**How does the app explain an RF prediction without weights?** Occlusion: set one feature to a
typical value and see how much the phishing probability falls.

**Does the app visit the URL?** Never. It only reads the text. That is safer and works offline.

**Why is the RF so much slower in the app?** Each prediction runs 100-300 trees through
scikit-learn, which takes milliseconds. Computing features takes microseconds.

**Did fewer features make the system faster?** Only by 2-16% end to end. Inference dominates. This
is the review's comment 4, confirmed by measurement.

## 11. Trap questions

- **"Your scores are 99%. Believable?"** On this dataset, yes. In general, no. Point to the shortcut
  check (section 5b), the path subset where full LR flags 43% of the 21 legitimate URLs, and the
  robustness failures.
- **"You didn't correct for multiple comparisons."** Correct, and the report states it. Most cost
  results have p = 0.002 and would survive a correction. The accuracy results are mostly
  non-significant anyway.
- **"The app says Wikipedia is phishing. Is it broken?"** No. It is the training data's bias, shown
  honestly. The README explains it.
- **"Memory delta is negative. Bug?"** OS memory measurements are noisy. We rely on `tracemalloc`
  and the file size.

## 12. Numbers to remember

| | |
|---|---|
| Test set per seed | 14,880 URLs |
| Seeds | 10 (smallest p = 0.002) |
| Full LR / CAFS LR macro-F1 | 0.9966 / 0.9940 |
| Full RF / CAFS RF macro-F1 | 0.9993 / 0.9976 |
| End-to-end saving with CAFS | LR −15.9%, RF −2.1% |
| Inference share of total time | LR 81%, RF 98% |
| Uppercase failure (full LR) | FPR 0.002 → 0.9996 |
| Query failure (CAFS LR/RF) | FPR → 1.000 |
| Bootstrap resamples | 1,000 |

## 13. Be ready to draw

1. The confusion matrix: TP, FP, FN, TN. Mark precision, recall and FPR on it.
2. An ROC curve with vertical lines at FPR 1% and 5%. Read off the recall.
3. The time for one prediction as a bar: a thin "extract" slice and a large "infer" slice. This is
   why fewer features barely help.
4. The app flow: URL → validate → parse → features → model → probability → threshold → label and
   cues.

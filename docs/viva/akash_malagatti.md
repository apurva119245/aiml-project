# Viva guide: Akash Malagatti

**Responsibility (from the proposal):** Random Forest model training, and feature selection using
training and validation data.

**Review comments that land on your part:**
- **Comment 1, novelty:** CAFS, our cost-aware feature selector.
- **Comment 2, stronger baselines:** mutual information, RFE, permutation importance, L1, random
  subsets.
- The Random Forest results everywhere.
- The **shortcut ablation**, because it is a feature-selection experiment.

**Code you should be able to open and explain:**
- `src/selection.py`: `SubsetScorer`, `backward_elimination`, `cafs`, `pick_within_tolerance`,
  `pick_smallest_k`, and the `rank_*` functions.
- `build_rf`, `build_proxy`, `param_grid` and `tune` in `src/models.py`.
- The `selection`, `models` and `ablation` blocks of `config.yaml`.

---

## 1. Your part in one paragraph

You own the core idea of the project. Normal feature selectors ask "which features help accuracy?".
CAFS asks "which features help accuracy *enough to justify what they cost to compute*?". You:
- implemented CAFS;
- implemented five comparison methods under identical rules;
- trained and tuned the Random Forest models;
- ran the experiment that removes the dataset's shortcut features.

Your answers decide whether the examiner accepts the novelty, so know the method exactly and know
the honest result.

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

## 3. Random Forest training

**What it is.** Many decision trees, each trained on a bootstrap sample of the rows and choosing
splits from random subsets of the features. The forest averages their votes. It is usually more
accurate than LR and handles non-linear patterns, but it is bigger and slower.

**Pipeline** (`build_rf`):
1. Median imputer.
2. RandomForestClassifier.

There is no scaler, because trees split on thresholds and scale does not matter.

**Tuning on validation.** We search 8 settings, the full grid of:
- `n_estimators` ∈ {100, 300};
- `max_depth` ∈ {None, 20};
- `min_samples_leaf` ∈ {1, 3}.

Each setting is fit on train and scored by validation macro-F1, and the best one is kept. The test
set is never used for tuning.

**Results:**
- Full RF on seed 42: 100 trees, no depth limit, leaf size 1; test macro-F1 0.9989.
- Across 10 seeds: 0.9993 (95% CI 0.9992-0.9994), recall 1.0000, false-positive rate 0.0017.

**Cost of RF:**
- The full RF file is 2,216 KB.
- Predicting one URL takes about 3,937 µs: roughly 13 times the full LR's 295 µs, and about
  170 times the 23.7 µs it takes to compute all 45 features.

This is the "fewer features do not mean a faster system" point from review comment 4. Apurva covers
it in detail.

## 4. How feature selection is set up (rules shared by every method)

- **Data roles.** Selection uses training data to fit and validation data to score. The test set is
  not touched until the chosen subset is retrained and evaluated once.
- **Search subsample.** Searching scores thousands of subsets, so the searches use a stratified
  20,000-row sample of the training set (`search_train_max_rows`). The chosen subset is then
  re-tuned and refit on the full training set.
- **Proxy models.** During search, subsets are scored with a fixed, cheaper model:
  - LR with C = 1;
  - RF with 100 trees, each trained on a random half of the rows (`max_samples` 0.5).

  `SubsetScorer` caches every subset's score and runs fits in parallel.
- **Tolerance.** A subset qualifies if its validation macro-F1 is within 2 points of the proxy
  full-feature score (`tolerance_pp: 2`).
- **Same final treatment.** Whichever method chose the subset, the final model is tuned the same
  way and tested once.

## 5. CAFS in detail (comment 1)

**Objective.** J(S) = macroF1_val(S) − λ × C(S):
- C(S) = (sum of measured costs of the features in S) / (sum over all features).
- So C(all features) = 1, and C of three cheap features might be 0.004.

**Algorithm: backward elimination** (`backward_elimination` + `cafs`):
1. Start with all 45 features.
2. For each feature still in the set, score the set *without* it and compute J.
3. Remove the feature whose removal gives the highest J.
4. Record the subset, then repeat until 3 features remain (`min_features: 3`).

**Size of the search:**
- One λ path needs 45 + 44 + … + 4 = 1,029 evaluations, plus the full set: 1,030 subsets. The log
  confirms it: `CAFS lambda=0 done (1030 cached subsets)`.
- We run 7 values of λ: {0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5}.
- Paths overlap, so the cache ends up with about 3,400-4,200 distinct subsets per model per seed.
  On seed 42 that was 3,468 for LR.

**What λ does.**
- λ = 0 ignores cost: plain accuracy-only backward elimination, a built-in baseline.
- Larger λ punishes expensive features harder and pushes the path toward cheaper subsets.

**Choosing the final subset** (`pick_within_tolerance`):
1. Pool every subset recorded on all 7 paths.
2. Keep those whose validation macro-F1 is within 2 points of the full-feature score.
3. Pick the **cheapest**.

So λ is chosen by validation, not by hand.

**Worked example** (illustrative numbers, not results). Say the full set scores F1 0.950 at cost
1.0, and λ = 0.05:
- Removing expensive feature X gives F1 0.949 at cost 0.60, so J = 0.949 − 0.030 = 0.919.
- Removing cheap feature Y gives F1 0.940 at cost 0.95, so J = 0.940 − 0.0475 = 0.8925.

CAFS removes X: almost no accuracy lost, a lot of cost saved. An accuracy-only method cannot see
that difference.

## 6. The baselines (comment 2)

Every baseline produces a **ranking** of features. We then try the top-k features for k = 3 to 45,
score each on validation with the same proxy, and pick the **smallest k** within 2 points of full
(`pick_smallest_k`).

| Method | How it ranks features | Data used |
|---|---|---|
| Mutual information | how much knowing the feature tells you about the label | train subsample |
| RFE | train a model, drop the weakest feature, repeat until one is left | train subsample |
| Permutation importance | shuffle one feature, measure the drop in macro-F1 (5 repeats) | fit on train, scored on validation |
| L1 path | the order in which features get a non-zero weight as L1 regularisation loosens (30 values of C from 10⁻⁴ to 10) | train subsample, scaled |
| Random | 20 random subsets for each k (sanity check) | — |

**Fairness.** All methods use the same split, the same proxy model, the same 2-point tolerance and
the same final tuning. Random subsets show what "no intelligence" achieves. Every selector should
beat it, and every one did.

**Why the stopping rules differ.** Baselines stop at the smallest k; CAFS takes the cheapest
qualifying subset. The baselines do not know about cost, so the number of features is the only
"size" they can minimize. Both rules use validation only, and every chosen subset is judged the same
way on test. Say this openly if asked.

**Engineering story.** On one seed the L1 path stalled for about an hour: a single liblinear fit
kept iterating on nearly separable data at large C. We capped it with `selection.l1_max_iter: 1000`
in `config.yaml`. That changed the L1 rankings, so we **reran all 10 seeds** with the same setting
rather than mix two settings. Consistency mattered more than saving an hour.

## 7. Results: full dataset (10 seeds, test set)

| Method | LR macro-F1 | LR cost | RF macro-F1 | RF cost |
|---|---|---|---|---|
| Full (45 features) | 0.9966 | 1.000 | 0.9993 | 1.000 |
| **CAFS** (3 features) | 0.9940 | **0.004** | 0.9976 | **0.003** |
| MI (3) | 0.9944 | 0.017 | 0.9979 | 0.017 |
| RFE (3) | 0.9923 | 0.060 | 0.9979 | 0.017 |
| Permutation (3) | 0.9942 | 0.011 | 0.9948 | 0.007 |
| L1 (3) | 0.9934 | 0.045 | 0.9980 | 0.043 |
| Random (about 7-8) | 0.9809 | 0.187 | 0.9870 | 0.164 |

Paired Wilcoxon tests across 10 seeds:
- **Cost:** CAFS is significantly cheaper than every method (p = 0.002, the smallest possible with
  10 seeds).
- **Accuracy, LR:** no significant difference from MI, RFE, permutation or L1.
- **Accuracy, RF:** no significant difference from MI, RFE or permutation; slightly lower than L1
  (0.9976 vs 0.9980, p = 0.010).
- **Against full:** CAFS is significantly below the full model, by 0.23 points (LR) and 0.18 points
  (RF).
- **Against random:** CAFS is significantly better than random subsets.

**Features chosen on seed 42:**
- CAFS LR: `hostname_length`, `count_slashes`, `domain_name_length`.
- CAFS RF: `path_length`, `query_length`, `query_param_count`. Tuned to 100 trees, leaf size 3.
- MI and RFE (RF): `path_length`, `count_slashes`, `path_depth`.

They all lean on the path, and section 9 explains why.

**Reading.** On the full data every selector finds 3 features that nearly separate the classes, so
they all look alike. CAFS's only clear win is cost.

## 8. Results: shortcut ablation (10 seeds)

We removed the 7 features whose single-split stump scores above 0.95 on the training split (path
length, path depth, slashes, tokens, digit count, digit share, HTTPS). 38 features remain.

| Method | LR macro-F1 | LR cost | RF macro-F1 | RF cost |
|---|---|---|---|---|
| Full (38) | 0.9924 | 1.000 | 0.9980 | 1.000 |
| **CAFS** | **0.9869** | **0.004** | 0.9903 | **0.004** |
| MI | 0.9775 | 0.392 | 0.9863 | 0.139 |
| RFE | 0.9815 | 0.069 | 0.9909 | 0.072 |
| Permutation | 0.9811 | 0.069 | 0.9894 | 0.010 |
| L1 | 0.9768 | 0.122 | 0.9890 | 0.104 |
| Random | 0.9751 | 0.344 | 0.9812 | 0.292 |

- **LR:** CAFS is significantly better than every selector on accuracy *and* cost (all p ≤ 0.006).
  It was the most accurate selector on 9 of 10 seeds.
- **RF:**
  - CAFS is significantly cheaper than everything (p = 0.002).
  - It was the most accurate selector on 9 of 10 seeds.
  - On **seed 1024**, CAFS chose `has_scheme` in place of `domain_name_length`. It scored 0.996 on
    validation but only 0.955 on test. That one seed pulls the CAFS mean just below RFE (0.9903 vs
    0.9909) and makes the accuracy tests non-significant (p = 0.084).
  - **Answer if asked:** "a validation-to-test generalization failure on one seed; we report it
    rather than drop the seed."

**One seed vs ten.** Seed 42 alone suggested CAFS was the best RF selector but only second-best for
LR. Ten seeds changed both pictures:
- for LR, CAFS became the significantly best selector;
- for RF, its mean dropped to second.

That is exactly why the review asked for repeated runs.

## 9. The weakness you must know about: fragile cheap features

The robustness probe appends a harmless tracking parameter. `https://www.example.com` becomes
`https://www.example.com/?utm_source=newsletter`. Results on the test set:

| Model | Macro-F1 before → after | False-positive rate after |
|---|---|---|
| Full LR | 0.997 → 0.989 | 0.0004 |
| **CAFS LR** | 0.990 → 0.381 | **1.000** |
| Full RF | 0.999 → 0.630 | 0.720 |
| **CAFS RF** | 0.998 → 0.384 | **1.000** |
| MI LR / RFE LR | about unchanged | 0.0036 / 0.0004 |

**Why.**
- The cheapest features are the structural counts: slashes, path length, query length.
- In this dataset, any path or query means phishing.
- Adding `/?utm_source=...` gives a homepage a path and a query, so CAFS flags every legitimate URL.
- In the ablation, CAFS LR still fails the same way (FPR 1.000), because `url_length` and
  `hostname_length` carry the same "short means homepage" signal.

**How to present it.** Cost-aware selection prefers cheap structural features. On this dataset
those are exactly the features that encode the collection shortcut. So CAFS saves cost but is less
robust than the full LR model. A fix for future work is to add robustness to the objective, for
example by scoring subsets on perturbed validation URLs too.

## 10. Likely viva questions and answers

**What is new in CAFS compared to normal selection?** It puts measured computation cost into the
objective. Normal selectors rank by accuracy alone.

**Why backward elimination and not forward selection?** Backward starts from the full set, so it
sees features working together and removes the least useful one at each step. It is also how
cost-aware removal is naturally framed: what can we drop cheaply?

**How is cost measured?** Median microseconds per feature over 5,000 training URLs (Aryan's cost
model). It is normalized so all features together cost 1.

**How do you choose λ?** We don't pick it by hand. We run 7 values and then take the cheapest
subset, from any λ, whose validation score is within 2 points of full.

**What does λ = 0 give?** Plain accuracy-only backward elimination, so the method contains its own
baseline.

**Why a proxy model and a subsample during search?** About 4,000 subsets per model per seed are
scored. Full tuning for each would take days. The chosen subset is then fully tuned and refit.

**Isn't using a proxy unfair?** Every method uses the same proxy during its search, and all final
models are tuned identically. The Pareto plot shows proxy scores; the main tables use tuned models.

**Why is permutation importance computed on validation?** Its importance should reflect how the
model does on unseen data. Using validation follows the rule: train fits, validation chooses.

**Why include random subsets?** It is a sanity check. A selector that cannot beat random choice is
useless. All of ours beat it significantly.

**Why did every method choose only 3 features?** On this dataset 3 features already reach within
2 points of the full model, because of the homepage-vs-path shortcut. That is also why we ran the
ablation.

**What are the RF hyperparameters and why those?** Trees {100, 300}, depth {None, 20}, minimum leaf
{1, 3}: standard values that control size and overfitting. The best is chosen on validation
macro-F1.

**Why is RF so slow per URL?** Every prediction runs through 100-300 trees plus scikit-learn's
per-call overhead. That is milliseconds, far more than the microseconds needed to compute features.

**Did CAFS win?** On cost, yes: significantly, everywhere. On accuracy:
- full dataset: tied with the other selectors;
- ablation, LR: significantly better;
- ablation, RF: better on 9 of 10 seeds but not significant.

**What would you improve?** Add robustness (perturbed URLs) to the objective, test on a second
dataset whose legitimate URLs have paths, and use a cost that includes inference time.

## 11. Trap questions

- **"So CAFS is just picking the cheapest features?"** No. It only removes a feature if the
  accuracy loss is worth the cost saved (the J objective), and the final subset must be within
  2 points of full on validation.
- **"Your RF CAFS confidence interval in the ablation is wide."** Yes, because of seed 1024 (section
  8). We report it rather than drop the seed.
- **"Couldn't you tune λ on test?"** That would be leakage. λ and the subset are chosen on
  validation only.
- **"Is a 0.2-point accuracy drop worth it?"** In feature cost, yes: 0.4% of the full cost. End to
  end, the saving is small because inference dominates. We report both.

## 12. Numbers to remember

| | |
|---|---|
| λ values | 0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5 |
| Subsets per λ path | 1,030 |
| Search subsample | 20,000 training rows |
| RF grid | 8 settings |
| Features chosen by every selector (full data) | 3 of 45 (93.3% fewer) |
| CAFS cost share (full data) | about 0.3-0.4% of all features |
| Full RF / CAFS RF macro-F1 (10 seeds) | 0.9993 / 0.9976 |
| Ablation LR: CAFS vs best other selector | 0.9869 vs 0.9815 (RFE) |
| Ablation RF: CAFS / RFE | 0.9903 / 0.9909 (p = 0.084) |

## 13. Be ready to draw

1. The CAFS loop: full set → try removing each feature → compute J → remove the best → repeat. Write
   the J formula next to it.
2. A Pareto plot: x = cost, y = macro-F1. A better selector's curve sits up and to the left. Show
   CAFS reaching the "within 2 points" line at the lowest cost.
3. A Random Forest: several trees, each voting, with the votes averaged into a probability.

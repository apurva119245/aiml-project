# Viva guide: Aryan Kumar

**Responsibility (from the proposal):** dataset preparation, URL feature extraction, and the Logistic
Regression baseline.

**Review comments that land on your part:**
- **Comment 3, better splitting:** de-duplication, domain-grouped split, random-vs-grouped comparison.
- **Part of comment 4, efficiency:** the per-feature cost model.
- **The original 40% objective:** it is measured against your full-feature LR baseline.

**Code you should be able to open and explain:** `src/data.py`, `src/features.py`, `src/cost.py`,
`build_lr` and `tune` in `src/models.py`, and the `dataset` and `split` blocks of `config.yaml`.

---

## 1. Your part in one paragraph

You turned a raw CSV of about 101,000 labelled URLs into clean, leakage-safe training data:
- You fixed the label direction.
- You removed exact and near-duplicate URLs.
- You grouped URLs by registered domain so that no website appears in both training and test data.

You wrote the 45 URL features, each computed only from the text of the URL, and measured how long
each one takes to compute. That measured cost is what makes CAFS "cost-aware". Finally you built the
full-feature Logistic Regression baseline, the reference every reduced model is compared against.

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

## 3. The dataset

**LegitPhish, version 2.**
- Source: Mendeley Data, DOI 10.17632/hx4m73v2sf.2, licence CC BY 4.0.
- Paper: Potpelwar, Kulkarni and Waghmare, *Data in Brief* 63, 111972, 2025.

| Fact | Value |
|---|---|
| Raw rows | 101,219 |
| Raw columns | 18 (the URL, the label, and 16 pre-computed attributes) |
| Raw label counts | 63,678 with label 0, 37,540 with label 1, 1 missing |
| Label direction in the raw file | **0 = phishing** |
| After our remap | **phishing = 1**, legitimate = 0 (everywhere in the code) |
| Rows after cleaning | 99,191 (61,816 phishing, 37,375 legitimate) |
| Phishing share | 62.3% |
| Date column | none, so a time-based test is impossible (stated in the report) |

**Why the remap matters.** Every metric treats class 1 as the "positive" class we want to catch. If
phishing stayed 0, "recall" would measure how many *legitimate* sites we found. That is the wrong
number. The remap is logged and set in `config.yaml` (`dataset.raw_phishing_value: 0`).

**We do not use the dataset's own 16 attribute columns.** All features are recomputed from the URL
text, so the app (which only has a URL) computes exactly what the model was trained on.

## 4. Cleaning and leakage control

| Step | Before | After | Removed |
|---|---:|---:|---:|
| 1. Drop missing URL/label, strip whitespace | 101,219 | 101,218 | 1 |
| 2. Exact duplicate URLs | 101,218 | 100,872 | 346 |
| 3. Near-duplicates (same normalized key) | 100,872 | 99,191 | 1,681 |
| 4. Registered domain extracted | 99,191 | 99,191 | 0 |

No duplicate pair had conflicting labels, so no rows were dropped for that reason.

**Near-duplicate key** (`normalize_key` in `src/data.py`):
1. Lowercase the URL.
2. Strip the scheme (`http://`, `https://`).
3. Strip a leading `www.`.
4. Drop the `#fragment`.
5. Drop a trailing `/`.

So `HTTPS://www.Example.com/` and `example.com` count as the same URL. Without this step, one copy
could land in training and the other in test, and the model would be tested on something it has
effectively already seen.

**Registered domain** = the domain plus its public suffix, from `tldextract`:
- `login.paypal.co.uk` → `paypal.co.uk`.
- We run `tldextract` with its bundled offline suffix list. It never goes to the internet, which
  matches the project rule that nothing is fetched.
- Only ICANN suffixes are used. So all `*.godaddysites.com` sites count as one group. That is
  stricter, and it makes leakage less likely.

**Domain concentration:**
- 62,801 distinct registered domains, about 1.6 URLs per domain on average.
- The largest 1% of domains (629 domains) hold 22.0% of all rows.
- That concentration is exactly why grouping matters: a few big domains would otherwise appear in
  both train and test.

## 5. The split

- **Method.** `StratifiedGroupKFold` with 20 folds, shuffled with the seed:
  - 3 folds become test (15%), 3 folds become validation (15%), 14 folds become train (70%);
  - "Grouped" keeps every domain in one fold;
  - "Stratified" keeps the phishing share the same in each part.
- **Primary seed 42 sizes:** train 69,431, validation 14,880, test 14,880. The phishing share is
  0.623 in all three parts.
- **Safety check.** `assert_no_domain_overlap` runs on every split and the log line is printed. For
  example: `Domain overlap check passed (seed 42): train_val 0, train_test 0, val_test 0`. If a
  domain were shared, the program would stop.
- **The rule for each part:**
  - Train fits the model, the imputer and the scaler.
  - Validation chooses settings: C, the feature count, λ, the threshold.
  - Test is used once per seed, at the end.
- **10 seeds.** The whole split is redone with each of 42, 7, 13, 21, 99, 123, 256, 512, 1024 and
  2048.

**Random split comparison (comment 3 asked for both).**
- We also ran an ordinary stratified random split on seed 42.
- We expected the random split to score *higher*, because shared domains leak. It did not:
  - Averaged over all 14 models, random minus grouped is −0.15 percentage points.
  - Example: full LR scored 0.9974 grouped and 0.9959 random.
- Be ready to explain why:
  1. **Few URLs per domain.** At about 1.6 URLs per domain, a random split shares very few domains
     anyway. We had also already removed near-duplicates, which is the main source of leakage.
  2. **Ceiling effect.** Both splits are near the top of the scale because of the dataset shortcut
     (section 8). Differences of 0.1-0.7 points on a single seed are within noise.
- **What it means.** On this dataset domain leakage is not what drives the high scores; the shortcut
  is. We report the comparison as measured and do not claim a gap that is not there.

## 6. URL feature extraction (45 features)

**Design:**
- Each feature is one small pure function in `src/features.py`.
- They all read a shared `ParsedURL` object, which is computed once per URL by `parse_url`
  (`urlsplit` + offline `tldextract`).
- `parse_url` never raises an error: a malformed URL gives empty parts instead.
- `FEATURE_NAMES` fixes the order. Training, the benchmark and the app all import that same list, so
  the app cannot feed features to a model in the wrong order.

**Groups of features** (all 45 are listed in `src/features.py`):
- **Lengths:** `url_length`, `hostname_length`, `path_length`, `query_length`,
  `domain_name_length`, `tld_length`, `longest_token_length`.
- **Character counts:** dots, hyphens, underscores, slashes, digits, letters, `@`, `?`, `=`, `&`,
  `%`, `#`, `~`, other special characters.
- **Ratios:** digits, letters, uppercase and special characters as a share of the URL; digits as a
  share of the host.
- **Host structure:** `subdomain_count`, `host_is_ip`, `has_port`, `has_punycode`,
  `host_hyphen_count`, `has_hyphen_in_domain`, `popular_tld`, `is_shortener`.
- **Path and query:** `path_depth`, `query_param_count`, `double_slash_in_path`,
  `hex_encoded_count`, `suspicious_file_extension`.
- **Scheme:** `has_scheme`, `uses_https`.
- **Content:**
  - `url_entropy` and `host_entropy`: how random the characters look.
  - `token_count`.
  - `suspicious_keyword_count`: counts of login, verify, secure, account, update, bank, signin,
    confirm, password and wallet.

**Recompute check** (`results/recompute_check.csv`). To show the features are correct, we
recomputed 16 of the dataset's own attributes on 5,000 URLs and compared them:
- **7 of 16 match exactly:** URL length, IP host, dot count, https flag, URL entropy, digit count,
  digit share.
- **Others are close:** path length 98.5%, hyphen-in-domain 99.8%, popular TLD 99.0%.
- **The rest differ by convention, not by bug.** For example:
  - The dataset counts a query parameter even when the query is empty.
  - It includes the port in the TLD field.
  - It counts subdomains from raw dots in the host.
- **Answer if asked.** "We checked the features against the dataset's own columns. Where they
  differ, it is a definition choice, and we documented each one."

## 7. The cost model (your part of comment 4)

**Goal:** know how long each feature takes, so CAFS can trade accuracy against real time.

**Method** (`src/cost.py`):
1. Take 5,000 training URLs and parse them once.
2. Warm up with 500 calls, so start-up effects don't count.
3. Time each feature over all URLs in chunks of 50 calls, repeated 5 times.
4. Subtract the cost of an empty function call (0.022 µs).
5. Take the median per URL.

Garbage collection is switched off while timing, so it cannot add random pauses.

**Results:**
- The shared parse costs 6.61 µs per URL. It is paid once, whatever features are used.
- All 45 features together cost 23.71 µs.
- Most expensive: `url_entropy` 3.57 µs (15% of the total), `host_entropy` 2.32 µs, `host_is_ip`
  2.12 µs.
- Cheapest: `has_port` 0.014 µs, `query_param_count` 0.015 µs, `domain_name_length` 0.024 µs.

**Why the parse is separate.** Several host features need `tldextract`, and every model pays the
parse. If it were charged to one feature, CAFS would avoid that feature for the wrong reason.

**Honest caveat.** These are microseconds and they depend on the machine, the Python version and the
timer. Rankings could change on another computer. This is in the report's limitations.

## 8. The Logistic Regression baseline

**Pipeline** (`build_lr`):
1. Median imputer.
2. StandardScaler.
3. LogisticRegression.

All three are fit on training data only, inside one scikit-learn pipeline. That is what prevents
leakage from scaling.

**Tuning:**
- C is chosen from {0.01, 0.1, 1, 10} by validation macro-F1.
- `class_weight="balanced"` is used because the minority class (legitimate, 37.7%) is below the 40%
  threshold in `config.yaml`. Balancing stops the model favouring the bigger phishing class.

**Results:**
- Full LR on seed 42: C = 1.0, test macro-F1 0.9974.
- Across 10 seeds: 0.9966 (95% CI 0.9961-0.9971), recall 0.9958, false-positive rate 0.0016.
- Model file: 4.7 KB. Prediction: about 295 µs per URL (most of it is scikit-learn call overhead).

**Largest weights on scaled features** (positive pushes toward phishing):

| Feature | Weight | Meaning |
|---|---:|---|
| `uses_https` | −4.93 | HTTPS strongly suggests legitimate (in this dataset) |
| `count_slashes` | +4.02 | more slashes (a path) suggests phishing |
| `suspicious_file_extension` | +3.31 | a path ending in an executable or archive (`.exe`, `.sh`, `.zip`, `.apk`, ...) suggests phishing or malware |
| `count_dots` | +2.60 | many dots suggests phishing |
| `subdomain_count` | −2.15 | |
| `hostname_length` | +2.00 | long host names suggest phishing |

**Why LR is the reference.** It is fast, small and explainable, and it was the baseline in the
original proposal. The 40% objective ("40% fewer features within 2 points of full-feature LR") is
measured against this model.

## 9. The dataset shortcut (you own the data, so expect this question)

The scores are very high (about 0.99), so we looked for leakage. No column leaks the label. The
problem is how the data was collected:

| URL property | Phishing | Legitimate |
|---|---:|---:|
| Path empty or just `/` | 0.6% | 98.9% |
| Starts with `https://www.` | 0.3% | 99.2% |
| Uses HTTPS | 5.3% | 100% |
| Host is an IP address | 78.7% | 0% |

So legitimate URLs are almost all bare homepages and phishing URLs almost always have a path:
- A one-split decision stump on `path_length` alone scores 0.9980 test macro-F1.
- On the 9,235 test URLs that do have a path, only 21 are legitimate. Even full LR flags 43% of
  those 21 as phishing.

**The ablation** (`RESULTS.md` section 13):
- We removed every feature whose stump scores above 0.95 macro-F1 *on the training split*:
  `path_length` 0.994, `path_depth` 0.990, `count_slashes` 0.989, `token_count` 0.970,
  `count_digits` 0.964, `digit_ratio` 0.964, `uses_https` 0.957.
- The rule was fixed before running and never looks at validation or test data.
- 38 features remain. Full LR then scores 0.9924 (10 seeds).

**Answer if asked.** "The dataset was collected so that legitimate examples are homepages. We found
it ourselves, measured it, and reran the whole comparison without those features. Real-world scores
would be lower."

## 10. Likely viva questions and answers

**Why phishing = 1?** Phishing is the class we want to catch, so it is the positive class. Recall and
false-positive rate are then measured on the right class.

**Why remove near-duplicates and not only exact ones?** The same page with `www.`, a different case
or a trailing slash is the same URL. Keeping both copies lets the test set contain URLs the model has
effectively seen.

**What is a registered domain and why group by it?** It is the part you buy, such as `paypal.com`.
Grouping keeps every URL of one website on one side of the split. The model is then tested on
websites it has never seen, which is the realistic case.

**How do you know there is no overlap?** An assertion checks it on every split and stops the program
if any domain is shared. The log shows 0 shared domains for all three pairs.

**Why 70/15/15?** Enough training data, plus a validation set big enough to choose settings and a
test set big enough for stable estimates (14,880 URLs each).

**Why not use the dataset's own feature columns?** The app only receives a URL, so it must compute
features itself. Training on the same code avoids any mismatch.

**Why is `parse_url` written so it never fails?** Real input can be malformed. A crash in the app or
benchmark is worse than a URL with empty parts.

**How did you measure feature cost?** See section 7: 5,000 training URLs, warm-up, chunks of 50,
5 repeats, overhead subtracted, median.

**Why use the median, not the mean?** Timing has occasional large spikes (the operating system,
caches). The median ignores them.

**Why scale features for LR but not for RF?** LR weights depend on feature scale, and the solver
converges better on scaled data. Trees only split on thresholds, so scale does not matter.

**What does `class_weight="balanced"` do?** It weighs mistakes on the smaller class more, so the
model does not just favour the majority class.

**Why a temporal split was not done?** The dataset has no date column. We say so instead of faking
one.

**Random split scored about the same as grouped. Is something wrong?** No. See section 5: there are
few URLs per domain, near-duplicates were already removed, and both splits are at the ceiling
because of the shortcut.

**Which feature is most expensive and why?** `url_entropy`. It counts every character and computes a
logarithm sum over the counts, which is more work than a single count.

## 11. Trap questions (answer honestly)

- **"99% accuracy: isn't that suspicious?"** Yes, and we investigated. It is a collection bias, not
  a code leak. See section 9 and the ablation.
- **"Would this work on real traffic?"** Not at these scores. Real legitimate URLs often have paths,
  and our models would flag many of them.
- **"Is your grouping perfect?"** No. Two domains run by the same attacker campaign can still fall on
  both sides. Grouping by registered domain is a reasonable, standard approximation.
- **"Are your costs reproducible?"** The method is. The exact microseconds depend on the machine.

## 12. Numbers to remember

| | |
|---|---|
| Raw / clean rows | 101,219 / 99,191 |
| Exact / near duplicates removed | 346 / 1,681 |
| Registered domains | 62,801 (top 1% hold 22.0% of rows) |
| Split (seed 42) | 69,431 / 14,880 / 14,880 |
| Features | 45 (38 in the ablation) |
| Parse cost / all features | 6.61 µs / 23.71 µs |
| Full LR macro-F1 (10 seeds) | 0.9966 [0.9961, 0.9971] |
| Legitimate URLs with an empty path | 98.9% (phishing 0.6%) |

## 13. Be ready to draw

1. Raw CSV → clean → near-duplicate removal → registered domain → 20 grouped folds → 70/15/15.
2. Why a random split leaks: the same domain in train and test. And why a grouped split doesn't.
3. LR: probability = 1 / (1 + e^−(w·x + b)) on scaled features. Positive weight means it pushes
   toward phishing.

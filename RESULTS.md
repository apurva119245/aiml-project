# Results

_Generated automatically from the CSV files in `results/` by `src/report.py`. Do not edit by hand; rerun `make report`._

## 1. Dataset

- Name: LegitPhish (version 2)
- Source: https://data.mendeley.com/datasets/hx4m73v2sf/2
- DOI: 10.17632/hx4m73v2sf.2
- License: CC BY 4.0
- File: `url_features_extracted1.csv`
- SHA-256: `8685e7901c3b4e73eb43c106cb166cc932dd14f76960a032c713c2c32f09dbcd`
- Download date: 2026-11-12
- Raw rows: 101219
- Raw columns (18): URL, url_length, has_ip_address, dot_count, https_flag, url_entropy, token_count, subdomain_count, query_param_count, tld_length, path_length, has_hyphen_in_domain, number_of_digits, tld_popularity, suspicious_file_extension, domain_name_length, percentage_numeric_chars, ClassLabel
- URL column: `URL`; label column: `ClassLabel`
- Raw label counts: {0.0: 63678, 1.0: 37540, nan: 1}
- Label orientation: raw value 0 = phishing. Remapped so phishing = 1, legitimate = 0.
- Rows after cleaning: 99191 (phishing 61816, legitimate 37375)
- Date/time column: none. A temporal split is not supported.
Citation: R. S. Potpelwar, U. V. Kulkarni and J. M. Waghmare, "LegitPhish: A large-scale annotated dataset for URL-based phishing detection," Data in Brief, vol. 63, 111972, 2025. DOI: 10.1016/j.dib.2025.111972.

## 2. Leakage control


## Cleaning steps

| Step | Rows before | Rows after | Removed |
|---|---:|---:|---:|
| 1. drop missing URL/label, strip whitespace | 101219 | 101218 | 1 |
| 2. exact duplicate URLs (conflicting-label copies dropped: 0) | 101218 | 100872 | 346 |
| 3. near-duplicates by normalized key (conflicting-label rows dropped: 0) | 100872 | 99191 | 1681 |
| 4. registered domain extracted (no rows removed) | 99191 | 99191 | 0 |

## Domain concentration

- Distinct registered domains: 62801
- Top 1% of domains (629 domains) hold 22.0% of rows
- Registered domain = tldextract domain + public suffix, offline bundled snapshot, ICANN suffixes only (private suffixes such as hosting platforms are not split off, so all `*.godaddysites.com` URLs share one group).


### Random split vs domain-grouped split (primary seed, test set)

| method | family | grouped_macro_f1 | random_macro_f1 | inflation_macro_f1_pp | grouped_recall | random_recall |
|---|---|---|---|---|---|---|
| full | lr | 0.9974 | 0.9959 | -0.1501 | 0.9975 | 0.9961 |
| cafs | lr | 0.9903 | 0.9913 | 0.0974 | 0.9881 | 0.9932 |
| mi | lr | 0.9940 | 0.9902 | -0.3790 | 0.9931 | 0.9908 |
| rfe | lr | 0.9939 | 0.9866 | -0.7304 | 0.9910 | 0.9802 |
| perm | lr | 0.9952 | 0.9913 | -0.3916 | 0.9944 | 0.9888 |
| l1 | lr | 0.9926 | 0.9897 | -0.2916 | 0.9910 | 0.9872 |
| random | lr | 0.9790 | 0.9802 | 0.1260 | 0.9713 | 0.9742 |
| full | rf | 0.9989 | 0.9996 | 0.0644 | 0.9998 | 1.0000 |
| cafs | rf | 0.9979 | 0.9968 | -0.1145 | 0.9997 | 0.9984 |
| mi | rf | 0.9984 | 0.9960 | -0.2367 | 0.9997 | 0.9997 |
| rfe | rf | 0.9984 | 0.9960 | -0.2367 | 0.9997 | 0.9997 |
| perm | rf | 0.9969 | 0.9968 | -0.0076 | 0.9972 | 0.9995 |
| l1 | rf | 0.9981 | 0.9961 | -0.2006 | 0.9991 | 0.9985 |
| random | rf | 0.9886 | 0.9918 | 0.3197 | 0.9863 | 0.9924 |

Mean macro-F1 difference (random minus grouped) across all models: -0.15 percentage points.

## 3. Feature recompute check against the dataset's own columns

7 of 16 provided attributes are reproduced exactly on a 5,000-row sample. The rest differ by convention, not by bug: the dataset counts a query parameter even for empty queries, includes the port in the TLD field, counts subdomains from raw host dots, splits tokens differently, and does not flag `.sh` as a suspicious extension. Only our own URL-computed features are used for modelling; the provided columns are never used.

| our_feature | dataset_column | n | match_rate |
|---|---|---|---|
| url_length | url_length | 5000 | 1.0000 |
| host_is_ip | has_ip_address | 5000 | 1.0000 |
| count_dots | dot_count | 5000 | 1.0000 |
| uses_https | https_flag | 5000 | 1.0000 |
| url_entropy | url_entropy | 5000 | 1.0000 |
| token_count | token_count | 5000 | 0.5048 |
| subdomain_count | subdomain_count | 5000 | 0.4452 |
| query_param_count | query_param_count | 5000 | 0.0068 |
| tld_length | tld_length | 5000 | 0.5044 |
| path_length | path_length | 5000 | 0.9848 |
| has_hyphen_in_domain | has_hyphen_in_domain | 5000 | 0.9982 |
| count_digits | number_of_digits | 5000 | 1.0000 |
| popular_tld | tld_popularity | 5000 | 0.9904 |
| suspicious_file_extension | suspicious_file_extension | 5000 | 0.8224 |
| domain_name_length | domain_name_length | 5000 | 0.4492 |
| digit_ratio | percentage_numeric_chars | 5000 | 1.0000 |

## 4. Feature cost model

Shared parse (urlsplit + offline tldextract, paid by every subset): 6.61 us median per URL. Sum of all 45 per-feature costs: 23.71 us. Timer call overhead subtracted: 0.022 us.

Five most and least expensive features:

| feature | cost_us | cost_norm |
|---|---|---|
| url_entropy | 3.5670 | 0.1504 |
| host_entropy | 2.3160 | 0.0977 |
| host_is_ip | 2.1150 | 0.0892 |
| count_other_special | 1.6890 | 0.0712 |
| special_char_ratio | 1.5240 | 0.0643 |
| query_length | 0.0240 | 0.0010 |
| has_scheme | 0.0240 | 0.0010 |
| domain_name_length | 0.0240 | 0.0010 |
| query_param_count | 0.0150 | 0.0006 |
| has_port | 0.0140 | 0.0006 |

## 5. Main comparison (10 seeds, domain-grouped split, test set)

Mean with 95% t-interval across seeds. Final models are tuned on validation and evaluated once on each seed's untouched test set. `random` = mean over random subsets of the selected size.

| method | family | macro_f1 | recall | fpr | precision | n_features | cost |
|---|---|---|---|---|---|---|---|
| full | lr | 0.9966 [0.9961, 0.9971] | 0.9958 [0.9951, 0.9966] | 0.0016 [0.0011, 0.0021] | 0.9990 [0.9987, 0.9994] | 45.0 ± 0.0 | 1.000 ± 0.000 |
| cafs | lr | 0.9940 [0.9927, 0.9952] | 0.9918 [0.9903, 0.9934] | 0.0016 [0.0007, 0.0025] | 0.9990 [0.9985, 0.9995] | 3.0 ± 0.0 | 0.004 ± 0.001 |
| mi | lr | 0.9944 [0.9935, 0.9953] | 0.9938 [0.9925, 0.9951] | 0.0036 [0.0033, 0.0039] | 0.9978 [0.9976, 0.9980] | 3.0 ± 0.0 | 0.017 ± 0.000 |
| rfe | lr | 0.9923 [0.9914, 0.9933] | 0.9889 [0.9876, 0.9903] | 0.0009 [0.0005, 0.0013] | 0.9995 [0.9992, 0.9997] | 3.0 ± 0.0 | 0.060 ± 0.000 |
| perm | lr | 0.9942 [0.9933, 0.9951] | 0.9927 [0.9916, 0.9939] | 0.0024 [0.0019, 0.0030] | 0.9985 [0.9982, 0.9988] | 3.0 ± 0.0 | 0.011 ± 0.001 |
| l1 | lr | 0.9934 [0.9924, 0.9943] | 0.9918 [0.9903, 0.9933] | 0.0030 [0.0027, 0.0033] | 0.9982 [0.9980, 0.9984] | 3.0 ± 0.0 | 0.045 ± 0.012 |
| random | lr | 0.9809 [0.9795, 0.9823] | 0.9742 [0.9718, 0.9766] | 0.0056 [0.0040, 0.0071] | 0.9966 [0.9957, 0.9975] | 8.1 ± 0.9 | 0.187 ± 0.021 |
| full | rf | 0.9993 [0.9992, 0.9994] | 1.0000 [0.9999, 1.0000] | 0.0017 [0.0014, 0.0019] | 0.9990 [0.9988, 0.9991] | 45.0 ± 0.0 | 1.000 ± 0.000 |
| cafs | rf | 0.9976 [0.9973, 0.9979] | 0.9986 [0.9980, 0.9992] | 0.0036 [0.0030, 0.0042] | 0.9978 [0.9975, 0.9982] | 3.0 ± 0.0 | 0.003 ± 0.000 |
| mi | rf | 0.9979 [0.9976, 0.9983] | 0.9994 [0.9991, 0.9996] | 0.0041 [0.0035, 0.0046] | 0.9975 [0.9972, 0.9979] | 3.0 ± 0.0 | 0.017 ± 0.000 |
| rfe | rf | 0.9979 [0.9976, 0.9983] | 0.9994 [0.9991, 0.9996] | 0.0041 [0.0035, 0.0046] | 0.9975 [0.9972, 0.9979] | 3.0 ± 0.0 | 0.017 ± 0.000 |
| perm | rf | 0.9948 [0.9888, 1.0000] | 0.9943 [0.9852, 1.0000] | 0.0036 [0.0031, 0.0040] | 0.9978 [0.9975, 0.9981] | 3.0 ± 0.0 | 0.007 ± 0.002 |
| l1 | rf | 0.9980 [0.9977, 0.9984] | 0.9992 [0.9988, 0.9996] | 0.0036 [0.0031, 0.0041] | 0.9978 [0.9975, 0.9981] | 3.0 ± 0.0 | 0.043 ± 0.011 |
| random | rf | 0.9870 [0.9838, 0.9902] | 0.9870 [0.9830, 0.9909] | 0.0109 [0.0075, 0.0143] | 0.9935 [0.9916, 0.9954] | 6.9 ± 1.2 | 0.164 ± 0.033 |

## 5b. Shortcut check: why the scores are so high

The scores above are very high, so we checked for leakage. No dataset column is used, only features recomputed from the URL text. The high scores instead come from how the dataset was collected: the two classes differ sharply in URL shape.

| url_property | phishing_share | legitimate_share |
|---|---|---|
| path empty or '/' | 0.006 | 0.989 |
| starts with https://www. | 0.003 | 0.992 |
| uses https | 0.053 | 1.000 |
| has explicit scheme | 0.979 | 1.000 |
| has query string | 0.012 | 0.001 |
| host is IP | 0.787 | 0.000 |

A single one-split decision stump on **path_length** alone, fit on train, scores test macro-F1 = 0.9980 on the domain-grouped split. Top single features:

| feature | stump_test_macro_f1 | stump_threshold | test_recall | test_fpr |
|---|---|---|---|---|
| path_length | 0.9980 | 0.5000 | 0.9998 | 0.0046 |
| path_depth | 0.9943 | 0.5000 | 0.9936 | 0.0037 |
| count_slashes | 0.9934 | 2.5000 | 0.9928 | 0.0046 |
| uses_https | 0.9866 | 0.5000 | 0.9798 | 0.0002 |
| token_count | 0.9725 | 5.5000 | 0.9782 | 0.0325 |
| digit_ratio | 0.9683 | 0.0037 | 0.9685 | 0.0273 |
| count_digits | 0.9683 | 0.5000 | 0.9685 | 0.0273 |
| letter_ratio | 0.9293 | 0.7219 | 0.9067 | 0.0260 |

Final models on the primary-seed test URLs that have a non-trivial path (path length > 1): 9235 URLs, of which only 21 are legitimate, so these estimates are uncertain. This removes the homepage-vs-path cue:

| method | family | n_urls | n_legitimate | macro_f1 | recall | fpr |
|---|---|---|---|---|---|---|
| full | lr | 9235 | 21 | 0.7393 | 0.9982 | 0.4286 |
| cafs | lr | 9235 | 21 | 0.4969 | 0.9901 | 1.0000 |
| mi | lr | 9235 | 21 | 0.5364 | 0.9995 | 0.9524 |
| rfe | lr | 9235 | 21 | 0.6703 | 0.9919 | 0.0476 |
| perm | lr | 9235 | 21 | 0.5970 | 0.9953 | 0.6667 |
| l1 | lr | 9235 | 21 | 0.5181 | 0.9920 | 0.9048 |
| full | rf | 9235 | 21 | 0.7809 | 0.9998 | 0.5714 |
| cafs | rf | 9235 | 21 | 0.4994 | 0.9999 | 1.0000 |
| mi | rf | 9235 | 21 | 0.6995 | 0.9997 | 0.7143 |
| rfe | rf | 9235 | 21 | 0.6995 | 0.9997 | 0.7143 |
| perm | rf | 9235 | 21 | 0.6657 | 0.9974 | 0.5714 |
| l1 | rf | 9235 | 21 | 0.7116 | 0.9995 | 0.6667 |

Consequence: on this dataset every reasonable selector reaches the accuracy target with very few features, so differences between selectors are small. Results should not be read as performance on real-world traffic, where legitimate URLs often have paths. Section 13 repeats the comparison without the near-separating features.

## 6. Paired significance tests (CAFS vs each method, across seeds)

Wilcoxon signed-rank, two-sided, n = 10 seeds. Effect size: matched-pairs rank-biserial correlation (positive = CAFS larger). With 10 seeds the test has limited power: the smallest attainable two-sided p-value is 0.0020. No correction for multiple comparisons is applied. Rate CIs in section 5 are clipped to [0, 1].

| family | cafs_vs | metric | cafs_mean | baseline_mean | median_diff | p_value | rank_biserial |
|---|---|---|---|---|---|---|---|
| lr | full | macro_f1 | 0.9940 | 0.9966 | -0.0023 | 0.0020 | -1.0000 |
| lr | full | cost | 0.0043 | 1.0000 | -0.9962 | 0.0020 | -1.0000 |
| lr | mi | macro_f1 | 0.9940 | 0.9944 | 0.0000 | 0.7695 | -0.1273 |
| lr | mi | cost | 0.0043 | 0.0169 | -0.0131 | 0.0020 | -1.0000 |
| lr | rfe | macro_f1 | 0.9940 | 0.9923 | 0.0019 | 0.0840 | 0.6364 |
| lr | rfe | cost | 0.0043 | 0.0601 | -0.0563 | 0.0020 | -1.0000 |
| lr | perm | macro_f1 | 0.9940 | 0.9942 | 0.0000 | 0.6953 | 0.1636 |
| lr | perm | cost | 0.0043 | 0.0107 | -0.0073 | 0.0020 | -1.0000 |
| lr | l1 | macro_f1 | 0.9940 | 0.9934 | 0.0008 | 0.1602 | 0.5273 |
| lr | l1 | cost | 0.0043 | 0.0454 | -0.0328 | 0.0020 | -1.0000 |
| lr | random | macro_f1 | 0.9940 | 0.9809 | 0.0135 | 0.0020 | 1.0000 |
| lr | random | cost | 0.0043 | 0.1874 | -0.1847 | 0.0020 | -1.0000 |
| rf | full | macro_f1 | 0.9976 | 0.9993 | -0.0018 | 0.0020 | -1.0000 |
| rf | full | cost | 0.0034 | 1.0000 | -0.9965 | 0.0020 | -1.0000 |
| rf | mi | macro_f1 | 0.9976 | 0.9979 | -0.0004 | 0.1055 | -0.6000 |
| rf | mi | cost | 0.0034 | 0.0169 | -0.0134 | 0.0020 | -1.0000 |
| rf | rfe | macro_f1 | 0.9976 | 0.9979 | -0.0004 | 0.1055 | -0.6000 |
| rf | rfe | cost | 0.0034 | 0.0169 | -0.0134 | 0.0020 | -1.0000 |
| rf | perm | macro_f1 | 0.9976 | 0.9948 | -0.0001 | 1.0000 | -0.0182 |
| rf | perm | cost | 0.0034 | 0.0073 | -0.0041 | 0.0020 | -1.0000 |
| rf | l1 | macro_f1 | 0.9976 | 0.9980 | -0.0004 | 0.0098 | -0.8909 |
| rf | l1 | cost | 0.0034 | 0.0431 | -0.0332 | 0.0020 | -1.0000 |
| rf | random | macro_f1 | 0.9976 | 0.9870 | 0.0088 | 0.0020 | 1.0000 |
| rf | random | cost | 0.0034 | 0.1636 | -0.1651 | 0.0020 | -1.0000 |

Reading (alpha = 0.05):

- Logistic Regression: CAFS macro-F1 is lower than full (median diff -0.0023, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than full (median diff -0.9962, p = 0.002).
- Logistic Regression: no significant macro-F1 difference vs mi (median diff +0.0000, p = 0.770).
- Logistic Regression: CAFS extraction cost is lower than mi (median diff -0.0131, p = 0.002).
- Logistic Regression: no significant macro-F1 difference vs rfe (median diff +0.0019, p = 0.084).
- Logistic Regression: CAFS extraction cost is lower than rfe (median diff -0.0563, p = 0.002).
- Logistic Regression: no significant macro-F1 difference vs perm (median diff +0.0000, p = 0.695).
- Logistic Regression: CAFS extraction cost is lower than perm (median diff -0.0073, p = 0.002).
- Logistic Regression: no significant macro-F1 difference vs l1 (median diff +0.0008, p = 0.160).
- Logistic Regression: CAFS extraction cost is lower than l1 (median diff -0.0328, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than random (median diff +0.0135, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than random (median diff -0.1847, p = 0.002).
- Random Forest: CAFS macro-F1 is lower than full (median diff -0.0018, p = 0.002).
- Random Forest: CAFS extraction cost is lower than full (median diff -0.9965, p = 0.002).
- Random Forest: no significant macro-F1 difference vs mi (median diff -0.0004, p = 0.105).
- Random Forest: CAFS extraction cost is lower than mi (median diff -0.0134, p = 0.002).
- Random Forest: no significant macro-F1 difference vs rfe (median diff -0.0004, p = 0.105).
- Random Forest: CAFS extraction cost is lower than rfe (median diff -0.0134, p = 0.002).
- Random Forest: no significant macro-F1 difference vs perm (median diff -0.0001, p = 1.000).
- Random Forest: CAFS extraction cost is lower than perm (median diff -0.0041, p = 0.002).
- Random Forest: CAFS macro-F1 is lower than l1 (median diff -0.0004, p = 0.010).
- Random Forest: CAFS extraction cost is lower than l1 (median diff -0.0332, p = 0.002).
- Random Forest: CAFS macro-F1 is higher than random (median diff +0.0088, p = 0.002).
- Random Forest: CAFS extraction cost is lower than random (median diff -0.1651, p = 0.002).

McNemar's test on per-URL correctness, primary seed (b = CAFS right / other wrong, c = the reverse):

| family | cafs_vs | b | c | statistic | p_value | test |
|---|---|---|---|---|---|---|
| lr | full | 26 | 126 | 64.4803 | 0.0000 | chi2_cc |
| lr | mi | 44 | 96 | 18.5786 | 0.0000 | chi2_cc |
| lr | rfe | 84 | 134 | 11.0138 | 0.0009 | chi2_cc |
| lr | perm | 52 | 121 | 26.7283 | 0.0000 | chi2_cc |
| lr | l1 | 82 | 115 | 5.1980 | 0.0226 | chi2_cc |
| rf | full | 2 | 16 | 2.0000 | 0.0013 | exact |
| rf | mi | 3 | 9 | 3.0000 | 0.1460 | exact |
| rf | rfe | 3 | 9 | 3.0000 | 0.1460 | exact |
| rf | perm | 24 | 10 | 4.9706 | 0.0258 | chi2_cc |
| rf | l1 | 8 | 10 | 8.0000 | 0.8145 | exact |

## 7. Original objective: at least 40% fewer features within 2 pp of full-feature LR

| method | family | baseline_full_lr_test_f1 | smallest_k_within_2pp_on_test_curve | reduction_pct_at_smallest_k | meets_40pct_within_2pp | selected_k | selected_reduction_pct | selected_test_f1 | selected_delta_pp | selected_meets_40pct_within_2pp |
|---|---|---|---|---|---|---|---|---|---|---|
| full | lr | 0.9974 | 45 | 0.0000 | False | 45 | 0.0000 | 0.9974 | 0.0000 | False |
| cafs | lr | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9903 | -0.7127 | True |
| mi | lr | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9940 | -0.3426 | True |
| rfe | lr | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9939 | -0.3561 | True |
| perm | lr | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9952 | -0.2213 | True |
| l1 | lr | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9926 | -0.4778 | True |
| random | lr | 0.9974 | 8 | 82.2222 | True | 8 | 82.2222 | 0.9790 | -1.8453 | True |
| full | rf | 0.9974 | 45 | 0.0000 | False | 45 | 0.0000 | 0.9989 | 0.1501 | False |
| cafs | rf | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9979 | 0.0498 | True |
| mi | rf | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9984 | 0.0928 | True |
| rfe | rf | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9984 | 0.0928 | True |
| perm | rf | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9969 | -0.0501 | True |
| l1 | rf | 0.9974 | 3 | 93.3333 | True | 3 | 93.3333 | 0.9981 | 0.0642 | True |
| random | rf | 0.9974 | 8 | 82.2222 | True | 8 | 82.2222 | 0.9886 | -0.8841 | True |

`smallest_k_within_2pp_on_test_curve` scans the proxy-model test curve (reporting check). `selected_*` columns use the validation-selected final model, which is the leakage-safe reading.

**Outcome: met.** Validation-selected models meeting the objective on test: cafs/lr, mi/lr, rfe/lr, perm/lr, l1/lr, random/lr, cafs/rf, mi/rf, rfe/rf, perm/rf, l1/rf, random/rf.

## 8. Accuracy vs cost

![Pareto](results/pareto_cost_vs_f1.png)

## 9. End-to-end efficiency (single URL, single thread)

Times are medians per URL in microseconds (mean ± std of the per-repeat medians). Extraction includes the shared parse. Hardware: see `environment.md`.

| method | family | n_features | extract_median_us | extract_p95_us | infer_median_us | infer_p95_us | total_median_us | total_median_std_us | model_size_kb | model_mem_kb | rss_delta_kb | tracemalloc_peak_kb | train_time_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | lr | 45 | 65.76 | 100.09 | 295.25 | 500.53 | 363.31 | 2.67 | 4.70 | 15.67 | -2496.00 | 31.27 | 0.38 |
| cafs | lr | 3 | 22.14 | 34.88 | 282.64 | 504.02 | 305.48 | 3.31 | 2.01 | 10.22 | 0.00 | 29.79 | 0.03 |
| mi | lr | 3 | 22.70 | 34.72 | 278.84 | 488.69 | 301.94 | 3.24 | 2.00 | 10.17 | 0.00 | 29.79 | 0.04 |
| rfe | lr | 3 | 24.60 | 36.23 | 286.39 | 502.74 | 311.75 | 5.77 | 2.01 | 10.15 | 0.00 | 49.38 | 0.03 |
| perm | lr | 3 | 22.16 | 33.28 | 281.05 | 489.88 | 303.96 | 2.88 | 2.01 | 10.07 | 0.00 | 31.50 | 0.03 |
| l1 | lr | 3 | 24.28 | 37.20 | 290.58 | 497.60 | 315.60 | 18.46 | 2.00 | 10.06 | 0.00 | 44.17 | 0.03 |
| full | rf | 45 | 83.79 | 131.01 | 3936.65 | 4782.43 | 4027.95 | 30.92 | 2215.75 | 193.36 | 12.00 | 290.78 | 0.63 |
| cafs | rf | 3 | 31.08 | 50.12 | 3909.72 | 4745.94 | 3944.14 | 47.33 | 1472.17 | 189.08 | -1000.00 | 304.75 | 0.32 |
| mi | rf | 3 | 33.12 | 52.57 | 3957.46 | 4792.18 | 3993.94 | 21.29 | 2824.04 | 189.10 | -1024.00 | 306.03 | 0.29 |
| rfe | rf | 3 | 33.18 | 53.63 | 3966.38 | 4814.97 | 4002.88 | 23.57 | 2824.04 | 189.08 | 0.00 | 298.24 | 0.30 |
| perm | rf | 3 | 35.99 | 59.68 | 10293.91 | 15886.05 | 10330.65 | 588.30 | 4913.10 | 518.82 | 0.00 | 304.77 | 0.76 |
| l1 | rf | 3 | 29.76 | 47.68 | 3501.84 | 4428.35 | 3533.90 | 12.43 | 1116.38 | 189.00 | 92.00 | 300.18 | 0.27 |
| random | lr | 8 | 26.28 | 34.76 | 267.38 | 339.06 | 294.13 | 6.24 | 2.36 | 10.66 | 0.00 | 32.71 | 0.11 |
| random | rf | 8 | 34.89 | 52.48 | 3557.13 | 4392.87 | 3593.75 | 37.43 | 5137.53 | 189.57 | 88.00 | 305.75 | 0.41 |

- Logistic Regression: full 363.3 us vs CAFS 305.5 us per URL (-15.9%); inference is 81% of the full model's end-to-end time.
- Random Forest: full 4,027.9 us vs CAFS 3,944.1 us per URL (-2.1%); inference is 98% of the full model's end-to-end time.

![Efficiency](results/efficiency.png)

## 10. Threshold analysis (primary seed)

Recall at fixed FPR is read off the test ROC curve. The FPR-1% threshold is chosen on validation and then applied to test.

| model | roc_auc | avg_precision | test_recall_at_fpr_0.01 | test_recall_at_fpr_0.05 | val_threshold_for_fpr_0.01 | test_fpr_at_val_threshold | test_recall_at_val_threshold | test_macro_f1_at_val_threshold |
|---|---|---|---|---|---|---|---|---|
| full_lr | 0.9997 | 0.9999 | 0.9988 | 0.9994 | 0.0404 | 0.0105 | 0.9988 | 0.9950 |
| full_rf | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.4600 | 0.0025 | 0.9998 | 0.9989 |
| cafs_lr | 0.9915 | 0.9903 | 0.9917 | 0.9926 | 0.1159 | 0.0061 | 0.9913 | 0.9918 |
| cafs_rf | 0.9994 | 0.9996 | 0.9998 | 0.9998 | 0.6827 | 0.0046 | 0.9995 | 0.9978 |

![Thresholds](results/threshold_curves.png)

## 11. Basic robustness probe (not an adversarial evaluation)

Label-preserving edits on the primary-seed test URLs: add `www.`, uppercase scheme and host, append `utm_source=newsletter`.

| model | perturbation | n_urls_changed | macro_f1_orig | macro_f1_pert | delta_macro_f1 | delta_recall | fpr_orig | fpr_pert |
|---|---|---|---|---|---|---|---|---|
| full_lr | www | 2597 | 0.9974 | 0.9974 | 0.0000 | 0.0000 | 0.0023 | 0.0023 |
| cafs_lr | www | 2597 | 0.9903 | 0.9902 | -0.0001 | -0.0001 | 0.0046 | 0.0046 |
| mi_lr | www | 2597 | 0.9940 | 0.9940 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| rfe_lr | www | 2597 | 0.9939 | 0.9937 | -0.0001 | -0.0002 | 0.0005 | 0.0005 |
| perm_lr | www | 2597 | 0.9952 | 0.9952 | 0.0000 | 0.0000 | 0.0027 | 0.0027 |
| l1_lr | www | 2597 | 0.9926 | 0.9926 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| full_rf | www | 2597 | 0.9989 | 0.9990 | 0.0001 | -0.0001 | 0.0023 | 0.0020 |
| cafs_rf | www | 2597 | 0.9979 | 0.9979 | 0.0000 | 0.0000 | 0.0046 | 0.0046 |
| mi_rf | www | 2597 | 0.9984 | 0.9984 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| rfe_rf | www | 2597 | 0.9984 | 0.9984 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| perm_rf | www | 2597 | 0.9969 | 0.9969 | 0.0000 | 0.0000 | 0.0030 | 0.0030 |
| l1_rf | www | 2597 | 0.9981 | 0.9971 | -0.0009 | -0.0013 | 0.0034 | 0.0036 |
| full_lr | case | 14880 | 0.9974 | 0.3843 | -0.6131 | 0.0025 | 0.0023 | 0.9996 |
| cafs_lr | case | 14880 | 0.9903 | 0.9903 | 0.0000 | 0.0000 | 0.0046 | 0.0046 |
| mi_lr | case | 14880 | 0.9940 | 0.9940 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| rfe_lr | case | 14880 | 0.9939 | 0.9939 | 0.0000 | 0.0000 | 0.0005 | 0.0005 |
| perm_lr | case | 14880 | 0.9952 | 0.9952 | 0.0000 | 0.0000 | 0.0027 | 0.0027 |
| l1_lr | case | 14880 | 0.9926 | 0.9926 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| full_rf | case | 14880 | 0.9989 | 0.9988 | -0.0001 | 0.0000 | 0.0023 | 0.0027 |
| cafs_rf | case | 14880 | 0.9979 | 0.9979 | 0.0000 | 0.0000 | 0.0046 | 0.0046 |
| mi_rf | case | 14880 | 0.9984 | 0.9984 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| rfe_rf | case | 14880 | 0.9984 | 0.9984 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| perm_rf | case | 14880 | 0.9969 | 0.9969 | 0.0000 | 0.0000 | 0.0030 | 0.0030 |
| l1_rf | case | 14880 | 0.9981 | 0.9981 | 0.0000 | 0.0000 | 0.0034 | 0.0034 |
| full_lr | query | 14880 | 0.9974 | 0.9890 | -0.0084 | -0.0139 | 0.0023 | 0.0004 |
| cafs_lr | query | 14880 | 0.9903 | 0.3811 | -0.6092 | 0.0000 | 0.0046 | 1.0000 |
| mi_lr | query | 14880 | 0.9940 | 0.9940 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| rfe_lr | query | 14880 | 0.9939 | 0.9934 | -0.0005 | -0.0009 | 0.0005 | 0.0004 |
| perm_lr | query | 14880 | 0.9952 | 0.9952 | 0.0000 | 0.0000 | 0.0027 | 0.0027 |
| l1_lr | query | 14880 | 0.9926 | 0.9926 | 0.0000 | 0.0000 | 0.0036 | 0.0036 |
| full_rf | query | 14880 | 0.9989 | 0.6296 | -0.3693 | 0.0000 | 0.0023 | 0.7195 |
| cafs_rf | query | 14880 | 0.9979 | 0.3839 | -0.6140 | 0.0003 | 0.0046 | 1.0000 |
| mi_rf | query | 14880 | 0.9984 | 0.3850 | -0.6133 | 0.0000 | 0.0036 | 0.9989 |
| rfe_rf | query | 14880 | 0.9984 | 0.3850 | -0.6133 | 0.0000 | 0.0036 | 0.9989 |
| perm_rf | query | 14880 | 0.9969 | 0.3850 | -0.6119 | 0.0000 | 0.0030 | 0.9984 |
| l1_rf | query | 14880 | 0.9981 | 0.5574 | -0.4407 | -0.0031 | 0.0034 | 0.8126 |

## 12. Bootstrap 95% CIs on the primary-seed test set

1000 resamples.

| method | family | metric | point | ci95_low | ci95_high |
|---|---|---|---|---|---|
| full | lr | macro_f1 | 0.9974 | 0.9966 | 0.9983 |
| full | lr | recall | 0.9975 | 0.9966 | 0.9985 |
| full | lr | fpr | 0.0023 | 0.0012 | 0.0036 |
| cafs | lr | macro_f1 | 0.9903 | 0.9886 | 0.9919 |
| cafs | lr | recall | 0.9881 | 0.9857 | 0.9904 |
| cafs | lr | fpr | 0.0046 | 0.0030 | 0.0064 |
| mi | lr | macro_f1 | 0.9940 | 0.9927 | 0.9952 |
| mi | lr | recall | 0.9931 | 0.9915 | 0.9948 |
| mi | lr | fpr | 0.0036 | 0.0021 | 0.0052 |
| rfe | lr | macro_f1 | 0.9939 | 0.9926 | 0.9952 |
| rfe | lr | recall | 0.9910 | 0.9892 | 0.9929 |
| rfe | lr | fpr | 0.0005 | 0.0000 | 0.0013 |
| perm | lr | macro_f1 | 0.9952 | 0.9941 | 0.9963 |
| perm | lr | recall | 0.9944 | 0.9929 | 0.9958 |
| perm | lr | fpr | 0.0027 | 0.0014 | 0.0042 |
| l1 | lr | macro_f1 | 0.9926 | 0.9912 | 0.9940 |
| l1 | lr | recall | 0.9910 | 0.9893 | 0.9928 |
| l1 | lr | fpr | 0.0036 | 0.0021 | 0.0052 |
| full | rf | macro_f1 | 0.9989 | 0.9984 | 0.9994 |
| full | rf | recall | 0.9998 | 0.9995 | 1.0000 |
| full | rf | fpr | 0.0023 | 0.0011 | 0.0036 |
| cafs | rf | macro_f1 | 0.9979 | 0.9972 | 0.9986 |
| cafs | rf | recall | 0.9997 | 0.9992 | 1.0000 |
| cafs | rf | fpr | 0.0046 | 0.0030 | 0.0064 |
| mi | rf | macro_f1 | 0.9984 | 0.9976 | 0.9990 |
| mi | rf | recall | 0.9997 | 0.9992 | 1.0000 |
| mi | rf | fpr | 0.0036 | 0.0021 | 0.0052 |
| rfe | rf | macro_f1 | 0.9984 | 0.9976 | 0.9990 |
| rfe | rf | recall | 0.9997 | 0.9992 | 1.0000 |
| rfe | rf | fpr | 0.0036 | 0.0021 | 0.0052 |
| perm | rf | macro_f1 | 0.9969 | 0.9960 | 0.9978 |
| perm | rf | recall | 0.9972 | 0.9960 | 0.9982 |
| perm | rf | fpr | 0.0030 | 0.0016 | 0.0046 |
| l1 | rf | macro_f1 | 0.9981 | 0.9973 | 0.9988 |
| l1 | rf | recall | 0.9991 | 0.9985 | 0.9997 |
| l1 | rf | fpr | 0.0034 | 0.0020 | 0.0049 |

## 13. Shortcut ablation: the comparison without the near-separating features

Section 5b shows that a few features nearly separate the classes on their own. To test whether the selector comparison holds without them, the whole pipeline was rerun (10 seeds, same splits, same costs) after removing every feature whose one-split stump reaches train macro-F1 > 0.95 on the primary seed's domain-grouped training split. The rule was fixed before the run and uses no validation or test data. Removed (7): `path_length`, `path_depth`, `count_slashes`, `token_count`, `count_digits`, `digit_ratio`, `uses_https`. Kept: 38 features ('full' = all kept features). Full report: [ablation/RESULTS.md](results/ablation/RESULTS.md).

| method | family | macro_f1 [95% CI] | n_features | cost |
|---|---|---|---|---|
| full | lr | 0.9924 [0.9916, 0.9932] | 38.0 | 1.000 |
| cafs | lr | 0.9869 [0.9845, 0.9892] | 3.0 | 0.004 |
| mi | lr | 0.9775 [0.9759, 0.9790] | 7.6 | 0.392 |
| rfe | lr | 0.9815 [0.9802, 0.9828] | 3.1 | 0.069 |
| perm | lr | 0.9811 [0.9797, 0.9825] | 3.0 | 0.069 |
| l1 | lr | 0.9768 [0.9746, 0.9789] | 4.3 | 0.122 |
| random | lr | 0.9751 [0.9728, 0.9773] | 13.1 | 0.344 |
| full | rf | 0.9980 [0.9974, 0.9986] | 38.0 | 1.000 |
| cafs | rf | 0.9903 [0.9813, 0.9993] | 3.0 | 0.004 |
| mi | rf | 0.9863 [0.9853, 0.9872] | 3.0 | 0.139 |
| rfe | rf | 0.9909 [0.9902, 0.9916] | 3.3 | 0.072 |
| perm | rf | 0.9894 [0.9886, 0.9902] | 3.0 | 0.010 |
| l1 | rf | 0.9890 [0.9876, 0.9905] | 4.1 | 0.104 |
| random | rf | 0.9812 [0.9773, 0.9850] | 10.7 | 0.292 |

Paired tests across seeds (alpha = 0.05):

- Logistic Regression: CAFS macro-F1 is lower than full (median diff -0.0042, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than full (median diff -0.9953, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than mi (median diff +0.0099, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than mi (median diff -0.3991, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than rfe (median diff +0.0063, p = 0.006).
- Logistic Regression: CAFS extraction cost is lower than rfe (median diff -0.0644, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than perm (median diff +0.0063, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than perm (median diff -0.0644, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than l1 (median diff +0.0105, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than l1 (median diff -0.0986, p = 0.002).
- Logistic Regression: CAFS macro-F1 is higher than random (median diff +0.0111, p = 0.002).
- Logistic Regression: CAFS extraction cost is lower than random (median diff -0.3361, p = 0.002).
- Random Forest: CAFS macro-F1 is lower than full (median diff -0.0042, p = 0.002).
- Random Forest: CAFS extraction cost is lower than full (median diff -0.9960, p = 0.002).
- Random Forest: no significant macro-F1 difference vs mi (median diff +0.0077, p = 0.084).
- Random Forest: CAFS extraction cost is lower than mi (median diff -0.1350, p = 0.002).
- Random Forest: no significant macro-F1 difference vs rfe (median diff +0.0033, p = 0.084).
- Random Forest: CAFS extraction cost is lower than rfe (median diff -0.0604, p = 0.002).
- Random Forest: no significant macro-F1 difference vs perm (median diff +0.0053, p = 0.084).
- Random Forest: CAFS extraction cost is lower than perm (median diff -0.0062, p = 0.002).
- Random Forest: no significant macro-F1 difference vs l1 (median diff +0.0052, p = 0.084).
- Random Forest: CAFS extraction cost is lower than l1 (median diff -0.0986, p = 0.002).
- Random Forest: no significant macro-F1 difference vs random (median diff +0.0145, p = 0.084).
- Random Forest: CAFS extraction cost is lower than random (median diff -0.2783, p = 0.002).

- Logistic Regression: CAFS had the highest test macro-F1 among the selectors on 9 of 10 seeds. Its lowest seed was 42 (macro-F1 0.9804, features: url_length, hostname_length, has_scheme).
- Random Forest: CAFS had the highest test macro-F1 among the selectors on 9 of 10 seeds. Its lowest seed was 1024 (macro-F1 0.9546, features: url_length, hostname_length, has_scheme).
- Logistic Regression end to end: full 336.3 us vs CAFS 286.1 us per URL (-14.9%); inference is 83% of the full model's time.
- Random Forest end to end: full 3,658.5 us vs CAFS 3,582.6 us per URL (-2.1%); inference is 98% of the full model's time.

Caveat: the remaining features still carry part of the homepage-vs-path signal (for example, bare homepages are short, so `url_length` stays informative). The ablation weakens the shortcut; it does not remove it.

## Limitations

- **Dataset labels and bias.** Labels come from the dataset authors' sources and may be stale or biased. Legitimate URLs are almost all bare homepages (`https://www.<site>`) while phishing URLs almost always carry a path (section 5b), so path length alone nearly separates the classes. Scores therefore reflect how the dataset was collected more than phishing itself, and will not transfer to real traffic. The robustness probe and the path-subset table show how much models lean on such cues.
- **Split protocol.** Domain-grouped scores are expected to be at or below random-split scores; the random-vs-grouped table quantifies the gap measured here. Grouping by registered domain still lets related domains of one campaign fall on both sides.
- **No temporal test.** The dataset has no timestamps, so performance on future URLs is not measured.
- **Costs are microseconds and machine-dependent.** Per-feature costs are tiny, so their ranking and the CAFS outcome depend on the measuring machine, Python version and timer resolution.
- **Search proxies.** Selection searches use a proxy model on a training subsample; the curves in the Pareto plot are proxy-model scores, while the main table uses tuned full-size models.
- **Prototype app.** The Streamlit app is a prototype. Predictions are estimates, not a guarantee that a website is safe or unsafe. URL-only features can be evaded by attackers.

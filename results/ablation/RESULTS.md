# Results

_Generated automatically from the CSV files in `results/` by `src/report.py`. Do not edit by hand; rerun `make report`._

> **SHORTCUT ABLATION RUN.** The main results are in the top-level `RESULTS.md`. This run removes every feature that nearly separates the classes on its own, using a rule fixed before running: a one-split stump on the feature alone reaches train macro-F1 > 0.95 on the primary seed's domain-grouped training split (validation and test data are not used by the rule). Feature costs are the main run's. Removed (7): `path_length` (0.994), `path_depth` (0.990), `count_slashes` (0.989), `token_count` (0.970), `count_digits` (0.964), `digit_ratio` (0.964), `uses_https` (0.957). Kept: 38 features; 'full' below means all kept features.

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
| full | lr | 0.9909 | 0.9908 | -0.0153 | 0.9873 | 0.9889 |
| cafs | lr | 0.9804 | 0.9859 | 0.5464 | 0.9725 | 0.9849 |
| mi | lr | 0.9741 | 0.9715 | -0.2662 | 0.9657 | 0.9617 |
| rfe | lr | 0.9825 | 0.9782 | -0.4245 | 0.9743 | 0.9699 |
| perm | lr | 0.9784 | 0.9782 | -0.0228 | 0.9689 | 0.9699 |
| l1 | lr | 0.9720 | 0.9774 | 0.5380 | 0.9600 | 0.9689 |
| random | lr | 0.9719 | 0.9765 | 0.4578 | 0.9603 | 0.9694 |
| full | rf | 0.9966 | 0.9986 | 0.2000 | 0.9961 | 0.9990 |
| cafs | rf | 0.9943 | 0.9960 | 0.1714 | 0.9948 | 0.9969 |
| mi | rf | 0.9859 | 0.9837 | -0.2213 | 0.9850 | 0.9834 |
| rfe | rf | 0.9891 | 0.9805 | -0.8544 | 0.9879 | 0.9797 |
| perm | rf | 0.9884 | 0.9861 | -0.2365 | 0.9863 | 0.9858 |
| l1 | rf | 0.9891 | 0.9890 | -0.0145 | 0.9907 | 0.9908 |
| random | rf | 0.9863 | 0.9827 | -0.3564 | 0.9833 | 0.9799 |

Mean macro-F1 difference (random minus grouped) across all models: -0.04 percentage points.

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

## 5. Main comparison (10 seeds, domain-grouped split, test set)

Mean with 95% t-interval across seeds. Final models are tuned on validation and evaluated once on each seed's untouched test set. `random` = mean over random subsets of the selected size.

| method | family | macro_f1 | recall | fpr | precision | n_features | cost |
|---|---|---|---|---|---|---|---|
| full | lr | 0.9924 [0.9916, 0.9932] | 0.9896 [0.9884, 0.9907] | 0.0017 [0.0013, 0.0021] | 0.9989 [0.9987, 0.9992] | 38.0 ± 0.0 | 1.000 ± 0.000 |
| cafs | lr | 0.9869 [0.9845, 0.9892] | 0.9827 [0.9790, 0.9865] | 0.0044 [0.0038, 0.0050] | 0.9973 [0.9970, 0.9977] | 3.0 ± 0.0 | 0.004 ± 0.000 |
| mi | lr | 0.9775 [0.9759, 0.9790] | 0.9700 [0.9674, 0.9726] | 0.0070 [0.0052, 0.0088] | 0.9957 [0.9945, 0.9968] | 7.6 ± 0.5 | 0.392 ± 0.060 |
| rfe | lr | 0.9815 [0.9802, 0.9828] | 0.9736 [0.9717, 0.9756] | 0.0029 [0.0024, 0.0034] | 0.9982 [0.9979, 0.9985] | 3.1 ± 0.3 | 0.069 ± 0.001 |
| perm | lr | 0.9811 [0.9797, 0.9825] | 0.9731 [0.9709, 0.9753] | 0.0030 [0.0026, 0.0034] | 0.9981 [0.9979, 0.9984] | 3.0 ± 0.0 | 0.069 ± 0.000 |
| l1 | lr | 0.9768 [0.9746, 0.9789] | 0.9671 [0.9638, 0.9705] | 0.0041 [0.0034, 0.0049] | 0.9974 [0.9970, 0.9979] | 4.3 ± 0.5 | 0.122 ± 0.058 |
| random | lr | 0.9751 [0.9728, 0.9773] | 0.9652 [0.9619, 0.9685] | 0.0055 [0.0046, 0.0063] | 0.9966 [0.9960, 0.9971] | 13.1 ± 1.6 | 0.344 ± 0.047 |
| full | rf | 0.9980 [0.9974, 0.9986] | 0.9982 [0.9973, 0.9990] | 0.0020 [0.0018, 0.0022] | 0.9988 [0.9987, 0.9989] | 38.0 ± 0.0 | 1.000 ± 0.000 |
| cafs | rf | 0.9903 [0.9813, 0.9993] | 0.9891 [0.9750, 1.0000] | 0.0063 [0.0054, 0.0071] | 0.9962 [0.9957, 0.9967] | 3.0 ± 0.0 | 0.004 ± 0.000 |
| mi | rf | 0.9863 [0.9853, 0.9872] | 0.9857 [0.9841, 0.9873] | 0.0106 [0.0097, 0.0115] | 0.9936 [0.9930, 0.9941] | 3.0 ± 0.0 | 0.139 ± 0.000 |
| rfe | rf | 0.9909 [0.9902, 0.9916] | 0.9917 [0.9903, 0.9931] | 0.0090 [0.0080, 0.0100] | 0.9946 [0.9939, 0.9952] | 3.3 ± 0.5 | 0.072 ± 0.018 |
| perm | rf | 0.9894 [0.9886, 0.9902] | 0.9888 [0.9872, 0.9904] | 0.0079 [0.0068, 0.0089] | 0.9952 [0.9946, 0.9958] | 3.0 ± 0.0 | 0.010 ± 0.000 |
| l1 | rf | 0.9890 [0.9876, 0.9905] | 0.9898 [0.9876, 0.9920] | 0.0105 [0.0091, 0.0119] | 0.9936 [0.9928, 0.9944] | 4.1 ± 0.3 | 0.104 ± 0.002 |
| random | rf | 0.9812 [0.9773, 0.9850] | 0.9762 [0.9706, 0.9819] | 0.0083 [0.0072, 0.0093] | 0.9949 [0.9942, 0.9955] | 10.7 ± 1.4 | 0.292 ± 0.036 |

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
| full | lr | 9235 | 21 | 0.6011 | 0.9883 | 0.2857 |
| cafs | lr | 9235 | 21 | 0.4938 | 0.9776 | 1.0000 |
| mi | lr | 9235 | 21 | 0.5316 | 0.9705 | 0.4286 |
| rfe | lr | 9235 | 21 | 0.5591 | 0.9787 | 0.2857 |
| perm | lr | 9235 | 21 | 0.5113 | 0.9734 | 0.7619 |
| l1 | lr | 9235 | 21 | 0.5044 | 0.9641 | 0.7619 |
| full | rf | 9235 | 21 | 0.6744 | 0.9972 | 0.5238 |
| cafs | rf | 9235 | 21 | 0.4985 | 0.9962 | 1.0000 |
| mi | rf | 9235 | 21 | 0.5400 | 0.9880 | 0.7143 |
| rfe | rf | 9235 | 21 | 0.5885 | 0.9914 | 0.5238 |
| perm | rf | 9235 | 21 | 0.5319 | 0.9902 | 0.8095 |
| l1 | rf | 9235 | 21 | 0.5226 | 0.9937 | 0.9048 |

Consequence: on this dataset every reasonable selector reaches the accuracy target with very few features, so differences between selectors are small. Results should not be read as performance on real-world traffic, where legitimate URLs often have paths.

## 6. Paired significance tests (CAFS vs each method, across seeds)

Wilcoxon signed-rank, two-sided, n = 10 seeds. Effect size: matched-pairs rank-biserial correlation (positive = CAFS larger). With 10 seeds the test has limited power: the smallest attainable two-sided p-value is 0.0020. No correction for multiple comparisons is applied. Rate CIs in section 5 are clipped to [0, 1].

| family | cafs_vs | metric | cafs_mean | baseline_mean | median_diff | p_value | rank_biserial |
|---|---|---|---|---|---|---|---|
| lr | full | macro_f1 | 0.9869 | 0.9924 | -0.0042 | 0.0020 | -1.0000 |
| lr | full | cost | 0.0044 | 1.0000 | -0.9953 | 0.0020 | -1.0000 |
| lr | mi | macro_f1 | 0.9869 | 0.9775 | 0.0099 | 0.0020 | 1.0000 |
| lr | mi | cost | 0.0044 | 0.3925 | -0.3991 | 0.0020 | -1.0000 |
| lr | rfe | macro_f1 | 0.9869 | 0.9815 | 0.0063 | 0.0059 | 0.9273 |
| lr | rfe | cost | 0.0044 | 0.0693 | -0.0644 | 0.0020 | -1.0000 |
| lr | perm | macro_f1 | 0.9869 | 0.9811 | 0.0063 | 0.0020 | 1.0000 |
| lr | perm | cost | 0.0044 | 0.0691 | -0.0644 | 0.0020 | -1.0000 |
| lr | l1 | macro_f1 | 0.9869 | 0.9768 | 0.0105 | 0.0020 | 1.0000 |
| lr | l1 | cost | 0.0044 | 0.1218 | -0.0986 | 0.0020 | -1.0000 |
| lr | random | macro_f1 | 0.9869 | 0.9751 | 0.0111 | 0.0020 | 1.0000 |
| lr | random | cost | 0.0044 | 0.3441 | -0.3361 | 0.0020 | -1.0000 |
| rf | full | macro_f1 | 0.9903 | 0.9980 | -0.0042 | 0.0020 | -1.0000 |
| rf | full | cost | 0.0041 | 1.0000 | -0.9960 | 0.0020 | -1.0000 |
| rf | mi | macro_f1 | 0.9903 | 0.9863 | 0.0077 | 0.0840 | 0.6364 |
| rf | mi | cost | 0.0041 | 0.1390 | -0.1350 | 0.0020 | -1.0000 |
| rf | rfe | macro_f1 | 0.9903 | 0.9909 | 0.0033 | 0.0840 | 0.6364 |
| rf | rfe | cost | 0.0041 | 0.0720 | -0.0604 | 0.0020 | -1.0000 |
| rf | perm | macro_f1 | 0.9903 | 0.9894 | 0.0053 | 0.0840 | 0.6364 |
| rf | perm | cost | 0.0041 | 0.0102 | -0.0062 | 0.0020 | -1.0000 |
| rf | l1 | macro_f1 | 0.9903 | 0.9890 | 0.0052 | 0.0840 | 0.6364 |
| rf | l1 | cost | 0.0041 | 0.1038 | -0.0986 | 0.0020 | -1.0000 |
| rf | random | macro_f1 | 0.9903 | 0.9812 | 0.0145 | 0.0840 | 0.6364 |
| rf | random | cost | 0.0041 | 0.2918 | -0.2783 | 0.0020 | -1.0000 |

Reading (alpha = 0.05):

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

McNemar's test on per-URL correctness, primary seed (b = CAFS right / other wrong, c = the reverse):

| family | cafs_vs | b | c | statistic | p_value | test |
|---|---|---|---|---|---|---|
| lr | full | 80 | 229 | 70.8867 | 0.0000 | chi2_cc |
| lr | mi | 265 | 176 | 17.5601 | 0.0000 | chi2_cc |
| lr | rfe | 159 | 188 | 2.2594 | 0.1328 | chi2_cc |
| lr | perm | 198 | 170 | 1.9810 | 0.1593 | chi2_cc |
| lr | l1 | 290 | 170 | 30.7848 | 0.0000 | chi2_cc |
| rf | full | 11 | 43 | 17.7963 | 0.0000 | chi2_cc |
| rf | mi | 153 | 35 | 72.8138 | 0.0000 | chi2_cc |
| rf | rfe | 103 | 30 | 38.9774 | 0.0000 | chi2_cc |
| rf | perm | 100 | 18 | 55.6017 | 0.0000 | chi2_cc |
| rf | l1 | 110 | 38 | 34.0608 | 0.0000 | chi2_cc |

## 7. Original objective: at least 40% fewer features within 2 pp of full-feature LR

| method | family | baseline_full_lr_test_f1 | smallest_k_within_2pp_on_test_curve | reduction_pct_at_smallest_k | meets_40pct_within_2pp | selected_k | selected_reduction_pct | selected_test_f1 | selected_delta_pp | selected_meets_40pct_within_2pp |
|---|---|---|---|---|---|---|---|---|---|---|
| full | lr | 0.9909 | 38 | 0.0000 | False | 38 | 0.0000 | 0.9909 | 0.0000 | False |
| cafs | lr | 0.9909 | 3 | 92.1053 | True | 3 | 92.1053 | 0.9804 | -1.0538 | True |
| mi | lr | 0.9909 | 8 | 78.9474 | True | 8 | 78.9474 | 0.9741 | -1.6824 | True |
| rfe | lr | 0.9909 | 3 | 92.1053 | True | 4 | 89.4737 | 0.9825 | -0.8483 | True |
| perm | lr | 0.9909 | 3 | 92.1053 | True | 3 | 92.1053 | 0.9784 | -1.2499 | True |
| l1 | lr | 0.9909 | 4 | 89.4737 | True | 4 | 89.4737 | 0.9720 | -1.8955 | True |
| random | lr | 0.9909 | 11 | 71.0526 | True | 11 | 71.0526 | 0.9719 | -1.9022 | True |
| full | rf | 0.9909 | 38 | 0.0000 | False | 38 | 0.0000 | 0.9966 | 0.5621 | False |
| cafs | rf | 0.9909 | 3 | 92.1053 | True | 3 | 92.1053 | 0.9943 | 0.3332 | True |
| mi | rf | 0.9909 | 3 | 92.1053 | True | 3 | 92.1053 | 0.9859 | -0.5075 | True |
| rfe | rf | 0.9909 | 3 | 92.1053 | True | 4 | 89.4737 | 0.9891 | -0.1867 | True |
| perm | rf | 0.9909 | 3 | 92.1053 | True | 3 | 92.1053 | 0.9884 | -0.2501 | True |
| l1 | rf | 0.9909 | 4 | 89.4737 | True | 4 | 89.4737 | 0.9891 | -0.1815 | True |
| random | rf | 0.9909 | 10 | 73.6842 | True | 11 | 71.0526 | 0.9863 | -0.4660 | True |

`smallest_k_within_2pp_on_test_curve` scans the proxy-model test curve (reporting check). `selected_*` columns use the validation-selected final model, which is the leakage-safe reading.

**Outcome: met.** Validation-selected models meeting the objective on test: cafs/lr, mi/lr, rfe/lr, perm/lr, l1/lr, random/lr, cafs/rf, mi/rf, rfe/rf, perm/rf, l1/rf, random/rf.

## 8. Accuracy vs cost

![Pareto](pareto_cost_vs_f1.png)

## 9. End-to-end efficiency (single URL, single thread)

Times are medians per URL in microseconds (mean ± std of the per-repeat medians). Extraction includes the shared parse. Hardware: see `environment.md`.

| method | family | n_features | extract_median_us | extract_p95_us | infer_median_us | infer_p95_us | total_median_us | total_median_std_us | model_size_kb | model_mem_kb | rss_delta_kb | tracemalloc_peak_kb | train_time_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full | lr | 38 | 55.93 | 71.37 | 278.29 | 331.93 | 336.28 | 2.22 | 4.26 | 14.89 | 0.00 | 46.30 | 0.35 |
| cafs | lr | 3 | 20.00 | 26.06 | 265.82 | 338.84 | 286.12 | 2.71 | 2.00 | 10.25 | 0.00 | 45.79 | 0.04 |
| mi | lr | 8 | 37.60 | 48.66 | 275.16 | 344.08 | 313.56 | 3.39 | 2.31 | 10.85 | 0.00 | 44.88 | 0.15 |
| rfe | lr | 4 | 23.01 | 31.28 | 268.39 | 364.64 | 291.75 | 3.31 | 2.07 | 10.31 | 0.00 | 49.91 | 0.08 |
| perm | lr | 3 | 22.52 | 27.80 | 267.18 | 315.55 | 290.06 | 4.52 | 2.01 | 10.12 | 0.00 | 44.66 | 0.04 |
| l1 | lr | 4 | 23.12 | 27.98 | 263.86 | 307.06 | 287.50 | 2.50 | 2.05 | 10.22 | 0.00 | 41.33 | 0.05 |
| full | rf | 38 | 69.59 | 102.11 | 3585.40 | 4123.77 | 3658.46 | 36.36 | 4629.10 | 192.57 | 152.00 | 300.99 | 0.72 |
| cafs | rf | 3 | 27.42 | 43.56 | 3554.41 | 4028.73 | 3582.57 | 6.44 | 5377.96 | 189.17 | 88.00 | 293.67 | 0.29 |
| mi | rf | 3 | 31.94 | 48.68 | 3585.30 | 4126.61 | 3618.06 | 26.58 | 6280.46 | 189.15 | 92.00 | 298.11 | 0.33 |
| rfe | rf | 4 | 30.88 | 44.66 | 3641.50 | 4128.27 | 3673.39 | 142.96 | 6572.81 | 189.21 | -2016.00 | 302.62 | 0.33 |
| perm | rf | 3 | 27.92 | 42.98 | 3542.46 | 4065.07 | 3571.10 | 16.27 | 2622.34 | 189.13 | 0.00 | 301.34 | 0.28 |
| l1 | rf | 4 | 31.25 | 46.97 | 3558.69 | 4041.50 | 3590.45 | 20.15 | 5228.11 | 189.13 | 92.00 | 295.95 | 0.34 |
| random | lr | 11 | 33.18 | 41.24 | 269.72 | 319.24 | 303.64 | 1.01 | 2.56 | 11.11 | 0.00 | 44.49 | 0.10 |
| random | rf | 11 | 43.54 | 62.93 | 3580.25 | 4000.67 | 3624.45 | 15.59 | 9104.96 | 189.92 | 88.00 | 292.35 | 0.46 |

- Logistic Regression: full 336.3 us vs CAFS 286.1 us per URL (-14.9%); inference is 83% of the full model's end-to-end time.
- Random Forest: full 3,658.5 us vs CAFS 3,582.6 us per URL (-2.1%); inference is 98% of the full model's end-to-end time.

![Efficiency](efficiency.png)

## 10. Threshold analysis (primary seed)

Recall at fixed FPR is read off the test ROC curve. The FPR-1% threshold is chosen on validation and then applied to test.

| model | roc_auc | avg_precision | test_recall_at_fpr_0.01 | test_recall_at_fpr_0.05 | val_threshold_for_fpr_0.01 | test_fpr_at_val_threshold | test_recall_at_val_threshold | test_macro_f1_at_val_threshold |
|---|---|---|---|---|---|---|---|---|
| full_lr | 0.9996 | 0.9996 | 0.9973 | 0.9988 | 0.0851 | 0.0086 | 0.9971 | 0.9946 |
| full_rf | 1.0000 | 1.0000 | 0.9997 | 1.0000 | 0.1996 | 0.0050 | 0.9987 | 0.9971 |
| cafs_lr | 0.9911 | 0.9917 | 0.9876 | 0.9909 | 0.2299 | 0.0055 | 0.9868 | 0.9891 |
| cafs_rf | 0.9985 | 0.9990 | 0.9969 | 0.9986 | 0.4271 | 0.0073 | 0.9955 | 0.9941 |

![Thresholds](threshold_curves.png)

## 11. Basic robustness probe (not an adversarial evaluation)

Label-preserving edits on the primary-seed test URLs: add `www.`, uppercase scheme and host, append `utm_source=newsletter`.

| model | perturbation | n_urls_changed | macro_f1_orig | macro_f1_pert | delta_macro_f1 | delta_recall | fpr_orig | fpr_pert |
|---|---|---|---|---|---|---|---|---|
| full_lr | www | 2597 | 0.9909 | 0.9866 | -0.0044 | -0.0067 | 0.0016 | 0.0016 |
| cafs_lr | www | 2597 | 0.9804 | 0.9790 | -0.0014 | -0.0022 | 0.0037 | 0.0037 |
| mi_lr | www | 2597 | 0.9741 | 0.9678 | -0.0063 | -0.0099 | 0.0084 | 0.0080 |
| rfe_lr | www | 2597 | 0.9825 | 0.9731 | -0.0094 | -0.0151 | 0.0016 | 0.0005 |
| perm_lr | www | 2597 | 0.9784 | 0.9807 | 0.0022 | 0.0035 | 0.0029 | 0.0029 |
| l1_lr | www | 2597 | 0.9720 | 0.9777 | 0.0057 | 0.0090 | 0.0045 | 0.0046 |
| full_rf | www | 2597 | 0.9966 | 0.9928 | -0.0038 | -0.0060 | 0.0021 | 0.0016 |
| cafs_rf | www | 2597 | 0.9943 | 0.9882 | -0.0061 | -0.0095 | 0.0057 | 0.0054 |
| mi_rf | www | 2597 | 0.9859 | 0.9677 | -0.0181 | -0.0281 | 0.0105 | 0.0100 |
| rfe_rf | www | 2597 | 0.9890 | 0.9867 | -0.0023 | -0.0038 | 0.0073 | 0.0068 |
| perm_rf | www | 2597 | 0.9884 | 0.9840 | -0.0045 | -0.0068 | 0.0062 | 0.0062 |
| l1_rf | www | 2597 | 0.9891 | 0.9892 | 0.0001 | 0.0000 | 0.0118 | 0.0116 |
| full_lr | case | 14880 | 0.9909 | 0.3851 | -0.6059 | 0.0126 | 0.0016 | 0.9989 |
| cafs_lr | case | 14880 | 0.9804 | 0.9804 | 0.0000 | 0.0000 | 0.0037 | 0.0037 |
| mi_lr | case | 14880 | 0.9741 | 0.9741 | 0.0000 | 0.0000 | 0.0084 | 0.0084 |
| rfe_lr | case | 14880 | 0.9825 | 0.9825 | 0.0000 | 0.0000 | 0.0016 | 0.0016 |
| perm_lr | case | 14880 | 0.9784 | 0.9784 | 0.0000 | 0.0000 | 0.0029 | 0.0029 |
| l1_lr | case | 14880 | 0.9720 | 0.9720 | 0.0000 | 0.0000 | 0.0045 | 0.0045 |
| full_rf | case | 14880 | 0.9966 | 0.9969 | 0.0004 | 0.0009 | 0.0021 | 0.0027 |
| cafs_rf | case | 14880 | 0.9943 | 0.9943 | 0.0000 | 0.0000 | 0.0057 | 0.0057 |
| mi_rf | case | 14880 | 0.9859 | 0.9859 | 0.0000 | 0.0000 | 0.0105 | 0.0105 |
| rfe_rf | case | 14880 | 0.9890 | 0.9890 | 0.0000 | 0.0000 | 0.0073 | 0.0073 |
| perm_rf | case | 14880 | 0.9884 | 0.9884 | 0.0000 | 0.0000 | 0.0062 | 0.0062 |
| l1_rf | case | 14880 | 0.9891 | 0.9891 | 0.0000 | 0.0000 | 0.0118 | 0.0118 |
| full_lr | query | 14880 | 0.9909 | 0.9725 | -0.0184 | -0.0290 | 0.0016 | 0.0004 |
| cafs_lr | query | 14880 | 0.9804 | 0.3837 | -0.5967 | 0.0267 | 0.0037 | 1.0000 |
| mi_lr | query | 14880 | 0.9741 | 0.9733 | -0.0008 | -0.0028 | 0.0084 | 0.0059 |
| rfe_lr | query | 14880 | 0.9825 | 0.9822 | -0.0003 | -0.0008 | 0.0016 | 0.0011 |
| perm_lr | query | 14880 | 0.9784 | 0.8587 | -0.1198 | 0.0231 | 0.0029 | 0.3134 |
| l1_lr | query | 14880 | 0.9720 | 0.5623 | -0.4097 | 0.0371 | 0.0045 | 0.8070 |
| full_rf | query | 14880 | 0.9966 | 0.6191 | -0.3775 | 0.0033 | 0.0021 | 0.7339 |
| cafs_rf | query | 14880 | 0.9943 | 0.4095 | -0.5848 | 0.0027 | 0.0057 | 0.9754 |
| mi_rf | query | 14880 | 0.9859 | 0.7447 | -0.2411 | 0.0019 | 0.0105 | 0.5267 |
| rfe_rf | query | 14880 | 0.9890 | 0.8839 | -0.1051 | -0.0040 | 0.0073 | 0.2479 |
| perm_rf | query | 14880 | 0.9884 | 0.5878 | -0.4007 | 0.0113 | 0.0062 | 0.7747 |
| l1_rf | query | 14880 | 0.9891 | 0.6002 | -0.3890 | 0.0018 | 0.0118 | 0.7549 |

## 12. Bootstrap 95% CIs on the primary-seed test set

1000 resamples.

| method | family | metric | point | ci95_low | ci95_high |
|---|---|---|---|---|---|
| full | lr | macro_f1 | 0.9909 | 0.9894 | 0.9926 |
| full | lr | recall | 0.9873 | 0.9851 | 0.9895 |
| full | lr | fpr | 0.0016 | 0.0007 | 0.0027 |
| cafs | lr | macro_f1 | 0.9804 | 0.9783 | 0.9824 |
| cafs | lr | recall | 0.9725 | 0.9695 | 0.9754 |
| cafs | lr | fpr | 0.0037 | 0.0023 | 0.0054 |
| mi | lr | macro_f1 | 0.9741 | 0.9713 | 0.9767 |
| mi | lr | recall | 0.9657 | 0.9620 | 0.9693 |
| mi | lr | fpr | 0.0084 | 0.0062 | 0.0108 |
| rfe | lr | macro_f1 | 0.9825 | 0.9803 | 0.9845 |
| rfe | lr | recall | 0.9743 | 0.9713 | 0.9773 |
| rfe | lr | fpr | 0.0016 | 0.0007 | 0.0027 |
| perm | lr | macro_f1 | 0.9784 | 0.9761 | 0.9808 |
| perm | lr | recall | 0.9689 | 0.9655 | 0.9724 |
| perm | lr | fpr | 0.0029 | 0.0016 | 0.0043 |
| l1 | lr | macro_f1 | 0.9720 | 0.9695 | 0.9745 |
| l1 | lr | recall | 0.9600 | 0.9562 | 0.9637 |
| l1 | lr | fpr | 0.0045 | 0.0028 | 0.0063 |
| full | rf | macro_f1 | 0.9966 | 0.9956 | 0.9974 |
| full | rf | recall | 0.9961 | 0.9948 | 0.9972 |
| full | rf | fpr | 0.0021 | 0.0011 | 0.0035 |
| cafs | rf | macro_f1 | 0.9943 | 0.9930 | 0.9955 |
| cafs | rf | recall | 0.9948 | 0.9932 | 0.9963 |
| cafs | rf | fpr | 0.0057 | 0.0038 | 0.0077 |
| mi | rf | macro_f1 | 0.9859 | 0.9838 | 0.9879 |
| mi | rf | recall | 0.9850 | 0.9825 | 0.9875 |
| mi | rf | fpr | 0.0105 | 0.0079 | 0.0133 |
| rfe | rf | macro_f1 | 0.9891 | 0.9875 | 0.9908 |
| rfe | rf | recall | 0.9879 | 0.9858 | 0.9901 |
| rfe | rf | fpr | 0.0073 | 0.0053 | 0.0096 |
| perm | rf | macro_f1 | 0.9884 | 0.9869 | 0.9902 |
| perm | rf | recall | 0.9863 | 0.9841 | 0.9889 |
| perm | rf | fpr | 0.0062 | 0.0042 | 0.0084 |
| l1 | rf | macro_f1 | 0.9891 | 0.9874 | 0.9908 |
| l1 | rf | recall | 0.9907 | 0.9888 | 0.9925 |
| l1 | rf | fpr | 0.0118 | 0.0089 | 0.0147 |

## Limitations

- **Dataset labels and bias.** Labels come from the dataset authors' sources and may be stale or biased. Legitimate URLs are almost all bare homepages (`https://www.<site>`) while phishing URLs almost always carry a path (section 5b), so path length alone nearly separates the classes. Scores therefore reflect how the dataset was collected more than phishing itself, and will not transfer to real traffic. The robustness probe and the path-subset table show how much models lean on such cues.
- **Split protocol.** Domain-grouped scores are expected to be at or below random-split scores; the random-vs-grouped table quantifies the gap measured here. Grouping by registered domain still lets related domains of one campaign fall on both sides.
- **No temporal test.** The dataset has no timestamps, so performance on future URLs is not measured.
- **Costs are microseconds and machine-dependent.** Per-feature costs are tiny, so their ranking and the CAFS outcome depend on the measuring machine, Python version and timer resolution.
- **Search proxies.** Selection searches use a proxy model on a training subsample; the curves in the Pareto plot are proxy-model scores, while the main table uses tuned full-size models.
- **Prototype app.** The Streamlit app is a prototype. Predictions are estimates, not a guarantee that a website is safe or unsafe. URL-only features can be evaded by attackers.

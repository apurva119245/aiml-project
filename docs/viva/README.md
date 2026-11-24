# Viva preparation guides

One guide per team member, matched to the responsibilities in the project proposal.

| Member | Responsibility in the proposal | Guide |
|---|---|---|
| Aryan Kumar | Dataset preparation, URL feature extraction, Logistic Regression baseline | [aryan_kumar.md](aryan_kumar.md) |
| Akash Malagatti | Random Forest model training and feature selection using training and validation data | [akash_malagatti.md](akash_malagatti.md) |
| Apurva Jha | Model evaluation, performance comparison, Streamlit interface for URL prediction | [apurva_jha.md](apurva_jha.md) |

## How to use these guides

1. Everyone reads section 2 of their own guide ("The project in two minutes"). It is the same in all three
   guides. Any member can be asked for the big picture.
2. Read your own guide fully, then skim the other two. Examiners often ask one member about another
   member's part to check that the team understands the whole project.
3. Practise the questions out loud. The answers here are short on purpose: say them in your own words.
4. Every number in these guides comes from the project's generated results (`RESULTS.md`,
   `results/*.csv`, `results/ablation/`) as of the final run. If the pipeline is rerun, check the
   numbers again against `RESULTS.md` before the viva.

## Three things the whole team must agree on before the viva

- **What is new:** CAFS, a feature selector that trades validation macro-F1 against the *measured*
  time each feature takes to compute. It is compared fairly with mutual information, RFE,
  permutation importance, L1 and random subsets.
- **The honest headline:**
  - On the full dataset all selectors look alike, because the data has a shortcut: legitimate URLs
    are almost all bare homepages.
  - With the shortcut features removed (the ablation, `RESULTS.md` section 13), CAFS gives the best
    accuracy-cost trade-off:
    - For Logistic Regression, this is statistically significant on both accuracy and cost.
    - For Random Forest, CAFS is significantly cheaper and the most accurate selector on 9 of 10
      seeds, but the accuracy lead is not significant (p = 0.084).
- **The known weaknesses:**
  - End-to-end time savings are small (2-16%) because running the model dominates.
  - The cheap features CAFS picks are fragile: appending a harmless `?utm_source=newsletter` makes
    the CAFS models flag every legitimate URL.

  Say these openly. A weakness you found yourselves is worth more than one the examiner finds.

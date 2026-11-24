# Leakage report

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

### Top 20 domains

| Domain | Rows | Phishing share |
|---|---:|---:|
| johnmccrea.com | 688 | 1.00 |
| cumpar-auto-orice-tip.ro | 686 | 1.00 |
| amwebsolution.com | 685 | 1.00 |
| esalesin.com | 685 | 1.00 |
| uniformeslaamistad.com | 685 | 1.00 |
| iestpchincha.edu.pe | 685 | 1.00 |
| mugutu.com | 685 | 1.00 |
| powerforxes.shop | 685 | 1.00 |
| amazonscouts.com | 680 | 1.00 |
| veritas.org.ng | 642 | 1.00 |
| healthnlife.pk | 467 | 1.00 |
| 147.45.44.104 | 466 | 1.00 |
| bitbucket.org | 441 | 1.00 |
| 141.98.11.136 | 195 | 1.00 |
| discordapp.com | 169 | 1.00 |
| githubusercontent.com | 157 | 1.00 |
| wikipedia.org | 102 | 0.00 |
| google.com | 100 | 0.92 |
| stackoverflow.com | 100 | 0.00 |
| duckdns.org | 99 | 0.99 |

## Temporal test

The dataset has no timestamp column, so a temporal (time-ordered) test is not supported. No time ordering was fabricated.

## Primary split check (protocol=grouped, seed=42)

- Shared domains train/val, train/test, val/test: 0, 0, 0 (asserted zero)
- Sizes: train 69431 (70.0%), val 14880 (15.0%), test 14880 (15.0%)
- Phishing ratio: train 0.623, val 0.623, test 0.623

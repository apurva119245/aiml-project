# Dataset card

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

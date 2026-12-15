# Table S39. Masking of 2-10 day same-cell recurrences

## Rows masked from the ignition sample

| Split | Region | Original rows | Positive rows | Masked rows | % masked |
|---|---|---:|---:|---:|---:|
| train | Chaco | 498762 | 45342 | 1172 | 0.23 |
| train | Oriental | 505219 | 45929 | 3978 | 0.79 |
| val | Chaco | 97383 | 8853 | 252 | 0.26 |
| val | Oriental | 91124 | 8284 | 525 | 0.58 |
| test | Chaco | 176616 | 16056 | 310 | 0.18 |
| test | Oriental | 199936 | 18176 | 995 | 0.50 |

## Model performance before and after masking (sampled test)

| Region | Model | Version | Cutoff | ROC-AUC | PR-AUC | BSS | ECE | Precision | Recall | F0.5 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Chaco | M2 | production | 0.2071 | 0.7996 | 0.2781 | 0.1089 | 0.0106 | 0.3346 | 0.2725 | 0.3200 |
| Chaco | M2 | masked_retrained | 0.2107 | 0.7992 | 0.2765 | 0.1085 | 0.0097 | 0.3331 | 0.2684 | 0.3178 |
| Chaco | M3 | production | 0.2218 | 0.8027 | 0.2859 | 0.1139 | 0.0084 | 0.3301 | 0.3030 | 0.3243 |
| Chaco | M3 | masked_retrained | 0.2385 | 0.8026 | 0.2859 | 0.1142 | 0.0083 | 0.3469 | 0.2672 | 0.3274 |
| Oriental | M2 | production | 0.1983 | 0.7420 | 0.2176 | 0.0652 | 0.0073 | 0.2650 | 0.1958 | 0.2475 |
| Oriental | M2 | masked_retrained | 0.1997 | 0.7423 | 0.2178 | 0.0657 | 0.0070 | 0.2628 | 0.2014 | 0.2477 |
| Oriental | M3 | production | 0.2186 | 0.7549 | 0.2379 | 0.0765 | 0.0087 | 0.3072 | 0.1859 | 0.2718 |
| Oriental | M3 | masked_retrained | 0.2163 | 0.7547 | 0.2371 | 0.0764 | 0.0082 | 0.2998 | 0.1991 | 0.2722 |

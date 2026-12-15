# Phase 1 results — Reviewer response R1 (`ENVSOFT-D-26-03919`)

Date: 2026-12-15. Scope: experiments that fix final numbers for the major-revision
response (code in `scripts/73_*.py`–`scripts/78_*.py`; canonical artifacts are
left untouched). New supplementary tables are numbered S38–S42 to avoid
collisions with the existing S33–S37 tables.

## 1. Permuted-label negative control ablation (R1, R2 #18)

Script: `scripts/73_ablation_control_permutado.py`  
Tables: `tablaS38_control_permutado_{semillas,familias,importancia}.csv/.md`

- The production permutation (seed 123, learner seed 42) reproduces test
  ROC-AUC = 0.6297 in Chaco and 0.5138 in Oriental.
- The excess is not stable across permutations: five permutation seeds give
  Chaco test ROC-AUC 0.5094–0.6297 (mean 0.5567) and Oriental 0.5138–0.5783
  (mean 0.5446).
- Removing monotonic constraints gives 0.6124 (Chaco) and 0.4817 (Oriental) at
  the production permutation, so the residual is not caused by a coded leak in
  the historical features.
- Feature-family ablation on the production permutation isolates static
  covariates as the source of the residual ranking. Single-feature permuted-label
  models reach test ROC-AUC 0.7538 (`dist_corredor_antropico_km`) and 0.7431
  (`densidad_hist_5km`) in Chaco, and 0.7141/0.6834 in Oriental; historical-prior
  and anthropogenic-access blocks alone reach 0.6798/0.6750 in Chaco.
  Test permutation importance ranks `densidad_hist_5km`, `dist_foco_hist_km`,
  `densidad_hist_10km`, `pct_agricultura_anual` and `borde_bosque_agro_pct`
  highest in Chaco.
- Interpretation: the >0.5 permuted-label AUC reflects spatial target clustering
  carried by strong static covariates combined with finite-sample tree fitting
  (and monotonic priors), not a deterministic temporal leakage path. The
  frozen-test unseen-cell drop already reported in Table S27 (M3 ROC-AUC
  0.8021→0.7841 Chaco; 0.7534→0.7148 Oriental) bounds the spatial
  inflation. The manuscript should report the seed range and static
  attribution, and avoid describing the control as deterministic evidence of
  no leakage.

## 2. Masking 2–10 day same-cell recurrences (R2 #12)

Script: `scripts/74_sensibilidad_enmascaramiento_recurrencias.py`  
Tables: `tablaS39_enmascaramiento_recurrencias*.csv/.md`

- Masked rows (same-cell thermal detection 2–10 days earlier): 5,150/1,003,981
  train (0.51%), 777/188,507 validation (0.41%), 1,305/376,552 test (0.35%).
  No sampled positive row was affected: under D2, positive detections recurring
  within 2–10 days are already unlabelled, while no-detection cell-days in that
  window were the contaminated negatives.
- Retraining M2/M3 on masked labels changed test ROC-AUC by ≤0.0004 in every
  region/model:
  - Chaco M3 0.8021→0.8020; M2 0.7991→0.7987.
  - Oriental M3 0.7534→0.7531; M2 0.7406→0.7409.
  Precision/recall/F0.5 changes are similarly negligible (Table S39).
- Manuscript correction: the D2 text/Figure 1 caption stating that recurring
  detections “remain candidate negatives” should be tightened: they are
  excluded from positive targets, and the intervening no-detection cell-days
  were candidate negatives; masking them has negligible effect.

## 3. M3/M2 routing diagnostic (R2 #19)

Script: `scripts/75_diagnostico_ruteo_m3_m2.py`  
Tables: `tablaS40_diagnostico_ruteo_{politicas,subgrupos}.csv/.md`

- Frozen-test sample metrics (F0.5 cutoff selected on 2023 validation):
  - Chaco: canonical routing ROC-AUC 0.8035, precision 0.3270, F0.5 0.3232;
    M3 alone 0.8021/0.3281/0.3228; M2 alone 0.7991/0.3327/0.3187.
  - Oriental: canonical routing 0.7502/0.3015/0.2679; M3 alone
    0.7534/0.3013/0.2680; M2 alone 0.7406/0.2609/0.2447.
- Fallback cells (`freq_hist_1km <= 0`) are 75.1% of Chaco test rows and 58.0%
  of Oriental test rows. Inside fallback cells M2 has slightly higher Chaco
  ROC-AUC than M3 (0.7841 vs 0.7806) but lower precision (0.339 vs 0.382); in
  Oriental M3 dominates both (0.7401 vs 0.7300). In non-fallback cells M3
  dominates in both regions. Mixing two separately calibrated scores creates a
  cross-subgroup offset that depresses aggregate precision/ranking.
- Alternative routing thresholds (fallback `freq <=1,2,3`) do not fix this;
  always-M3 improves Oriental ROC-AUC, while a simple 50:50 mean of M2 and M3
  gives the best Chaco test ROC-AUC (0.8041) and precision (0.3527). Recalibrating
  the combined score on validation cannot change ROC ranking (monotone
  calibration), so the operational choice is whether to retain the fallback,
  switch to M3 everywhere, or blend scores; the manuscript should state that
  the routed policy is not uniformly superior.

## 4. Asymmetric MapBiomas fuel-map lag (R2 #14)

Script: `scripts/76_cuantificar_rezago_mapbiomas.py`  
Tables: `tablaS41_rezago_mapbiomas_{cambios,sensibilidad}.csv/.md`

- Consecutive map change (2022→2023): mean absolute change in
  `pct_agricultura_anual` 1.40 pp (all cells; 6.24% of cells >5 pp),
  `pct_pastura_ganadera` 1.75 pp (7.65% >5 pp); Chaco dry forest −0.66 mean
  (mean absolute 1.40 pp, 5.67% >5 pp); Oriental humid forest −0.92 mean
  (mean absolute 1.44 pp, 6.74% >5 pp). Non-combustible flips are negligible
  (0.017%).
- Replacing the fuel block with the previous annual map (one extra lag year)
  shifts mean absolute probabilities by 0.0017–0.0031 and fuel features by
  0.76–1.45 pp, with ROC-AUC changes of −0.0024 to −0.0001 (Table S41). The
  asymmetric 2025 lag is real for frontier expansion but does not alter model
  rankings materially; quantify these bounds in Limitations.

## 5. Native x86_64 computational benchmark (R2 #16)

Scripts: `scripts/77_benchmark_x86_64.py`, `scripts/78_consolidar_benchmark_arquitectura.py`  
Tables: `tablaS42_benchmark_computacional_arquitectura.csv/.md`, plus
`tablaS42_benchmark_arm64_local.*` and `tablaS42_benchmark_x86_64_ubuntu.*`

National alert pipeline on 2024-09-09 (400,006 cells):

| Environment | Host | Ingestion (s) | Inference (s) | Bulletin (s) | Total (s) | Peak RSS (MB) |
|---|---|---:|---:|---:|---:|---:|
| Native arm64 | Apple M5 (local) | 1.425 | 0.538 | 0.024 | 1.987 | 1,588.7 |
| Native x86_64 | Ubuntu runner, AMD EPYC 7763 (GitHub Actions) | 4.772 | 1.567 | 0.059 | 6.398 | 1,529.1 |

The x86_64 measurement is native Linux x86_64 (not Rosetta translation) and
confirms sub-7 s end-to-end runtime and ~1.5 GB peak RSS on commodity server
hardware; the lockfile versions are identical across the two runs.

## Remaining phases

Phase 2 (Figures 1 and 300-dpi/font refresh; promote supplement tables to main
text) and Phase 3 (abstract/introduction rewrites, equations in Section 2,
FWI/INPE parameterization, causal discussion, references and responses) are not
started here.

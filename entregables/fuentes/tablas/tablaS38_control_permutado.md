# Table S38. Diagnostic ablation of the permuted-label control

## Seed sensitivity and monotonic constraints

| Region | Setting | Seed | Val AUC | Test AUC |
|---|---|---:|---:|---:|
| Chaco | monotone | 123 | 0.6215 | 0.6297 |
| Chaco | monotone | 1 | 0.5772 | 0.5759 |
| Chaco | monotone | 2 | 0.5082 | 0.5357 |
| Chaco | monotone | 3 | 0.5138 | 0.5329 |
| Chaco | monotone | 4 | 0.5069 | 0.5094 |
| Chaco | no_monotone | 123 | 0.6039 | 0.6124 |
| Oriental | monotone | 123 | 0.4982 | 0.5138 |
| Oriental | monotone | 1 | 0.5385 | 0.5349 |
| Oriental | monotone | 2 | 0.5283 | 0.5254 |
| Oriental | monotone | 3 | 0.5745 | 0.5706 |
| Oriental | monotone | 4 | 0.5891 | 0.5783 |
| Oriental | no_monotone | 123 | 0.4572 | 0.4817 |

## Feature-family ablations (seed 123)

| Region | Setting | Family | Features | Val AUC | Test AUC |
|---|---|---|---:|---:|---:|
| Chaco | leave_family_out | weather_dynamic | 18 | 0.6381 | 0.6452 |
| Chaco | only_family | weather_dynamic | 18 | 0.5005 | 0.5123 |
| Chaco | leave_family_out | fuel_static | 11 | 0.6163 | 0.6436 |
| Chaco | only_family | fuel_static | 11 | 0.5616 | 0.5715 |
| Chaco | leave_family_out | historical_prior | 5 | 0.5919 | 0.6108 |
| Chaco | only_family | historical_prior | 5 | 0.6715 | 0.6798 |
| Chaco | leave_family_out | calendar | 7 | 0.6283 | 0.6356 |
| Chaco | only_family | calendar | 7 | 0.5000 | 0.5000 |
| Chaco | leave_family_out | anthropogenic_access | 3 | 0.6072 | 0.6272 |
| Chaco | only_family | anthropogenic_access | 3 | 0.6526 | 0.6750 |
| Chaco | only_feature | densidad_hist_5km | 1 | 0.7337 | 0.7431 |
| Chaco | only_feature | dist_corredor_antropico_km | 1 | 0.7421 | 0.7538 |
| Chaco | only_feature | pct_bosque_seco | 1 | 0.5439 | 0.5496 |
| Chaco | only_feature | focalizacion_antropica_local | 1 | 0.5734 | 0.5839 |
| Chaco | only_feature | dia_del_anio | 1 | 0.5000 | 0.5000 |
| Oriental | leave_family_out | weather_dynamic | 18 | 0.5062 | 0.5125 |
| Oriental | only_family | weather_dynamic | 18 | 0.5103 | 0.5187 |
| Oriental | leave_family_out | fuel_static | 11 | 0.5128 | 0.5290 |
| Oriental | only_family | fuel_static | 11 | 0.4846 | 0.4885 |
| Oriental | leave_family_out | historical_prior | 6 | 0.4900 | 0.5039 |
| Oriental | only_family | historical_prior | 6 | 0.5325 | 0.5296 |
| Oriental | leave_family_out | calendar | 7 | 0.5022 | 0.5133 |
| Oriental | only_family | calendar | 7 | 0.5000 | 0.5000 |
| Oriental | leave_family_out | anthropogenic_access | 3 | 0.4917 | 0.5101 |
| Oriental | only_family | anthropogenic_access | 3 | 0.5787 | 0.5864 |
| Oriental | only_feature | densidad_hist_5km | 1 | 0.6769 | 0.6834 |
| Oriental | only_feature | dist_corredor_antropico_km | 1 | 0.7204 | 0.7141 |
| Oriental | only_feature | pct_bosque_humedo | 1 | 0.4948 | 0.4913 |
| Oriental | only_feature | focalizacion_antropica_local | 1 | 0.4996 | 0.5008 |
| Oriental | only_feature | dia_del_anio | 1 | 0.5000 | 0.5000 |

## Top test permutation importance of the permuted-label model

| Region | Feature | ΔAUC |
|---|---|---:|
| Chaco | `densidad_hist_5km` | 0.0449 |
| Chaco | `potencial_viento_cuadratico` | 0.0268 |
| Chaco | `dist_foco_hist_km` | 0.0209 |
| Chaco | `densidad_hist_10km` | 0.0173 |
| Chaco | `pct_agricultura_anual` | 0.0162 |
| Chaco | `borde_bosque_agro_pct` | 0.0141 |
| Chaco | `presion_quema_pastura` | 0.0094 |
| Chaco | `dist_corredor_antropico_km` | 0.0093 |
| Chaco | `viento_max_kmh` | 0.0070 |
| Chaco | `interaccion_acceso_vpd` | 0.0062 |
| Oriental | `riesgo_estero_seco` | 0.0092 |
| Oriental | `dist_corredor_antropico_km` | 0.0089 |
| Oriental | `freq_hist_1km` | 0.0077 |
| Oriental | `isi` | 0.0073 |
| Oriental | `interaccion_acceso_vpd` | 0.0073 |
| Oriental | `deficit_hidrico_acumulado` | 0.0060 |
| Oriental | `pct_desmonte_t1` | 0.0050 |
| Oriental | `swvl1_m3m3` | 0.0047 |
| Oriental | `densidad_hist_5km` | 0.0047 |
| Oriental | `vpd_max_kpa` | 0.0045 |

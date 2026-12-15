"""Script 73 (R1 / R2 #18): diagnostic ablation of the permuted-label control.

The negative control in ``scripts/60_control_negativo_permutacion.py`` trains
M3 on permuted training labels and still obtains ROC-AUC > 0.5 in the Chaco.
This script isolates whether that residual ranking is driven by a specific
static covariate, by the monotonic physical constraints, or by seed-specific
noise. It runs:

1. Five independent label permutations (including the production seed 123).
2. Leave-one-family-out and single-family refits on the production
   permutation, to identify which feature blocks transmit the residual signal.
3. A no-monotone-constraint control.
4. Permutation importance of the permuted-label model on the test set.

All outputs are supplementary sensitivity tables; no canonical artifact is
overwritten.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
import pandas as pd
import polars as pl
import lightgbm as lgb
from sklearn.metrics import roc_auc_score

from src.constantes import DIR_PROCESSED, DIR_TABLAS
from src.modelo import (
    FEATURES_HIBRIDO_CHACO,
    FEATURES_HIBRIDO_ORIENTAL,
    obtener_restricciones_monotonas,
    preparar_matrices_xy,
)

SEEDS = [123, 1, 2, 3, 4]

FAMILIAS = {
    "weather_dynamic": [
        "temp_max_c", "temp_min_c", "rango_termico_diario", "vpd_max_kpa",
        "deficit_hidrico_acumulado", "precipitacion_mm", "precipitacion_48h_mm",
        "dias_secos_consecutivos", "viento_max_kmh", "potencial_viento_cuadratico",
        "interaccion_viento_vpd", "ffmc", "isi", "swvl1_m3m3", "fdd_heladas_60d",
        "deficit_hidro_60d", "riesgo_estero_seco", "combustible_curado_helada",
    ],
    "fuel_static": [
        "pct_pastura_ganadera", "pct_agricultura_anual", "pct_plantacion_forestal",
        "pct_sabana_pastizal", "pct_humedal_palmar", "pct_bosque_seco",
        "pct_bosque_humedo", "indice_ecotono", "borde_bosque_agro_pct",
        "pct_desmonte_t1", "pct_desmonte_t2", "presion_desmonte_vpd",
    ],
    "historical_prior": [
        "dist_foco_hist_km", "densidad_hist_25km", "densidad_hist_5km",
        "densidad_hist_10km", "freq_hist_1km", "focalizacion_antropica_local",
    ],
    "calendar": [
        "dia_semana", "es_fin_de_semana", "mes", "dia_del_anio",
        "doy_sin", "doy_cos", "temporada_quema_ganadera",
    ],
    "anthropogenic_access": [
        "dist_corredor_antropico_km", "presion_quema_pastura",
        "interaccion_acceso_vpd",
    ],
}


def _params(seed: int, features: list[str], region: str, monotone: bool) -> dict:
    p = {
        "objective": "binary",
        "metric": ["auc", "binary_logloss"],
        "boosting_type": "gbdt",
        "learning_rate": 0.03,
        "num_leaves": 23 if region == "Chaco" else 31,
        "max_depth": 5,
        "min_child_samples": 20 if region == "Chaco" else 10,
        "scale_pos_weight": 1.0 if region == "Chaco" else 2.0,
        "feature_fraction": 0.8,
        "bagging_fraction": 0.8,
        "bagging_freq": 1,
        "lambda_l1": 0.2,
        "lambda_l2": 1.0,
        # Keep the learner seed fixed (42, as in scripts/60); only the label
        # permutation seed varies across the control replicates.
        "random_state": 42,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": 1,
        "verbose": -1,
    }
    if monotone:
        p["monotone_constraints"] = obtener_restricciones_monotonas(features)
    return p


def _fit(Xtr, ytr, Xval, yval, features, region, seed, monotone=True):
    """Mirror src.modelo.entrenar_modelo_lightgbm but allow feature subsets."""
    dtrain = lgb.Dataset(Xtr, label=ytr, feature_name=features, free_raw_data=False)
    dval = lgb.Dataset(Xval, label=yval, reference=dtrain, feature_name=features, free_raw_data=False)
    b = lgb.train(
        _params(seed, features, region, monotone),
        dtrain,
        num_boost_round=45 if region == "Chaco" else 60,
        valid_sets=[dtrain, dval],
        valid_names=["train", "val"],
        callbacks=[lgb.log_evaluation(period=0)],
    )
    return b


def _subset(X, features, keep):
    idx = [features.index(f) for f in keep]
    return X[:, idx]


def main() -> None:
    DIR_TABLAS.mkdir(parents=True, exist_ok=True)
    seed_rows = []
    family_rows = []
    importance_rows = []

    for region in ("Chaco", "Oriental"):
        tr = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "train_ignicion.parquet").filter(pl.col("region") == region)
        va = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "val_ignicion.parquet").filter(pl.col("region") == region)
        te = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "test_ignicion.parquet").filter(pl.col("region") == region)
        Xtr, ytr, feats = preparar_matrices_xy(tr, region, modo="hibrido")
        Xva, yva, _ = preparar_matrices_xy(va, region, modo="hibrido")
        Xte, yte, _ = preparar_matrices_xy(te, region, modo="hibrido")

        # 1. Seed sensitivity and monotone-constraint control.
        for seed in SEEDS:
            y_perm = np.random.default_rng(seed).permutation(ytr)
            b = _fit(Xtr, y_perm, Xva, yva, feats, region, seed, monotone=True)
            auc_val = float(roc_auc_score(yva, b.predict(Xva)))
            auc_test = float(roc_auc_score(yte, b.predict(Xte)))
            seed_rows.append({
                "region": region, "permutation_seed": seed,
                "val_auc": round(auc_val, 4), "test_auc": round(auc_test, 4),
                "setting": "monotone",
            })
            print(f"{region} seed={seed} val={auc_val:.4f} test={auc_test:.4f}", flush=True)

        y_perm123 = np.random.default_rng(123).permutation(ytr)
        b_nomono = _fit(Xtr, y_perm123, Xva, yva, feats, region, 123, monotone=False)
        seed_rows.append({
            "region": region, "permutation_seed": 123,
            "val_auc": round(float(roc_auc_score(yva, b_nomono.predict(Xva))), 4),
            "test_auc": round(float(roc_auc_score(yte, b_nomono.predict(Xte))), 4),
            "setting": "no_monotone",
        })

        b_perm = _fit(Xtr, y_perm123, Xva, yva, feats, region, 123, monotone=True)

        # 2. Feature-family ablations on the production permutation.
        for familia, cols in FAMILIAS.items():
            cols = [c for c in cols if c in feats]
            keep = [f for f in feats if f not in cols]
            # Leave-one-family-out refit.
            b = _fit(
                _subset(Xtr, feats, keep), y_perm123,
                _subset(Xva, feats, keep), yva, keep, region, 123, monotone=True,
            )
            family_rows.append({
                "region": region, "setting": "leave_family_out", "family": familia,
                "n_features": len(cols),
                "val_auc": round(float(roc_auc_score(yva, b.predict(_subset(Xva, feats, keep)))), 4),
                "test_auc": round(float(roc_auc_score(yte, b.predict(_subset(Xte, feats, keep)))), 4),
            })
            # Single-family-only model (keeps monotone constraints for that block).
            b = _fit(
                _subset(Xtr, feats, cols), y_perm123,
                _subset(Xva, feats, cols), yva, cols, region, 123, monotone=True,
            )
            family_rows.append({
                "region": region, "setting": "only_family", "family": familia,
                "n_features": len(cols),
                "val_auc": round(float(roc_auc_score(yva, b.predict(_subset(Xva, feats, cols)))), 4),
                "test_auc": round(float(roc_auc_score(yte, b.predict(_subset(Xte, feats, cols)))), 4),
            })
            print(f"{region} family={familia} done", flush=True)

        # Single-feature-only control for the strongest static predictors.
        for f in ["densidad_hist_5km", "dist_corredor_antropico_km", "pct_bosque_seco",
                  "pct_bosque_humedo", "focalizacion_antropica_local", "dia_del_anio"]:
            if f not in feats:
                continue
            b = _fit(
                _subset(Xtr, feats, [f]), y_perm123,
                _subset(Xva, feats, [f]), yva, [f], region, 123, monotone=True,
            )
            family_rows.append({
                "region": region, "setting": "only_feature", "family": f,
                "n_features": 1,
                "val_auc": round(float(roc_auc_score(yva, b.predict(_subset(Xva, feats, [f])))), 4),
                "test_auc": round(float(roc_auc_score(yte, b.predict(_subset(Xte, feats, [f])))), 4),
            })

        # 3. Test-set permutation importance of the permuted-label model.
        base = float(roc_auc_score(yte, b_perm.predict(Xte)))
        rng = np.random.default_rng(42)
        for j, f in enumerate(feats):
            drops = []
            for _ in range(5):
                Xp = Xte.copy()
                Xp[:, j] = rng.permutation(Xp[:, j])
                drops.append(base - float(roc_auc_score(yte, b_perm.predict(Xp))))
            importance_rows.append({
                "region": region, "feature": f,
                "delta_auc": round(float(np.mean(drops)), 6),
            })

    df_seed = pd.DataFrame(seed_rows)
    df_family = pd.DataFrame(family_rows)
    df_imp = pd.DataFrame(importance_rows).sort_values(["region", "delta_auc"], ascending=[True, False])
    df_seed.to_csv(DIR_TABLAS / "tablaS38_control_permutado_semillas.csv", index=False)
    df_family.to_csv(DIR_TABLAS / "tablaS38_control_permutado_familias.csv", index=False)
    df_imp.to_csv(DIR_TABLAS / "tablaS38_control_permutado_importancia.csv", index=False)

    lines = ["# Table S38. Diagnostic ablation of the permuted-label control", "",
             "## Seed sensitivity and monotonic constraints", "",
             "| Region | Setting | Seed | Val AUC | Test AUC |", "|---|---|---:|---:|---:|"]
    for r in df_seed.itertuples(index=False):
        lines.append(f"| {r.region} | {r.setting} | {r.permutation_seed} | {r.val_auc:.4f} | {r.test_auc:.4f} |")
    lines += ["", "## Feature-family ablations (seed 123)", "",
              "| Region | Setting | Family | Features | Val AUC | Test AUC |", "|---|---|---|---:|---:|---:|"]
    for r in df_family.itertuples(index=False):
        lines.append(f"| {r.region} | {r.setting} | {r.family} | {r.n_features} | {r.val_auc:.4f} | {r.test_auc:.4f} |")
    lines += ["", "## Top test permutation importance of the permuted-label model", "",
              "| Region | Feature | ΔAUC |", "|---|---|---:|"]
    for r in df_imp.groupby("region").head(10).itertuples(index=False):
        lines.append(f"| {r.region} | `{r.feature}` | {r.delta_auc:.4f} |")
    (DIR_TABLAS / "tablaS38_control_permutado.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved Table S38 diagnostics.")


if __name__ == "__main__":
    main()

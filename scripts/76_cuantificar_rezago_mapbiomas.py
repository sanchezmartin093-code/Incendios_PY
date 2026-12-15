"""Script 76 (R2 #14): quantify the asymmetric MapBiomas fuel-map lag.

MapBiomas Paraguay Collection 2 ends in 2023, so the modelling table uses a
one-year lag for 2018-2024 and a two-year lag for 2025. This script:

1. Quantifies map-to-map change in fuel fractions between the last consecutive
   maps available (2021->2022 and 2022->2023), globally by region and for
   agricultural-frontier cells.
2. Re-scores the frozen M3 model after replacing the fuel block with the
   previous annual map (an extra lag year), on 2023 validation and on the
   2024 test (where the production map is 2023 and the alternative is 2022).
   This measures the score/metric sensitivity to the asymmetric lag without
   retraining or touching frozen artifacts.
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
from sklearn.metrics import average_precision_score, roc_auc_score

from src.constantes import DIR_MODELOS, DIR_PROCESSED, DIR_TABLAS
from src.espaciotemporal import calcular_indice_ecotono
from src.metricas import calcular_brier_score, calcular_brier_skill_score
from src.modelo import cargar_modelo_y_calibrador, predecir_probabilidad, preparar_matrices_xy

FUEL_COLS = [
    "pct_pastura", "pct_pastura_ganadera", "pct_agricultura_anual",
    "pct_plantacion_forestal", "pct_sabana_pastizal", "pct_bosque_seco",
    "pct_bosque_humedo", "pct_humedal_palmar", "pct_no_combustible",
    "borde_bosque_agro_pct", "es_combustible",
]


def _recompute_derived(df: pl.DataFrame) -> pl.DataFrame:
    df = df.with_columns(calcular_indice_ecotono(df))
    return df.with_columns([
        (
            (pl.col("pct_pastura_ganadera") / 100.0) * pl.col("vpd_max_kpa")
            * pl.when(pl.col("mes").is_in([8, 9, 10])).then(1.5).otherwise(0.5)
        ).cast(pl.Float32).alias("presion_quema_pastura"),
        (
            (pl.col("pct_humedal_palmar") / 100.0)
            * pl.when(pl.col("deficit_hidro_60d") > 0.0)
            .then(pl.col("deficit_hidro_60d")).otherwise(0.0)
        ).cast(pl.Float32).alias("riesgo_estero_seco"),
        (
            ((pl.col("pct_pastura_ganadera") + pl.col("pct_sabana_pastizal")) / 100.0)
            * pl.col("fdd_heladas_60d")
        ).cast(pl.Float32).alias("combustible_curado_helada"),
    ])


def _swap_fuel(df: pl.DataFrame, combustible: pl.DataFrame, mapa_alt: int) -> pl.DataFrame:
    alt = (
        combustible.filter(pl.col("anio_mapa") == mapa_alt)
        .unique(subset=["cell_id"], keep="first")
        .select(["cell_id"] + FUEL_COLS)
    )
    base = df.drop([c for c in FUEL_COLS if c in df.columns])
    out = base.join(alt, on="cell_id", how="left")
    return _recompute_derived(out)


def _map_difference(c: pl.DataFrame, grilla: pl.DataFrame, desmonte: pl.DataFrame, anio_a: int, anio_b: int) -> list[dict]:
    cols = ["pct_agricultura_anual", "pct_bosque_seco", "pct_bosque_humedo", "pct_pastura_ganadera", "es_combustible"]
    a = (
        c.filter(pl.col("anio_mapa") == anio_a).unique(subset=["cell_id"], keep="first")
        .select(["cell_id"] + cols).rename({col: f"{col}_a" for col in cols})
    )
    b = (
        c.filter(pl.col("anio_mapa") == anio_b).unique(subset=["cell_id"], keep="first")
        .select(["cell_id"] + cols).rename({col: f"{col}_b" for col in cols})
    )
    h = desmonte.filter(pl.col("anio") == anio_b).select(["cell_id", "pct_desmonte_t1"])
    d = a.join(b, on="cell_id").join(grilla.select(["cell_id", "region"]), on="cell_id").join(h, on="cell_id", how="left")
    d = d.with_columns((pl.col("pct_desmonte_t1").fill_null(0) > 0).alias("frontier"))
    rows = []
    for region in ("Chaco", "Oriental", "All"):
        sub_r = d if region == "All" else d.filter(pl.col("region") == region)
        for stratum, sub in (("all", sub_r), ("frontier_loss_gt0", sub_r.filter(pl.col("frontier")))):
            for col in ["pct_agricultura_anual", "pct_bosque_seco", "pct_bosque_humedo", "pct_pastura_ganadera"]:
                if sub.height == 0:
                    continue
                delta = sub[f"{col}_b"] - sub[f"{col}_a"]
                rows.append({
                    "pair": f"{anio_a}->{anio_b}", "region": region, "stratum": stratum,
                    "variable": col, "n_cells": sub.height,
                    "mean_delta_pp": round(float(delta.mean()), 3),
                    "mean_abs_delta_pp": round(float(delta.abs().mean()), 3),
                    "p95_abs_delta_pp": round(float(delta.abs().quantile(0.95)), 3),
                    "pct_cells_abs_gt_5pp": round(100.0 * float((delta.abs() > 5).mean()), 2),
                })
            if sub.height == 0:
                continue
            flips = sub["es_combustible_a"] != sub["es_combustible_b"]
            rows.append({
                "pair": f"{anio_a}->{anio_b}", "region": region, "stratum": stratum,
                "variable": "es_combustible_flip", "n_cells": sub.height,
                "mean_delta_pp": np.nan, "mean_abs_delta_pp": np.nan, "p95_abs_delta_pp": np.nan,
                "pct_cells_abs_gt_5pp": round(100.0 * float(flips.mean()), 3),
            })
    return rows


def main() -> None:
    DIR_TABLAS.mkdir(parents=True, exist_ok=True)
    combustible = pl.read_parquet(DIR_PROCESSED / "combustible_mapbiomas_1km_anual.parquet")
    grilla = pl.read_parquet(DIR_PROCESSED / "grilla_nacional_1km.parquet", columns=["cell_id", "region"])
    desmonte = pl.read_parquet(DIR_PROCESSED / "desmonte_hansen_1km.parquet", columns=["cell_id", "anio", "pct_desmonte_t1"])

    diff_rows = []
    diff_rows.extend(_map_difference(combustible, grilla, desmonte, 2021, 2022))
    diff_rows.extend(_map_difference(combustible, grilla, desmonte, 2022, 2023))
    df_diff = pd.DataFrame(diff_rows)
    df_diff.to_csv(DIR_TABLAS / "tablaS41_rezago_mapbiomas_cambios.csv", index=False)

    # Score sensitivity: compare production fuel map with one additional lag.
    score_rows = []
    for region in ("Chaco", "Oriental"):
        lower = region.lower()
        b, c = cargar_modelo_y_calibrador(
            DIR_MODELOS / f"lightgbm_hibrido_{lower}.booster",
            DIR_MODELOS / "calibradores" / f"calibrador_hibrido_{lower}.joblib",
        )
        for split_name, path, mapa_alt, ver in [
            ("val_2023", DIR_PROCESSED / "targets_poblacionales" / "val_ignicion.parquet", 2021, "lag1_to_lag2"),
            ("test_2024", DIR_PROCESSED / "targets_poblacionales" / "test_ignicion.parquet", 2022, "lag1_to_lag2"),
            ("test_2025", DIR_PROCESSED / "targets_poblacionales" / "test_ignicion.parquet", 2021, "lag2_to_lag3"),
        ]:
            df = pl.read_parquet(path).filter(pl.col("region") == region)
            if split_name == "test_2024":
                df = df.filter(pl.col("fecha").str.slice(0, 4) == "2024")
            if split_name == "test_2025":
                df = df.filter(pl.col("fecha").str.slice(0, 4) == "2025")
            df_alt = _swap_fuel(df, combustible, mapa_alt)
            X0, y, feats = preparar_matrices_xy(df, region, modo="hibrido")
            X1, y1, _ = preparar_matrices_xy(df_alt, region, modo="hibrido")
            assert np.array_equal(y, y1)
            p0 = predecir_probabilidad(b, c, X0)
            p1 = predecir_probabilidad(b, c, X1)
            # Fuel feature shift averaged across MapBiomas fuel variables.
            fuel_feats = [f for f in [
                "pct_pastura_ganadera", "pct_agricultura_anual", "pct_plantacion_forestal",
                "pct_sabana_pastizal", "pct_humedal_palmar", "pct_bosque_seco",
                "pct_bosque_humedo", "indice_ecotono", "borde_bosque_agro_pct",
            ] if f in feats]
            deltas = []
            for f in fuel_feats:
                j = feats.index(f)
                deltas.append(np.abs(X1[:, j] - X0[:, j]))
            mad_pp = float(np.mean(deltas)) if deltas else np.nan
            score_rows.append({
                "region": region, "split": split_name, "version": ver,
                "n": int(len(y)), "n_pos": int(y.sum()),
                "alternate_map_year": mapa_alt,
                "roc_original": round(float(roc_auc_score(y, p0)), 4),
                "roc_alternate": round(float(roc_auc_score(y, p1)), 4),
                "delta_roc": round(float(roc_auc_score(y, p1) - roc_auc_score(y, p0)), 4),
                "pr_auc_original": round(float(average_precision_score(y, p0)), 4),
                "pr_auc_alternate": round(float(average_precision_score(y, p1)), 4),
                "brier_original": round(float(calcular_brier_score(y, p0)), 6),
                "brier_alternate": round(float(calcular_brier_score(y, p1)), 6),
                "bss_original": round(float(calcular_brier_skill_score(y, p0)), 4),
                "bss_alternate": round(float(calcular_brier_skill_score(y, p1)), 4),
                "mean_abs_prob_change": round(float(np.mean(np.abs(p1 - p0))), 6),
                "p95_abs_prob_change": round(float(np.quantile(np.abs(p1 - p0), 0.95)), 6),
                "mean_abs_fuel_feature_change_pp": round(mad_pp, 3),
            })
            print(region, split_name, ver, score_rows[-1]["delta_roc"], flush=True)

    df_score = pd.DataFrame(score_rows)
    df_score.to_csv(DIR_TABLAS / "tablaS41_rezago_mapbiomas_sensibilidad.csv", index=False)

    lines = ["# Table S41. Asymmetric lag of MapBiomas annual fuel maps", "",
             "## Consecutive map-to-map change (percentage points over 1 km² cells)", "",
             "| Pair | Region | Stratum | Variable | n | Mean delta (pp) | Mean abs delta (pp) | p95 abs delta (pp) | % cells >5 pp |",
             "|---|---|---|---|---:|---:|---:|---:|---:|"]
    for r in df_diff.itertuples(index=False):
        lines.append(
            f"| {r.pair} | {r.region} | {r.stratum} | {r.variable} | {r.n_cells} | "
            f"{r.mean_delta_pp} | {r.mean_abs_delta_pp} | {r.p95_abs_delta_pp} | {r.pct_cells_abs_gt_5pp} |"
        )
    lines += ["", "## Score sensitivity to replacing the fuel block with the previous annual map", "",
              "| Region | Split | Version | Alt map | n | ROC orig | ROC alt | Delta ROC | PR orig | PR alt | Mean abs prob change | Mean abs fuel change (pp) |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in df_score.itertuples(index=False):
        lines.append(
            f"| {r.region} | {r.split} | {r.version} | {r.alternate_map_year} | {r.n} | "
            f"{r.roc_original:.4f} | {r.roc_alternate:.4f} | {r.delta_roc:+.4f} | "
            f"{r.pr_auc_original:.4f} | {r.pr_auc_alternate:.4f} | "
            f"{r.mean_abs_prob_change:.5f} | {r.mean_abs_fuel_feature_change_pp:.3f} |"
        )
    (DIR_TABLAS / "tablaS41_rezago_mapbiomas.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved Table S41.")


if __name__ == "__main__":
    main()

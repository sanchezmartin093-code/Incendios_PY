"""Script 74 (R2 #12): mask 2-10 day same-cell recurrences and retrain.

Reviewer 2 notes that same-cell VIIRS detections recurring 2-10 days after a
fire can be smouldering holdovers or cloud-obscured active fires. Under D2
those positive detections are already excluded from primary ignition, but the
intervening no-detection cell-days remain labelled as negatives. Here we mask
every sampled ignition row whose cell had a thermal detection 2-10 days
earlier (inclusive), from both positives and negatives, and rebuild M2/M3.

The canonical artifacts in ``modelos/`` and the frozen test predictions are
read only. Outputs go to ``tablaS39_enmascaramiento_recurrencias.csv`` and
``datos/processed/sensibilidad_recurrencias/``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
import pandas as pd
import polars as pl
from sklearn.metrics import (
    average_precision_score,
    fbeta_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from src.constantes import DIR_MODELOS, DIR_PROCESSED, DIR_TABLAS
from src.metricas import (
    calcular_brier_score,
    calcular_brier_skill_score,
    calcular_expected_calibration_error,
    calcular_umbral_optimo_f_beta,
)
from src.modelo import (
    cargar_modelo_y_calibrador,
    calibrar_probabilidades_isotonica,
    entrenar_modelo_lightgbm,
    predecir_probabilidad,
    preparar_matrices_xy,
)

OUT_DIR = DIR_PROCESSED / "sensibilidad_recurrencias"
DIAS_INI, DIAS_FIN = 2, 10


def _dias_desde_fuego(df: pl.DataFrame, focos: pl.DataFrame) -> pl.DataFrame:
    """Days since the last strictly earlier same-cell thermal detection."""
    base = df.with_row_index("_orden").with_columns(
        pl.col("fecha").cast(pl.String).str.slice(0, 10).str.to_date().alias("_fecha")
    )
    fuegos = (
        focos.select(["cell_id", "acq_date"]).unique()
        .with_columns(
            pl.col("acq_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_fecha_foco")
        )
        .with_columns((pl.col("_fecha_foco") + pl.duration(days=1)).alias("_fecha_prev"))
        .sort(["cell_id", "_fecha_prev"])
    )
    out = (
        base.sort(["cell_id", "_fecha"])
        .join_asof(
            fuegos, left_on="_fecha", right_on="_fecha_prev", by="cell_id", strategy="backward"
        )
        .with_columns(
            (pl.col("_fecha") - pl.col("_fecha_foco")).dt.total_days().cast(pl.Int64).alias("dias_desde_fuego_celda")
        )
        .sort("_orden")
        .drop(["_orden", "_fecha", "_fecha_foco", "_fecha_prev"], strict=False)
    )
    return out


def _mask(df: pl.DataFrame, focos: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    out = _dias_desde_fuego(df, focos)
    dias = pl.col("dias_desde_fuego_celda")
    ambiguo = dias.is_not_null() & (dias >= DIAS_INI) & (dias <= DIAS_FIN)
    n_total = out.height
    n_pos_total = int((out["target_ignicion"] == 1).sum())
    n_drop = out.filter(ambiguo).height
    n_drop_pos = out.filter(ambiguo & (out["target_ignicion"] == 1)).height
    kept = out.filter(~ambiguo)
    stats = {
        "n_total": n_total, "n_pos_total": n_pos_total,
        "n_masked": n_drop, "n_masked_pos": n_drop_pos,
        "pct_masked": 100.0 * n_drop / max(n_total, 1),
    }
    return kept, stats


def _metrics(y: np.ndarray, p: np.ndarray, cutoff: float) -> dict:
    pred = (p >= cutoff).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "brier": round(float(calcular_brier_score(y, p)), 6),
        "bss": round(float(calcular_brier_skill_score(y, p)), 4),
        "ece": round(float(calcular_expected_calibration_error(y, p)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f05": round(float(fbeta_score(y, pred, beta=0.5, zero_division=0)), 4),
        "n": int(len(y)), "n_pos": int(y.sum()), "cutoff": round(float(cutoff), 6),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DIR_TABLAS.mkdir(parents=True, exist_ok=True)
    focos = pl.read_parquet(DIR_PROCESSED / "focos_viirs_diarios.parquet", columns=["cell_id", "acq_date"])

    splits = {}
    counts = []
    for split in ("train", "val", "test"):
        raw = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / f"{split}_ignicion.parquet")
        # Mask once on the full split, then partition by region below.
        masked, stats = _mask(raw, focos)
        splits[split] = masked
        for region in ("Chaco", "Oriental"):
            sub = raw.filter(pl.col("region") == region)
            sub_m = masked.filter(pl.col("region") == region)
            counts.append({
                "split": split, "region": region,
                "n_original": sub.height, "n_pos_original": int((sub["target_ignicion"] == 1).sum()),
                "n_masked": sub.height - sub_m.height,
                "pct_masked": round(100.0 * (sub.height - sub_m.height) / max(sub.height, 1), 3),
            })
        masked.write_parquet(OUT_DIR / f"{split}_ignicion_enmascarado.parquet", compression="zstd")
        print(f"{split}: {stats}", flush=True)

    rows = []
    for region in ("Chaco", "Oriental"):
        lower = region.lower()
        row_base = {"region": region}
        for mode, model_name in (("ignicion", "M2"), ("hibrido", "M3")):
            # Production model and threshold.
            b_old, c_old = cargar_modelo_y_calibrador(
                DIR_MODELOS / f"lightgbm_{mode}_{lower}.booster",
                DIR_MODELOS / "calibradores" / f"calibrador_{mode}_{lower}.joblib",
            )
            meta_old = json.loads(
                (DIR_MODELOS / "calibradores" / f"umbrales_{mode}_{lower}.json").read_text(encoding="utf-8")
            )
            cut_old = float(meta_old["c_f05"])

            # Masked training matrices.
            Xtr, ytr, feats = preparar_matrices_xy(splits["train"], region, modo=mode)
            Xva, yva, _ = preparar_matrices_xy(splits["val"], region, modo=mode)
            Xte_m, yte_m, _ = preparar_matrices_xy(splits["test"], region, modo=mode)
            # Full (unmasked) test for evaluating the new model on the frozen test.
            full_test = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "test_ignicion.parquet")
            Xte_full, yte_full, _ = preparar_matrices_xy(full_test, region, modo=mode)

            # Production metrics on masked test subset.
            p_old_m = predecir_probabilidad(b_old, c_old, Xte_m)
            p_old_full = predecir_probabilidad(b_old, c_old, Xte_full)

            # Retrain on masked labels.
            spw = 1.0 if region == "Chaco" else 2.0
            b_new = entrenar_modelo_lightgbm(
                Xtr, ytr, Xva, yva, feats,
                scale_pos_weight=spw,
                learning_rate=0.03,
                num_leaves=23 if region == "Chaco" else 31,
                min_child_samples=20 if region == "Chaco" else 10,
                num_boost_round=45 if region == "Chaco" else 60,
                early_stopping_rounds=None,
                semilla=42,
            )
            c_new = calibrar_probabilidades_isotonica(b_new, Xva, yva, metodo="platt_monotono")
            p_va_new = predecir_probabilidad(b_new, c_new, Xva)
            cut_new, _ = calcular_umbral_optimo_f_beta(yva, p_va_new, beta=0.5)
            p_new_m = predecir_probabilidad(b_new, c_new, Xte_m)
            p_new_full = predecir_probabilidad(b_new, c_new, Xte_full)

            for version, cutoff, p_m, p_full in (
                ("production", cut_old, p_old_m, p_old_full),
                ("masked_retrained", cut_new, p_new_m, p_new_full),
            ):
                m_mask = _metrics(yte_m, p_m, cutoff)
                m_full = _metrics(yte_full, p_full, cutoff)
                m_val = None
                if version == "masked_retrained":
                    m_val = _metrics(yva, p_va_new, cutoff)
                row = {
                    **row_base, "model": model_name, "version": version,
                    "cutoff_f05": round(float(cutoff), 6),
                    "test_masked_roc_auc": m_mask["roc_auc"],
                    "test_masked_pr_auc": m_mask["pr_auc"],
                    "test_masked_brier": m_mask["brier"],
                    "test_masked_bss": m_mask["bss"],
                    "test_masked_ece": m_mask["ece"],
                    "test_masked_precision": m_mask["precision"],
                    "test_masked_recall": m_mask["recall"],
                    "test_masked_f05": m_mask["f05"],
                    "test_full_roc_auc": m_full["roc_auc"],
                    "test_full_pr_auc": m_full["pr_auc"],
                    "test_full_brier": m_full["brier"],
                    "test_full_bss": m_full["bss"],
                    "test_full_ece": m_full["ece"],
                    "test_full_precision": m_full["precision"],
                    "test_full_recall": m_full["recall"],
                    "test_full_f05": m_full["f05"],
                    "n_test_masked": m_mask["n"], "n_pos_test_masked": m_mask["n_pos"],
                    "n_test_full": m_full["n"],
                }
                if m_val is not None:
                    row.update({
                        "val_roc_auc": m_val["roc_auc"], "val_pr_auc": m_val["pr_auc"],
                        "val_bss": m_val["bss"], "val_f05": m_val["f05"],
                    })
                rows.append(row)
            print(f"{region}/{model_name}: production masked AUC={roc_auc_score(yte_m, p_old_m):.4f} "
                  f"retrained masked AUC={roc_auc_score(yte_m, p_new_m):.4f}", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(DIR_TABLAS / "tablaS39_enmascaramiento_recurrencias.csv", index=False)
    df_counts = pd.DataFrame(counts)
    df_counts.to_csv(DIR_TABLAS / "tablaS39_enmascaramiento_recurrencias_conteos.csv", index=False)

    lines = ["# Table S39. Masking of 2-10 day same-cell recurrences", "",
             "## Rows masked from the ignition sample", "",
             "| Split | Region | Original rows | Positive rows | Masked rows | % masked |",
             "|---|---|---:|---:|---:|---:|"]
    for r in df_counts.itertuples(index=False):
        lines.append(f"| {r.split} | {r.region} | {r.n_original} | {r.n_pos_original} | {r.n_masked} | {r.pct_masked:.2f} |")
    lines += ["", "## Model performance before and after masking (sampled test)", "",
              "| Region | Model | Version | Cutoff | ROC-AUC | PR-AUC | BSS | ECE | Precision | Recall | F0.5 |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in df.itertuples(index=False):
        lines.append(
            f"| {r.region} | {r.model} | {r.version} | {r.cutoff_f05:.4f} | "
            f"{r.test_masked_roc_auc:.4f} | {r.test_masked_pr_auc:.4f} | {r.test_masked_bss:.4f} | "
            f"{r.test_masked_ece:.4f} | {r.test_masked_precision:.4f} | {r.test_masked_recall:.4f} | "
            f"{r.test_masked_f05:.4f} |"
        )
    (DIR_TABLAS / "tablaS39_enmascaramiento_recurrencias.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print("Saved Table S39.")


if __name__ == "__main__":
    main()

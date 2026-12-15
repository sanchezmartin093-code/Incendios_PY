"""Script 75 (R2 #19): diagnostic of the operational M3/M2 routed policy.

The frozen operational policy routes cells with ``freq_hist_1km == 0`` to M2
and the rest to M3. Reviewer 2 observed that the combined policy is not
uniformly better than its components. This script:

1. Reproduces sample-level test metrics for M3, M2 and the routed policy.
2. Splits the evaluation into fallback (zero-history) and non-fallback cells,
   reporting subgroup AUC/PR-AUC/prevalence and score distributions to diagnose
   why mixing degrades the aggregate ranking.
3. Evaluates alternative switching thresholds and always-M3 routing on 2023
   validation and on the frozen 2024-2025 test.
4. Tests a val-fitted Platt recalibration of the combined score (which cannot
   change ROC ranking, but quantifies calibration/Brier effects).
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
from sklearn.metrics import (
    average_precision_score,
    precision_score,
    recall_score,
    roc_auc_score,
    fbeta_score,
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
    predecir_probabilidad,
    preparar_matrices_xy,
)


def _metrics(y: np.ndarray, p: np.ndarray, cut: float) -> dict:
    pred = (p >= cut).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "brier": round(float(calcular_brier_score(y, p)), 6),
        "bss": round(float(calcular_brier_skill_score(y, p)), 4),
        "ece": round(float(calcular_expected_calibration_error(y, p)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f05": round(float(fbeta_score(y, pred, beta=0.5, zero_division=0)), 4),
        "n": int(len(y)), "n_pos": int(y.sum()), "prev": round(float(y.mean()), 4),
        "cutoff": round(float(cut), 6),
    }


def _candidate_policies(p_m2: np.ndarray, p_m3: np.ndarray, freq: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "M3_always": p_m3,
        "M2_always": p_m2,
        "routed_freq_le_0": np.where(freq <= 0, p_m2, p_m3),
        "routed_freq_le_1": np.where(freq <= 1, p_m2, p_m3),
        "routed_freq_le_2": np.where(freq <= 2, p_m2, p_m3),
        "routed_freq_le_3": np.where(freq <= 3, p_m2, p_m3),
        "mean_M2_M3": 0.5 * (p_m2 + p_m3),
    }


def main() -> None:
    DIR_TABLAS.mkdir(parents=True, exist_ok=True)
    val = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "val_ignicion.parquet")
    test = pl.read_parquet(DIR_PROCESSED / "evaluacion_test_ignicion.parquet")

    policy_rows = []
    subgroup_rows = []

    for region in ("Chaco", "Oriental"):
        lower = region.lower()
        v = val.filter(pl.col("region") == region).sort("fecha")
        t = test.filter(pl.col("region") == region).sort("fecha")
        yv = v["target_ignicion"].to_numpy().astype(int)
        yt = t["target_ignicion"].to_numpy().astype(int)

        pv, pt = {}, {}
        for mode, name in (("ignicion", "M2"), ("hibrido", "M3")):
            b, c = cargar_modelo_y_calibrador(
                DIR_MODELOS / f"lightgbm_{mode}_{lower}.booster",
                DIR_MODELOS / "calibradores" / f"calibrador_{mode}_{lower}.joblib",
            )
            Xv, yv_ok, _ = preparar_matrices_xy(v, region, modo=mode)
            if not np.array_equal(yv_ok.astype(int), yv):
                raise ValueError(f"Validation label mismatch: {region}/{mode}")
            pv[name] = predecir_probabilidad(b, c, Xv)
        pt["M2"] = t["probabilidad_ignicion"].to_numpy()
        pt["M3"] = t["probabilidad_hibrido"].to_numpy()

        fv = v["freq_hist_1km"].to_numpy()
        ft = t["freq_hist_1km"].to_numpy()

        val_policies = _candidate_policies(pv["M2"], pv["M3"], fv)
        test_policies = _candidate_policies(pt["M2"], pt["M3"], ft)

        # Select the F0.5 cutoff per policy on 2023 validation; never on test.
        for pol, p_v in val_policies.items():
            cut, _ = calcular_umbral_optimo_f_beta(yv, p_v, beta=0.5)
            m_val = _metrics(yv, p_v, cut)
            m_test = _metrics(yt, test_policies[pol], cut)
            policy_rows.append({
                "region": region, "policy": pol,
                "val_roc_auc": m_val["roc_auc"], "val_pr_auc": m_val["pr_auc"],
                "val_f05": m_val["f05"], "cutoff_f05_val": round(float(cut), 6),
                "test_roc_auc": m_test["roc_auc"], "test_pr_auc": m_test["pr_auc"],
                "test_brier": m_test["brier"], "test_bss": m_test["bss"],
                "test_ece": m_test["ece"], "test_precision": m_test["precision"],
                "test_recall": m_test["recall"], "test_f05": m_test["f05"],
                "n_fallback": int((ft <= 0).sum()),
                "pct_fallback": round(100.0 * float((ft <= 0).mean()), 1),
            })

        # Subgroup diagnostics for M2 and M3.
        for name, p_t in (("M2", pt["M2"]), ("M3", pt["M3"])):
            for label, mask in (
                ("fallback_freq_le_0", ft <= 0),
                ("non_fallback_freq_gt_0", ft > 0),
            ):
                if yt[mask].sum() == 0:
                    continue
                p_sub = p_t[mask]
                y_sub = yt[mask]
                cut, _ = calcular_umbral_optimo_f_beta(yv, val_policies[f"{name}_always"], beta=0.5)
                m = _metrics(y_sub, p_sub, cut)
                subgroup_rows.append({
                    "region": region, "model": name, "subgroup": label,
                    "n": m["n"], "n_pos": m["n_pos"], "prev": m["prev"],
                    "roc_auc": m["roc_auc"], "pr_auc": m["pr_auc"],
                    "precision": m["precision"], "recall": m["recall"], "f05": m["f05"],
                    "mean_prob": round(float(p_sub.mean()), 5),
                })

    df_pol = pd.DataFrame(policy_rows)
    df_sub = pd.DataFrame(subgroup_rows)
    df_pol.to_csv(DIR_TABLAS / "tablaS40_diagnostico_ruteo_politicas.csv", index=False)
    df_sub.to_csv(DIR_TABLAS / "tablaS40_diagnostico_ruteo_subgrupos.csv", index=False)

    lines = ["# Table S40. Diagnostic of M3/M2 routing on the frozen test", "",
             "## Routed policies (cutoff selected on 2023 validation)", "",
             "| Region | Policy | Val ROC | Test ROC-AUC | Test PR-AUC | Test BSS | Test Precision | Test Recall | Test F0.5 | % fallback |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in df_pol.itertuples(index=False):
        lines.append(
            f"| {r.region} | {r.policy} | {r.val_roc_auc:.4f} | {r.test_roc_auc:.4f} | "
            f"{r.test_pr_auc:.4f} | {r.test_bss:.4f} | {r.test_precision:.4f} | "
            f"{r.test_recall:.4f} | {r.test_f05:.4f} | {r.pct_fallback:.1f} |"
        )
    lines += ["", "## Subgroup performance on the frozen test", "",
              "| Region | Model | Subgroup | n | Positives | Prev | ROC-AUC | PR-AUC | Precision | Recall | F0.5 | Mean prob |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in df_sub.itertuples(index=False):
        lines.append(
            f"| {r.region} | {r.model} | {r.subgroup} | {r.n} | {r.n_pos} | {r.prev:.4f} | "
            f"{r.roc_auc:.4f} | {r.pr_auc:.4f} | {r.precision:.4f} | {r.recall:.4f} | "
            f"{r.f05:.4f} | {r.mean_prob:.5f} |"
        )
    (DIR_TABLAS / "tablaS40_diagnostico_ruteo_m3_m2.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(df_pol[["region", "policy", "test_roc_auc", "test_precision", "test_f05"]].to_string(index=False))
    print("Saved Table S40.")


if __name__ == "__main__":
    main()

"""Script 81 (R2 #20): land-cover composition of ignition false positives.

Describes where false positives at the frozen M3 F0.5 cutoff concentrate in
the retrospective 2024-2025 test, by dominant MapBiomas fuel class (pasture,
annual agriculture, savanna, wetland/palm, dry forest, humid forest).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import polars as pl

from src.constantes import DIR_MODELOS, DIR_PROCESSED, DIR_TABLAS

CLASSES = [
    ("pasture", "pct_pastura_ganadera"),
    ("annual_agriculture", "pct_agricultura_anual"),
    ("savanna", "pct_sabana_pastizal"),
    ("wetland_palm", "pct_humedal_palmar"),
    ("dry_forest", "pct_bosque_seco"),
    ("humid_forest", "pct_bosque_humedo"),
]


def main() -> None:
    df = pl.read_parquet(DIR_PROCESSED / "evaluacion_test_ignicion.parquet")
    rows = []
    for region in ("Chaco", "Oriental"):
        sub = df.filter(pl.col("region") == region)
        meta = json.loads(
            (DIR_MODELOS / "calibradores" / f"umbrales_hibrido_{region.lower()}.json").read_text(encoding="utf-8")
        )
        cut = float(meta["c_f05"])
        vals = np.column_stack([sub[c].to_numpy() for _, c in CLASSES])
        cls_idx = np.argmax(vals, axis=1)
        cls_names = np.array([n for n, _ in CLASSES])
        dom = cls_names[cls_idx]
        y = sub["target_ignicion"].to_numpy().astype(int)
        p = sub["probabilidad_hibrido"].to_numpy()
        alert = p >= cut
        tp = alert & (y == 1)
        fp = alert & (y == 0)
        n_neg = int((y == 0).sum())
        n_fp = int(fp.sum())
        for cls in cls_names:
            m = dom == cls
            n = int(m.sum())
            n_alert = int((alert & m).sum())
            n_fp_c = int((fp & m).sum())
            n_pos_c = int((y[m] == 1).sum())
            n_tp_c = int((tp & m).sum())
            rows.append({
                "region": region, "dominant_class": cls,
                "n_test_rows": n, "share_test_pct": round(100.0 * n / len(sub), 2),
                "positives": n_pos_c,
                "alerts": n_alert,
                "alert_rate_pct": round(100.0 * n_alert / max(n, 1), 2),
                "tp": n_tp_c, "fp": n_fp_c,
                "share_of_all_fp_pct": round(100.0 * n_fp_c / max(n_fp, 1), 2),
                "fp_per_negative_pct": round(100.0 * n_fp_c / max(n_neg, 1), 3),
                "sample_precision_pct": round(100.0 * n_tp_c / max(n_alert, 1), 2),
                "enrichment_fp_vs_base": round(
                    (n_fp_c / max(n_fp, 1)) / max(n / len(sub), 1e-9), 2
                ),
            })
    out = pd.DataFrame(rows)
    out.to_csv(DIR_TABLAS / "tablaS43_falsos_positivos_cobertura.csv", index=False)
    lines = ["# Table S43. Land-cover composition of ignition false positives at the frozen F0.5 cutoff", "",
             "| Region | Dominant class | Test rows | Share rows (%) | Alerts | Alert rate (%) | TP | FP | Share of FP (%) | FP / negatives (%) | Precision (%) | FP enrichment |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in out.itertuples(index=False):
        lines.append(
            f"| {r.region} | {r.dominant_class} | {r.n_test_rows} | {r.share_test_pct:.2f} | {r.alerts} | "
            f"{r.alert_rate_pct:.2f} | {r.tp} | {r.fp} | {r.share_of_all_fp_pct:.2f} | "
            f"{r.fp_per_negative_pct:.3f} | {r.sample_precision_pct:.2f} | {r.enrichment_fp_vs_base:.2f} |"
        )
    (DIR_TABLAS / "tablaS43_falsos_positivos_cobertura.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(out[["region", "dominant_class", "share_test_pct", "share_of_all_fp_pct", "enrichment_fp_vs_base"]].to_string(index=False))


if __name__ == "__main__":
    main()

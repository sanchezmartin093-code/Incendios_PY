"""Script 82 (R2 #5): characterize the 25-km / 24-h propagation target.

Reports the distribution of D2 propagation positives across distance to the
nearest t-1 fire, and the share of positives in managed pasture/agriculture
cells, to quantify the risk that independent synchronous human ignitions are
classified as tactical propagation.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import polars as pl

from src.constantes import DIR_PROCESSED, DIR_TABLAS


def main() -> None:
    df = pl.read_parquet(DIR_PROCESSED / "targets_poblacionales" / "test_propagacion.parquet")
    bins = [0.0, 0.5, 1.0, 5.0, 10.0, 15.0, 20.0, 25.0]
    labels = ["same cell (0)", "0-1 km", "1-5 km", "5-10 km", "10-15 km", "15-20 km", "20-25 km"]
    rows = []
    for region in ("Chaco", "Oriental"):
        sub = df.filter(pl.col("region") == region)
        d = sub["dist_foco_t1_km"].to_numpy()
        y = sub["target_propagacion"].to_numpy().astype(int)
        pos = d[y == 1]
        n_pos = len(pos)
        past = sub["pct_pastura_ganadera"].to_numpy()
        agr = sub["pct_agricultura_anual"].to_numpy()
        managed = (past >= 50) | (agr >= 50)
        rows.append({
            "region": region, "bin": "all_positive", "n_positive": n_pos,
            "share_positive_pct": 100.0,
            "median_dist_km": round(float(np.median(pos)), 3),
            "managed_pasture_agri_share_of_positive_pct": round(100.0 * float(managed[y == 1].mean()), 2),
            "share_same_cell_pct": round(100.0 * float((pos == 0).mean()), 2),
        })
        edges = [0.0, 0.001, 1.0, 5.0, 10.0, 15.0, 20.0, 25.0001]
        for i in range(len(edges) - 1):
            lo, hi = edges[i], edges[i + 1]
            m = (d >= lo) & (d < hi) & (y == 1)
            if m.sum() == 0:
                continue
            rows.append({
                "region": region, "bin": labels[i] if i < len(labels) else f"{lo}-{hi}",
                "n_positive": int(m.sum()),
                "share_positive_pct": round(100.0 * m.sum() / n_pos, 2),
                "median_dist_km": round(float(np.median(d[m])), 3),
                "managed_pasture_agri_share_of_positive_pct": round(
                    100.0 * float(managed[m].mean()), 2
                ),
                "share_same_cell_pct": np.nan,
            })
    out = pd.DataFrame(rows)
    out.to_csv(DIR_TABLAS / "tablaS44_diagnostico_radio_propagacion.csv", index=False)
    lines = ["# Table S44. Distance structure of D2 propagation positives", "",
             "| Region | Distance bin | Positive rows | Share of positives (%) | Median distance (km) | Managed pasture/agri share (%) | Same-cell share (%) |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for r in out.itertuples(index=False):
        sc = "" if pd.isna(r.share_same_cell_pct) else f"{r.share_same_cell_pct:.2f}"
        lines.append(
            f"| {r.region} | {r.bin} | {r.n_positive} | {r.share_positive_pct:.2f} | "
            f"{r.median_dist_km:.3f} | {r.managed_pasture_agri_share_of_positive_pct:.2f} | {sc} |"
        )
    (DIR_TABLAS / "tablaS44_diagnostico_radio_propagacion.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()

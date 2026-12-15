"""Script 78: consolidate architecture-specific runtime benchmarks.

Reads the per-architecture outputs of scripts/77_benchmark_x86_64.py
(``tablaS42_benchmark_<label>.csv``) and emits a single comparison table with
explicit host/translation context so the x86_64 numbers are not mistaken for a
native server measurement when they are not.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
from src.constantes import DIR_TABLAS

LABELS = ["arm64_local", "x86_64_ubuntu"]


def main() -> None:
    frames = []
    for label in LABELS:
        path = DIR_TABLAS / f"tablaS42_benchmark_{label}.csv"
        if not path.exists():
            print(f"Missing {path}; run scripts/77 with --label {label}")
            continue
        frames.append(pd.read_csv(path))
    if not frames:
        raise SystemExit("No benchmark files found")
    out = pd.concat(frames, ignore_index=True)
    cols = [
        "label", "python_arch", "proc_translated", "host_cpu", "platform",
        "etapa", "tiempo_s", "peak_rss_mb", "n_cells", "fecha",
        "python", "numpy", "polars", "lightgbm",
    ]
    out = out[[c for c in cols if c in out.columns]]
    out.to_csv(DIR_TABLAS / "tablaS42_benchmark_computacional_arquitectura.csv", index=False)
    lines = ["# Table S42. Architecture-specific runtime of the national alert pipeline", "",
             "| Environment | Python arch | Translated | Host CPU | Stage | Time (s) | Peak RSS (MB) |",
             "|---|---|---|---|---|---:|---:|"]
    for r in out.itertuples(index=False):
        lines.append(
            f"| {r.label} | {r.python_arch} | {r.proc_translated} | {r.host_cpu} | "
            f"{r.etapa} | {r.tiempo_s:.3f} | {r.peak_rss_mb:.1f} |"
        )
    (DIR_TABLAS / "tablaS42_benchmark_computacional_arquitectura.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(out[["label", "etapa", "tiempo_s", "peak_rss_mb"]].to_string(index=False))


if __name__ == "__main__":
    main()

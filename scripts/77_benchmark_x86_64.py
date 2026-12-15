"""Script 77 (R2 #16): architecture-specific computational benchmark.

Measures the real national alert pipeline (ingestion + causal priors + gate,
dual LightGBM inference, bulletin aggregation) on a fixed high-activity date
using the interpreter/binary architecture that executes this script.

Run this script with both an arm64 and an x86_64 Python environment; it emits
one row per stage with architecture metadata and peak RSS. The x86_64 run must
be reported together with its true host/translation context (for example,
Rosetta 2 on Apple silicon) and must not be described as a native x86_64
server.
"""

from __future__ import annotations

import argparse
import json
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import numpy as np
import pandas as pd
import polars as pl
import lightgbm as lgb

from src.constantes import DIR_PROCESSED, DIR_TABLAS
from src.alerta import (
    cargar_artefactos_modelos,
    evaluar_alerta_nacional,
    generar_boletin_operativo,
    preparar_datos_diarios,
)


def _sysctl(key: str) -> str:
    try:
        return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
    except Exception:
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default=None)
    parser.add_argument("--fecha", default="2024-09-09")
    args = parser.parse_args()

    arch = platform.machine()
    label = args.label or arch
    trans = _sysctl("sysctl.proc_translated")
    host_cpu = _sysctl("machdep.cpu.brand_string")
    if host_cpu == "unknown":
        try:
            with open("/proc/cpuinfo", encoding="utf-8") as fh:
                for line in fh:
                    if line.lower().startswith("model name"):
                        host_cpu = line.split(":", 1)[1].strip()
                        break
        except OSError:
            pass

    df_fechas = pl.read_parquet(DIR_PROCESSED / "clima_era5_diario.parquet", columns=["fecha"])
    fechas_disponibles = set(df_fechas["fecha"].unique().to_list())
    fecha = args.fecha if args.fecha in fechas_disponibles else sorted(fechas_disponibles)[-1]

    t0 = time.perf_counter()
    artefactos = cargar_artefactos_modelos()
    df_nacional = preparar_datos_diarios(fecha)
    t_ingesta = time.perf_counter() - t0

    t0 = time.perf_counter()
    df_evaluado = evaluar_alerta_nacional(df_nacional, artefactos)
    t_inferencia = time.perf_counter() - t0

    t0 = time.perf_counter()
    _resumen, _boletin = generar_boletin_operativo(df_evaluado, fecha)
    t_boletin = time.perf_counter() - t0

    peak_raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mb = peak_raw / (1024 * 1024) if sys.platform == "darwin" else peak_raw / 1024
    total = t_ingesta + t_inferencia + t_boletin
    meta = {
        "label": label,
        "python_arch": arch,
        "proc_translated": trans,
        "host_cpu": host_cpu,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "polars": pl.__version__,
        "lightgbm": lgb.__version__,
        "n_cells": int(df_evaluado.height),
        "fecha": fecha,
        "peak_rss_mb": round(peak_mb, 1),
    }
    rows = [
        {"etapa": "1. Ingesta, priors causales y gating", "tiempo_s": round(t_ingesta, 3), **meta},
        {"etapa": "2. Inferencia dual LightGBM", "tiempo_s": round(t_inferencia, 3), **meta},
        {"etapa": "3. Agregación y boletín", "tiempo_s": round(t_boletin, 3), **meta},
        {"etapa": "TOTAL PIPELINE NACIONAL", "tiempo_s": round(total, 3), **meta},
    ]
    df = pd.DataFrame(rows)
    DIR_TABLAS.mkdir(parents=True, exist_ok=True)
    out = DIR_TABLAS / f"tablaS42_benchmark_{label}.csv"
    df.to_csv(out, index=False)
    (out.with_suffix(".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(df[["etapa", "tiempo_s", "peak_rss_mb"]].to_string(index=False))
    print(f"Saved {out}")


if __name__ == "__main__":
    main()

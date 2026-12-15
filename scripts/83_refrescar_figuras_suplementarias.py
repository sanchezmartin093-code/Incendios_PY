"""Script 83 (R1): refresh supplementary figures S1-S5, S7-S8 and S10 with
larger fonts and 600-dpi PNG + vector PDF outputs.

Uses only frozen tables/predictions and does not retrain any model. Figures
S6 and S9 are refreshed by scripts 56 and 68 with the same enlarged typography.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import polars as pl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, precision_recall_curve, roc_auc_score, average_precision_score

from src.constantes import DIR_FIGURAS, DIR_TABLAS

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 9,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})
COLORS = {"Chaco": "#D55E00", "Oriental": "#0072B2", "M1": "#777777", "M2": "#009E73", "M3": "#D55E00"}


def _save(fig, stem: str) -> None:
    fig.savefig(DIR_FIGURAS / f"{stem}.png", dpi=600, bbox_inches="tight")
    fig.savefig(DIR_FIGURAS / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def s1_shap() -> None:
    df = pd.read_csv(DIR_TABLAS / "tabla03_shap_ranking_variables.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 5.0))
    for ax, region in zip(axes, ("Chaco", "Oriental")):
        sub = df[df.region == region].head(10).sort_values("shap_importancia_media")
        ax.barh(sub["nombre_legible"], sub["shap_importancia_media"], color=COLORS[region], alpha=0.88)
        ax.set_title(f"TreeSHAP feature attribution — {region}")
        ax.set_xlabel("Mean absolute SHAP value (log-odds)")
        ax.grid(axis="x", alpha=0.25)
        for y, v in enumerate(sub["shap_importancia_media"]):
            ax.text(v, y, f" {v:.3f}", va="center", fontsize=8.5)
        ax.set_xlim(0, float(sub["shap_importancia_media"].max()) * 1.22)
    fig.tight_layout()
    _save(fig, "supp_fig01_shap")


def s2_ablation() -> None:
    df = pd.read_csv(DIR_TABLAS / "tabla05_ablacion_hibrido_socioecologico.csv")
    rename = {
        "M3: multiscale socio-ecological hybrid": "M3 hybrid",
        "M2: macro-anchor ignition (v1)": "M2 base",
        "M1: biophysical only (no anthropic)": "M1 biophysical",
        "Benchmark: full Canadian FWI": "Full FWI",
        "Benchmark: INPE Fire Risk": "INPE",
    }
    df["model"] = df["arquitectura"].map(rename)
    order = ["M3 hybrid", "M2 base", "M1 biophysical", "Full FWI", "INPE"]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))
    x = np.arange(len(order))
    width = 0.36
    for i, region in enumerate(("Chaco", "Oriental")):
        sub = df[df.region == region].set_index("model").loc[order]
        ax = axes[0] if i == 0 else axes[1]
        ax.bar(x - width / 2, sub["roc_auc"], width, label="ROC-AUC", color=COLORS[region])
        ax.bar(x + width / 2, sub["pr_auc"], width, label="PR-AUC", color="#CC79A7")
        ax.set_xticks(x)
        ax.set_xticklabels(order, rotation=25, ha="right")
        ax.set_ylim(0, 1.0)
        ax.set_title(f"Controlled ablation — {region}")
        ax.set_ylabel("Score")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(loc="upper right")
        for xi, v in zip(x - width / 2, sub["roc_auc"]):
            ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=7.8, rotation=90)
    fig.suptitle("Biophysical vs hybrid models and canonical benchmarks (retrospective test, 2024–2025)", fontsize=11.5)
    fig.tight_layout()
    _save(fig, "supp_fig02_ablacion")


def s3_cost_loss() -> None:
    df = pd.read_csv(DIR_TABLAS / "tabla11_cost_loss.csv")
    fig, (ax_prop, ax_ign) = plt.subplots(1, 2, figsize=(10.5, 4.4), gridspec_kw={"width_ratios": [1.0, 1.08]})
    for reg in ("Chaco", "Oriental"):
        sub = df[(df.region == reg) & (df.task == "propagacion")].sort_values("alpha")
        ax_prop.plot(sub["alpha"], sub["valor"], color=COLORS[reg], lw=2, label=f"{reg} propagation")
        ax_prop.fill_between(sub["alpha"], sub["valor_lo"], sub["valor_hi"], color=COLORS[reg], alpha=0.18, lw=0)
    ax_prop.axhline(0, color="grey", lw=0.8)
    ax_prop.set_xlim(0, 0.5)
    ax_prop.set_xlabel("α = C/L")
    ax_prop.set_ylabel("Normalized value V(α)")
    ax_prop.set_title("Propagation: decision value")
    ax_prop.legend(loc="upper right", frameon=True)
    ax_prop.grid(alpha=0.25)
    labels = {"M3_ignicion_hibrida": "M3", "M2_ignicion_base": "M2"}
    for reg in ("Chaco", "Oriental"):
        for model, label in labels.items():
            sub = df[(df.region == reg) & (df.task == "ignicion") & (df.modelo == model) & (df.alpha <= 0.006)].sort_values("alpha")
            ax_ign.plot(sub["alpha"], sub["valor"], color=COLORS[reg], ls="-" if model == labels["M3_ignicion_hibrida"] else "--",
                        lw=2, label=f"{reg} {label}")
            ax_ign.fill_between(sub["alpha"], sub["valor_lo"], sub["valor_hi"], color=COLORS[reg], alpha=0.12, lw=0)
    ax_ign.axhline(0, color="grey", lw=0.8)
    ax_ign.set_xlim(0, 0.006)
    ax_ign.set_xlabel("α = C/L")
    ax_ign.set_title("Ignition: low-α screening value")
    ax_ign.legend(loc="upper right", frameon=True, fontsize=8.2)
    ax_ign.grid(alpha=0.25)
    fig.tight_layout()
    _save(fig, "supp_fig03_cost_loss")


def s4_net_benefit() -> None:
    df = pd.read_csv(DIR_TABLAS / "tablaS23_net_benefit.csv")
    fig, axes = plt.subplots(2, 2, figsize=(10.2, 7.4), sharex=False)
    panels = [("Chaco", "ignicion"), ("Oriental", "ignicion"), ("Chaco", "propagacion"), ("Oriental", "propagacion")]
    colors = {"M3": "#D55E00", "M2": "#009E73", "M1": "#777777", "Gated": "#CC79A7", "FWI": "#56B4E9",
              "INPE": "#E69F00", "Propagation": "#D55E00", "No alert": "black", "Alert all": "#999999", "Climatology": "#000000"}
    styles = {"M3": "-", "M2": "--", "M1": ":", "Gated": "-.", "FWI": ":", "INPE": ":", "Propagation": "-",
              "No alert": "--", "Alert all": ":", "Climatology": "-."}
    for ax, (region, task) in zip(axes.ravel(), panels):
        sub = df[(df.region == region) & (df.task == task)]
        for model in sub["model"].unique():
            m = sub[sub.model == model].sort_values("pt")
            if model in ("No alert", "Climatology"):
                ax.plot(m.pt, m.nb_per_1000, color=colors.get(model, "black"), ls=styles.get(model, ":"), lw=1.1, label=model)
            else:
                ax.plot(m.pt, m.nb_per_1000, color=colors.get(model, "#333333"), ls=styles.get(model, "-"), lw=1.6, label=model)
        ax.axhline(0, color="black", lw=0.6)
        ax.set_xlim(0, 0.30 if task == "ignicion" else 0.90)
        ax.set_ylim(bottom=-20)
        ax.set_title(f"{region} — {'Ignition' if task == 'ignicion' else 'Propagation'}")
        ax.set_xlabel("Threshold probability p_t")
        ax.set_ylabel("Net benefit per 1 000 cell-days")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.4, ncol=2, loc="upper right")
    fig.tight_layout()
    _save(fig, "supp_fig04_net_benefit")


def s5_rolling() -> None:
    df = pd.read_csv(DIR_TABLAS / "tablaS26_rolling_origin.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.2), sharey=True)
    for ax, region in zip(axes, ("Chaco", "Oriental")):
        sub = df[df.region == region].sort_values("test_year")
        for model in ("M1", "M2", "M3"):
            m = sub[sub.model == model]
            ax.plot(m.test_year, m.roc_auc, marker="o", lw=1.9, label=model, color=COLORS.get(model, "#333333"))
        for year in sorted(sub.test_year.unique()):
            row = sub[(sub.test_year == year) & (sub.model == "M3")].iloc[0]
            ax.annotate(f"{row.delta_roc_m3_m2:+.3f}", (year, row.roc_auc), textcoords="offset points",
                        xytext=(0, 10), ha="center", fontsize=8.5, color=COLORS["M3"])
        ax.set_title(region)
        ax.set_xlabel("Test year")
        ax.set_xticks(sorted(sub.test_year.unique()))
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("ROC-AUC")
    axes[0].legend(frameon=False)
    fig.tight_layout()
    _save(fig, "supp_fig05_rolling_origin")


def s7_permutation() -> None:
    df = pd.read_csv(DIR_TABLAS / "tablaS32_permutacion.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.8), sharex=False)
    for ax, region in zip(axes, ("Chaco", "Oriental")):
        sub = df[df.region == region].sort_values("delta_roc", ascending=False).head(15).sort_values("delta_roc")
        ax.barh(sub["feature"], sub["delta_roc"], color=COLORS[region])
        ax.set_title(f"Permutation importance — {region}")
        ax.set_xlabel("ΔROC after permutation")
        ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    _save(fig, "supp_fig07_permutation_importance")


def s8_budget() -> None:
    df = pd.read_csv(DIR_TABLAS / "tablaS08_presupuesto_alertas.csv")
    fig, axes = plt.subplots(2, 2, figsize=(10.2, 7.4), sharex=True)
    panels = [("ignicion", "Chaco"), ("ignicion", "Oriental"), ("propagacion", "Chaco"), ("propagacion", "Oriental")]
    for ax, (task, region) in zip(axes.ravel(), panels):
        sub = df[(df.task == task) & (df.region == region)]
        for model in sub["model"].unique():
            m = sub[(sub.model == model) & (sub.kind == "budget")].sort_values("alerts_per_day")
            ax.plot(m["alerts_per_day"], m["precision_pct"], marker="o", ms=3.5, lw=1.6, label=model,
                    color=COLORS.get(model, "#CC79A7"))
            op = sub[(sub.model == model) & (sub.kind == "operating")]
            if len(op):
                ax.scatter(op["alerts_per_day"], op["precision_pct"], marker="D", s=45,
                           color=COLORS.get(model, "#CC79A7"), edgecolor="black", zorder=5)
        ax.set_xscale("log")
        ax.set_title(f"{'Ignition' if task == 'ignicion' else 'Propagation'} — {region}")
        ax.set_xlabel("Alerts per day")
        ax.set_ylabel("Population precision (%)")
        ax.grid(alpha=0.25, which="both")
        ax.legend(fontsize=8.2)
    fig.tight_layout()
    _save(fig, "supp_fig08_presupuesto_alertas")


def s10_formosa() -> None:
    pred = pl.read_parquet(ROOT / "auditoria" / "g0_externa" / "predicciones_g0.parquet")
    pred = pred.filter((pl.col("arm") == "G0-C") & (pl.col("model").is_in(["M2", "M3"])))
    fig, axes = plt.subplots(2, 2, figsize=(9.8, 7.6))
    for col, year in enumerate(("2024", "2025")):
        sub = pred.filter(pl.col("fecha").str.slice(0, 4) == year)
        for model, color, ls in (("M2", "#0072B2", "-"), ("M3", "#D55E00", "--")):
            m = sub.filter(pl.col("model") == model)
            y = m["y"].to_numpy().astype(int)
            p = m["p"].to_numpy()
            fpr, tpr, _ = roc_curve(y, p)
            prec, rec, _ = precision_recall_curve(y, p)
            axes[0, col].plot(fpr, tpr, color=color, ls=ls, lw=1.8, label=f"{model} (AUC {roc_auc_score(y, p):.3f})")
            axes[1, col].plot(rec, prec, color=color, ls=ls, lw=1.8, label=f"{model} (AP {average_precision_score(y, p):.3f})")
        axes[0, col].plot([0, 1], [0, 1], color="grey", ls=":", lw=1)
        axes[0, col].set_title(f"Formosa {year} — ROC")
        axes[1, col].set_title(f"Formosa {year} — Precision–recall")
        axes[0, col].set_xlabel("False positive rate")
        axes[0, col].set_ylabel("True positive rate")
        axes[1, col].set_xlabel("Recall")
        axes[1, col].set_ylabel("Precision")
        axes[0, col].legend(fontsize=8.3, loc="lower right")
        axes[1, col].legend(fontsize=8.3, loc="upper right")
        for ax in (axes[0, col], axes[1, col]):
            ax.grid(alpha=0.25)
    fig.suptitle("Cross-country trial in Formosa (G0-C, case-control 1:10)", fontsize=12)
    fig.tight_layout()
    _save(fig, "supp_fig10_external_formosa")


def main() -> None:
    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    for fn in (s1_shap, s2_ablation, s3_cost_loss, s4_net_benefit, s5_rolling, s7_permutation, s8_budget, s10_formosa):
        fn()
        print("refreshed", fn.__name__, flush=True)


if __name__ == "__main__":
    main()

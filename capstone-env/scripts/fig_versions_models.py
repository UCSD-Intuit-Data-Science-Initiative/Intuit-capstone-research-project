#!/usr/bin/env python3
"""Per-version pass^1 and pass^k for every model, one panel per model (six-family headline set).

Reuses scripts/plot_q1.py (style) and scripts/analyze_q1.py (loaders, pass^k estimator), so values match
Table E1 / docs/q1_analysis.md.

Draws Figure 3 of the Q1 report (Q1_report_latex/figure/fig3_pass_by_version.png).

Usage (from capstone-env):
  python scripts/fig_versions_models.py results/<qwen k10 folder> results/<gemma k10 folder> --out DIR
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

spec = importlib.util.spec_from_file_location("plot_q1", Path(__file__).resolve().parent / "plot_q1.py")
P = importlib.util.module_from_spec(spec)
sys.modules["plot_q1"] = P
spec.loader.exec_module(P)
A = P.A


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    P._style()
    data = []
    for f in args.folders:
        runs = A.subset(A.load_runs(f, read_traces=False), A.HEADLINE[1])
        data.append((A.model_name(f), runs))
    k = min(A.kmax(A.conversations(r)) for _, r in data)
    data = [(m, A.first_k_repeats(r, k)) for m, r in data]

    def rows_for(runs):
        convs = P._by_version(runs)
        rows = {v: (A.mean_pass_k(convs[v], 1), A.mean_pass_k(convs[v], k)) for v in convs}
        allc = A.conversations(runs)
        rows["all"] = (A.mean_pass_k(allc, 1), A.mean_pass_k(allc, k))
        return rows

    tables = [(m, rows_for(r)) for m, r in data]
    first = tables[0][1]
    versions = sorted((v for v in first if v != "all"), key=lambda v: (first[v][1], first[v][0]))
    order = ["all"] + versions                      # bottom row: all versions
    labels = ["All versions"] + [f"v{v}  {A.VERSION_NAMES[v]}" for v in versions]

    fig, axes = plt.subplots(1, len(tables), figsize=(3.6 * len(tables) + 1.6, 3.9), sharey=True)
    axes = list(axes) if len(tables) > 1 else [axes]
    for ax, (model, rows), color in zip(axes, tables, P.SERIES):
        for i, v in enumerate(order):
            p1, pk = rows[v]
            ax.plot([100 * pk, 100 * p1], [i, i], color="#c8c8c8", lw=2, zorder=1, solid_capstyle="round")
            ax.scatter([100 * p1], [i], s=44, color=color, zorder=3, edgecolor="white", linewidth=1.2)
            ax.scatter([100 * pk], [i], s=40, facecolor="white", edgecolor=color, linewidth=1.8, zorder=3)
        ax.axhline(0.5, color=P.GRID, lw=0.8)
        ax.set_title(P._label(model), loc="left", fontsize=9, color=P.INK)
        ax.set_xlim(-3, 104)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
        P._axes(ax)
    axes[0].set_yticks(range(len(order)))
    axes[0].set_yticklabels(labels)
    axes[0].get_yticklabels()[0].set_fontweight("bold")
    handles = [Line2D([], [], marker="o", ls="", color=P.INK2, markeredgecolor="white", ms=7,
                      label="pass$^1$ (share of runs valid)"),
               Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=P.INK2, mew=1.8, ms=6.5,
                      label=f"pass$^{{{k}}}$ (all {k} runs of a conversation valid)")]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.6, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    args.out.mkdir(parents=True, exist_ok=True)
    for fmt in ("png", "pdf"):
        print(P._save(fig, args.out, "fig_versions_models", [fmt]))


if __name__ == "__main__":
    main()

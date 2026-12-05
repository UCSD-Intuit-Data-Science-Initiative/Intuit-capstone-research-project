#!/usr/bin/env python3
"""Methods figure: how one run of the benchmark works. Pure drawing, no data.

Draws Figure 1 of the Q1 report (Q1_report_latex/figure/fig1_benchmark_run.png).

Usage (from capstone-env): python scripts/fig_run_diagram.py --out DIR
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
INK, INK2, LINE = "#191919", "#666666", "#8a8a8a"
FILL = {"in": "#eef4fc", "agent": "#fdeee5", "env": "#e6f7f2", "out": "#f3f3f3", "harness": "#fafafa"}


def box(ax, x, y, w, h, title, body="", fill="#ffffff", edge=LINE, dashed=False, title_color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fill, ec=edge,
                                lw=1.1, ls=(0, (3, 2)) if dashed else "-", zorder=2))
    cy = y + h / 2
    if body:
        ax.text(x + w / 2, cy + 1.7, title, ha="center", va="center", fontsize=8.2, weight="bold",
                color=title_color, zorder=3)
        ax.text(x + w / 2, cy - 1.6, body, ha="center", va="center", fontsize=6.9, color=INK2, zorder=3,
                linespacing=1.25)
    else:
        ax.text(x + w / 2, cy, title, ha="center", va="center", fontsize=8.2, weight="bold", color=title_color,
                zorder=3)


def arrow(ax, a, b, label="", rad=0.0, dashed=False, lx=0, ly=0, color=LINE):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, lw=1.1, color=color,
                                 connectionstyle=f"arc3,rad={rad}", ls=(0, (3, 2)) if dashed else "-",
                                 shrinkA=1, shrinkB=1, zorder=4))
    if label:
        mx, my = (a[0] + b[0]) / 2 + lx, (a[1] + b[1]) / 2 + ly
        ax.text(mx, my, label, ha="center", va="center", fontsize=6.6, color=INK2, zorder=5,
                bbox=dict(fc="white", ec="none", pad=0.6))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "svg.hashsalt": "q1"})
    fig, ax = plt.subplots(figsize=(9.2, 4.3))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 47)
    ax.axis("off")

    # inputs
    ax.text(10, 45, "Inputs", ha="center", fontsize=7.5, color=INK2, style="italic")
    box(ax, 1, 28, 18, 14, "Family file",
        "one version × mode;\nrenamed borrower,\ntable, documents", FILL["in"])
    box(ax, 1, 9, 18, 14, "RNW-4 policy",
        "+ system prompt\n+ 10 tools", FILL["in"])

    # harness
    ax.add_patch(FancyBboxPatch((23, 3), 45, 41, boxstyle="round,pad=0,rounding_size=1.5", fc=FILL["harness"],
                                ec=GRAY, lw=1.0, zorder=1))
    ax.text(45.5, 41.6, "Harness (open mode): plays the conversation turn by turn, logs every step",
            ha="center", fontsize=7.3, color=INK2, style="italic")
    box(ax, 26, 27, 18, 11, "Analyst turn", "fixed script\n+ new documents", "#ffffff")
    box(ax, 26, 7, 18, 12, "Agent (LLM)", "Qwen 3.5 9B or Gemma 4\nserved by llama.cpp", FILL["agent"],
        edge=ORANGE)
    box(ax, 49, 7, 16, 12, "Record", "starts from the family's\nfigures; facts + sources,\nchange and event logs", FILL["env"],
        edge=AQUA)
    box(ax, 49, 27, 16, 11, "Run stops", "final action (renew /\ndecline / escalate)\nor a limit", "#ffffff")

    arrow(ax, (38.5, 27), (38.5, 19.2), "message", lx=3.6)
    arrow(ax, (31.5, 19.2), (31.5, 27), "reply,\nnext turn", lx=-3.4)
    arrow(ax, (44.2, 15.5), (48.8, 15.5), "tool call", ly=1.6)
    arrow(ax, (48.8, 10.5), (44.2, 10.5), "result", ly=-1.6)
    arrow(ax, (42, 19.2), (50.5, 27), "final action", lx=3.4, ly=-0.6)

    # inputs -> harness
    arrow(ax, (19.2, 35), (25.8, 33), "script,\ndocuments", ly=3.4)
    arrow(ax, (19.2, 16), (25.8, 13.5))

    # outputs
    ax.text(84, 45, "Grading (after the run)", ha="center", fontsize=7.5, color=INK2, style="italic")
    box(ax, 72, 30, 14, 11, "Trace (JSON)", "every message,\ntool call and\nrecord change", FILL["out"])
    box(ax, 88, 30, 11.5, 11, "Answer key", "computed by\ncode; never\nshown to agent", "#ffffff", dashed=True)
    box(ax, 75, 15.5, 21, 10, "Grader", "labels, lean per turn,\nvalid run?, failure type", FILL["out"])
    box(ax, 75, 3, 21, 9, "× 10 repeats", "per conversation\n→ pass$^1$ … pass$^{10}$", FILL["out"])

    arrow(ax, (65.2, 32.5), (71.8, 34))
    arrow(ax, (79, 30), (82, 25.7))
    arrow(ax, (93.7, 30), (90.5, 25.7), dashed=True)
    arrow(ax, (85.5, 15.5), (85.5, 12.2))

    fig.tight_layout(pad=0.3)
    args.out.mkdir(parents=True, exist_ok=True)
    for fmt in ("png", "pdf"):
        meta = {"CreationDate": None, "ModDate": None, "Producer": None} if fmt == "pdf" else {"Software": None}
        fig.savefig(args.out / f"fig_run_diagram.{fmt}", dpi=220, metadata=meta)
        print(args.out / f"fig_run_diagram.{fmt}")


if __name__ == "__main__":
    main()

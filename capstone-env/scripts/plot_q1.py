#!/usr/bin/env python3
"""Q1 figures: the report's charts, drawn from the same saved, graded run folders as scripts/analyze_q1.py.

Every number comes from analyze_q1's loaders and estimators (pass^k, failure types), so a figure and the
matching table in docs/q1_analysis.md always agree. Nothing here regrades.

Figures (PNG and PDF, written to --out):
  fig_pass_by_version     pass^1 and pass^k for each version, primary dataset (k = 5, or all repeats if fewer)
  fig_failures_by_version failed runs by version and failure type, primary dataset
  fig_models_by_version   pass^1 for each version, every dataset, on the first k repeats they share
                          (only with two or more folders)
  fig_pass_k_curve        pass^k for k = 1 .. all repeats, every dataset

By default the figures use analyze_q1's headline set (HEADLINE: the families other than F003), so they match
the report's headline numbers; --all-families draws all seven.

The output is byte-for-byte reproducible: fixed font, no timestamps in the files, and no random draws.

Usage:
  python scripts/plot_q1.py RUN_DIR [RUN_DIR ...] [--out results/q1_figures] [--formats png,pdf] [--all-families]
The first folder is the primary dataset, as in analyze_q1.py.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("analyze_q1", HERE / "analyze_q1.py")
A = importlib.util.module_from_spec(_spec)
sys.modules["analyze_q1"] = A   # dataclasses look their module up while the script loads
_spec.loader.exec_module(A)

# Categorical colors in a fixed order (never cycled), text in neutral inks, recessive grid.
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#9c9c9c"
SERIES = (BLUE, ORANGE, AQUA, YELLOW, MAGENTA)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

# Failure types drawn as their own segment; the rare ones are pooled as "Other" so the chart stays readable.
# The table in docs/q1_analysis.md lists every type separately.
SHOWN_FAILURES = (
    ("over_escalated", "Over-escalated", BLUE),
    ("no_decision", "No decision", ORANGE),
    ("decided_too_early", "Decided too early", AQUA),
    ("skipped_restatement_rule", "Skipped restatement rule", YELLOW),
    ("valid_decision_wrong_record", "Valid decision, wrong record", MAGENTA),
)
OTHER = ("Other (rarer types, listed in the table)", GRAY)

FIGURE_NAMES = ("fig_pass_by_version", "fig_failures_by_version", "fig_models_by_version", "fig_pass_k_curve")


def _style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK, "svg.hashsalt": "q1", "pdf.fonttype": 42,
    })


def _axes(ax, grid_axis: str = "x") -> None:
    ax.grid(axis=grid_axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)


def _save(fig, out: Path, name: str, formats: Sequence[str]) -> list[Path]:
    paths = []
    for fmt in formats:
        path = out / f"{name}.{fmt}"
        meta = {"CreationDate": None, "ModDate": None, "Producer": None} if fmt == "pdf" else {"Software": None}
        fig.savefig(path, dpi=220, metadata=meta)
        paths.append(path)
    plt.close(fig)
    return paths


def _note(drop: frozenset) -> str:
    return f" (without {', '.join(sorted(drop))})" if drop else ""


def _label(model: str) -> str:
    return {"llama-qwen9b": "Qwen 3.5 9B", "llama-gemma4-26b": "Gemma 4 26B-A4B",
            "ollama-qwen9b": "Qwen 3.5 9B (Ollama)"}.get(model, model)


def _versions(runs: Sequence) -> list[str]:
    present = {r.version for r in runs}
    return [v for v in A.VERSION_ORDER if v in present]


def _by_version(runs: Sequence) -> dict[str, dict]:
    groups: dict[str, list] = defaultdict(list)
    for r in runs:
        groups[r.version].append(r)
    return {v: A.conversations(rs) for v, rs in groups.items()}


# ---------------------------------------------------------------- figures

def pass_by_version(runs: Sequence, model: str, k: int = 5, note: str = ""):
    """Dumbbell chart: pass^1 and pass^k per version, sorted by pass^k. A long line = inconsistent version.
    k is capped at the number of repeats every conversation has, so any run folder gives a full chart."""
    k = max(1, min(k, A.kmax(A.conversations(runs))))
    convs = _by_version(runs)
    rows = [(v, A.mean_pass_k(convs[v], 1), A.mean_pass_k(convs[v], k)) for v in _versions(runs)]
    rows = [r for r in rows if r[2] is not None]
    rows.sort(key=lambda r: (r[2], r[1]))
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    for i, (_, p1, pk) in enumerate(rows):
        ax.plot([100 * pk, 100 * p1], [i, i], color="#c8c8c8", lw=2, zorder=1, solid_capstyle="round")
    ys = range(len(rows))
    ax.scatter([100 * r[1] for r in rows], ys, s=46, color=BLUE, zorder=3, edgecolor="white", linewidth=1.5,
               label="pass$^1$ (share of runs valid)")
    ax.scatter([100 * r[2] for r in rows], ys, s=46, color=ORANGE, zorder=3, edgecolor="white", linewidth=1.5,
               label=f"pass$^{{{k}}}$ (chance {k} runs are all valid)")
    ax.set_yticks(list(ys))
    ax.set_yticklabels([f"v{v}  {A.VERSION_NAMES[v]}" for v, _, _ in rows])
    ax.set_xlim(-2, 104)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    _axes(ax)
    ax.legend(loc="lower center", bbox_to_anchor=(0.4, 1.0), ncol=2, frameon=False, fontsize=8, handletextpad=0.3)
    ax.set_title(_label(model) + note, loc="left", fontsize=9, color=INK2, pad=22)
    fig.tight_layout()
    return fig


def failure_counts(runs: Sequence) -> tuple[dict[str, Counter], Counter]:
    """Failed runs per version and failure type, and graded runs per version."""
    counts: dict[str, Counter] = defaultdict(Counter)
    per_version: Counter = Counter()
    for r in runs:
        t = A.failure_type(r)
        if t:
            counts[r.version][t] += 1
        if r.passed is not None:
            per_version[r.version] += 1
    return counts, per_version


def failures_by_version(runs: Sequence, model: str, note: str = ""):
    """Stacked horizontal bars: failed runs per version, split by failure type. Bar end = total failures."""
    counts, per_version = failure_counts(runs)
    versions = sorted((v for v in _versions(runs) if counts[v]), key=lambda v: sum(counts[v].values()))
    shown = {t for t, _, _ in SHOWN_FAILURES}
    fig, ax = plt.subplots(figsize=(6.5, 4.3))
    left = [0] * len(versions)
    segments = [(t, name, color) for t, name, color in SHOWN_FAILURES] + [(None, *OTHER)]
    for t, name, color in segments:
        widths = [counts[v][t] if t else sum(n for tt, n in counts[v].items() if tt not in shown) for v in versions]
        if not any(widths):
            continue
        ax.barh(range(len(versions)), widths, left=left, color=color, height=0.62, edgecolor="white",
                linewidth=1.5, label=name)
        left = [a + b for a, b in zip(left, widths)]
    for i, total in enumerate(left):
        ax.text(total + 0.6, i, str(total), va="center", fontsize=8, color=INK2)
    ax.set_yticks(range(len(versions)))
    ax.set_yticklabels([f"v{v}  {A.VERSION_NAMES[v]}" for v in versions])
    runs_each = sorted(set(per_version[v] for v in versions))
    ax.set_xlabel("Failed runs" + (f" (out of {runs_each[0]} per version)" if len(runs_each) == 1 else ""))
    _axes(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.18), ncol=2, frameon=False, fontsize=7.5)
    ax.set_title(_label(model) + note, loc="left", fontsize=9, color=INK2)
    fig.tight_layout()
    return fig


def models_by_version(datasets: Sequence[tuple[str, Sequence]], note: str = ""):
    """Dot plot: pass^1 per version for each dataset, on the first k repeats all datasets share."""
    k = min(A.kmax(A.conversations(runs)) for _, runs in datasets)
    trimmed = [(m, A.first_k_repeats(runs, k)) for m, runs in datasets]
    versions = [v for v in A.VERSION_ORDER if all(v in {r.version for r in rs} for _, rs in trimmed)]
    first = _by_version(trimmed[0][1])
    versions.sort(key=lambda v: A.mean_pass_k(first[v], 1))
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    step = 0.22 if len(trimmed) > 1 else 0
    for j, ((model, rs), color) in enumerate(zip(trimmed, SERIES)):
        convs = _by_version(rs)
        offset = (j - (len(trimmed) - 1) / 2) * step
        ax.scatter([100 * A.mean_pass_k(convs[v], 1) for v in versions], [i + offset for i in range(len(versions))],
                   s=40, color=color, zorder=3, edgecolor="white", linewidth=1.2, label=_label(model))
    ax.set_yticks(range(len(versions)))
    ax.set_yticklabels([f"v{v}  {A.VERSION_NAMES[v]}" for v in versions])
    ax.set_xlim(-2, 104)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel(f"pass$^1$ (first {k} repeats of each conversation){note}")
    _axes(ax)
    ax.legend(loc="lower center", bbox_to_anchor=(0.4, 1.0), ncol=len(trimmed), frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


def pass_k_curve(datasets: Sequence[tuple[str, Sequence]], note: str = ""):
    """Lines: pass^k for k = 1 .. each dataset's repeats. How fast reliability falls as k grows."""
    fig, ax = plt.subplots(figsize=(5.5, 3.2))
    for (model, runs), color in zip(datasets, SERIES):
        convs = A.conversations(runs)
        ks = list(range(1, A.kmax(convs) + 1))
        vals = [100 * A.mean_pass_k(convs, k) for k in ks]
        ax.plot(ks, vals, color=color, lw=2, marker="o", ms=5, markeredgecolor="white", label=_label(model))
        ax.text(ks[-1] + 0.15, vals[-1], f"{vals[-1]:.0f}%", va="center", fontsize=8, color=INK2)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("k (repeats that must all be valid)" + note)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    _axes(ax, grid_axis="y")
    ax.tick_params(axis="y", colors=INK2)
    ax.legend(loc="lower left", frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- main

def make_figures(folders: Sequence[Path], out: Path, formats: Sequence[str] = ("png", "pdf"),
                 drop: frozenset = A.HEADLINE[1]) -> list[Path]:
    """Draw every figure. `drop` names families to leave out; the default is analyze_q1's headline set."""
    _style()
    out.mkdir(parents=True, exist_ok=True)
    loaded = [(A.model_name(f), A.load_runs(f, read_traces=False)) for f in folders]
    dropped = drop & {r.family for _, runs in loaded for r in runs}       # only name families that were there
    datasets = [(m, A.subset(runs, drop)) for m, runs in loaded]
    if not datasets[0][1]:
        raise SystemExit(f"no runs left in {folders[0]} after leaving out {sorted(drop)}")
    note = _note(dropped)
    model, primary = datasets[0]
    written = []
    written += _save(pass_by_version(primary, model, note=note), out, "fig_pass_by_version", formats)
    written += _save(failures_by_version(primary, model, note=note), out, "fig_failures_by_version", formats)
    if len(datasets) > 1:
        written += _save(models_by_version(datasets, note=note), out, "fig_models_by_version", formats)
    written += _save(pass_k_curve(datasets, note=note), out, "fig_pass_k_curve", formats)
    return written


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folders", nargs="+", type=Path, help="experiment folders; the first is the primary dataset")
    p.add_argument("--out", type=Path, default=Path("results/q1_figures"),
                   help="output folder (default: results/q1_figures, which git ignores)")
    p.add_argument("--formats", default="png,pdf", help="comma-separated: png, pdf, svg")
    p.add_argument("--all-families", action="store_true",
                   help="draw all seven families (default: the headline set, without F003)")
    args = p.parse_args(argv)
    drop = frozenset() if args.all_families else A.HEADLINE[1]
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    for path in make_figures(args.folders, args.out, formats, drop):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

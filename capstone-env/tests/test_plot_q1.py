"""The Q1 figure script (scripts/plot_q1.py): it draws every figure from small hand-made run folders, its
counts match scripts/analyze_q1.py, and the same input gives byte-identical files."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("plot_q1", ROOT / "scripts/plot_q1.py")
P = importlib.util.module_from_spec(_spec)
sys.modules["plot_q1"] = P
_spec.loader.exec_module(P)
A = P.A

FIELDS = ("model", "case_id", "version", "mode", "repeat", "passed", "check_decision", "final_action",
          "expected_outcome", "status", "trace")


def write_runs(folder: Path, model: str, k: int, fail: dict) -> Path:
    """One family, every version, both modes, k repeats. `fail` maps version -> (failed repeats, decision)."""
    folder.mkdir(parents=True)
    with open(folder / "runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        for v in A.VERSION_ORDER:
            for mode in ("unscripted", "scripted"):
                for rep in range(k):
                    n_fail, decision = fail.get(v, (0, "valid"))
                    failed = rep < n_fail
                    w.writerow({"model": model, "case_id": "F001", "version": v, "mode": mode, "repeat": rep,
                                "passed": str(not failed), "check_decision": decision if failed else "valid",
                                "final_action": "escalate" if failed else "decline", "expected_outcome": "decline",
                                "status": "completed", "trace": ""})
    return folder


@pytest.fixture
def folders(tmp_path):
    a = write_runs(tmp_path / "qwen", "llama-qwen9b", 10,
                   {"1": (6, "over_escalated"), "3": (3, "skipped_restatement_rule"), "5b": (2, "no_decision"),
                    "2": (1, "valid"), "8": (1, "invalid_approval")})
    b = write_runs(tmp_path / "gemma", "llama-gemma4-26b", 5, {"1": (3, "over_escalated")})
    return a, b


def test_headline_default_leaves_out_f003_and_says_so(tmp_path):
    a = write_runs(tmp_path / "q", "llama-qwen9b", 5, {"1": (2, "over_escalated")})
    with open(a / "runs.csv") as fh:
        rows = list(csv.DictReader(fh))
    with open(a / "runs.csv", "a", newline="") as fh:                # the same runs again as F003, all failed
        w = csv.DictWriter(fh, FIELDS)
        for r in rows:
            w.writerow({**r, "case_id": "F003", "passed": "False", "check_decision": "no_decision"})
    assert P.make_figures([a], tmp_path / "head", ("png",))          # default: headline set
    runs = A.subset(A.load_runs(a, read_traces=False), A.HEADLINE[1])
    assert {r.family for r in runs} == {"F001"}
    fig = P.failures_by_version(runs, "llama-qwen9b", note=P._note(frozenset({"F003"})))
    assert fig.axes[0].get_title(loc="left").endswith("(without F003)")
    assert P.make_figures([a], tmp_path / "all", ("png",), drop=frozenset())   # --all-families


def test_all_figures_are_written(folders, tmp_path):
    written = P.make_figures(folders, tmp_path / "out", ("png", "pdf"))
    names = {p.stem for p in written}
    assert names == set(P.FIGURE_NAMES)
    assert all(p.stat().st_size > 1000 for p in written)


def test_one_folder_skips_the_model_comparison(folders, tmp_path):
    written = P.make_figures(folders[:1], tmp_path / "out", ("png",))
    assert {p.stem for p in written} == set(P.FIGURE_NAMES) - {"fig_models_by_version"}


def test_same_input_gives_identical_files(folders, tmp_path):
    first = P.make_figures(folders, tmp_path / "one", ("png", "pdf"))
    second = P.make_figures(folders, tmp_path / "two", ("png", "pdf"))
    for a, b in zip(first, second):
        assert a.read_bytes() == b.read_bytes(), a.name


def test_failure_counts_match_the_analysis_failure_types(folders):
    runs = A.load_runs(folders[0], read_traces=False)
    counts, per_version = P.failure_counts(runs)
    assert sum(sum(c.values()) for c in counts.values()) == sum(r.passed is False for r in runs)
    assert counts["1"]["over_escalated"] == 12                     # 6 failed repeats x 2 modes
    assert counts["2"]["valid_decision_wrong_record"] == 2         # failed run with a valid decision
    assert counts["8"]["invalid_approval"] == 2                    # a rarer type, drawn as "Other"
    assert set(per_version.values()) == {20}


def test_every_failure_type_is_drawn_or_pooled():
    shown = {t for t, _, _ in P.SHOWN_FAILURES}
    assert shown <= set(A.FAILURE_TYPES)                           # pooled types are the rest of the list


def test_folders_with_fewer_than_five_repeats_still_get_every_figure(tmp_path):
    a = write_runs(tmp_path / "k3", "llama-qwen9b", 3, {"1": (2, "over_escalated")})
    b = write_runs(tmp_path / "k1", "ollama-qwen9b", 1, {"1": (1, "over_escalated")})
    written = P.make_figures([a, b], tmp_path / "out", ("png",))
    assert {p.stem for p in written} == set(P.FIGURE_NAMES)
    runs = A.load_runs(a, read_traces=False)
    fig = P.pass_by_version(runs, "llama-qwen9b")
    assert len(fig.axes[0].get_yticks()) == len(A.VERSION_ORDER)   # no version dropped for lack of repeats

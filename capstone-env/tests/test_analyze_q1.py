"""The Q1 analysis script (scripts/analyze_q1.py): its estimators, intervals, sign test and failure types on
small hand-made data, so every number in docs/q1_analysis.md rests on tested code."""

from __future__ import annotations

import csv
import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

from capstone.credit.grader import DECISION_SEVERITY

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/analyze_q1.py"
_spec = importlib.util.spec_from_file_location("analyze_q1", SCRIPT)
A = importlib.util.module_from_spec(_spec)
sys.modules["analyze_q1"] = A   # dataclasses look their module up while the script loads
_spec.loader.exec_module(A)


def run(family="F001", version="1", mode="unscripted", repeat=0, passed=True, decision="valid", **kw):
    return A.Run(family=family, version=version, mode=mode, repeat=repeat, passed=passed, decision=decision,
                 final_action=kw.get("final_action", "decline"), expected=kw.get("expected", "decline"),
                 status=kw.get("status", "completed"), stop_reason=kw.get("stop_reason", "final_action"),
                 attempt=kw.get("attempt", 1))


def test_the_script_imports_nothing_from_capstone():
    text = SCRIPT.read_text()
    assert "import capstone" not in text and "from capstone" not in text


def test_every_grader_decision_label_has_a_failure_type():
    assert set(A.DECISION_LABELS) == set(DECISION_SEVERITY)
    assert set(A.FAILURE_TYPES) == (set(DECISION_SEVERITY) - {"valid"}) | {"valid_decision_wrong_record"}
    assert set(A.FAILURE_NAMES) == set(A.FAILURE_TYPES)


@pytest.mark.parametrize("n,c,k,expected", [(5, 5, 5, 1.0), (5, 4, 5, 0.0), (5, 4, 2, 0.6), (5, 4, 4, 0.2),
                                            (10, 7, 1, 0.7), (3, 3, 5, None)])
def test_pass_hat_k(n, c, k, expected):
    got = A.pass_hat_k(n, c, k)
    assert got == expected if expected is None else math.isclose(got, expected)


def test_pass_k_is_a_mean_over_conversations_and_pass1_equals_pooled_with_equal_n():
    runs = [run(repeat=i, passed=i < 4) for i in range(5)] + \
           [run(version="2", repeat=i, passed=True) for i in range(5)]
    convs = A.conversations(runs)
    assert math.isclose(A.mean_pass_k(convs, 1), 0.9)
    assert math.isclose(A.pooled_pass1(convs), 0.9)
    assert math.isclose(A.mean_pass_k(convs, 5), 0.5)       # one conversation all-pass, one not
    assert math.isclose(A.mean_pass_k(convs, 2), (0.6 + 1.0) / 2)


def test_ungraded_runs_leave_the_denominator():
    convs = A.conversations([run(passed=True), run(repeat=1, passed=None)])
    assert convs == {("F001", "1", "unscripted"): [True]}


def test_failure_types_cover_every_failed_run_once():
    runs = [run(passed=True), run(passed=False, decision="over_escalated"), run(passed=False, decision="valid"),
            run(passed=False, decision="invalid_approval"), run(passed=None, decision="")]
    types = [A.failure_type(r) for r in runs]
    assert types == [None, "over_escalated", "valid_decision_wrong_record", "invalid_approval", None]
    assert sum(t is not None for t in types) == sum(r.passed is False for r in runs)


def test_decision_only_ignores_the_record():
    assert run(passed=False, decision="valid").decision_ok is True
    assert run(passed=False, decision="no_decision").decision_ok is False
    assert run(passed=None).decision_ok is None


@pytest.mark.parametrize("diffs,expected", [
    ([1] * 6, (6, 0, 0, 0.03125)),
    ([1, -1], (1, 1, 0, 1.0)),
    ([0, 0, 0], (0, 0, 3, 1.0)),
    ([1] * 5 + [-1] * 2, (5, 2, 0, 0.453125)),
])
def test_sign_test_is_exact_and_two_sided(diffs, expected):
    pos, neg, ties, p = A.sign_test(diffs)
    assert (pos, neg, ties) == expected[:3] and math.isclose(p, expected[3])


def _two_family_convs():
    runs = [run(family="F001", version=v, repeat=i, passed=True) for v in "12" for i in range(5)] + \
           [run(family="F002", version=v, repeat=i, passed=i < 2) for v in "12" for i in range(5)]
    return A.conversations(runs)


def test_cluster_bootstrap_resamples_families_and_is_reproducible():
    convs = _two_family_convs()
    stat = lambda s: A.mean_pass_k(s, 1)
    lo, hi = A.cluster_bootstrap(convs, lambda k: k[-3], stat, 500, seed=1)
    assert (lo, hi) == A.cluster_bootstrap(convs, lambda k: k[-3], stat, 500, seed=1)
    # Only three family draws are possible: both F001 (1.0), mixed (0.7), both F002 (0.4).
    assert math.isclose(lo, 0.4) and math.isclose(hi, 1.0)


def test_run_bootstrap_keeps_conversations_fixed():
    convs = {("F001", "1", "unscripted"): [True] * 5}
    assert A.run_bootstrap(convs, lambda s: A.mean_pass_k(s, 1), 200, seed=1) == (1.0, 1.0)


def test_subsets_and_first_k_repeats():
    runs = [run(family=f, repeat=i) for f in ("F001", "F003", "S01") for i in range(3)]
    assert {r.family for r in A.subset(runs, frozenset({"F003", "S01"}))} == {"F001"}
    assert {r.repeat for r in A.first_k_repeats(runs, 2)} == {0, 1}


def test_load_runs_reads_runs_csv_and_trace_summary(tmp_path):
    (tmp_path / "traces").mkdir()
    (tmp_path / "traces/a.json").write_text(json.dumps({"attempt": 2, "summary": {"stop_reason": "no_decision"}}))
    cols = ["run_id", "case_id", "version", "mode", "model", "repeat", "status", "expected_outcome", "final_action",
            "passed", "check_decision", "trace"]
    with open(tmp_path / "runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerow(dict(run_id="a", case_id="F002", version="5b", mode="scripted", model="m", repeat="3",
                        status="completed", expected_outcome="renew", final_action="none", passed="False",
                        check_decision="no_decision", trace="traces/a.json"))
    [r] = A.load_runs(tmp_path)
    assert (r.family, r.version, r.mode, r.repeat, r.passed) == ("F002", "5b", "scripted", 3, False)
    assert (r.stop_reason, r.attempt, r.final_action) == ("no_decision", 2, "none")
    assert A.model_name(tmp_path) == "m"


def test_companies_come_from_the_family_files():
    companies = A.load_companies()
    assert companies["F001"] == companies["F002"] == "LMT"
    assert companies["S01"] == companies["S02"] == "AON"
    assert len(set(companies.values())) == 5


def _write_folder(path, families, model="m"):
    (path / "traces").mkdir(parents=True)
    cols = ["run_id", "case_id", "version", "mode", "model", "repeat", "status", "expected_outcome", "final_action",
            "passed", "check_decision", "trace"]
    with open(path / "runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for f in families:
            for mode in ("unscripted", "scripted"):
                for r in range(2):
                    w.writerow(dict(run_id=f"{f}{mode}{r}", case_id=f, version="1", mode=mode, model=model, repeat=r,
                                    status="completed", expected_outcome="decline", final_action="decline",
                                    passed=str(r == 0), check_decision="valid", trace=""))


def test_report_builds_for_a_small_replication_with_one_family(tmp_path):
    """An outside replication may run only some families; empty family sets must not crash the report."""
    _write_folder(tmp_path / "a", ["S01"])
    _write_folder(tmp_path / "b", ["S01"], model="other")
    report = A.build_report([tmp_path / "a", tmp_path / "b"], batches="0-1", boot=50, seed=1)
    assert "# Q1 analysis" in report and "Without F003, S01, S02" not in report.split("## By version")[0]
    assert "No family × version has both modes" in report   # the core-family mode comparison has nothing left


def test_run_bootstrap_is_biased_for_pass_k_so_the_report_gives_it_for_pass1_only(tmp_path):
    convs = {("F001", str(v), "unscripted"): [True, True, True, True, False] for v in range(20)}
    lo, hi = A.run_bootstrap(convs, lambda s: A.mean_pass_k(s, 5), 400, seed=1)
    assert A.mean_pass_k(convs, 5) == 0.0 and lo >= 0.0 and hi > 0.0   # the estimate sits at the edge: biased
    _write_folder(tmp_path / "a", ["F001", "F002"])
    report = A.build_report([tmp_path / "a"], batches=None, boot=50, seed=1)
    line = next(l for l in report.splitlines() if l.startswith("| pass^2 |"))
    assert line.rstrip(" |").endswith("—")


def test_the_headline_set_leaves_out_f003_in_every_section_the_report_quotes(tmp_path):
    """The report pools the families other than F003; the script must give each quoted section for that set."""
    _write_folder(tmp_path / "a", ["F001", "F003"])
    _write_folder(tmp_path / "b", ["F001", "F003"], model="other")
    report = A.build_report([tmp_path / "a", tmp_path / "b"], batches=None, boot=50, seed=1)
    assert A.HEADLINE == ("Without F003", frozenset({"F003"}))
    for heading in ("## By version (Without F003)", "## Failure types (Without F003)",
                    "## Mode comparison (Without F003)", "### By version (Without F003)",
                    "### Failure types (Without F003)", "### Mode comparison (Without F003)",
                    "### Decision-only pass rates (final record ignored)"):
        assert heading in report, heading
    comparison = report.split("### other vs m")[1]
    assert "**Without F003**" in comparison
    section = report.split("## By version (Without F003)")[1].split("##")[0]
    assert "| 1 Upfront | 2 |" in section          # F001's two modes only: F003 is left out

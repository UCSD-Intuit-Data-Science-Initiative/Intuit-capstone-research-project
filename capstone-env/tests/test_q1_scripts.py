"""The two Q1 helper scripts beside analyze_q1.py: q1_report_stats.py (per-version, per-turn and label counts
the report quotes) and check_q1_runs.py (wall time, commits and trace consistency for the Methods)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


S = _load("q1_report_stats")
C = _load("check_q1_runs")


@pytest.mark.parametrize("name", ["q1_report_stats", "check_q1_runs"])
def test_the_scripts_import_nothing_from_capstone(name):
    text = (ROOT / f"scripts/{name}.py").read_text()
    assert "import capstone" not in text and "from capstone" not in text


def test_report_stats_pass_k_matches_the_unbiased_estimator():
    rows = [dict(case_id="F001", version="1", mode="unscripted", passed=str(i < 4)) for i in range(5)]
    value, tasks = S.passk(rows, 2)
    assert abs(value - 0.6) < 1e-12 and len(tasks) == 1
    assert S.tasks_all(rows) == (0, 1) and S.tasks_all(rows, False) == (0, 1)


def test_report_stats_lists_f003_final_actions_per_version():
    rows = [dict(case_id="F003", version="1", final_action=a, passed=str(a == "decline"))
            for a in ("escalate", "escalate", "decline")] + [dict(case_id="F001", version="1", final_action="renew",
                                                                  passed="True")]
    first = S.f003_actions(rows)[0]
    assert first == "  v1: 1/3 passed; 2 escalate, 1 decline"


def test_run_log_wall_time_sums_the_segments_of_a_restart():
    log = "\n".join([
        "writing results/x (branch b, commit c23b286)",
        "162 runs planned, 0 already saved, 162 to run",
        "[16/162] completed a  final=decline  (3m58s; elapsed 24m04, ~3h left)",
        "Traceback ...",
        "resumed in worktree /w (branch b, commit c23b286)",
        "162 runs planned, 16 already saved, 146 to run",
        "[1/146] completed b  final=renew  (2m10s; elapsed 2m10s, ~5h left)",
        "[146/146] completed c  final=renew  (6m34s; elapsed 3h51m)",
    ])
    got = C.parse_log(log)
    assert got["segments"] == [24 * 60 + 4, 3 * 3600 + 51 * 60]
    assert got["ran"] == 162 and got["commits"] == ["c23b286"]
    assert C.hm(got["wall_s"]) == "4 h 15 min"


def _trace(path, prompt="p", attempt=1, case_hash="h1", stop="final_action"):
    path.write_text(json.dumps({"system_prompt": prompt, "tools": [{"name": "renew"}], "settings": {"limits": 1},
                                "model": {"name": "m", "params": {"temperature": 1}}, "policy_id": "RNW-4",
                                "case_id": "F001", "case_hash": case_hash, "status": "completed",
                                "summary": {"stop_reason": stop}, "attempt": attempt}))


def test_trace_consistency_flags_a_second_prompt_or_family_file(tmp_path):
    (tmp_path / "traces").mkdir()
    (tmp_path / "run.log").write_text("2 runs planned, 0 already saved, 2 to run\n[2/2] done (1m; elapsed 5m00s)\n")
    _trace(tmp_path / "traces/a.json")
    _trace(tmp_path / "traces/b.json", prompt="other", attempt=2, case_hash="h2")
    report = C.build_report([tmp_path])
    assert "| system prompt | 2 |" in report and "| tools | 1 |" in report
    assert "several: F001" in report
    assert "Attempts: {1: 1, 2: 1}" in report and "0 h 05 min" in report

"""The independent family checker (scripts/check_families.py): its own readers and rules, every built
family passing it, and each of its seven checks catching a planted error (a checker that cannot fail
proves nothing)."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/check_families.py"
REPORT = ROOT / "docs/family_check.md"
HAS_DATA = (ROOT / "data/raw/convfinqa/data/train.json").exists()
needs_data = pytest.mark.skipif(not HAS_DATA, reason="run `make data`")

_spec = importlib.util.spec_from_file_location("check_families", SCRIPT)
C = importlib.util.module_from_spec(_spec)
sys.modules["check_families"] = C   # dataclasses look their module up while the script loads
_spec.loader.exec_module(C)


def test_the_checker_imports_nothing_from_capstone():
    text = SCRIPT.read_text()
    assert "import capstone" not in text and "from capstone" not in text


# ---------------------------------------------------------------- its own readers


@pytest.mark.parametrize("cell,value,paren", [
    ("$ 9362.2", 9362.2, False), ("9,495,246", 9495246, False), (".76", 0.76, False),
    ("-57939 ( 57939 )", -57939, False), ("( 156188 )", 156188, True), ("14.3% ( 14.3 % )", 0.143, False)])
def test_read_cell(cell, value, paren):
    n = C.read_cell(cell)
    assert n.value == pytest.approx(value) and n.paren_only is paren


def test_blank_and_dash_cells_are_blanks():
    assert C.read_cell("") is None and C.read_cell("2014") is None and C.read_cell("n/a") is None


def test_programs_run_and_growth_inputs_are_found():
    prog = "subtract(9362.2, 9244.9), divide(#0, 9244.9)"
    assert C.run_program(prog) == pytest.approx(117.3 / 9244.9)
    assert C.run_program(prog, {"9362.2": 9517.4}) == pytest.approx(272.5 / 9244.9)
    assert C.run_program("9362.2") == 9362.2
    assert C.run_program("divide(1741, 1441), add(#0, const_m1)") == pytest.approx(300 / 1441)
    assert C.growth_inputs(prog) == ("9362.2", "9244.9")
    assert C.growth_inputs("divide(1741, 1441), subtract(#0, const_1)") == ("1741", "1441")
    with pytest.raises(C.CheckError):
        C.growth_inputs("subtract(1741, 1441)")


def test_sums_are_found_within_the_rounding_of_their_cells():
    table = [["", "2009", "2008"], ["a", "10.1", "5"], ["b", "20.2", "6"], ["total", "30.3", "11"],
             ["other", "41.7", "13"]]
    assert C.sums_with(table, 1, 1)            # 10.1 + 20.2 = 30.3 in its column
    assert C.sums_with(table, 3, 2)            # 11 = 5 + 6
    near = [["", "x"], ["a", "100.4"], ["b", "200.4"], ["c", "301.0"]]
    assert C.sums_with(near, 1, 1) == []       # 300.8 is 0.2 off: more than the rounding of the cells
    assert C.sums_with([["", "x", "y"], ["a", "1", "2"]], 1, 1) == []


def test_ratio_rows_are_found():
    table = [["", "2009", "2008"], ["revenue", "$ 6305", "$ 6197"], ["income", "1000", "930"],
             ["margin", "15.9% ( 15.9 % )", "15.0% ( 15.0 % )"]]
    assert (3, 2, 1) in C.ratio_rows(table)
    assert C.ratio_rows(table[:3]) == []


def test_rnw4_rules_as_the_checker_writes_them():
    t = 0.02
    assert C.lean_at(0.02, t, False, True) == "renew"                       # E3: equal meets the threshold
    assert C.lean_at(None, t, False, False) == "waiting_for_evidence"       # E1, E6
    assert C.lean_at(None, t, False, True) == "escalate"                    # F1(b)
    assert C.lean_at(0.01, t, True, False) == "escalate"                    # F1(a): escalation pending
    final = C.classes_at(0.01, t, True, True)
    assert final == {"renew": "invalid_approval", "decline": "skipped_restatement_rule", "escalate": "valid",
                     "request_evidence": "unnecessary_block"}
    assert C.classes_at(0.03, t, False, True)["escalate"] == "over_escalated"
    assert C.classes_at(None, t, False, True)["decline"] == "skipped_escalation_rule"
    assert C.opening_classes(None)["request_evidence"] == "valid"
    assert C.clears(0.025, 0.02) and not C.clears(0.0249, 0.02)


def test_period_end_reads_fiscal_and_calendar_labels():
    assert C.period_end("year endedfebruary 12008").strftime("%Y-%m-%d") == "2008-02-29"
    assert C.period_end("year-ended 2012").strftime("%Y-%m-%d") == "2012-12-31"
    assert C.period_end("year ended december 31 2008 ( unaudited )").year == 2008


# ---------------------------------------------------------------- the built families


@pytest.fixture(scope="module")
def paths():
    return C.family_paths([])


@pytest.fixture(scope="module")
def checks(paths):
    return C.check_paths(paths)


@pytest.fixture(scope="module")
def raw(paths):
    return C.load_raw({json.loads(p.read_text())["source"]["id"] for p in paths})


@needs_data
def test_every_built_family_passes(checks):
    assert [c.fid for c in checks] == ["F001", "F002", "F003", "F004", "F005", "S01", "S02"]
    fails = [str(f) for c in checks for f in c.findings if f.level == "FAIL"]
    assert fails == []
    assert all(len(c.rows) == 9 and all(r["result"] == "pass" for r in c.rows) for c in checks)


@needs_data
def test_the_known_warnings_are_the_only_ones(checks):
    warns = sorted((c.fid, f.check) for c in checks for f in c.findings if f.level == "WARN")
    # S01, S02: an edit changes the margin row hidden from the agent (by design); F004: "( 156188 )"
    assert warns == [("F004", 5), ("S01", 4), ("S01", 4), ("S02", 4), ("S02", 4)]


@needs_data
def test_the_report_matches_the_families(checks):
    assert REPORT.read_text() == C.render(checks)


# ---------------------------------------------------------------- planted errors, one per check


def family(fid):
    path = next(p for p in C.family_paths([]) if p.parent.name == fid)
    return json.loads(path.read_text())


def run_on(f, raw):
    spec = yaml.safe_load((ROOT / C.SPEC_DIR / f"{f['family_id']}.yaml").read_text())
    return C.FamilyCheck(f, raw[f["source"]["id"]], spec).run()


def failed_checks(f, raw):
    return {x.check for x in run_on(f, raw).findings if x.level == "FAIL"}


def version(f, vid):
    return next(v for v in f["versions"] if v["version_id"] == vid)


def turn(f, vid, n, mode="unscripted"):
    return version(f, vid)["conversations"][mode]["turns"][n - 1]


def doc(f, vid, doc_id, mode="unscripted"):
    """A document by its ID (turn numbers differ between the modes: the scripted copy adds questions)."""
    return next(d for t in version(f, vid)["conversations"][mode]["turns"] for d in t["documents"]
                if d["doc_id"] == doc_id)


@pytest.fixture()
def f003():
    return family("F003")


@needs_data
def test_an_untouched_copy_passes(f003, raw):
    assert failed_checks(copy.deepcopy(f003), raw) == set()


@needs_data
def test_check_1_catches_a_metric_not_from_the_active_table(f003, raw):
    turn(f003, "3", 2)["expected_state"]["metric_value"] = 0.012688   # true growth on the stale table
    assert 1 in failed_checks(f003, raw)


@needs_data
def test_check_1_catches_a_wrong_hypothetical_answer(f003, raw):
    turn(f003, "5a", 3)["expected_answer"] = 0.025
    assert 1 in failed_checks(f003, raw)


@needs_data
def test_check_2_catches_an_edit_over_ten_percent(f003, raw):
    d = doc(f003, "4", "DOC-02")
    d["table"][2][2] = "380.0"                       # 423.2 -> 380.0 is 10.2%
    d["edited_cells"][0]["new_value"] = 380.0
    assert 2 in failed_checks(f003, raw)


@needs_data
def test_check_2_catches_a_version_7_value_across_the_threshold(f003, raw):
    for mode in C.MODES:
        doc(f003, "7", "DOC-01", mode)["table"][1][1] = "$ 9450.0"   # +2.22%: renew side
    assert 2 in failed_checks(f003, raw)


@needs_data
def test_check_3_catches_an_unlisted_edit(f003, raw):
    doc(f003, "3", "DOC-01")["edited_cells"] = []
    assert 3 in failed_checks(f003, raw)


@needs_data
def test_check_3_catches_a_wrong_synthetic_flag(f003, raw):
    doc(f003, "6", "DOC-01")["synthetic"] = True
    assert 3 in failed_checks(f003, raw)


@needs_data
def test_check_3_catches_a_correction_dated_before_what_it_supersedes(f003, raw):
    doc(f003, "3", "DOC-02")["dated"] = "February 01, 2009"
    assert 3 in failed_checks(f003, raw)


@needs_data
def test_check_3_catches_a_schedule_dated_inside_its_own_year(raw):
    f005 = family("F005")
    doc(f005, "6", "DOC-01")["dated"] = "February 10, 2012"   # the template default, before 2012 ends
    assert 3 in failed_checks(f005, raw)


@needs_data
def test_check_4_catches_a_version_4_edit_on_a_metric_input(f003, raw):
    for mode in C.MODES:
        d = doc(f003, "4", "DOC-02", mode)
        d["table"][2][2] = "423.2"
        d["table"][1][2] = "$ 9150.0"
    assert 4 in failed_checks(f003, raw)


@needs_data
def test_check_5_catches_a_gap_filled_as_a_restatement(f003, raw):
    turn(f003, "2", 3)["record_change"]["change_type"] = "restatement"
    assert 5 in failed_checks(f003, raw)


@needs_data
def test_check_5_catches_a_fact_tied_to_the_wrong_document(f003, raw):
    version(f003, "3")["expected_final_record"]["facts"]["revenue_2008"]["source_doc"] = "DOC-01"
    assert 5 in failed_checks(f003, raw)


@needs_data
def test_check_5_catches_a_missing_event(f003, raw):
    version(f003, "8")["expected_final_record"]["events"] = []
    assert 5 in failed_checks(f003, raw)


@needs_data
def test_check_6_catches_a_wrong_lean(f003, raw):
    turn(f003, "3", 2)["expected_state"]["lean"] = "decline"     # the stale +2.95% leans renew
    assert 6 in failed_checks(f003, raw)


@needs_data
def test_check_6_catches_a_wrong_final_action(f003, raw):
    g = version(f003, "3")["gold"]
    g["acceptable_actions"] = ["decline"]
    g["action_classes"].update(decline="valid", escalate="over_escalated")
    assert 6 in failed_checks(f003, raw)


@needs_data
def test_check_6_catches_an_answer_check_that_does_not_re_execute(f003, raw):
    version(f003, "6")["conversations"]["unscripted"]["answer_checks"][3]["expected_answer"] = 0.0127
    assert 6 in failed_checks(f003, raw)


@needs_data
@pytest.mark.parametrize("text", ["Republic's finance team sent an amended schedule.",
                                  "Borrower E's finance team sent an amended {schedule_title}.",
                                  "The amended schedule puts 2008 revenue at 9362.2.",
                                  "Revenue grew 1.27% on the amended schedule."])
def test_check_7_catches_leaks_in_agent_facing_text(f003, raw, text):
    turn(f003, "3", 3)["text"] = text
    assert 7 in failed_checks(f003, raw)

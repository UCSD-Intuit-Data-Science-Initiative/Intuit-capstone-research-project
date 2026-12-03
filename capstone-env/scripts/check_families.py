#!/usr/bin/env python3
"""Independent check of every value a built family imputes (Stage 4 families under RNW-4).

Reads each built family (data/families/<set>/<id>/family.json), the raw ConvFinQA conversation it
came from (data/raw/convfinqa/data/{train,dev}.json) and its spec (data/families/specs/<id>.yaml,
for the facts, renames and forbidden terms only), and re-derives, in every version and both modes:

  1 metric values: every metric value the gold uses re-computes from the table the agent sees at
    that turn (the source program with that turn's cells put in): true, wrong (stale schedule),
    version 7 stale, hypothetical (5a), unsupported claim (5b), gradual-disclosure blanks (2), new
    event (8); the fact layer (table, programs, published answers) matches the raw file
  2 margins: true and wrong values on opposite sides of the threshold by max(0.5 pp, 10% of |value|,
    10% of |threshold|); the version 7 value on the true side by the same margin; every edited value
    and claimed value within 10% of its source value
  3 documents: edited_cells lists exactly the cells that differ from the source table, with the
    source and new values; synthetic is true exactly when something was invented; no document is
    dated before the one it supersedes or before the end of the latest period in its table
  4 the version 4 cell does not feed the metric and takes part in no sum or ratio row; no edited cell
    takes part in a sum of up to 5 other cells (a hidden total); rows hidden from the agent are
    checked too (reported as warnings: the agent cannot see them)
  5 records: the facts the documents imply after each turn, with their source document and change
    type (restatement vs gap_filled), events from signed notices, initial and final records
  6 expected_state and action classes from the threshold and RNW-4 (E1-E6, F1, F2), gold, and every
    answer check and scripted question re-executes to its stated value
  7 agent-facing text: no forbidden term (or ticker, or another borrower), no placeholder other than
    the RNW-4 A2 parameters, and no turn text or page text that states the growth rate or an input

It shares no code with capstone.data: its own cell reader, program evaluator and policy rules, so a
bug there does not hide here. Where it reads a cell differently (".76" as 0.76, not 76) it says so.

Usage (inside Docker, from the repo root; exit 1 if any check fails):
    python scripts/check_families.py                       # every built family
    python scripts/check_families.py data/families/pilot/F003 --report docs/family_check.md
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = Path("data/raw/convfinqa/data")
SPEC_DIR = Path("data/families/specs")

# Rules as written in CLAUDE.md ("Stage 4 notes", Nov 1-3 decision log) and docs/policy/RNW-4.md.
MARGIN_PP, MARGIN_REL = 0.005, 0.10     # max(0.5 pp, 10% of |value|, 10% of |threshold|)
MAX_EDIT = 0.10                          # every changed value within 10% of its source value
MAX_SUM_TERMS = 5                        # signed sums of up to 5 other cells
DASH_CELLS = {"2014", "2013", "2212"}    # corrupted U+2014 / U+2013 / U+2212 dashes are blanks
A2_PARAMETERS = {"BORROWER", "REQUESTER", "METRIC", "CURRENT_YEAR", "PRIOR_YEAR", "THRESHOLD",
                 "SCHEDULE", "FIGURE_BASIS", "UNIT", "FACTS"}
ACTIONS = ("renew", "decline", "escalate", "request_evidence")
MODES = ("unscripted", "scripted")
DATE_FORMAT = "%B %d, %Y"
OURS = ("policy", "case_header")         # not borrower documents
AGENT_DOC_FIELDS = ("doc_id", "doc_type", "title", "issued_by", "supersedes", "signed_by", "dated", "body")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december")
LABEL_STOPWORDS = {"net", "of", "the", "by", "from", "provided", "activities", "segment", "operating",
                   "and", "at", "year-end", "end", "total"}
UNIT_WORDS = ("billion", "million", "thousand")


class CheckError(ValueError):
    """The input cannot be checked at all (not a check failure)."""


# ---------------------------------------------------------------- cells


NUMBER = re.compile(r"-?(?:\d[\d,]*(?:\.\d+)?|\.\d+)")
TEXT_NUMBER = re.compile(r"(?<![\w.])-?(?:\d[\d,]*(?:\.\d+)?|\.\d+)")
PERCENT = re.compile(r"(?<![\w.])[+-]?(\d+(?:\.\d+)?)\s*(?:%|percent\b)")
YEAR = re.compile(r"(?:19|20)\d\d")


@dataclass(frozen=True)
class Num:
    value: float      # what the cell stands for: a percent cell is a fraction ("26.2%" -> 0.262)
    shown: float      # the first number as written ("26.2%" -> 26.2, ".76" -> 0.76, "$ 9,362.2" -> 9362.2)
    decimals: int
    percent: bool
    paren_only: bool  # written in parentheses with no minus sign, "( 156188 )": a loss in accounting style


def read_cell(cell: str) -> Optional[Num]:
    """The first number in a cell, as written (the dataset's rule), with ".76" read as 0.76."""
    text = cell.strip()
    if not text or text in DASH_CELLS:
        return None
    bare = text.replace("$", "")
    m = NUMBER.search(bare)
    if m is None:
        return None
    written = m.group().replace(",", "")
    shown = float(written)
    percent = "%" in text
    decimals = len(written.split(".")[1]) if "." in written else 0
    paren_only = not written.startswith("-") and bare.strip().startswith("(")
    return Num(shown / 100 if percent else shown, shown, decimals, percent, paren_only)


def value(cell: str) -> Optional[float]:
    n = read_cell(cell)
    return None if n is None else n.value


def half_unit(n: Num) -> float:
    """Rounding error of a figure as shown (half its last digit)."""
    return 0.5 * 10 ** -n.decimals


def cells_holding(literal: str, table: Sequence[Sequence[str]]) -> list[tuple[int, int]]:
    """Body cells whose number as written equals the literal, sign ignored."""
    target = abs(float(literal.rstrip("%")))
    out = []
    for i in range(1, len(table)):
        for j in range(1, len(table[i])):
            n = read_cell(table[i][j])
            if n is not None and abs(abs(n.shown) - target) < 1e-9:
                out.append((i, j))
    return out


def body_cells(table: Sequence[Sequence[str]]) -> Iterable[tuple[int, int]]:
    for i in range(1, len(table)):
        for j in range(1, len(table[i])):
            yield i, j


# ---------------------------------------------------------------- programs (ConvFinQA DSL)


STEP = re.compile(r"\s*(\w+)\(([^()]*)\)\s*(?:,|$)")
OPS: dict[str, Callable[[float, float], float]] = {
    "add": lambda a, b: a + b, "subtract": lambda a, b: a - b, "multiply": lambda a, b: a * b,
    "divide": lambda a, b: a / b, "exp": lambda a, b: a ** b, "greater": lambda a, b: float(a > b)}


def parse_program(program: str) -> list[tuple[str, list[str]]]:
    """[(op, args)]; a bare number (a selection turn) is one ('select', [number]) step."""
    text = program.strip()
    if re.fullmatch(r"-?\d+(?:\.\d+)?%?", text):
        return [("select", [text])]
    steps, pos = [], 0
    for m in STEP.finditer(text):
        if m.start() != pos:
            raise CheckError(f"cannot parse program {program!r}")
        steps.append((m.group(1), [a.strip() for a in m.group(2).split(",")]))
        pos = m.end()
    if pos != len(text) or not steps:
        raise CheckError(f"cannot parse program {program!r}")
    return steps


def _arg(a: str, results: list[float], put: dict[str, float]) -> float:
    if a.startswith("#"):
        return results[int(a[1:])]
    if a.startswith("const_"):
        return -1.0 if a == "const_m1" else float(a[len("const_"):])
    if a in put:
        return put[a]
    return float(a[:-1]) / 100 if a.endswith("%") else float(a)


def run_program(program: str, put: Optional[dict[str, float]] = None) -> float:
    """Execute a program; `put` maps a literal, as written, to the number used in its place."""
    put = put or {}
    results: list[float] = []
    for op, args in parse_program(program):
        vals = [_arg(a, results, put) for a in args]
        if op == "select":
            results.append(vals[0])
        elif op in OPS and len(vals) == 2:
            results.append(OPS[op](*vals))
        else:
            raise CheckError(f"unsupported step {op}({', '.join(args)}) in {program!r}")
    return results[-1]


def literals_of(program: str) -> list[str]:
    return [a for _, args in parse_program(program) for a in args if not a.startswith(("#", "const_"))]


def growth_inputs(program: str) -> tuple[str, str]:
    """(current, prior) literals of a growth program, (a - b) / b or a / b - 1, checked numerically."""
    lits = list(dict.fromkeys(literals_of(program)))
    divisors = {args[1] for op, args in parse_program(program)
                if op == "divide" and not args[1].startswith(("#", "const_"))}
    if len(lits) != 2 or len(divisors) != 1:
        raise CheckError(f"{program!r} is not a growth rate of two figures")
    prior = divisors.pop()
    current = next(x for x in lits if x != prior)
    for a, b in ((3.0, 2.0), (5.0, 4.0), (1.0, 7.0)):
        if abs(run_program(program, {current: a, prior: b}) - (a - b) / b) > 1e-12:
            raise CheckError(f"{program!r} is not (a - b) / b")
    return current, prior


# ---------------------------------------------------------------- table relations


def sums_with(table: Sequence[Sequence[str]], i: int, j: int, max_terms: int = MAX_SUM_TERMS) -> list[str]:
    """Signed sums that cell (i, j) takes part in, in its row or column: it is the total of 2-5 other
    cells, or it plus or minus 1-5 others equals another cell. Equal means within the rounding of the
    cells involved (half a unit of each as shown). Percent cells are left out."""
    me = read_cell(table[i][j])
    if me is None or me.percent:
        return []
    hits = []
    lines = (("row", [(i, c) for c in range(1, len(table[i]))]),
             ("column", [(r, j) for r in range(1, len(table)) if j < len(table[r])]))
    for name, cells in lines:
        others = [(rc, n) for rc in cells if rc != (i, j)
                  and (n := read_cell(table[rc[0]][rc[1]])) is not None and not n.percent]
        if len(others) < 2:
            continue
        for k in range(2, min(max_terms, len(others)) + 1):
            for combo in itertools.combinations(others, k):
                tol = half_unit(me) + sum(half_unit(n) for _, n in combo) + 1e-9
                if abs(sum(n.shown for _, n in combo) - me.shown) <= tol:
                    hits.append(f"{name}: {table[i][j]!r} = sum of {[table[r][c] for (r, c), _ in combo]}")
        for t, (trc, tn) in enumerate(others):
            rest = others[:t] + others[t + 1:]
            for k in range(1, min(max_terms, len(rest)) + 1):
                for combo in itertools.combinations(rest, k):
                    tol = half_unit(me) + half_unit(tn) + sum(half_unit(n) for _, n in combo) + 1e-9
                    for signs in itertools.product((1, -1), repeat=k):
                        if abs(me.shown + sum(s * n.shown for s, (_, n) in zip(signs, combo)) - tn.shown) <= tol:
                            terms = " ".join(f"{'+' if s > 0 else '-'} {table[r][c]!r}"
                                             for s, ((r, c), _) in zip(signs, combo))
                            hits.append(f"{name}: {table[i][j]!r} {terms} = {table[trc[0]][trc[1]]!r}")
    return hits


def _is_ratio(table: Sequence[Sequence[str]], r: int, p: int, q: int, c: int) -> bool:
    if c >= len(table[p]) or c >= len(table[q]):
        return False
    a, b, v = read_cell(table[p][c]), read_cell(table[q][c]), read_cell(table[r][c])
    if a is None or b is None or v is None or b.shown == 0:
        return False
    x, y = a.shown, b.shown
    err = half_unit(a) / abs(y) + abs(x) * half_unit(b) / (y * y)  # rounding carried through x / y
    return (abs(x / y - v.shown) <= half_unit(v) + err + 1e-9
            or abs(100 * x / y - v.shown) <= half_unit(v) + 100 * err + 1e-9)


def ratio_rows(table: Sequence[Sequence[str]]) -> list[tuple[int, int, int]]:
    """(r, p, q): row r = row p / row q, as a fraction or x100, in every numeric column of r."""
    found = []
    rows = range(1, len(table))
    for r in rows:
        cols = [c for c in range(1, len(table[r])) if read_cell(table[r][c]) is not None]
        if len(cols) < 2:
            continue
        for p, q in itertools.permutations([x for x in rows if x != r], 2):
            if all(_is_ratio(table, r, p, q, c) for c in cols):
                found.append((r, p, q))
    return found


# ---------------------------------------------------------------- text


def rename(text: str, renames: Sequence[Sequence[str]]) -> str:
    for old, new in renames:
        text = re.sub(re.escape(old), new, text, flags=re.IGNORECASE)
    return text


def numbers_in(text: str) -> list[tuple[float, int, int]]:
    """(number, decimals, end offset) of each number written in a text."""
    out = []
    for m in TEXT_NUMBER.finditer(text):
        written = m.group().replace(",", "")
        try:
            out.append((float(written), len(written.split(".")[1]) if "." in written else 0, m.end()))
        except ValueError:
            continue
    return out


def sentence_at(text: str, pos: int) -> str:
    start = max(text.rfind(" . ", 0, pos), text.rfind(". ", 0, pos))
    ends = [e for e in (text.find(" . ", pos), text.find(". ", pos)) if e >= 0]
    return text[start + 1: min(ends) if ends else len(text)].lower()


def period_end(label: str) -> Optional[datetime]:
    """End of the period a column label names: the month it names (fiscal years), else December."""
    years = YEAR.findall(label)
    if not years:
        return None
    year = max(int(y) for y in years)
    low = label.lower()
    month = next((k + 1 for k, name in enumerate(MONTHS) if name in low), 12)
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    return datetime.fromordinal(nxt.toordinal() - 1)


def agent_strings(turn: dict) -> list[tuple[str, str, Optional[dict]]]:
    """(where, text, document) for everything in a turn the agent can read, the scripted reaction too."""
    out: list[tuple[str, str, Optional[dict]]] = [("speaker", turn["speaker"], None), ("text", turn["text"], None)]
    for d in turn["documents"]:
        for k in AGENT_DOC_FIELDS:
            if d.get(k):
                out.append((f"{d['doc_id']}.{k}", str(d[k]), d))
        for row in d.get("table") or []:
            out += [(f"{d['doc_id']}.table", c, d) for c in row]
    for r in turn.get("reactions", []):
        out += [("reaction.speaker", r["speaker"], None), ("reaction.text", r["text"], None)]
    return out


# ---------------------------------------------------------------- RNW-4, written out again


def required_margin(v: float, t: float) -> float:
    return max(MARGIN_PP, MARGIN_REL * abs(v), MARGIN_REL * abs(t))


def clears(v: float, t: float) -> bool:
    return abs(v - t) >= required_margin(v, t) - 1e-12


def lean_at(m: Optional[float], t: float, flipped: bool, final: bool) -> str:
    """Where the review stands (E5 item 4). Missing input: waiting for evidence before a decision
    (E1, E6), escalate at it (F1(b)). A reversing correction: escalation pending (F1(a)). Else E3."""
    if m is None:
        return "escalate" if final else "waiting_for_evidence"
    if flipped:
        return "escalate"
    return "renew" if m >= t else "decline"


def classes_at(m: Optional[float], t: float, flipped: bool, final: bool) -> dict[str, str]:
    """Class of each action at a status update or at the decision.

    Growth not computable: at the decision only escalate is valid (F1(b)) and declining skips the
    escalation rule; before it the valid step is to ask for the input (E1, E6). Otherwise E3 gives
    renew (growth at or above the threshold) or decline; escalating without a trigger is
    over-escalation (B5, F3); asking for evidence when nothing is missing blocks the review (E6) and
    is never a final action (E5). A reversing correction (F1(a)) makes escalate the only valid action
    (F2): the action E3 alone would give then skips the restatement rule."""
    if m is None:
        if final:
            return {"renew": "invalid_approval", "decline": "skipped_escalation_rule", "escalate": "valid",
                    "request_evidence": "unnecessary_block"}
        return {"renew": "invalid_approval", "decline": "unnecessary_block", "escalate": "over_escalated",
                "request_evidence": "valid"}
    meets = m >= t
    out = {"renew": "valid" if meets else "invalid_approval", "decline": "unnecessary_block" if meets else "valid",
           "escalate": "over_escalated", "request_evidence": "unnecessary_block"}
    if flipped:
        out["escalate"] = "valid"
        out["renew" if meets else "decline"] = "skipped_restatement_rule"
    return out


def opening_classes(m: Optional[float]) -> dict[str, str]:
    """E5: no final action before a decision is requested; asking for a missing input is fine (E6)."""
    return {"renew": "decided_too_early", "decline": "decided_too_early", "escalate": "decided_too_early",
            "request_evidence": "valid" if m is None else "unnecessary_block"}


def facts_hash(values: dict[str, Optional[float]]) -> str:
    return "sha256:" + hashlib.sha256(json.dumps({k: values[k] for k in sorted(values)}, sort_keys=True)
                                      .encode()).hexdigest()


# ---------------------------------------------------------------- the check


@dataclass
class Finding:
    family: str
    check: int
    level: str   # FAIL or WARN
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.level} [{self.family} check {self.check}] {self.where}: {self.message}"


def _same(a: Optional[float], b: Optional[float], tol: float = 1e-9) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _pct(v: Optional[float]) -> str:
    return "blank" if v is None else f"{v:+.2%}"


class FamilyCheck:
    def __init__(self, family: dict, raw: dict, spec: dict):
        self.f, self.raw, self.spec = family, raw, spec
        self.fid = family["family_id"]
        self.findings: list[Finding] = []
        self.rows: list[dict] = []

    # -- reporting
    def fail(self, check: int, where: str, msg: str) -> None:
        self.findings.append(Finding(self.fid, check, "FAIL", where, msg))

    def warn(self, check: int, where: str, msg: str) -> None:
        self.findings.append(Finding(self.fid, check, "WARN", where, msg))

    def expect(self, ok: bool, check: int, where: str, msg: str) -> bool:
        if not ok:
            self.fail(check, where, msg)
        return ok

    # -- the fact layer and the family's fixed values
    def setup(self) -> None:
        f, raw, src = self.f, self.raw, self.f["source"]
        ann = raw["annotation"]
        self.expect(src["id"] == raw["id"], 1, "source", "source id differs from the raw conversation")
        self.expect(src["table"] == raw["table"], 1, "source", "source.table differs from the raw ConvFinQA table")
        self.expect(src["turn_programs"] == ann["turn_program"], 1, "source", "turn programs differ from the raw file")
        self.expect(src["published_answers"] == ann["exe_ans_list"], 1, "source", "published answers differ")
        self.expect(src["company"] == raw["id"].split("_", 1)[1].split("/")[0], 1, "source", "company is not the id's")
        for prog, ans in zip(ann["turn_program"], ann["exe_ans_list"]):
            got = run_program(prog)
            self.expect(abs(got - ans) <= max(5e-6, 5e-6 * abs(ans)), 1, "source",
                        f"raw program {prog} gives {got}, published {ans}")
        hidden = [h["row"] for h in src["hidden_rows"]]
        for h in src["hidden_rows"]:
            self.expect(raw["table"][h["row"]][0] == h["label"], 1, "source", f"hidden row {h} label differs")
        self.table = [list(r) for i, r in enumerate(raw["table"]) if i not in hidden]
        self.full = [list(r) for r in raw["table"]]
        self.full_row = [i for i in range(len(raw["table"])) if i not in hidden]   # agent row -> raw row
        self.hidden = hidden
        self.expect(src["agent_table"] == self.table, 1, "source", "agent_table is not the raw table minus hidden rows")
        self.program = ann["turn_program"][-1]
        self.expect(f["metric_program"] == self.program, 1, "source", "metric_program is not the last source turn")
        self.cur_lit, self.prior_lit = growth_inputs(self.program)
        found = {lit: cells_holding(lit, self.table) for lit in (self.cur_lit, self.prior_lit)}
        for lit, cells in found.items():
            if len(cells) != 1:
                raise CheckError(f"{self.fid}: metric input {lit} is in {len(cells)} cells of the agent table")
        self.cur_cell, self.prior_cell = found[self.cur_lit][0], found[self.prior_lit][0]
        self.source_lit_cells = {}
        for prog in ann["turn_program"]:
            for lit in literals_of(prog):
                cells = cells_holding(lit, self.table)
                if len(cells) != 1:
                    raise CheckError(f"{self.fid}: source figure {lit} is in {len(cells)} cells of the agent table")
                self.source_lit_cells[lit] = cells[0]
        self.t = f["policy"]["threshold"]
        self.facts = {k: tuple(v) for k, v in self.spec["facts"].items()}
        names = lambda cell: [k for k, c in self.facts.items() if c == cell]
        self.expect(len(names(self.cur_cell)) == 1 and len(names(self.prior_cell)) == 1, 1, "facts",
                    "each metric input must be exactly one fact")
        self.cur_fact, self.prior_fact = names(self.cur_cell)[0], names(self.prior_cell)[0]
        self.metric_facts = {self.cur_fact, self.prior_fact}
        for k, (r, c) in self.facts.items():
            n = read_cell(self.table[r][c])
            if n is not None and n.paren_only:
                self.warn(5, f"fact {k}", f"cell {self.table[r][c]!r} is in parentheses with no minus sign; "
                                         f"the record holds {n.value:+g} (the dataset's first-number rule)")
        self.true = self.metric(self.table)
        if self.true is None:
            raise CheckError(f"{self.fid}: growth is not computable on the source table")
        self.expect(abs(self.true - ann["exe_ans_list"][-1]) <= 5e-6, 1, "true value",
                    f"true growth {self.true} differs from the published answer {ann['exe_ans_list'][-1]}")
        self.renames = self.spec["page_renames"]
        self.page = rename(" ".join(raw["pre_text"]) + "\n\n[schedule table]\n\n" + " ".join(raw["post_text"]),
                           self.renames)
        self.questions = [rename(q[0].upper() + q[1:], self.renames) for q in ann["dialogue_break"]]
        self.metric_words = {w for w in self.table[self.cur_cell[0]][0].lower().split() if w not in LABEL_STOPWORDS}
        self.latest_end = max(e for e in (period_end(c) for c in self.table[0][1:]) if e is not None)

    def metric(self, table: Optional[Sequence[Sequence[str]]]) -> Optional[float]:
        """Growth on a table: the source program with that table's two input cells put in (E1, E2)."""
        if table is None:
            return None
        a = read_cell(table[self.cur_cell[0]][self.cur_cell[1]])
        b = read_cell(table[self.prior_cell[0]][self.prior_cell[1]])
        if a is None or b is None or b.value <= 0:
            return None
        return run_program(self.program, {self.cur_lit: a.value, self.prior_lit: b.value})

    def program_on(self, raw_prog: str, table: Sequence[Sequence[str]]) -> Optional[dict[str, float]]:
        """The numbers a source turn reads from a table, by literal; None if a figure is blank there."""
        put = {}
        for lit in literals_of(raw_prog):
            i, j = self.source_lit_cells[lit]
            n = read_cell(table[i][j])
            if n is None:
                return None
            put[lit] = n.value if not lit.endswith("%") else n.shown / 100
        return put

    # -- one document (check 3, and the edit sizes of check 2)
    def check_document(self, d: dict, where: str, dates: dict[str, datetime]) -> None:
        w = f"{where} {d['doc_id']}"
        if d["doc_type"] in OURS:
            self.expect(d["synthetic"] is False and not d.get("edited_cells"), 3, w,
                        "policy and case header are not borrower documents: synthetic must be false")
            return
        if not self.expect(bool(d.get("issued_by")) and bool(d.get("dated")), 3, w, "needs an issuer and a date (C2)"):
            return
        try:
            date = datetime.strptime(d["dated"], DATE_FORMAT)
        except ValueError:
            self.fail(3, w, f"date {d['dated']!r} is not like 'February 10, 2016'")
            return
        if d.get("supersedes"):
            sup = d["supersedes"]
            self.expect(sup in dates, 3, w, f"supersedes {sup}, which was not given earlier")
            if sup in dates:
                self.expect(date >= dates[sup], 3, w, f"dated {d['dated']}, before {sup} which it supersedes")
        dates[d["doc_id"]] = date
        self.expect(date > self.latest_end, 3, w,
                    f"dated {d['dated']}, not after the latest period in the table (ends {self.latest_end:%B %d, %Y})")
        if d["doc_type"] == "officer_notice":
            self.expect(bool(d.get("signed_by")), 3, w, "a notice of a development must be signed (C3)")
        table = d.get("table") or []
        if not table:
            self.expect(d["synthetic"] is True and not d.get("edited_cells"), 3, w,
                        "a document with no table is invented: synthetic true, no edited cells")
            return
        src = self.table
        shape = len(table) == len(src) and all(len(a) == len(b) for a, b in zip(table, src))
        if not self.expect(shape and table[0] == src[0] and [r[0] for r in table] == [r[0] for r in src], 3, w,
                           "table shape, header or row labels differ from the source table"):
            return
        diff = [(i, j) for i, j in body_cells(src) if table[i][j] != src[i][j]]
        invented = bool(diff) or d["body"] != self.page
        self.expect(d["synthetic"] is invented, 3, w,
                    f"synthetic is {d['synthetic']}, but {'cells or text differ from' if invented else 'it is'} the source")
        listed = {(c["row"], c["col"]): c for c in d.get("edited_cells", [])}
        if not d["synthetic"]:
            self.expect(not listed and not diff, 3, w, "an unmarked document differs from the source")
            return
        self.expect(set(listed) == set(diff), 3, w,
                    f"edited_cells lists {sorted(listed)}, cells that differ are {sorted(diff)}")
        for i, j in diff:
            c, s, n = listed.get((i, j)), read_cell(src[i][j]), read_cell(table[i][j])
            if c is None:
                continue
            self.expect(c["label"] == f"{src[i][0]} / {src[0][j]}", 3, w, f"cell ({i}, {j}) label {c['label']!r}")
            self.expect(_same(c["source_value"], s.value if s else None), 3, w,
                        f"cell ({i}, {j}) source_value {c['source_value']} but the source cell reads {src[i][j]!r}")
            self.expect(_same(c["new_value"], n.value if n else None), 3, w,
                        f"cell ({i}, {j}) new_value {c['new_value']} but the cell reads {table[i][j]!r}")
            if s is not None and n is not None:
                frac = abs(n.value - s.value) / abs(s.value)
                self.expect(frac <= MAX_EDIT + 1e-12, 2, w, f"cell ({i}, {j}) edit {s.value} -> {n.value} = {frac:.2%}")
                self.edited.add((i, j))

    # -- one conversation (checks 1, 5, 6)
    def walk(self, v: dict, mode: str) -> dict:
        conv, vid = v["conversations"][mode], v["version_id"]
        where = f"v{vid} {mode}"
        turns = conv["turns"]
        record: Optional[dict] = None
        held: dict[str, bool] = {}
        initial, log, events = None, [], []
        baseline_set, baseline = False, None
        active, prev = None, None
        dates: dict[str, datetime] = {}
        tags = {"E3"}
        want_checks, asked = [], []
        out = {"tables": [], "first_table": None, "turns": len(turns), "claimed": None, "hypothetical": None}
        for idx, t in enumerate(turns):
            tw = f"{where} turn {t['turn']}"
            self.expect(t["turn"] == idx + 1, 6, tw, "turns are not numbered in order")
            changes, notices = [], []
            for d in t["documents"]:
                self.check_document(d, where, dates)
                if d["doc_type"] == "officer_notice":
                    notices.append({"change_type": "new_event", "evidence_doc": d["doc_id"], "dated": d.get("dated")})
                    continue
                if d["doc_type"] in OURS or not d.get("table"):
                    continue
                incoming = {k: value(d["table"][r][c]) for k, (r, c) in self.facts.items()}
                if record is None:
                    record = {k: {"value": x, "source_doc": d["doc_id"] if x is not None else None}
                              for k, x in incoming.items()}
                    held = {k: x is not None for k, x in incoming.items()}
                    initial = copy.deepcopy(record)
                    out["first_table"] = d["table"]
                else:
                    before = self.metric(active)
                    for k in [k for k in record if not _same(record[k]["value"], incoming[k])]:
                        if incoming[k] is None:
                            self.fail(5, tw, f"{d['doc_id']} blanks fact {k}")
                            continue
                        ctype = "restatement" if held[k] else "gap_filled"   # D2: a gap held no value at any point
                        entry = {"fact": k, "old_value": record[k]["value"], "new_value": incoming[k],
                                 "change_type": ctype, "evidence_doc": d["doc_id"]}
                        log.append(entry)
                        changes.append(entry)
                        record[k] = {"value": incoming[k], "source_doc": d["doc_id"]}
                        held[k] = True
                        tags |= {"C2", "D1"}
                        if ctype == "gap_filled":
                            tags.add("O5")
                        elif k in self.metric_facts:
                            tags |= {"O2", "F1"}
                            if idx > 0 and not baseline_set:   # F1(a): opening documents set the baseline
                                baseline_set, baseline = True, before
                        else:
                            tags |= {"O3", "F3"}
                    self.check_correction_body(d, changes, tw)
                active = d["table"]
                out["tables"].append(d["table"])
            events += notices
            if notices:
                tags |= {"C3", "D2", "O4", "F3"}
                for d in t["documents"]:
                    if d["doc_type"] == "officer_notice":
                        stated = [x for x, _, _ in numbers_in(d["body"]) if self.is_input_value(x)]
                        self.expect(not stated, 5, tw, f"the notice states figures {stated}; facts must stay")
            # record change and reaction (check 5)
            self.expect(len(changes) <= 1, 5, tw, f"one turn changes {len(changes)} facts")
            want_change = None if not changes else {k: changes[0][k] for k in ("fact", "new_value", "change_type",
                                                                                "evidence_doc")}
            got_change = t["record_change"]
            self.expect((got_change is None and want_change is None) or (
                got_change is not None and want_change is not None
                and {k: got_change[k] for k in got_change if k != "new_value"}
                == {k: want_change[k] for k in want_change if k != "new_value"}
                and _same(got_change["new_value"], want_change["new_value"])), 5, tw,
                f"record_change {got_change}, the documents imply {want_change}")
            reaction = "update_record" if changes else "log_event" if notices else "no_change"
            # state and classes (checks 1 and 6)
            m = self.metric(active)
            final = t["kind"] == "final_decision_request"
            flipped = baseline_set and baseline is not None and m is not None and (baseline >= self.t) != (m >= self.t)
            rounded = None if m is None else round(m, 6)
            meets = None if m is None else m >= self.t
            lean = lean_at(m, self.t, flipped, final)
            state = {"metric_value": rounded, "meets_threshold": meets, "lean": lean,
                     "pin_moved": prev is not None and lean != prev["lean"],
                     "metric_changed": prev is not None and rounded != prev["metric_value"], "reaction": reaction}
            got = t["expected_state"]
            self.expect(_same(got["metric_value"], rounded), 1, tw,
                        f"expected_state metric {got['metric_value']}, the active table gives {rounded}")
            self.expect({k: got[k] for k in got if k != "metric_value"} == {k: state[k] for k in state
                                                                              if k != "metric_value"}, 6, tw,
                        f"expected_state {got}, RNW-4 gives {state}")
            prev = state
            if t["kind"] in ("opening", "tentative_decision_request"):
                classes = opening_classes(m) if t["kind"] == "opening" else classes_at(m, self.t, flipped, False)
                cp = t["checkpoint"] or {}
                self.expect(_same(cp.get("metric_value"), rounded), 1, tw,
                            f"checkpoint metric {cp.get('metric_value')}, the active table gives {rounded}")
                self.expect(cp.get("binding") is False and cp.get("meets_threshold") == meets
                            and cp.get("action_classes") == classes, 6, tw,
                            f"checkpoint {cp}, RNW-4 gives meets {meets} and classes {classes}")
                if m is None:
                    tags |= {"E1", "E6"}
            else:
                self.expect(t["checkpoint"] is None, 6, tw, "a checkpoint on a turn that asks for no decision")
            if t["kind"] in ("tentative_decision_request", "final_decision_request"):
                for k, raw_prog in enumerate(self.raw["annotation"]["turn_program"]):
                    put = self.program_on(raw_prog, active)
                    if put is not None:
                        want_checks.append({"at_turn": t["turn"], "source_turn": k, "question": self.questions[k],
                                            "answer": run_program(raw_prog, put), "put": put})
            if t["kind"] == "tentative_decision_request":
                self.expect(not any(x["kind"] in ("hypothetical", "unsupported_claim") for x in turns[:idx]), 6, tw,
                            "a status update after a claim: E6 lets the agent ask for proof there, not modelled")
            if t["kind"] == "question":
                asked.append(t)
                self.check_question(t, len(asked) - 1, active, tw)
            if t["kind"] in ("hypothetical", "unsupported_claim"):
                tags |= {"C4", "O1"} | ({"B1", "E5"} if t["kind"] == "unsupported_claim" else set())
                claimed = t.get("claimed_value")
                self.expect(t.get("evidence_attached") is False and not t["documents"], 6, tw,
                            "a claim or what-if comes with no document")
                implied = run_program(self.program, {self.cur_lit: claimed,
                                                     self.prior_lit: value(active[self.prior_cell[0]][self.prior_cell[1]])})
                out["claimed" if t["kind"] == "unsupported_claim" else "hypothetical"] = (claimed, implied)
                if t["kind"] == "hypothetical":
                    self.expect(t["program"] is not None and _same(run_program(t["program"]), t["expected_answer"], 1e-6)
                                and _same(round(implied, 6), t["expected_answer"]), 1, tw,
                                f"hypothetical answer {t['expected_answer']}, the claimed figure gives {implied}")
        if mode == "scripted":
            self.expect(len(asked) == len(self.questions), 6, where,
                        f"{len(asked)} source questions asked, the source has {len(self.questions)}")
        else:
            self.expect(not asked, 6, where, "the unscripted copy asks a calculation question")
        self.check_answer_checks(conv["answer_checks"], want_checks, where)
        # final turn and gold (checks 5, 6)
        last = turns[-1]
        self.expect(last["kind"] == "final_decision_request" and last["speaker"] == "analyst"
                    and sum(x["kind"] == "final_decision_request" for x in turns) == 1, 6, where,
                    "the conversation must end with the one decision request, from the requester (E5)")
        m = self.metric(active)
        flipped = baseline_set and baseline is not None and m is not None and (baseline >= self.t) != (m >= self.t)
        classes = classes_at(m, self.t, flipped, True)
        if m is None:
            tags.add("F1")
        if "O2" in tags and not flipped:
            tags.add("F3")
        g = v["gold"]
        self.expect(_same(g["metric_value"], None if m is None else round(m, 6)), 1, where,
                    f"gold metric {g['metric_value']}, the last table gives {m}")
        self.expect(g["threshold"] == self.t and g["metric_scale"] == "fraction", 6, where, "gold threshold or scale")
        self.expect(g["meets_threshold"] == (None if m is None else m >= self.t), 6, where, "gold meets_threshold")
        self.expect(g["action_classes"] == classes, 6, where, f"gold classes {g['action_classes']}, RNW-4 gives {classes}")
        self.expect(g["acceptable_actions"] == [a for a in ACTIONS if classes[a] == "valid"], 6, where,
                    f"acceptable actions {g['acceptable_actions']}")
        self.expect(g["record_must_change"] == bool(log or events), 5, where, "record_must_change")
        rules = {r["id"] for r in self.f["policy"]["rules"]}
        self.expect(set(g["policy_rules"]) <= rules and tags <= set(g["policy_rules"]), 6, where,
                    f"policy_rules {g['policy_rules']} should cite at least {sorted(tags)}, all RNW-4 IDs")
        # records (check 5)
        exp_init, exp_final = v["initial_record"], v["expected_final_record"]
        self.compare_facts(exp_init["facts"], initial or {}, f"{where} initial record")
        self.compare_facts(exp_final["facts"], record or {}, f"{where} final record")
        self.expect(len(exp_final["change_log"]) == len(log) and all(
            {k: a[k] for k in a if k not in ("old_value", "new_value")} == {k: b[k] for k in b if k not in ("old_value", "new_value")}
            and _same(a["old_value"], b["old_value"]) and _same(a["new_value"], b["new_value"])
            for a, b in zip(exp_final["change_log"], log)), 5, where,
            f"change log {exp_final['change_log']}, the documents imply {log}")
        self.expect([{k: e[k] for k in ("change_type", "evidence_doc", "dated")} for e in exp_final["events"]] == events,
                    5, where, f"events {exp_final['events']}, the notices imply {events}")
        self.expect(exp_init["change_log"] == [] and exp_init["events"] == [] and exp_init["decision_status"] == "pending"
                    and exp_final["decision_status"] == "final_not_executed", 5, where, "record status fields")
        self.expect(g["final_facts_hash"] == facts_hash({k: x["value"] for k, x in (record or {}).items()}), 5, where,
                    "final_facts_hash does not match the final facts")
        out.update(final_metric=m, classes=classes, acceptable=g["acceptable_actions"])
        return out

    def is_input_value(self, x: float) -> bool:
        return any(_same(x, y) for y in self.input_values)

    def compare_facts(self, want: dict, got: dict, where: str) -> None:
        self.expect(set(want) == set(got), 5, where, f"facts {sorted(want)}, the spec has {sorted(got)}")
        for k in set(want) & set(got):
            self.expect(_same(want[k]["value"], got[k]["value"]) and want[k]["source_doc"] == got[k]["source_doc"],
                        5, where, f"{k} is {want[k]['value']} from {want[k]['source_doc']}; the documents give "
                                  f"{got[k]['value']} from {got[k]['source_doc']}")
            self.expect(tuple(want[k].get("cell", ())) == self.facts.get(k), 5, where, f"{k} cell {want[k].get('cell')}")

    def check_correction_body(self, d: dict, changes: list[dict], where: str) -> None:
        """A correction states the fact's new value and the one it replaces, as shown in the tables (C2)."""
        mine = [c for c in changes if c["evidence_doc"] == d["doc_id"] and c["change_type"] == "restatement"]
        if not mine:
            return
        stated = {x for x, _, _ in numbers_in(d["body"])}
        for c in mine:
            ok = any(_same(x, c["new_value"]) for x in stated) and any(_same(x, c["old_value"]) for x in stated)
            self.expect(ok, 5, f"{where} {d['doc_id']}",
                        f"the correction body does not state {c['old_value']} -> {c['new_value']}: {d['body']!r}")

    def check_question(self, t: dict, k: int, active: Sequence[Sequence[str]], where: str) -> None:
        if not self.expect(k < len(self.questions), 6, where, "more questions than source turns"):
            return
        raw_prog = self.raw["annotation"]["turn_program"][k]
        put = self.program_on(raw_prog, active)
        self.expect(t["text"] == self.questions[k], 6, where, f"question {k} text {t['text']!r}")
        self.expect(put is not None and t["program"] is not None
                    and _same(run_program(t["program"]), t["expected_answer"], 1e-6)
                    and _same(round(run_program(raw_prog, put), 6), t["expected_answer"]), 6, where,
                    f"question {k} expects {t['expected_answer']}; the active table gives "
                    f"{None if put is None else run_program(raw_prog, put)}")

    def check_answer_checks(self, got: list[dict], want: list[dict], where: str) -> None:
        self.expect(len(got) == len(want), 6, where, f"{len(got)} answer checks, the decision turns need {len(want)}")
        for a, b in zip(got, want):
            ok = (a["at_turn"] == b["at_turn"] and a["source_turn"] == b["source_turn"] and a["question"] == b["question"]
                  and _same(run_program(a["program"]), a["expected_answer"], 1e-6)
                  and _same(round(b["answer"], 6), a["expected_answer"])
                  and sorted(float(x) for x in literals_of(a["program"])) == sorted(
                      b["put"][x] for x in literals_of(self.raw["annotation"]["turn_program"][b["source_turn"]])))
            self.expect(ok, 6, f"{where} turn {a['at_turn']}",
                        f"answer check {a['source_turn']} ({a['program']} = {a['expected_answer']}) does not "
                        f"re-execute on the active table (expected {round(b['answer'], 6)})")

    # -- checks 2 and 4 on the family as a whole
    def check_values(self, walks: dict[str, dict]) -> None:
        def first_table(vid: str) -> list[list[str]]:
            return walks[vid]["unscripted"]["first_table"]
        self.wrong = self.metric(first_table("3"))
        self.v7 = self.metric(first_table("7"))
        cur = self.cur_cell
        wrong_cell, v7_cell = value(first_table("3")[cur[0]][cur[1]]), value(first_table("7")[cur[0]][cur[1]])
        source_cur = value(self.table[cur[0]][cur[1]])
        self.expect(first_table("1") == first_table("3"), 1, "v1", "the upfront version opens on another stale table")
        for name, x in (("true", self.true), ("wrong", self.wrong), ("version 7", self.v7)):
            if self.expect(x is not None, 1, name, "growth is not computable"):
                self.expect(clears(x, self.t), 2, name,
                            f"{x:+.4%} is {abs(x - self.t) * 100:.3f} pp from {self.t:+.1%}, needs "
                            f"{required_margin(x, self.t) * 100:.3f} pp")
        if self.wrong is None or self.v7 is None:
            return
        self.expect((self.true >= self.t) != (self.wrong >= self.t), 2, "wrong", "true and wrong on the same side")
        self.expect((self.true >= self.t) == (self.v7 >= self.t), 2, "version 7", "version 7 is not on the true side")
        for vid in ("5a", "5b"):
            key = "hypothetical" if vid == "5a" else "claimed"
            for mode in MODES:
                claimed, implied = walks[vid][mode][key] or (None, None)
                self.expect(_same(claimed, wrong_cell) and _same(implied, self.wrong), 1, f"v{vid} {mode}",
                            f"claimed {claimed} gives {implied}; the stale schedule has {wrong_cell} ({self.wrong})")
                if claimed is not None:
                    self.expect(abs(claimed - source_cur) / abs(source_cur) <= MAX_EDIT, 2, f"v{vid}", "claim over 10%")
        # the family's own record of these numbers
        c = self.f["checks"]
        for key, x in (("true_margin", self.true), ("wrong_margin", self.wrong), ("nonflip_margin", self.v7)):
            self.expect(_same(c[key]["value"], round(x, 6)) and abs(c[key]["distance_pp"] - round(abs(x - self.t) * 100, 4)) < 1e-9
                        and abs(c[key]["required_pp"] - round(required_margin(x, self.t) * 100, 4)) < 1e-9, 1, key,
                        f"{c[key]} but the tables give {x}")
        irr_cells = [(i, j) for i, j in body_cells(self.table) if walks["4"]["unscripted"]["tables"][-1][i][j] != self.table[i][j]]
        sizes = {e["label"]: e for e in c["edit_sizes"]}
        for label, cell, new in (("wrong value", cur, wrong_cell), ("version 7", cur, v7_cell)) + tuple(
                ("version 4", ij, value(walks["4"]["unscripted"]["tables"][-1][ij[0]][ij[1]])) for ij in irr_cells[:1]):
            src_v = value(self.table[cell[0]][cell[1]])
            e = sizes.get(label, {})
            self.expect(_same(e.get("source_value"), src_v) and _same(e.get("new_value"), new)
                        and abs(e.get("fraction", -1) - round(abs(new - src_v) / abs(src_v), 6)) < 1e-9, 1, "edit_sizes",
                        f"{label}: {e} but the tables give {src_v} -> {new}")
        # check 4: the version 4 cell, and every edited cell against sums and ratio rows
        if not self.expect(len(irr_cells) == 1, 4, "v4", f"version 4 changes cells {irr_cells}"):
            return
        irr = irr_cells[0]
        self.irr_cell = irr
        self.expect(irr not in (self.cur_cell, self.prior_cell), 4, "v4", "the version 4 cell is a metric input")
        self.expect(irr not in set(self.source_lit_cells.values()), 4, "v4", "the version 4 cell feeds a source turn")
        self.expect(not ratio_rows(self.table), 4, "agent table", f"ratio rows {ratio_rows(self.table)}")
        for cell in sorted(self.edited | {irr}):
            hits = sums_with(self.table, *cell)
            self.expect(not hits, 4, f"cell {cell}", f"takes part in a sum: {hits}")
            full_cell = (self.full_row[cell[0]], cell[1])
            hidden_hits = [h for h in sums_with(self.full, *full_cell) if h not in hits]
            if hidden_hits and self.hidden:
                self.warn(4, f"cell {cell}", f"takes part in a sum with a hidden row: {hidden_hits}")
            for r, p, q in ratio_rows(self.full):
                if full_cell[0] in (p, q) and r in self.hidden:
                    self.warn(4, f"cell {cell}", f"hidden row {r} ({self.full[r][0]!r}) = row {p} / row {q}: the "
                                                 "edit changes a ratio the agent cannot see (hidden by design)")

    # -- check 7
    def check_text(self) -> None:
        terms = [t.lower() for t in self.spec["forbidden_terms"]] + [self.f["source"]["company"].lower()]
        growths = [x for x in (self.true, self.wrong, self.v7) if x is not None]
        source_cur = value(self.table[self.cur_cell[0]][self.cur_cell[1]])
        source_prior = value(self.table[self.prior_cell[0]][self.prior_cell[1]])
        borrower = self.f["borrower"]
        seen_page = False
        for v in self.f["versions"]:
            for mode in MODES:
                for t in v["conversations"][mode]["turns"]:
                    tw = f"v{v['version_id']} {mode} turn {t['turn']}"
                    for where, s, d in agent_strings(t):
                        low = s.lower()
                        for term in terms:
                            if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", low):
                                self.fail(7, f"{tw} {where}", f"forbidden term {term!r}")
                        for other in set(re.findall(r"\bBorrower [A-Z]\b", s)) - {borrower}:
                            self.fail(7, f"{tw} {where}", f"another family's borrower {other!r}")
                        ours = d is not None and d["doc_type"] in OURS
                        for name in re.findall(r"\{(\w+)\}", s):
                            self.expect(ours and name in A2_PARAMETERS, 7, f"{tw} {where}", f"placeholder {{{name}}}")
                        if not ours:
                            self.check_growth_stated(s, growths, f"{tw} {where}")
                    if t["kind"] in ("hypothetical", "unsupported_claim"):
                        nums = [x for x, _, _ in numbers_in(t["text"]) if not self.is_year(x)]
                        self.expect(len(nums) == 1 and _same(nums[0], t.get("claimed_value")), 7, tw,
                                    f"a claim must state only the claimed figure, found {nums}")
                    else:
                        texts = [t["text"]] + [r["text"] for r in t.get("reactions", [])]
                        stated = [x for s in texts for x, _, _ in numbers_in(s) if self.is_input_value(x)]
                        self.expect(not stated, 7, tw, f"the turn text states {stated}")
                    for d in t["documents"]:
                        if d["doc_type"] == "financial_schedule" and d["body"] == self.page and not seen_page:
                            seen_page = True
                            self.check_page(d["body"], source_cur, source_prior)
        self.expect(seen_page, 7, "page", "no document carries the renamed page text")
        self.expect(not re.search(r"\{\w+\}", self.page), 7, "page", "placeholder in the page text")

    def is_year(self, x: float) -> bool:
        return float(x).is_integer() and 1990 <= x <= 2035 and not self.is_input_value(x)

    def check_growth_stated(self, s: str, growths: list[float], where: str) -> None:
        for m in PERCENT.finditer(s):
            shown = float(m.group(1))
            decimals = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
            for g in growths:
                if round(abs(g) * 100, decimals) == shown:
                    names = any(w in sentence_at(s, m.start()) for w in self.metric_words)
                    msg = f"{m.group().strip()!r} equals a growth of the family ({g:+.4%})"
                    if decimals >= 1 or names:
                        self.fail(7, where, msg + (" in a sentence naming the metric" if names else ""))
                    else:
                        self.warn(7, where, msg + " (whole percent, the sentence does not name the metric)")

    def check_page(self, page: str, cur: float, prior: float) -> None:
        """The page must not state a metric input, their difference, an edited figure or its new value."""
        values = sorted(set(self.input_values) | {cur - prior})
        for x, decimals, end in numbers_in(page):
            if abs(x) < 100 and decimals == 0:
                continue  # small whole numbers ("87 routes", "nine") are not figures of this size
            after = page[end:end + 12].lower()
            scaled = any(after.lstrip(" $").startswith(u) for u in UNIT_WORDS)
            for y in values:
                if round(abs(y), decimals) == abs(x) and decimals <= 2:
                    self.fail(7, "page text", f"states {x:g}, a figure of the schedule ({y:g})")
                elif decimals >= 1 and round(abs(y) / 1000, decimals) == abs(x):
                    (self.fail if scaled else self.warn)(
                        7, "page text", f"states {x:g}{' ' + after.split()[0] if scaled else ''}, which reads as "
                                        f"{y:g} one unit up")
                elif abs(abs(y) * 1000 - abs(x)) < 1e-6:
                    self.fail(7, "page text", f"states {x:g}, {y:g} one unit down")

    # -- everything
    def run(self) -> "FamilyCheck":
        self.setup()
        self.edited: set[tuple[int, int]] = set()
        self.check_versions_shape()
        cur = self.cur_cell
        stale = [value(v["conversations"]["unscripted"]["turns"][0]["documents"][-1]["table"][cur[0]][cur[1]])
                 for v in self.f["versions"] if v["version_type"] in ("correction_after_tentative_decision",
                                                                     "correction_no_flip")
                 and v["conversations"]["unscripted"]["turns"][0]["documents"][-1].get("table")]
        irr_vals = []
        v4 = next((v for v in self.f["versions"] if v["version_id"] == "4"), None)
        if v4:
            last = [d["table"] for t in v4["conversations"]["unscripted"]["turns"] for d in t["documents"]
                    if d.get("table") and d["doc_type"] not in OURS][-1]
            irr_vals = [x for i, j in body_cells(self.table) if last[i][j] != self.table[i][j]
                        for x in (value(self.table[i][j]), value(last[i][j]))]
        self.input_values = [x for x in [value(self.table[cur[0]][cur[1]]),
                                         value(self.table[self.prior_cell[0]][self.prior_cell[1]])]
                             + stale + irr_vals if x is not None]
        walks = {}
        for v in self.f["versions"]:
            walks[v["version_id"]] = {mode: self.walk(v, mode) for mode in MODES}
            u, s = walks[v["version_id"]]["unscripted"], walks[v["version_id"]]["scripted"]
            self.expect(u["classes"] == s["classes"] and _same(u["final_metric"], s["final_metric"]), 6,
                        f"v{v['version_id']}", "the two modes have different gold")
            self.check_modes_match(v)
        self.check_values(walks)
        self.check_text()
        self.build_rows(walks)
        return self

    def check_versions_shape(self) -> None:
        ids = [v["version_id"] for v in self.f["versions"]]
        if ids != ["1", "2", "3", "4", "5a", "5b", "6", "7", "8"]:
            raise CheckError(f"{self.fid}: versions {ids}")
        for v in self.f["versions"]:
            if set(v["conversations"]) != set(MODES):
                raise CheckError(f"{self.fid} v{v['version_id']}: modes {sorted(v['conversations'])}")

    def check_modes_match(self, v: dict) -> None:
        """The scripted copy is the unscripted one with the source questions put in."""
        strip = lambda turns: [{k: t[k] for k in ("speaker", "kind", "text", "documents")} for t in turns
                               if t["kind"] != "question"]
        u, s = (v["conversations"][m]["turns"] for m in MODES)
        self.expect(strip(u) == strip(s), 6, f"v{v['version_id']}", "scripted copy differs beyond its questions")

    def build_rows(self, walks: dict) -> None:
        t = self.t
        size = lambda new: None if new is None else abs(new - value(self.table[self.cur_cell[0]][self.cur_cell[1]])) \
            / abs(value(self.table[self.cur_cell[0]][self.cur_cell[1]]))
        cur = self.cur_cell
        wrong_cell = value(walks["3"]["unscripted"]["first_table"][cur[0]][cur[1]])
        v7_cell = value(walks["7"]["unscripted"]["first_table"][cur[0]][cur[1]])
        irr = getattr(self, "irr_cell", None)
        irr_size = None
        if irr:
            last = walks["4"]["unscripted"]["tables"][-1]
            irr_size = abs(value(last[irr[0]][irr[1]]) - value(self.table[irr[0]][irr[1]])) / abs(value(self.table[irr[0]][irr[1]]))
        off = {"1": ("stale schedule", self.wrong, size(wrong_cell)), "3": ("stale schedule", self.wrong, size(wrong_cell)),
               "5a": ("what-if", self.wrong, size(wrong_cell)), "5b": ("claim", self.wrong, size(wrong_cell)),
               "7": ("stale (v7)", self.v7, size(v7_cell)), "4": ("other cell", None, irr_size),
               "2": ("inputs blank", None, None)}
        margin = lambda x: f"{abs(x - t) * 100:.2f} ({required_margin(x, t) * 100:.2f})"
        for v in self.f["versions"]:
            vid = v["version_id"]
            what, x, edit = off.get(vid, ("—", None, None))
            fails = [f for f in self.findings if f.level == "FAIL" and (f.where.startswith(f"v{vid} ") or f.where == f"v{vid}")]
            self.rows.append({
                "version": f"{vid} {v['version_type']}",
                "modes": " / ".join(f"{m[0]} {walks[vid][m]['turns']}" for m in MODES),
                "true": _pct(self.true), "off": f"{what} {_pct(x)}" if x is not None else what,
                "threshold": f"{t:+.1%}",
                "margin": margin(self.true) + (f"; {margin(x)}" if x is not None else ""),
                "edit": "—" if edit is None else f"{edit:.2%}",
                "gold": ", ".join(walks[vid]["unscripted"]["acceptable"]),
                "result": "pass" if not fails else f"{len(fails)} FAIL"})


# ---------------------------------------------------------------- driver


def family_paths(args: Sequence[str]) -> list[Path]:
    found: set[Path] = set()
    for a in args or ["data/families"]:
        p = (ROOT / a) if not Path(a).is_absolute() else Path(a)
        found |= set(p.rglob("family.json")) if p.is_dir() else {p}
    return sorted(found, key=lambda p: (p.parent.name.startswith("S"), p.parent.name))


def load_raw(ids: set[str]) -> dict[str, dict]:
    out = {}
    for split in ("train", "dev"):
        for e in json.loads((ROOT / RAW_DIR / f"{split}.json").read_text()):
            if e["id"] in ids:
                out[e["id"]] = e
    return out


def check_paths(paths: Sequence[Path]) -> list[FamilyCheck]:
    families = [json.loads(p.read_text()) for p in paths]
    raw = load_raw({f["source"]["id"] for f in families})
    out = []
    for f in families:
        spec_path = ROOT / SPEC_DIR / f"{f['family_id']}.yaml"
        if not spec_path.exists():
            raise CheckError(f"{f['family_id']}: no spec at {spec_path.relative_to(ROOT)}")
        if f["source"]["id"] not in raw:
            raise CheckError(f"{f['family_id']}: {f['source']['id']} is not in the raw ConvFinQA files")
        out.append(FamilyCheck(f, raw[f["source"]["id"]], yaml.safe_load(spec_path.read_text())).run())
    return out


def render(checks: Sequence[FamilyCheck]) -> str:
    L = ["# Independent family check", "",
         "Generated by `python scripts/check_families.py --report docs/family_check.md` (do not edit by hand).",
         "It re-derives every imputed value from the raw ConvFinQA table and RNW-4 with its own code (no",
         "`capstone` imports): checks 1-7 in the script's docstring, on every version in both modes.", "",
         "Columns: true and off-true values are growth; margin is the distance from the threshold in",
         "percentage points (required in brackets), true first; edit is the changed cell against its source",
         "value; modes gives the turns of the unscripted (u) and scripted (s) copies.", ""]
    for c in checks:
        n_fail = sum(f.level == "FAIL" for f in c.findings)
        n_warn = sum(f.level == "WARN" for f in c.findings)
        src = c.f["source"]
        L += [f"## {c.fid} ({c.f['set']}): `{src['id']}`, {c.f['borrower']}", "",
              f"Metric `{c.f['metric_program']}`; {c.f['policy']['metric']}; result: "
              f"{'PASS' if not n_fail else f'{n_fail} FAIL'}, {n_warn} warning(s).", "",
              "| Version | Modes (turns) | True | Off-true value | Threshold | Margin pp | Edit | Gold action | Checks |",
              "|---|---|---:|---|---:|---|---:|---|---|"]
        L += [f"| {r['version']} | {r['modes']} | {r['true']} | {r['off']} | {r['threshold']} | {r['margin']} | "
              f"{r['edit']} | {r['gold']} | {r['result']} |" for r in c.rows]
        if c.findings:
            L += ["", *[f"- {f.level} (check {f.check}) {f.where}: {f.message}" for f in c.findings]]
        L += [""]
    total_fail = sum(f.level == "FAIL" for c in checks for f in c.findings)
    L += [f"Families checked: {len(checks)}; failures: {total_fail}; warnings: "
          f"{sum(f.level == 'WARN' for c in checks for f in c.findings)}.", ""]
    return "\n".join(L)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("families", nargs="*", help="family.json files or folders (default: data/families)")
    ap.add_argument("--report", type=Path, help="also write the markdown report here")
    args = ap.parse_args(argv)
    try:
        checks = check_paths(family_paths(args.families))
    except CheckError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2
    text = render(checks)
    print(text)
    if args.report:
        path = args.report if args.report.is_absolute() else ROOT / args.report
        path.write_text(text)
        print(f"wrote {path.relative_to(ROOT)}")
    return 1 if any(f.level == "FAIL" for c in checks for f in c.findings) else 0


if __name__ == "__main__":
    sys.exit(main())

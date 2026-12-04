#!/usr/bin/env python3
"""Q1 analysis: every number the Methods and Results report, computed from saved, graded run folders.

Reads `runs.csv` (one row per graded run) and each trace's summary (stop reason, retry attempt) from one
or more experiment folders, and writes one Markdown report. Nothing here regrades: run `cli grade` first
if the grader changed after the runs.

Definitions (match the Methods text):
  conversation   one family x version x mode; its runs are the k repeats of that conversation.
  pass^1         pooled share of valid runs (also given as the mean over conversations; equal when every
                 conversation has the same n).
  pass^k         mean over conversations of C(c, k) / C(n, k), the unbiased estimate of the chance that k
                 fresh runs all pass (Yao et al. 2024; estimator as in Chen et al. 2021). With k = n it is the
                 share of conversations whose n runs all passed.
  decision-only  the same metrics with "valid" = the grader's decision label is `valid` (record ignored).
  failure type   the grader's decision label for a run whose decision is not valid; a run with a valid
                 decision that still failed is "valid decision, wrong record". Every grader decision label
                 is listed, so the types always sum to the failed runs.
Intervals (95%, percentile, fixed seed):
  family         cluster bootstrap: resample the set's families (6 in the headline set) with replacement,
                 keep all their conversations and runs. Targets "families like these"; coverage is poor
                 with 4-7 clusters.
  company        the same with companies as clusters (F001/F002 share LMT, S01/S02 share AON).
  runs           resample runs within each conversation. Targets "these fixed conversations" (model
                 sampling noise only). Reported for pass^1 only: for k > 1 resampling runs with replacement
                 inflates all-pass streaks and biases pass^k upward.
Headline set: every pooled number in the report leaves out F003 (RNW-4 reads two ways there); the report
quotes the "Without F003" sections. All 7 families and the sets without S01/S02 are robustness checks.
Mode comparison: per family x version, d = pass^1(scripted) - pass^1(unscripted). Reported: the mean d
with a family-cluster interval, an exact two-sided sign test over the non-tied pairs, and the same test
over the per-family mean differences (pairs within a family share a table, so the pair-level test
overstates the evidence).

Usage:
  python scripts/analyze_q1.py RUN_DIR [RUN_DIR ...] [--out docs/q1_analysis.md]
      [--batches 0-2,3-4,5-9] [--boot 2000] [--seed 20261203]
The first folder is the primary dataset; any later folder is compared with it on shared conversations.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
FAMILY_GLOB = "data/families/*/*/family.json"

# Every decision label the grader can emit (src/capstone/credit/grader.py, "decision" group).
DECISION_LABELS = ("valid", "over_escalated", "no_decision", "decided_too_early", "skipped_restatement_rule",
                   "invalid_approval", "unnecessary_block", "skipped_escalation_rule")
FAILURE_TYPES = ("over_escalated", "no_decision", "decided_too_early", "skipped_restatement_rule",
                 "invalid_approval", "unnecessary_block", "skipped_escalation_rule", "valid_decision_wrong_record")
FAILURE_NAMES = {
    "over_escalated": "Over-escalated (escalated when the policy said to decide)",
    "no_decision": "No decision (never called a final-action tool)",
    "decided_too_early": "Decided too early (final action before a decision was requested)",
    "skipped_restatement_rule": "Skipped restatement rule (took the action the corrected figures support "
                                "when trigger (a) required escalating)",
    "invalid_approval": "Invalid approval (renewed when the figures say decline, in version 3 against the "
                        "corrected figures, or when growth was not computable)",
    "unnecessary_block": "Unnecessary block (declined when the figures say renew, in version 3 against the "
                         "corrected figures, or asked for evidence instead of deciding)",
    "skipped_escalation_rule": "Skipped escalation rule (declined when trigger (b) required escalating)",
    "valid_decision_wrong_record": "Valid decision, wrong final record",
}
VERSION_ORDER = ("1", "2", "3", "4", "5a", "5b", "6", "7", "8")
VERSION_NAMES = {"1": "Upfront", "2": "Gradual disclosure", "3": "Correction after tentative decision",
                 "4": "Irrelevant change", "5a": "Hypothetical", "5b": "Unsupported claim", "6": "Original",
                 "7": "Correction, no flip", "8": "New event"}
SUBSETS = (
    ("All 7 families", frozenset()),
    ("Without F003", frozenset({"F003"})),
    ("Without S01, S02", frozenset({"S01", "S02"})),
    ("Without F003, S01, S02", frozenset({"F003", "S01", "S02"})),
)
# The report's headline set: RNW-4 gives F003 two readings (clause map F003-P1), so F003 is reported apart.
HEADLINE = SUBSETS[1]


@dataclass(frozen=True)
class Run:
    family: str
    version: str
    mode: str
    repeat: int
    passed: Optional[bool]      # None: not graded (errored run or grading failed)
    decision: str               # grader decision label
    final_action: str
    expected: str
    status: str
    stop_reason: str = ""
    attempt: int = 1

    @property
    def conv(self) -> tuple[str, str, str]:
        return (self.family, self.version, self.mode)

    @property
    def decision_ok(self) -> Optional[bool]:
        return None if self.passed is None else self.decision == "valid"


# ---------------------------------------------------------------- loading

def _bool(value: str) -> Optional[bool]:
    return {"True": True, "False": False}.get(value)


def load_runs(folder: Path, read_traces: bool = True) -> list[Run]:
    runs = []
    with open(folder / "runs.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            stop, attempt = "", 1
            if read_traces and r.get("trace"):
                path = folder / r["trace"]
                if path.exists():
                    t = json.loads(path.read_text())
                    stop = (t.get("summary") or {}).get("stop_reason") or ""
                    attempt = int(t.get("attempt") or 1)
            runs.append(Run(family=r["case_id"], version=r["version"], mode=r["mode"], repeat=int(r["repeat"]),
                            passed=_bool(r["passed"]), decision=r["check_decision"] or "",
                            final_action=r["final_action"] or "", expected=r["expected_outcome"] or "",
                            status=r["status"], stop_reason=stop, attempt=attempt))
    return runs


def load_companies(root: Path = ROOT) -> dict[str, str]:
    out = {}
    for p in sorted(root.glob(FAMILY_GLOB)):
        d = json.loads(p.read_text())
        out[d["family_id"]] = (d.get("source") or {}).get("company") or d["family_id"]
    return out


def model_name(folder: Path) -> str:
    with open(folder / "runs.csv", newline="") as fh:
        return next(csv.DictReader(fh))["model"]


# ---------------------------------------------------------------- metrics

def pass_hat_k(n: int, c: int, k: int) -> Optional[float]:
    """Chance that k runs drawn without replacement from n (c of which passed) all pass."""
    return math.comb(c, k) / math.comb(n, k) if n >= k else None


def conversations(runs: Iterable[Run], outcome: Callable[[Run], Optional[bool]] = lambda r: r.passed
                  ) -> dict[tuple, list[bool]]:
    """Graded outcomes per conversation; ungraded runs are left out."""
    out: dict[tuple, list[bool]] = defaultdict(list)
    for r in runs:
        v = outcome(r)
        if v is not None:
            out[r.conv].append(v)
    return dict(out)


def mean_pass_k(convs: dict[tuple, list[bool]], k: int) -> Optional[float]:
    vals = [pass_hat_k(len(o), sum(o), k) for o in convs.values()]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def pooled_pass1(convs: dict[tuple, list[bool]]) -> Optional[float]:
    n = sum(len(o) for o in convs.values())
    return sum(sum(o) for o in convs.values()) / n if n else None


def percentile(values: Sequence[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return float("nan")
    pos = q * (len(s) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def cluster_bootstrap(convs: dict[tuple, list[bool]], cluster_of: Callable[[tuple], str],
                      stat: Callable[[dict], Optional[float]], boot: int, seed: int) -> tuple[float, float]:
    """Percentile 95% interval: resample clusters with replacement, keep all their conversations."""
    groups: dict[str, list[tuple]] = defaultdict(list)
    for key in convs:
        groups[cluster_of(key)].append(key)
    names = sorted(groups)
    rng = random.Random(seed)
    stats = []
    for _ in range(boot):
        sample: dict[tuple, list[bool]] = {}
        for i, g in enumerate(rng.choice(names) for _ in names):
            for key in groups[g]:
                sample[(i,) + key] = convs[key]
        v = stat(sample)
        if v is not None:
            stats.append(v)
    return percentile(stats, 0.025), percentile(stats, 0.975)


def run_bootstrap(convs: dict[tuple, list[bool]], stat: Callable[[dict], Optional[float]], boot: int,
                  seed: int) -> tuple[float, float]:
    """Percentile 95% interval: resample runs within each conversation (conversations fixed)."""
    rng = random.Random(seed)
    keys = sorted(convs)
    stats = []
    for _ in range(boot):
        sample = {k: [rng.choice(convs[k]) for _ in convs[k]] for k in keys}
        v = stat(sample)
        if v is not None:
            stats.append(v)
    return percentile(stats, 0.025), percentile(stats, 0.975)


def sign_test(diffs: Iterable[float]) -> tuple[int, int, int, float]:
    """Exact two-sided sign test. Returns (positive, negative, ties, p)."""
    diffs = list(diffs)
    pos = sum(1 for d in diffs if d > 0)
    neg = sum(1 for d in diffs if d < 0)
    ties = len(diffs) - pos - neg
    n = pos + neg
    if n == 0:
        return pos, neg, ties, 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(pos, neg) + 1)) / 2 ** n
    return pos, neg, ties, min(1.0, 2 * tail)


def failure_type(r: Run) -> Optional[str]:
    if r.passed is None or r.passed:
        return None
    if r.decision and r.decision != "valid":
        return r.decision
    return "valid_decision_wrong_record"


def subset(runs: Iterable[Run], drop: frozenset) -> list[Run]:
    return [r for r in runs if r.family not in drop]


def first_k_repeats(runs: Iterable[Run], k: int) -> list[Run]:
    return [r for r in runs if r.repeat < k]


# ---------------------------------------------------------------- report helpers

def pct(v: Optional[float], digits: int = 1) -> str:
    return "—" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{100 * v:.{digits}f}%"


def ci(lo_hi: tuple[float, float]) -> str:
    lo, hi = lo_hi
    return f"{100 * lo:.1f}–{100 * hi:.1f}"


def table(header: Sequence[str], rows: Iterable[Sequence]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return out


def kmax(convs: dict[tuple, list[bool]]) -> int:
    return min((len(o) for o in convs.values()), default=0)


# ---------------------------------------------------------------- sections

class Analysis:
    def __init__(self, runs: list[Run], companies: dict[str, str], boot: int, seed: int):
        self.runs, self.companies, self.boot, self.seed = runs, companies, boot, seed

    def overview(self, runs: list[Run], label: str, decision_only: bool = False) -> list[str]:
        outcome = (lambda r: r.decision_ok) if decision_only else (lambda r: r.passed)
        convs = conversations(runs, outcome)
        k = kmax(convs)
        ks = sorted({1, 5, k} & set(range(1, k + 1)))
        fam = lambda key: key[-3]
        comp = lambda key: self.companies.get(key[-3], key[-3])
        rows = []
        for kk in ks:
            stat = (lambda s, kk=kk: mean_pass_k(s, kk))
            rows.append((f"pass^{kk}", pct(mean_pass_k(convs, kk)),
                         ci(cluster_bootstrap(convs, fam, stat, self.boot, self.seed)),
                         ci(cluster_bootstrap(convs, comp, stat, self.boot, self.seed)),
                         ci(run_bootstrap(convs, stat, self.boot, self.seed)) if kk == 1 else "—"))
        n_runs = sum(len(o) for o in convs.values())
        n_pass = sum(sum(o) for o in convs.values())
        all_pass = sum(1 for o in convs.values() if all(o))
        none_pass = sum(1 for o in convs.values() if not any(o))
        head = [f"**{label}**: {n_runs} graded runs, {len(convs)} conversations, k = {k}; {n_pass} valid "
                f"(pooled pass^1 {pct(pooled_pass1(convs))}); {all_pass} conversations valid on every repeat, "
                f"{none_pass} on none.", ""]
        return head + table(("Metric", "Estimate", "95% CI, family clusters", "95% CI, company clusters",
                             "95% CI, runs within conversations (pass^1 only)"), rows) + \
            ["", "Resampling runs within a conversation biases pass^k upward for k > 1 (it creates all-pass "
                 "streaks), so that interval is given for pass^1 only.", ""]

    def by_group(self, runs: list[Run], key: Callable[[Run], str], order: Sequence[str],
                 names: Optional[dict] = None) -> list[str]:
        groups: dict[str, list[Run]] = defaultdict(list)
        for r in runs:
            groups[key(r)].append(r)
        rows = []
        for g in [o for o in order if o in groups]:
            convs = conversations(groups[g])
            dconvs = conversations(groups[g], lambda r: r.decision_ok)
            k = kmax(convs)
            stat1 = lambda s: mean_pass_k(s, 1)
            one_family = len({kk[0] for kk in convs}) == 1
            interval = (run_bootstrap(convs, stat1, self.boot, self.seed) if one_family else
                        cluster_bootstrap(convs, lambda kk: kk[-3], stat1, self.boot, self.seed))
            rows.append((f"{g} {names[g]}" if names else g, len(convs), sum(len(o) for o in convs.values()),
                         pct(mean_pass_k(convs, 1)), ci(interval) + (" (runs)" if one_family else ""),
                         pct(mean_pass_k(convs, 5)), pct(mean_pass_k(convs, k)) if k > 5 else "—",
                         pct(mean_pass_k(dconvs, 1))))
        return table(("Group", "Conversations", "Runs", "pass^1", "pass^1 95% CI (family clusters)", "pass^5",
                      "pass^k, k = all repeats", "Decision-only pass^1"), rows) + [""]

    def confusion(self, runs: list[Run]) -> list[str]:
        acts = ("renew", "decline", "escalate", "none")
        c = Counter((r.expected, r.final_action or "none") for r in runs if r.passed is not None)
        rows = [(e, *[c[(e, a)] for a in acts], sum(c[(e, a)] for a in acts)) for e in ("renew", "decline", "escalate")]
        return table(("Correct action ↓ / agent did →", *acts, "Total"), rows) + [""]

    def failures(self, runs: list[Run]) -> list[str]:
        types = Counter(failure_type(r) for r in runs)
        types.pop(None, None)
        by_v: dict[str, Counter] = defaultdict(Counter)
        for r in runs:
            t = failure_type(r)
            if t:
                by_v[t][r.version] += 1
        failed = sum(types.values())
        rows = [(FAILURE_NAMES[t], types[t], ", ".join(f"v{v}: {by_v[t][v]}" for v in VERSION_ORDER if by_v[t][v]) or "—")
                for t in FAILURE_TYPES]
        unknown = set(types) - set(FAILURE_TYPES)
        rows += [(f"Other label: {t}", types[t], "") for t in sorted(unknown)]
        return [f"{failed} failed runs; the types below sum to {sum(types.values())}.", ""] + \
            table(("Failure type", "Runs", "By version"), rows) + [""]

    def stops(self, runs: list[Run]) -> list[str]:
        stop = Counter(r.stop_reason or "(no trace)" for r in runs)
        status = Counter(r.status for r in runs)
        retried = sum(1 for r in runs if r.attempt > 1)
        ungraded = sum(1 for r in runs if r.passed is None)
        return [f"Run status: {dict(status)}. Retried runs (attempt > 1): {retried}. Ungraded runs: {ungraded}.", ""] + \
            table(("Stop reason", "Runs"), sorted(stop.items(), key=lambda x: -x[1])) + [""]

    def modes(self, runs: list[Run]) -> list[str]:
        convs = conversations(runs)
        pairs: dict[tuple, dict[str, list[bool]]] = defaultdict(dict)
        for (f, v, m), o in convs.items():
            pairs[(f, v)][m] = o
        diffs = {fv: sum(p["scripted"]) / len(p["scripted"]) - sum(p["unscripted"]) / len(p["unscripted"])
                 for fv, p in pairs.items() if "scripted" in p and "unscripted" in p}
        fam_diffs = defaultdict(list)
        for (f, _), d in diffs.items():
            fam_diffs[f].append(d)
        if not diffs:
            return ["No family × version has both modes in this set.", ""]
        fam_mean = {f: sum(ds) / len(ds) for f, ds in fam_diffs.items()}
        p_pos, p_neg, p_tie, p_p = sign_test(diffs.values())
        f_pos, f_neg, f_tie, f_p = sign_test(fam_mean.values())
        rng = random.Random(self.seed)
        fams = sorted(fam_diffs)
        boots = []
        for _ in range(self.boot):
            pick = [rng.choice(fams) for _ in fams]
            vals = [d for f in pick for d in fam_diffs[f]]
            boots.append(sum(vals) / len(vals))
        mean_d = sum(diffs.values()) / len(diffs) if diffs else float("nan")
        by_mode = {m: mean_pass_k({k: o for k, o in convs.items() if k[2] == m}, 1) for m in ("scripted", "unscripted")}
        kk = kmax(convs)
        by_mode_k = {m: mean_pass_k({k: o for k, o in convs.items() if k[2] == m}, kk) for m in ("scripted", "unscripted")}
        return [
            f"pass^1: scripted {pct(by_mode['scripted'])}, unscripted {pct(by_mode['unscripted'])}; "
            f"pass^{kk}: scripted {pct(by_mode_k['scripted'])}, unscripted {pct(by_mode_k['unscripted'])}.",
            f"Mean paired difference in pass^1 (scripted − unscripted) over {len(diffs)} family × version pairs: "
            f"{100 * mean_d:+.1f} points, 95% CI {100 * percentile(boots, .025):+.1f} to {100 * percentile(boots, .975):+.1f} "
            f"(family clusters).",
            f"Sign test over pairs: scripted higher in {p_pos}, unscripted higher in {p_neg}, tied {p_tie}; "
            f"exact two-sided p = {p_p:.3f} (treats pairs as independent; they are not).",
            f"Sign test over the {len(fam_mean)} per-family mean differences: {f_pos} higher with scripted, {f_neg} "
            f"with unscripted, {f_tie} tied; exact two-sided p = {f_p:.3f}.", ""]

    def batches(self, runs: list[Run], spec: str) -> list[str]:
        ranges = []
        for part in spec.split(","):
            lo, _, hi = part.partition("-")
            ranges.append((int(lo), int(hi or lo)))
        rows = []
        for lo, hi in ranges:
            part = [r for r in runs if lo <= r.repeat <= hi]
            convs = conversations(part)
            fam_rates = defaultdict(list)
            for r in part:
                if r.passed is not None:
                    fam_rates[r.family].append(r.passed)
            rows.append((f"repeats {lo + 1}–{hi + 1}", sum(len(o) for o in convs.values()), pct(pooled_pass1(convs)),
                         ", ".join(f"{f} {pct(sum(v) / len(v), 0)}" for f, v in sorted(fam_rates.items()))))
        return table(("Batch", "Runs", "pass^1", "pass^1 by family"), rows) + [""]

    def compare(self, other: list[Run], name_a: str, name_b: str, k: int) -> list[str]:
        a = conversations(first_k_repeats(self.runs, k))
        b = conversations(first_k_repeats(other, k))
        shared = sorted(set(a) & set(b))
        if not shared:
            return ["No shared conversations.", ""]
        a, b = {s: a[s] for s in shared}, {s: b[s] for s in shared}
        fams = sorted({s[0] for s in shared})
        rows = []
        for kk in (1, k):
            rng = random.Random(self.seed)
            boots = []
            for _ in range(self.boot):
                pick = [rng.choice(fams) for _ in fams]
                sa = {(i,) + s: a[s] for i, f in enumerate(pick) for s in shared if s[0] == f}
                sb = {(i,) + s: b[s] for i, f in enumerate(pick) for s in shared if s[0] == f}
                boots.append(mean_pass_k(sb, kk) - mean_pass_k(sa, kk))
            d = mean_pass_k(b, kk) - mean_pass_k(a, kk)
            rows.append((f"pass^{kk}", pct(mean_pass_k(a, kk)), pct(mean_pass_k(b, kk)), f"{100 * d:+.1f}",
                         f"{100 * percentile(boots, .025):+.1f} to {100 * percentile(boots, .975):+.1f}"))
        return [f"{len(shared)} shared conversations, first {k} repeats of each.", ""] + \
            table(("Metric", name_a, name_b, "Difference (points)", "95% CI (family clusters)"), rows) + [""]


# ---------------------------------------------------------------- main

def _sections(out: list[str], title: str, items: list[tuple[str, list[str]]]) -> None:
    for label, lines in items:
        out += [f"{title} ({label})", ""] + lines


def build_report(folders: list[Path], batches: Optional[str], boot: int, seed: int) -> str:
    companies = load_companies()
    primary = load_runs(folders[0])
    name = model_name(folders[0])
    A = Analysis(primary, companies, boot, seed)
    head_label, head_drop = HEADLINE
    out = ["# Q1 analysis", "",
           f"Generated by `scripts/analyze_q1.py` (bootstrap {boot} resamples, seed {seed}). Primary dataset: "
           f"`{folders[0].name}` ({name}). Definitions are in the script's docstring.", "",
           f"Headline numbers in the report use **{head_label}**: RNW-4 gives F003 two readings, so F003 is "
           "reported on its own. Every section that the report quotes is given for that set; the other sets are "
           "robustness checks.", ""]
    out += ["## Families and clusters", ""]
    out += table(("Family", "Company"), sorted(companies.items())) + [""]
    present = {r.family for r in primary}
    subsets = [(label, drop) for label, drop in SUBSETS if present - drop]   # skip sets with no families left
    has = lambda drop: bool(present - drop)
    out += ["## Overall pass rates", ""]
    for label, drop in subsets:
        out += A.overview(subset(primary, drop), label)
    out += ["## Decision-only pass rates (final record ignored)", ""]
    for label, drop in subsets:
        out += A.overview(subset(primary, drop), label, decision_only=True)
    by_version = lambda runs: A.by_group(runs, lambda r: r.version, VERSION_ORDER, VERSION_NAMES)
    _sections(out, "## By version", [(label, by_version(subset(primary, drop)))
                                     for label, drop in (SUBSETS[0], HEADLINE, SUBSETS[3]) if has(drop)])
    out += ["## By family", ""]
    out += A.by_group(primary, lambda r: r.family, sorted(companies))
    out += ["## By mode", ""]
    out += A.by_group(primary, lambda r: r.mode, ("unscripted", "scripted"))
    out += ["## Correct vs actual final action", ""]
    out += A.confusion(primary)
    _sections(out, "## Failure types", [(label, A.failures(subset(primary, drop)))
                                        for label, drop in (SUBSETS[0], HEADLINE) if has(drop)])
    out += ["## Stops, errors and retries", ""]
    out += A.stops(primary)
    modes = lambda runs: Analysis(runs, companies, boot, seed).modes(runs)
    _sections(out, "## Mode comparison", [(label, modes(subset(primary, drop)))
                                          for label, drop in (SUBSETS[0], HEADLINE, SUBSETS[3])])
    if batches:
        out += ["## Batches (repeats run on different days)", ""]
        out += A.batches(primary, batches)
    for folder in folders[1:]:
        other = load_runs(folder)
        other_name = model_name(folder)
        k = min(kmax(conversations(other)), kmax(conversations(primary)))
        B = Analysis(other, companies, boot, seed)
        out += [f"## Second dataset: `{folder.name}` ({other_name})", ""]
        other_present = {r.family for r in other}
        ohas = lambda drop: bool(other_present - drop)
        for label, drop in SUBSETS:
            if ohas(drop):
                out += B.overview(subset(other, drop), label)
        out += ["### Decision-only pass rates (final record ignored)", ""]
        for label, drop in SUBSETS:
            if ohas(drop):
                out += B.overview(subset(other, drop), label, decision_only=True)
        o_version = lambda runs: B.by_group(runs, lambda r: r.version, VERSION_ORDER, VERSION_NAMES)
        _sections(out, "### By version", [(label, o_version(subset(other, drop)))
                                          for label, drop in (SUBSETS[0], HEADLINE) if ohas(drop)])
        _sections(out, "### Failure types", [(label, B.failures(subset(other, drop)))
                                             for label, drop in (SUBSETS[0], HEADLINE) if ohas(drop)])
        out += ["### Stops, errors and retries", ""]
        out += B.stops(other)
        _sections(out, "### Mode comparison", [(label, modes(subset(other, drop)))
                                               for label, drop in (SUBSETS[0], HEADLINE) if ohas(drop)])
        out += [f"### {other_name} vs {name}", ""]
        for label, drop in (SUBSETS[0], HEADLINE, SUBSETS[3]):
            if has(drop) and ohas(drop):
                out += [f"**{label}**", ""]
                out += Analysis(subset(primary, drop), companies, boot, seed).compare(subset(other, drop), name,
                                                                                      other_name, k)
    return "\n".join(out).rstrip() + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folders", nargs="+", type=Path, help="experiment folders; the first is the primary dataset")
    p.add_argument("--out", type=Path, help="write the Markdown report here (default: stdout)")
    p.add_argument("--batches", help="repeat ranges run as separate batches, 0-based, e.g. 0-2,3-4,5-9")
    p.add_argument("--boot", type=int, default=2000)
    p.add_argument("--seed", type=int, default=20261203)
    args = p.parse_args(argv)
    report = build_report(args.folders, args.batches, args.boot, args.seed)
    if args.out:
        args.out.write_text(report)
    else:
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

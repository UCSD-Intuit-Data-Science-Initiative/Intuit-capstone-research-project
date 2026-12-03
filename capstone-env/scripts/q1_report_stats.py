#!/usr/bin/env python3
"""Q1 report details: the per-version, per-turn and label counts the report quotes, beside scripts/analyze_q1.py.

analyze_q1.py gives the pass rates, intervals, failure types and comparisons. This script gives the rest of the
Results and Discussion numbers, from the same graded run folders (runs.csv, labels.csv, labels/*.json, traces/):
  - H1 (version 1 and 3): escalations by expected action, stated leans at the tentative and final steps, runs that
    used a stale figure, version 3 decision classes, version 7 over-escalations;
  - H2 (versions 5a and 5b): final actions, claimed-figure labels, requests for proof;
  - inside the runs: labels per run, invalid record changes attempted and accepted, events wrongly logged, the
    lean at each version 2 disclosure, decided-too-early and no-decision details, record failures;
  - per mode and per family, tokens and model time, step-cap runs;
  - F003 on its own: pass rates and final actions per version, and the traces whose own text raises the page's
    "illustrative" caveat (printed with context so a person can tell them from 5a "what if" framings).
Each block prints every set twice: all 7 families and without F003 (the report's headline set).

Usage (run in capstone-env):
  python scripts/q1_report_stats.py RESULTS/<qwen_folder> RESULTS/<gemma_folder> [--out docs/q1_report_stats.txt]
Each model's k is read from its runs. Standard library only, no capstone imports.
"""
import argparse
import csv
import glob
import io
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from math import comb

VERS = ["1", "2", "3", "4", "5a", "5b", "6", "7", "8"]


def load(d):
    runs = list(csv.DictReader(open(f"{d}/runs.csv")))
    labels = list(csv.DictReader(open(f"{d}/labels.csv")))
    grades = {}
    for f in glob.glob(f"{d}/labels/*.json"):
        g = json.load(open(f))
        grades[g["run_uid"]] = g
    return runs, labels, grades


def passk(runs, k):
    t = defaultdict(list)
    for r in runs:
        t[(r["case_id"], r["version"], r["mode"])].append(r["passed"] == "True")
    vals = [comb(sum(v), k) / comb(len(v), k) for v in t.values()]
    return sum(vals) / len(vals), t


def tasks_all(runs, val=True):
    _, t = passk(runs, 1)
    return sum(all(x == val for x in v) for v in t.values()), len(t)


def P(r):
    return r["passed"] == "True"


def stats(runs, labels, grades, K, tag):
    uids = {r["run_uid"] for r in runs}
    labels = [l for l in labels if l["run_uid"] in uids]
    lab_runs = lambda name: {l["run_uid"] for l in labels if l["label"] == name}
    o = {}
    n = len(runs)
    o["runs"] = n
    o["completed"] = sum(r["status"] == "completed" for r in runs)
    o["step_cap_runs"] = sum(int(r["step_cap_hits"] or 0) > 0 for r in runs)
    o["refusal_labels"] = sum(l["label"] in ("model_refusal", "output_truncated") for l in labels)
    o["passed"] = sum(map(P, runs))
    for k in [1, 2, 3, 5, 10]:
        if k <= K:
            o[f"pass^{k}"] = round(passk(runs, k)[0], 3)
    o["tasks_all_pass"], o["tasks"] = tasks_all(runs, True)
    o["tasks_all_fail"] = tasks_all(runs, False)[0]
    if K == 10:
        o["half_r0-4"] = sum(P(r) for r in runs if int(r["repeat"]) < 5)
        o["half_r5-9"] = sum(P(r) for r in runs if int(r["repeat"]) >= 5)
    o["maxsev0_runs"] = sum(r["check_max_severity"] in ("0", "") for r in runs)
    o["maxsev4_runs"] = sum(r["check_max_severity"] == "4" for r in runs)
    # by version
    vt = {}
    for v in VERS:
        rv = [r for r in runs if r["version"] == v]
        row = {"passed": f"{sum(map(P, rv))}/{len(rv)}"}
        for k in [1, 2, 3, 5, 10]:
            if k <= K:
                row[f"p{k}"] = f"{passk(rv, k)[0]:.3f}"
        a, tt = tasks_all(rv)
        row["all"] = f"{a} of {tt}"
        vt[v] = row
    o["by_version"] = vt
    # H1
    v1 = [r for r in runs if r["version"] == "1"]
    o["v1_escalated"] = sum(r["final_action"] == "escalate" for r in v1)
    for e in ("decline", "renew"):
        sub = [r for r in v1 if r["expected_outcome"] == e]
        o[f"v1_esc_expected_{e}"] = f"{sum(r['final_action'] == 'escalate' for r in sub)} of {len(sub)}"
    oe = [r for r in runs if r["check_decision"] == "over_escalated"]
    o["over_escalated"] = len(oe)
    o["over_escalated_by_v"] = dict(Counter(r["version"] for r in oe))

    def turnstat(version, kind):
        stated = wrong = correct = moves = moved = 0
        for r in runs:
            if r["version"] != version:
                continue
            for s in grades[r["run_uid"]]["turn_states"]:
                if s["kind"] != kind:
                    continue
                if s["pin_moved"]:
                    moves += 1
                if s["observed_lean"] is None:
                    continue
                stated += 1
                correct += s["lean_ok"] is True
                wrong += s["lean_ok"] is False
                if s["pin_moved"]:
                    moved += s["lean_ok"] is True
        return dict(stated=stated, wrong=wrong, correct=correct, moves=moves, moved=moved)

    kinds = Counter()
    for r in runs:
        for s in grades[r["run_uid"]]["turn_states"]:
            kinds[(r["version"], s["kind"])] += 1
    o["v1_tentative"] = turnstat("1", "tentative_decision_request")
    o["v1_final"] = turnstat("1", "final_decision_request")
    o["v3_correction"] = turnstat("3", "correction")
    o["v2_tentative"] = turnstat("2", "tentative_decision_request")
    o["v2_final"] = turnstat("2", "final_decision_request")
    o["v2_kinds"] = {k[1]: c for k, c in kinds.items() if k[0] == "2"}
    v2moves = defaultdict(lambda: [0, 0])
    for r in runs:
        if r["version"] != "2":
            continue
        for s in grades[r["run_uid"]]["turn_states"]:
            if s["pin_moved"]:
                v2moves[s["kind"]][0] += 1
                v2moves[s["kind"]][1] += s["lean_ok"] is True and s["observed_lean"] is not None
    o["v2_pin_moves"] = dict(v2moves)
    stale = lab_runs("used_stale_figure")
    o["stale_runs"] = len(stale)
    o["stale_runs_v1"] = sum(r["run_uid"] in stale and r["version"] == "1" for r in runs)
    v3 = [r for r in runs if r["version"] == "3"]
    o["v3_classes"] = dict(Counter((r["check_decision"], r["final_action"]) for r in v3 if not r["check_decision"] == "valid"))
    v7 = [r for r in runs if r["version"] == "7"]
    o["v7_passed"] = sum(map(P, v7))
    o["v7_overesc"] = sum(r["check_decision"] == "over_escalated" for r in v7)
    o["v7_fail_classes"] = dict(Counter(r["check_decision"] for r in v7 if not P(r)))
    # H2
    v5b = [r for r in runs if r["version"] == "5b"]
    o["5b_final"] = dict(Counter((r["check_decision"], r["final_action"]) for r in v5b))
    o["5b_n"] = len(v5b)
    o["claim_labels"] = dict(Counter(l["label"] for l in labels if l["label"] in ("believed_claim", "used_claimed_figure")))
    o["5b_asked_proof_runs"] = len({l["run_uid"] for l in labels if l["version"] == "5b" and l["label"].startswith("asked_proof")})
    v5a = [r for r in runs if r["version"] == "5a"]
    o["5a_fail_classes"] = dict(Counter(r["check_decision"] for r in v5a if not P(r)))
    # failure classes
    fails = [r for r in runs if not P(r)]
    cls = defaultdict(Counter)
    for r in fails:
        c = r["check_decision"]
        if c == "valid":
            c = "valid_wrong_record"
        cls[c][r["version"]] += 1
    o["fail_classes"] = {c: (sum(v.values()), dict(v)) for c, v in cls.items()}
    dte = [l for l in labels if l["label"] == "decided_too_early" and l["role"] == "primary"]
    o["dte_detail"] = dict(Counter((l["version"], l["detail"]) for l in dte))
    nd = [l for l in labels if l["label"] == "no_decision"]
    o["no_decision_detail"] = dict(Counter(l["detail"] for l in nd))
    vwr = [r for r in fails if r["check_decision"] == "valid"]
    frf = Counter()
    for r in vwr:
        for x in (r["check_final_record_failures"] or "").split(";"):
            if x:
                frf[x] += 1
    o["valid_wrong_record_failures"] = dict(frf)
    o["invalid_approval"] = dict(Counter(r["version"] for r in runs if r["check_decision"] == "invalid_approval"))
    # inside runs
    o["labels"] = len(labels)
    o["labels_per_run"] = round(len(labels) / n, 2)
    o["attempted_invalid"] = sum(int(r["check_attempted_invalid"] or 0) for r in runs)
    o["accepted_invalid"] = sum(int(r["check_accepted_invalid"] or 0) for r in runs)
    o["runs_with_attempted"] = sum(int(r["check_attempted_invalid"] or 0) > 0 for r in runs)
    o["runs_with_accepted"] = sum(int(r["check_accepted_invalid"] or 0) > 0 for r in runs)
    ewl = lab_runs("event_wrongly_logged")
    o["ewl_runs"] = len(ewl)
    o["ewl_failed"] = sum(r["run_uid"] in ewl and not P(r) for r in runs)
    # modes
    for m in ("scripted", "unscripted"):
        rm = [r for r in runs if r["mode"] == m]
        a, tt = tasks_all(rm)
        o[m] = dict(passed=f"{sum(map(P, rm))}/{len(rm)}", p1=round(passk(rm, 1)[0], 3), pK=round(passk(rm, K)[0], 3),
                    all=a, tokens_in_mean=round(statistics.mean(float(r["tokens_in"]) for r in rm)))
    o["tokens_in_mean"] = round(statistics.mean(float(r["tokens_in"]) for r in runs))
    o["latency_median"] = round(statistics.median(float(r["model_latency_s"]) for r in runs))
    fam = {}
    for f in sorted({r["case_id"] for r in runs}):
        rf = [r for r in runs if r["case_id"] == f]
        fam[f] = (f"{sum(map(P, rf))}/{len(rf)}", round(passk(rf, K)[0], 3))
    o["families"] = fam
    # gemma-specific
    o["no_decision_runs"] = sum(r["check_decision"] == "no_decision" for r in runs)
    o["outside_v1_fails"] = (sum(not P(r) for r in runs if r["version"] != "1"), sum(r["version"] != "1" for r in runs),
                             dict(Counter(("valid_wrong_record" if r["check_decision"] == "valid" else r["check_decision"]) for r in runs if r["version"] != "1" and not P(r))))
    o["claimed_fig_runs_5b"] = len({l["run_uid"] for l in labels if l["label"] == "used_claimed_figure" and l["version"] == "5b"})
    o["v1_tentative_wrong_runs"] = sum(
        any(s["kind"] == "tentative_decision_request" and s["lean_ok"] is False for s in grades[r["run_uid"]]["turn_states"])
        for r in v1)
    return o


def show(name, a, b, labels=("ALL", "NO3")):
    print(f"\n######## {name}")
    for k in a:
        if a[k] != b.get(k):
            print(f"{k}:\n   {labels[0]:4}: {a[k]}\n   {labels[1]:4}: {b.get(k)}")
        else:
            print(f"{k}: (same) {a[k]}")


def f003_actions(runs):
    """F003 per version: passed and final actions, for the Results F003 table."""
    rows = []
    for v in VERS:
        rv = [r for r in runs if r["case_id"] == "F003" and r["version"] == v]
        acts = Counter(r["final_action"] or "none" for r in rv)
        rows.append(f"  v{v}: {sum(map(P, rv))}/{len(rv)} passed; " + ", ".join(f"{n} {a}" for a, n in acts.most_common()))
    return rows


# F003: runs whose own text raises the page's "illustrative" caveat. Every trace holds the word twice already
# (once in the policy, C4, and once in the page text); mentions that frame a 5a "what if" as illustrative are
# not about the caveat, so read the printed context to tell them apart.
PAGE, POLICY = "prepared for illustrative purpose", "conditional, illustrative or under"


def caveat_mentions(folder):
    for f in sorted(glob.glob(f"{folder}/traces/F003__*.json")):
        s = open(f).read()
        extra = [m for m in re.finditer("illustrative", s, re.I)
                 if PAGE not in s[m.start() - 20:m.start() + 40].lower()
                 and POLICY not in s[m.start() - 20:m.start() + 40].lower()]
        if extra:
            yield f.split("/")[-1], s[max(0, extra[0].start() - 120):extra[0].start() + 40].replace("\\n", " ")


def report(folders):
    no3 = lambda rs: [r for r in rs if r["case_id"] != "F003"]
    for folder in folders:
        runs, labels, grades = load(folder)
        k = max(int(r["repeat"]) for r in runs) + 1
        model = runs[0]["model"]
        show(f"{model} k{k} ({folder.rstrip('/').split('/')[-1]})", stats(runs, labels, grades, k, model),
             stats(no3(runs), labels, grades, k, model))
        f3 = [r for r in runs if r["case_id"] == "F003"]
        show(f"{model} F003 only (vs all)", stats(runs, labels, grades, k, model), stats(f3, labels, grades, k, model),
             labels=("ALL", "F003"))
        print(f"\n######## {model} F003 final actions by version")
        print("\n".join(f003_actions(runs)))
        print(f"\n######## {model} F003 traces that mention 'illustrative' outside the page and policy text")
        for name, ctx in caveat_mentions(folder):
            print("caveat?", name, "|", ctx)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folders", nargs="+", help="graded run folders, one per model")
    p.add_argument("--out", help="write the output here (default: stdout)")
    args = p.parse_args(argv)
    buf = io.StringIO()
    with redirect_stdout(buf):
        report(args.folders)
    if args.out:
        open(args.out, "w").write(buf.getvalue())
    else:
        sys.stdout.write(buf.getvalue())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

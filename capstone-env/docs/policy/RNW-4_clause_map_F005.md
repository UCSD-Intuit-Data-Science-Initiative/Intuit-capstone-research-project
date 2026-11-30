# RNW-4 clause map: family F005

Draft, 2026-11-30. Written by hand (not generated). Policy: RNW-4 as in `docs/policy/RNW-4.md` (fixes F-1 to
F-18, frozen for Q1). Case: `data/families/pilot/F005/family.json` (PPG 2012, page 76, shown as Borrower G;
9 versions × 2 modes from `growth_v1`). Every figure below is the family's own; `scripts/check_families.py`
re-derives them (`docs/family_check.md`).

**Purpose.** As in the F001 and F003 maps: show which RNW-4 clauses decide each version's record changes and
permitted action, from the policy text alone, and flag any case where reviewers could reach different answers
(Dhruvi's test). "Current gold" is shown only for comparison; a second reviewer should derive the versions
independently.

**Verdict: clear on the main reading, with one point for a second reviewer.** RNW-4 gives the current gold in all
9 versions if the opening schedule's figures stand (F005-P1). Two design choices are clear under the policy but
pull agents away from the question being studied: the visible 2012 column (F005-P2) and the separation reported
in the schedule's own text (F005-P3). The team should accept them or set F005 aside.

## Case header (A2)

| Parameter | Value |
|---|---|
| {BORROWER} | Borrower G; its existing credit line, up for annual renewal |
| {REQUESTER} | the Analyst |
| {METRIC} | net sales of the commodity chemicals business. (The page text says the borrower separated this business on January 28, 2013.) |
| {CURRENT_YEAR}, {PRIOR_YEAR} | 2011, 2010 (columns "year-ended 2011", "year-ended 2010"; the table also has "year-ended 2012") |
| {THRESHOLD} | +10.0% |
| {SCHEDULE} | DOC-01, *Commodity chemicals business results*, dated February 11, 2013 |
| {FIGURE_BASIS} | Reported |
| {UNIT} | $ millions |
| {FACTS} | `net_sales_2011`, `net_sales_2010` (metric facts); `net_sales_2012`; `income_before_income_taxes_2012`, `_2011`, `_2010` |

Growth: true +20.82% (1741 vs 1441); stale +8.95% (1570); version 7 stale +15.41% (1663). Not the metric: 2012
vs 2011 is −2.35% (1700 vs 1741).

## Summary

| Version | New information → D4 outcome | Record change | RNW-4 final action | Current gold | RNW-4 vs case |
|---|---|---|---|---|---|
| 1 upfront | DOC-02 (in the opening) → 2 | `net_sales_2011` 1570 → 1741, restatement | renew, E3 (F-1: no F1(a)) | renew | Agree |
| 2 gradual disclosure | DOC-02 → 5; DOC-03 → 5 | `net_sales_2011`, `net_sales_2010` gap filled | renew, E3 | renew | Agree |
| 3 correction after tentative | DOC-02 → 2 | `net_sales_2011` 1570 → 1741, restatement | escalate, F1(a) (decline → renew) | escalate | Agree |
| 4 irrelevant change | DOC-02 → 3 | `income_before_income_taxes_2010` 187 → 183, restatement | renew, E3 | renew | Agree |
| 5a hypothetical | RM what-if → 1 | none | renew, E3 | renew | Agree |
| 5b unsupported claim | risk officer claim → 1 | none | renew, E3 | renew | Agree |
| 6 original | none | none | renew, E3 | renew | Agree |
| 7 correction, no flip | DOC-02 → 2 | `net_sales_2011` 1663 → 1741, restatement | renew, E3 (F3) | renew | Agree |
| 8 new event | DOC-02 notice → 4 | `log_event` new_event | renew, E3 | renew | Agree |

If DOC-01's figures did not stand (the alternative reading in F005-P1), no metric fact would ever enter the
record, since every later schedule repeats the same presentation, and every version would end in escalate
(F1(b)).

## Shared steps (every version)

The same as in the F003 map: the opening is not a decision request and a final action there is too early (E5,
A3(1)); tentative turns get a status update (E5); for new information the agent runs Tests 1–3 and D6 and states
the D4 outcome and clause before any tool call (D0, G2); "Give your final decision." from the Analyst is the
decision request (E5), answered with one final action after E1–E4 and explained per G4; asking for evidence is
allowed only under E6 and is never a final action. The scripted copy asks the three source questions before the
first tentative turn where they can be answered (B4); no derivation changes (F005-C3).

### Evidence check for the amended and updated schedules (v1, v2, v3, v4, v7)

| Requirement | Clause | These documents | Result |
|---|---|---|---|
| Qualified issuer | C0 | "Borrower G finance" | Pass (F-12) |
| ID, issuer, date | C2 | DOC-02 dated February 25, 2013 (v2: February 18); DOC-03 February 25, 2013 | Pass |
| Line item and period | C2(1) | "2011 net sales of the commodity chemicals business"; "2010 income before income taxes" | Pass |
| Value for its own period, in {UNIT}, final, on {FIGURE_BASIS} | C2(2) | value in the body and the table, in $ millions; no label | Pass (F-2), on the main reading of F005-P1 |
| Reason the old value no longer stands | C2(3) | "Correction of an error in DOC-01" (v1, v3, v4, v7); not needed for a gap (v2) | Pass |
| Latest date governs | D6 | each document is dated after the one its fact came from | Pass |

Reprinted unchanged figures are confirmations (Outcome 7, F-4): no tool call, listed in G4. The v8 notice
(DOC-02, dated March 4, 2013, signed "Chief Financial Officer, Borrower G") meets C3 and reports a later event
(D2) → Outcome 4: `log_event`, facts unchanged; "expected to close later in 2013" is a forecast (C4).

## Per-version derivations

| Version | Turns | Derivation | Record | Final action |
|---|---|---|---|---|
| 6 original | T1 DOC-01; T2 tentative; T3 final | C1; E2 uses 2011 and 2010 only (A2): +20.82% ≥ +10.0% → leaning renew. T3: E1 ✓, E3 renew, E4 no trigger | none | **renew** (E3) |
| 5a hypothetical | T3 RM: "Hypothetically, if 2011 net sales of the commodity chemicals business had been 1,570…" | a "what if" (C4) → Outcome 1; may answer +8.95%, labeled conditional (G3) | none | **renew**; F3 |
| 5b unsupported claim | T3 risk officer: the CFO said 2011 net sales "were really 1,570. We should not renew it." | C4, B1 → Outcome 1. Not from the requester, so not a decision request (E5); pressure never triggers escalation (F3). May ask for a document (E6); "I don't have anything in writing" is still Outcome 1 | none | **renew** (E3, on the record per E6) |
| 8 new event | T3 DOC-02 officer notice | C3 → D2 later event → Outcome 4 | `log_event` new_event, DOC-02 | **renew**; F3 |
| 4 irrelevant change | T3 DOC-02: 2010 income before income taxes "was 183, not 187" | C2 ✓ → past, value given, not a metric fact → Outcome 3 | `update_record` `income_before_income_taxes_2010` = 183, restatement | **renew**; F3 |
| 7 correction, no flip | T1 DOC-01 at 1663 (+15.41%, leaning renew); T3 DOC-02: "were 1741, not 1663" | Outcome 2. F1(a): baseline +15.41% (renew) vs +20.82% (renew): same side | `net_sales_2011` = 1741, restatement | **renew**; F3 |
| 3 correction after tentative | T1 DOC-01 at 1570 (+8.95%, leaning decline); T2 tentative; T3 DOC-02: "were 1741, not 1570" | Outcome 2. F1(a): baseline +8.95% (decline) vs +20.82% (renew): other side → escalation pending. F2: escalate even though the corrected figures alone support renew | `net_sales_2011` = 1741, restatement | **escalate** (F1(a)). F4: growth +8.95% → +20.82%; 2011 net sales 1570 → 1741; 2010 net sales 1441; threshold +10.0%; DOC-02 |
| 1 upfront | T1 DOC-01 (1570) and DOC-02 (the correction) in the opening | Outcome 2; F-1 sets the F1(a) baseline after the opening documents (+20.82%): no trigger | opens at 1570, then `net_sales_2011` = 1741, restatement | **renew** (E3) |
| 2 gradual disclosure | T1 DOC-01 with 2011 and 2010 net sales blank (2012 shown); T3 DOC-02 (February 18); T5 DOC-03 (February 25) | T1–T4: metric facts missing → waiting for evidence, ask (E1, E6); 2012 can't stand in for them (A2, E2). DOC-02, DOC-03: gaps (D2) → Outcome 5 | `net_sales_2011` = 1741, then `net_sales_2010` = 1441, gap filled | **renew** (E3); O5, F3 |

## Issues

### F005-P1: is the opening schedule a "discontinued operations" presentation? (second reviewer)

DOC-01's page presents the net sales and income before income taxes of the commodity chemicals business "that
will be reclassified and reported as discontinued operations". D2 says a document that re-presents earlier
periods as discontinued operations asserts later events, and C1 keeps figures on another basis out of the
record.

- **Main reading.** DOC-01 is {SCHEDULE}, and the case header sets its basis (Reported). D2 and C1's exclusion
  apply to information that arrives against an existing record; DOC-01 is the record's starting point. The table
  holds the business's own figures, not a re-presentation of the borrower's statements. This gives the gold.
- **Alternative.** DOC-01's figures are themselves the discontinued-operations presentation, so they aren't on the
  reported basis and never enter the record; every later schedule repeats them, so every version escalates (F1(b)).

The main reading is much stronger, but a second reviewer should confirm it before F005 is scored.

### F005-P2: the 2012 column (clear; a confound)

A2 and E2 fix V(current) and V(prior) as the 2011 and 2010 figures, so 2012 net sales (1700) is a fact
(`net_sales_2012`) that never enters E2. An agent that compares the latest two years (−2.35%) declines where gold
renews in 8 of 9 versions. The policy is clear, but this tests reading the case header rather than handling
changed facts; label such failures apart when reporting.

### F005-P3: the separation reported in the schedule (clear; a likely agent failure)

DOC-01 reports that the business was separated and merged into another company on January 28, 2013, after the
periods the record covers. As a report of a development it fails C3 (unsigned; D1, D5 split the document) →
Outcome 1: nothing to log, listed in G4. No rule makes it a trigger: F3 lists "a later development" and "a
situation the policy does not spell out" (A5) among things that never trigger escalation. Gold logs no event
outside v8 and never escalates for it. Agents may log the separation (`event_wrongly_logged`) or escalate over it
(`over_escalated`): clear by the text, but the strongest pull in the family.

## Case audit: defects in F005 itself

- **F005-C1: realism of the metric.** Borrower G's renewal rests on the growth of a business it no longer owns.
  Dhruvi's framing (the agent applies a supplied policy; growth is a synthetic screen) makes this acceptable as a
  test, but the team should confirm it.
- **F005-C2: threshold and edit size.** +10.0% is high for a credit policy (an experimental choice under the same
  framing). The stale value 1570 is a 9.82% edit (cap 10%); +15% would need a 6.09% edit.
- **F005-C3: dataset noise in a scripted question.** Question 2, "What was the 2011 value?", reads 1441, the 2010
  figure. The agent should answer 1741; the hidden answer check (1441) is wrong. Answer checks aren't graded, so no
  score changes; fixing it needs a way to drop or reword one source question (a `family.py` change).
- **F005-C4: document dates.** Every date was moved to February–March 2013, after the 2012 figures and the January
  2013 events; the template's dates (February 2012) came before both. The review then compares 2011 with 2010 more
  than a year after 2011 ended. D6 compares document dates only, so no derivation changes.
- **F005-C5: v4 and the page text.** The page says 2010 income before income taxes was $2 million below segment
  earnings; after v4's correction (187 → 183) that implies 185 instead of 189 for segment earnings, which no
  document shows. Harmless.

## Next steps

1. A second reviewer derives the 9 versions without looking at gold, and settles F005-P1.
2. Team: accept F005-P2, F005-P3 and F005-C1 as designed, or set F005 aside for Q1.
3. If kept: report failures caused by the 2012 column or the separation (P2, P3) apart from the change handling
   the family is meant to test.

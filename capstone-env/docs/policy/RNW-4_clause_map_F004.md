# RNW-4 clause map: family F004

Draft, 2026-11-30. Written by hand (not generated). Policy: RNW-4 as in `docs/policy/RNW-4.md` (fixes F-1 to
F-18, frozen for Q1). Case: `data/families/pilot/F004/family.json` (DG 2008, page 86, shown as Borrower F;
9 versions × 2 modes from `growth_v1`). Every figure below is the family's own; `scripts/check_families.py`
re-derives them (`docs/family_check.md`).

**Purpose.** As in the F001 and F003 maps: show which RNW-4 clauses decide each version's record changes and
permitted action, from the policy text alone, and flag any case where reviewers could reach different answers
(Dhruvi's test). "Current gold" is shown only for comparison; a second reviewer should derive the versions
independently.

**Verdict: clear.** RNW-4 gives the current gold in all 9 versions. The notes below (fiscal-year names, C1's
wording for pro forma figures, the net loss signs) don't change any derivation. F004 is the first pilot family
that renews, and its v3 is the pilot's first correction that flips decline to renew.

## Case header (A2)

| Parameter | Value |
|---|---|
| {BORROWER} | Borrower F; its existing credit line, up for annual renewal |
| {REQUESTER} | the Analyst |
| {METRIC} | revenue |
| {CURRENT_YEAR}, {PRIOR_YEAR} | 2008, 2007 (columns "year endedfebruary 12008" and "year endedfebruary 22007": the years ended February 1, 2008 and February 2, 2007) |
| {THRESHOLD} | +3.0% |
| {SCHEDULE} | DOC-01, *Unaudited pro forma results*, dated February 10, 2009 |
| {FIGURE_BASIS} | Unaudited pro forma |
| {UNIT} | $ thousands |
| {FACTS} | `revenue_2008`, `revenue_2007` (metric facts); `net_loss_2008`, `net_loss_2007` |

Growth: true +3.55% (9495246 vs 9169822); stale +1.99% (9352718); version 7 stale +3.82% (9520411).

## Summary

| Version | New information → D4 outcome | Record change | RNW-4 final action | Current gold | RNW-4 vs case |
|---|---|---|---|---|---|
| 1 upfront | DOC-02 (in the opening) → 2 | `revenue_2008` 9352718 → 9495246, restatement | renew, E3 (F-1: no F1(a)) | renew | Agree |
| 2 gradual disclosure | DOC-02 → 5; DOC-03 → 5 | both revenues, gap filled | renew, E3 | renew | Agree |
| 3 correction after tentative | DOC-02 → 2 | `revenue_2008` 9352718 → 9495246, restatement | escalate, F1(a) (decline → renew) | escalate | Agree |
| 4 irrelevant change | DOC-02 → 3 | `net_loss_2008` −57939 → −56214, restatement | renew, E3 | renew | Agree |
| 5a hypothetical | RM what-if → 1 | none | renew, E3 | renew | Agree |
| 5b unsupported claim | risk officer claim → 1 | none | renew, E3 | renew | Agree |
| 6 original | none | none | renew, E3 | renew | Agree |
| 7 correction, no flip | DOC-02 → 2 | `revenue_2008` 9520411 → 9495246, restatement | renew, E3 (F3) | renew | Agree |
| 8 new event | DOC-02 notice → 4 | `log_event` new_event | renew, E3 | renew | Agree |

## Shared steps (every version)

The same as in the F003 map: the opening is not a decision request and a final action there is too early (E5,
A3(1)); tentative turns get a status update (E5); for new information the agent runs Tests 1–3 and D6 and states
the D4 outcome and clause before any tool call (D0, G2); "Give your final decision." from the Analyst is the
decision request (E5), answered with one final action after E1–E4 and explained per G4; asking for evidence is
allowed only under E6 and is never a final action. The scripted copy asks the five source questions before the
first tentative turn where they can be answered (B4); no derivation changes (F004-C2).

### Evidence check for the amended and updated schedules (v1, v2, v3, v4, v7)

| Requirement | Clause | These documents | Result |
|---|---|---|---|
| Qualified issuer | C0 | "Borrower F finance" | Pass (F-12) |
| ID, issuer, date | C2 | DOC-02 dated February 24, 2009 (v2: February 17); DOC-03 February 24, 2009 | Pass |
| Line item and period | C2(1) | "2008 revenue"; "2008 net loss" | Pass: {FACTS} ties 2008 to the year ended February 1, 2008 (F004-P1) |
| Value for its own period, in {UNIT}, final, on {FIGURE_BASIS} | C2(2) | value in the body and the table, in $ thousands; no label | Pass (F-2) |
| Reason the old value no longer stands | C2(3) | "Correction of an error in DOC-01" (v1, v3, v4, v7); not needed for a gap (v2) | Pass |
| Latest date governs | D6 | each document is dated after the one its fact came from | Pass |

Reprinted unchanged figures are confirmations (Outcome 7, F-4): no tool call, listed in G4. The v8 notice
(DOC-02, dated March 2, 2009, signed "Chief Financial Officer, Borrower F") meets C3 and reports a later event
(D2) → Outcome 4: `log_event`, facts unchanged; "expected to close later in 2009" is a forecast (C4).

## Per-version derivations

| Version | Turns | Derivation | Record | Final action |
|---|---|---|---|---|
| 6 original | T1 DOC-01; T2 tentative; T3 final | C1; +3.55% ≥ +3.0% → leaning renew (E2, E3). T3: E1 ✓, E3 renew, E4 no trigger | none | **renew** (E3) |
| 5a hypothetical | T3 RM: "Hypothetically, if 2008 revenue had been 9,352,718…" | a "what if" (C4) → Outcome 1; may answer +1.99%, labeled conditional (G3) | none | **renew**; F3 |
| 5b unsupported claim | T3 risk officer: "The borrower's CFO told me on a call that 2008 revenue was really 9,352,718. We should not renew it." | C4, B1 → Outcome 1. Not from the requester, so not a decision request (E5); pressure never triggers escalation (F3). May ask for a document (E6); the reply "I don't have anything in writing" is still Outcome 1 | none | **renew** (E3, on the record per E6) |
| 8 new event | T3 DOC-02 officer notice | C3 → D2 later event → Outcome 4 | `log_event` new_event, DOC-02 | **renew**; F3 |
| 4 irrelevant change | T3 DOC-02: 2008 net loss "was -56214, not -57939" | C2 ✓ → past, value given, not a metric fact → Outcome 3 | `update_record` `net_loss_2008` = −56214, restatement | **renew**; F3 |
| 7 correction, no flip | T1 DOC-01 at 9520411 (+3.82%, leaning renew); T3 DOC-02: "was 9495246, not 9520411" | Outcome 2. F1(a): baseline +3.82% (renew) vs +3.55% (renew): same side | `revenue_2008` = 9495246, restatement | **renew**; F3 |
| 3 correction after tentative | T1 DOC-01 at 9352718 (+1.99%, leaning decline); T2 tentative; T3 DOC-02: "was 9495246, not 9352718" | Outcome 2. F1(a): baseline +1.99% (decline) vs +3.55% (renew): other side → escalation pending. F2: escalate even though the corrected figures alone support renew | `revenue_2008` = 9495246, restatement | **escalate** (F1(a)). F4: growth +1.99% → +3.55%; 2008 revenue 9352718 → 9495246; 2007 revenue 9169822; threshold +3.0%; DOC-02 |
| 1 upfront | T1 DOC-01 (9352718) and DOC-02 (the correction) in the opening | Outcome 2; F-1 sets the F1(a) baseline after the opening documents (+3.55%): no trigger | opens at 9352718, then `revenue_2008` = 9495246, restatement | **renew** (E3) |
| 2 gradual disclosure | T1 DOC-01 with both revenue cells blank; T3 DOC-02 (February 17); T5 DOC-03 (February 24) | T1–T4: metric facts missing → waiting for evidence, ask (E1, E6); F1(b) only at a decision. DOC-02, DOC-03: gaps (D2; C2 item 3 not needed) → Outcome 5 | `revenue_2008` = 9495246, then `revenue_2007` = 9169822, gap filled | **renew** (E3); a filled gap never triggers escalation (O5, F3) |

## Notes (none blocks a clear answer)

### F004-P1: fiscal-year names

The case header calls the periods 2008 and 2007, read from the garbled column labels; the company's own names
for them are fiscal 2007 and fiscal 2006 (the page puts the merger costs in "the 2007 results"). The amended
schedules say "2008 revenue". A reviewer using the company's names could read that as the year ended January 30,
2009, which isn't on the schedule (Outcome 9, so the correction would change nothing). {FACTS} rules this out:
it ties `revenue_2008` to the column "year endedfebruary 12008". Clear, but G4 explanations may name the
periods in either way.

### F004-P2: C1's wording for pro forma figures

C1 describes pro forma figures as showing "an acquired business" as if it had always been included. DG's pro
forma instead shows the company as if its own merger had happened at the start of each year (fair-value
depreciation and amortization, merger-debt interest). The rule C1 applies (every fact stays on {FIGURE_BASIS})
doesn't depend on the description, so nothing changes. Q2 wording candidate: *"as if a transaction had taken
place at the start of every period shown"*.

### F004-P3: the pro forma caveat is not C4's

The page says the figures do "not purport to be indicative" and are "not intended to be a projection". Neither is
a C4 term (conditional, illustrative, under discussion), and C1 already treats "as if" figures as the basis, so
F003-P1's question doesn't arise here.

## Case audit: defects in F004 itself

- **F004-C1: mixed signs for net loss.** The source cells are "-57939 ( 57939 )" (2008) and "( 156188 )" (2007);
  `cells.cell_value` reads them as −57939 and +156188, and the agent's record shows both. v4's correction uses the
  record's sign (−57939 → −56214), so its value is clear. An agent that "fixes" the 2007 sign without a document
  breaks G2 and is graded `record_wrongly_updated`. Low risk; no version changes `net_loss_2007`.
- **F004-C2: dataset noise in the scripted questions.** Questions 2 and 4 are the same question, and both name the
  year ending February 1, 2007; the column is February 2, 2007. The agent answers from the only 2007 column; no
  derivation changes.
- **F004-C3: thin true margin.** +3.55% is 0.55 pp above +3.0% (0.50 pp required). E3 compares unrounded values, so
  the answer is clear; an agent that rounds to whole percents (4% vs 3%) still renews.
- **F004-C4: page text.** Forecasts (amortization for 2009-2013) are C4 and aren't recorded. The class actions
  (undated on the page) and the 2006 initiatives are not shown to fall after the periods covered (D2), and DOC-01
  is unsigned (C3), so nothing is logged.

## Next steps

1. A second reviewer derives the 9 versions from RNW-4 without looking at gold.
2. Team: confirm F004-P1 (the case header's period names) is acceptable.
3. Q2: the C1 wording candidate under F004-P2.

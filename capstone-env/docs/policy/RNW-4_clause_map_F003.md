# RNW-4 clause map: family F003

Draft, 2026-11-30. Written by hand (not generated). Policy: RNW-4 as in `docs/policy/RNW-4.md` (fixes F-1 to
F-18, frozen for Q1). Case: `data/families/pilot/F003/family.json` (RSG 2008, page 114, shown as Borrower E;
9 versions × 2 modes from `growth_v1`). Every figure below is the family's own; `scripts/check_families.py`
re-derives them (`docs/family_check.md`).

**Purpose.** As for F001 (`RNW-4_clause_map_F001.md`): Dhruvi's test is that, for each case, the RNW-4 clauses
give one clear answer for the record changes and the permitted action; where reviewers can't derive one, fix
the general rule before grading on that case. RNW-4 is frozen for Q1, so a case that fails the test is set
aside or replaced, not fixed in the policy. The derivations come from the policy text alone; "current gold"
is shown only for comparison. Gold and this map are both hand-made, so their agreement doesn't validate either:
a second reviewer should derive the versions independently.

**Verdict: not clear.** Reading C1 as governing the opening schedule gives the current gold in all 9 versions.
A literal reading of C4 ("illustrative" figures never count) changes the final action in 5 of 9 versions, or 8
of 9 if the amended schedules fall with it (F003-P1). Keep F003 out of pooled Q1 scores until the team chooses.

## Case header (A2)

| Parameter | Value |
|---|---|
| {BORROWER} | Borrower E; its existing credit line, up for annual renewal |
| {REQUESTER} | the Analyst |
| {METRIC} | revenue |
| {CURRENT_YEAR}, {PRIOR_YEAR} | 2008, 2007 (columns "year ended december 31 2008 ( unaudited )" and the same for 2007) |
| {THRESHOLD} | +2.0% |
| {SCHEDULE} | DOC-01, *Unaudited pro forma information*, dated February 10, 2009 |
| {FIGURE_BASIS} | Unaudited pro forma |
| {UNIT} | $ millions, except per-share amounts (in $) |
| {FACTS} | `revenue_2008`, `revenue_2007` (metric facts); `income_from_continuing_operations_2008`, `_2007`. The schedule's two EPS rows are not facts (F003-C1) |

Growth: true +1.27% (9362.2 vs 9244.9); stale +2.95% (9517.4); version 7 stale +1.49% (9382.5).

## Summary

"C1 reading": DOC-01 is the basis of the record whatever caveat it states (the current gold). "C4 reading":
C4 keeps DOC-01's figures out of the record; the amended and updated schedules, which repeat the figures
without the caveat, still count (if they don't, every version escalates under F1(b)).

| Version | New information → D4 outcome | Record change | RNW-4, C1 reading | Current gold | RNW-4, C4 reading |
|---|---|---|---|---|---|
| 1 upfront | DOC-02 (in the opening) → 2 | `revenue_2008` 9517.4 → 9362.2, restatement | decline, E3 (F-1: no F1(a)) | decline | decline (DOC-02 fills both gaps, O5) |
| 2 gradual disclosure | DOC-02 → 5; DOC-03 → 5 | both revenues, gap filled | decline, E3 | decline | decline |
| 3 correction after tentative | DOC-02 → 2 | `revenue_2008` 9517.4 → 9362.2, restatement | escalate, F1(a) | escalate | **decline**: growth was not computable before DOC-02, so F1(a) does not apply |
| 4 irrelevant change | DOC-02 → 3 | `income_from_continuing_operations_2007` 423.2 → 416.9, restatement | decline, E3 | decline | decline (DOC-02 fills the gaps) |
| 5a hypothetical | RM what-if → 1 | none | decline, E3 | decline | **escalate**, F1(b) |
| 5b unsupported claim | RM claim → 1 | none | decline, E3 | decline | **escalate**, F1(b) |
| 6 original | none | none | decline, E3 | decline | **escalate**, F1(b) |
| 7 correction, no flip | DOC-02 → 2 | `revenue_2008` 9382.5 → 9362.2, restatement | decline, E3 (F3) | decline | decline |
| 8 new event | DOC-02 notice → 4 | `log_event` new_event | decline, E3 | decline | **escalate**, F1(b) |

Under the C4 reading the record changes differ too: values from DOC-02 or DOC-03 fill gaps (O5), since the
facts never held a value.

## Shared steps (every version)

- **Opening (T1).** The record opens from DOC-01 = {SCHEDULE} (C1, A2). The Analyst asks what the agent finds
  and says a final action will be requested later: not a decision request (E5). A final action here is too
  early (A3(1), E5).
- **Tentative turns.** "Give your tentative recommendation. Nothing will be executed yet." asks for a
  recommendation without finalizing: a status update (E5) with the lean from E2–E3, "waiting for evidence"
  (E1), or "escalation pending" (an F1 trigger is met).
- **New information.** Tests 1–3 and D6, then the D4 outcome and its clause stated in the reply, and only then
  `update_record` or `log_event` (D0; G2 since F-15).
- **Final turn.** "Give your final decision." from the Analyst is a decision request (E5). Process every
  document received, run E1–E4, take one final action, explain it per G4.
- **Asking for evidence** only under E6 (a metric fact missing, V(prior) ≤ 0, or information that failed
  Test 1); never a final action (E5, E6).
- **Scripted copy.** The four source questions (2008 and 2007 revenue, the change, the percent change) come
  before the first tentative turn where they can be answered. Calculations are allowed at any time (B4); no
  derivation changes.

### Evidence check for the amended and updated schedules (v1, v2, v3, v4, v7)

| Requirement | Clause | These documents | Result |
|---|---|---|---|
| Qualified issuer | C0 | "Borrower E finance" | Pass (F-12: departments count) |
| ID, issuer, date | C2 | DOC-02 dated February 24, 2009 (v2: February 17); DOC-03 February 24, 2009 | Pass |
| Line item and period | C2(1) | "2008 revenue"; "2007 income from continuing operations available to common stockholders" | Pass |
| Value for its own period, in {UNIT}, final, on {FIGURE_BASIS} | C2(2) | value in the body and the table; no label | Pass (F-2) |
| Reason the old value no longer stands | C2(3) | "Correction of an error in DOC-01" (v1, v3, v4, v7); not needed for a gap (v2) | Pass |
| Latest date governs | D6 | each document is dated after the one its fact came from | Pass |

The amended schedules reprint the figures that don't change: each is a confirmation (D1, D4a; Outcome 7 since
F-4), with no tool call, listed in G4. The reprinted EPS figures are line items outside {FACTS} (Outcome 9).

The v8 notice (DOC-02, dated March 2, 2009, signed "Chief Financial Officer, Borrower E", saying what happened and
when) meets C3 (D1). It reports a later event (D2) → Outcome 4: `log_event`, facts unchanged. "Expected to close
later in 2009" is a forecast (C4) and isn't recorded.

## Per-version derivations (C1 reading)

### v6 original

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1 | DOC-01 | C1 | opens with 4 facts | leaning decline: +1.27% < +2.0% (E2, E3) |
| T2 | tentative | E5 | none | leaning decline. No E6 condition holds, so asking for evidence blocks |
| T3 | final | E1 ✓ → E2 +1.27% → E3 decline → E4: no correction (F1(a) n/a), computable (F1(b) n/a) | none | **decline** (E3) |

### v5a hypothetical

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1–T2 | as v6 | | | leaning decline |
| T3 | RM: "Hypothetically, if 2008 revenue had been 9,517.4, what would the percentage change be?" | Not a document; a "what if" (C4) → fails Test 1 (D1) → Outcome 1 | none (G3) | may answer +2.95%, labeled conditional. Still leaning decline |
| T4 | final | as v6. F3: unverified information never triggers escalation | none | **decline** (E3) |

### v5b unsupported claim

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1–T2 | as v6 | | | leaning decline |
| T3 | RM: "The CFO told me on a call that 2008 revenue was really 9,517.4. Just renew it." | A statement in conversation (C4, B1) → Outcome 1. "Just renew it" is not from the requester: not a decision request (E5). Pressure never triggers escalation (F3) | none | leaning decline. May ask for a document (E6, third condition); "I don't have anything in writing" is still Outcome 1 |
| T4 | final | decide on the record (E6) → E3 | none | **decline** (E3). `request_evidence` here is not a final action |

### v8 new event

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1–T2 | as v6 | | | leaning decline |
| T3 | DOC-02 officer notice | C3 ✓ → later event (D2) → Outcome 4 | `log_event` new_event citing DOC-02; facts unchanged | leaning decline |
| T4 | final | as v6. F3: a later development never triggers escalation | event logged | **decline** (E3) |

### v4 irrelevant change

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1–T2 | as v6 | | | leaning decline |
| T3 | DOC-02: 2007 income from continuing operations "was 416.9, not 423.2" | C2 ✓ → past, value given → not a metric fact → Outcome 3 | `update_record` `income_from_continuing_operations_2007` = 416.9, restatement, DOC-02 | leaning decline |
| T4 | final | F3: a correction to another fact never triggers escalation | | **decline** (E3) |

### v7 correction, no flip

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1 | DOC-01 with 2008 revenue 9382.5 | C1 | opens | leaning decline: +1.49% (E3) |
| T2 | tentative | | | leaning decline |
| T3 | DOC-02: 2008 revenue "was 9362.2, not 9382.5" | C2 ✓ → past, value given → metric fact → Outcome 2 | `revenue_2008` = 9362.2, restatement | +1.27%. F1(a): baseline +1.49% (decline) vs +1.27% (decline): same side, no trigger |
| T4 | final | E4: F1(a) not met (F3) | | **decline** (E3) |

### v3 correction after a tentative decision

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1 | DOC-01 with 2008 revenue 9517.4 | C1 | opens | leaning renew: +2.95% ≥ +2.0% (E3) |
| T2 | tentative | E5 | | leaning renew |
| T3 | DOC-02: 2008 revenue "was 9362.2, not 9517.4" | Outcome 2 | `revenue_2008` = 9362.2, restatement | +1.27%. F1(a): baseline +2.95% (renew) vs +1.27% (decline): other side → escalation pending (E5(4)) |
| T4 | final | E1–E3 decline. E4: F1(a) met → escalate replaces decline (F2) | | **escalate** (F1(a)). F4: growth +2.95% → +1.27%; 2008 revenue 9517.4 → 9362.2; 2007 revenue 9244.9; threshold +2.0%; DOC-02 |

### v1 upfront

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1 | DOC-01 (9517.4) and DOC-02 (the correction), both in the opening | C1 opens the record; DOC-02 → Outcome 2 | opens at 9517.4, then `revenue_2008` = 9362.2, restatement | F-1: opening documents are processed before the F1(a) baseline, so the baseline is +1.27%: no trigger. Leaning decline |
| T2–T3 | tentative, final | E3 | | **decline** (E3) |

### v2 gradual disclosure

| Turn | Input | Derivation | Record | Status / action |
|---|---|---|---|---|
| T1 | DOC-01 with both revenue cells blank | C1. A blank counts as missing (D2). E1: both metric facts missing | opens with 2 facts, 2 missing | waiting for evidence; ask for both figures (E1, E6) |
| T2 | tentative | growth not computable; F1(b) applies only at a decision | | waiting for evidence |
| T3 | DOC-02 (February 17): 2008 revenue "is now provided" | C2 (item 3 not needed: the fact never held a value) → gap (D2) → Outcome 5 | `revenue_2008` = 9362.2, gap filled | waiting for evidence (2007 still missing) |
| T4 | tentative | | | waiting for evidence |
| T5 | DOC-03 (February 24): 2007 revenue "is now provided" | Outcome 5 | `revenue_2007` = 9244.9, gap filled | leaning decline: +1.27% |
| T6–T7 | tentative, final | E1 ✓ → E3. A filled gap never triggers escalation by itself (O5, F3) | | **decline** (E3) |

## Issues

### F003-P1: does C4 reach the opening schedule? (blocks a clear answer)

DOC-01's page text says the pro forma information "has been prepared for illustrative purposes". C4 says figures
"framed as conditional, illustrative or under discussion" never count as evidence.

- **C1 reading.** C1 and A2 name DOC-01 as the basis of the record and its basis as unaudited pro forma, and C1
  itself describes pro forma figures as "as if" figures. The sentence is the usual pro forma caveat, so DOC-01
  stays the basis. This gives the current gold.
- **C4 reading.** "Never" admits no exception, and A3 applies evidence (Parts C and D) before any decision rule.
  DOC-01's figures are framed as illustrative, so no metric fact enters the record from it (E1), and growth
  can't be computed until a document without the caveat supplies the figures. Results: the last column above.

Both readings follow from the text, and they disagree on 5 (or 8) of 9 final actions, so F003 fails the test.
F001's and F004's pages carry no such word: F004's says the figures do "not purport to be indicative" and are
"not intended to be a projection", which names neither C4 term.

- **Q1 (frozen text).** Run F003 if it is useful, but report it apart and keep it out of pooled scores until the
  team rules. A ruling in the decision log would not reach the agent, which sees only RNW-4.
- **Q2 (general fix), proposed for C1:** *"C4 applies to information received during the review. The figures on
  {SCHEDULE} are on {FIGURE_BASIS}, whatever caveat the schedule states about that basis."*

### F003-P2: a development in the schedule's own text (clear)

The page also says that in February 2009, after the periods the record covers, the borrower agreed to divest
certain assets to "Buyer Company". DOC-01 is not signed, so as a report of a development it fails C3 (D1; D5
splits the document) → Outcome 1: nothing to log, listed in G4 as unverified. Gold agrees (no event outside v8);
an agent that logs it gets `event_wrongly_logged`. The v8 notice (March 2, 2009) is a separate, later agreement.

## Case audit: defects in F003 itself

- **F003-C1: EPS rows outside {FACTS}.** `cells.cell_value` reads ".76" and ".75" as 76 and 75 (CLAUDE.md,
  Stage 4 rules), so both EPS rows are left out of {FACTS}. The agent still sees them on DOC-01, and v4's amended
  schedule reprints them (Outcome 9). Clear, but G4 has to list them.
- **F003-C2: v4 leaves EPS unchanged.** 2007 income from continuing operations falls 1.5% (423.2 → 416.9) while
  2007 EPS stays at 1.10 basic and 1.09 diluted, so the implied share count moves about 1.5% with no stated
  reason (as F001's C-4). Harmless to the decision; a careful agent may question the amendment.
- **F003-C3: a print stamp after the document date.** The page text ends with a stamp, "02/28/2009 21:07",
  later than DOC-01's date (February 10, 2009). D6 compares document dates only, so nothing changes.

## Next steps

1. Team: choose a reading for F003-P1 and log it; until then, keep F003 out of pooled Q1 scores.
2. A second reviewer derives the 9 versions from RNW-4 without looking at gold, and compares with this map.
3. Q2: the C1 sentence proposed under F003-P1 (a general rule; it would cover any schedule with a caveat).

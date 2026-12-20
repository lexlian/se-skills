# Phase 3 — The findings document, finding template, and work items

## Document skeleton

Write it under `docs/` (or the repository's analysis directory). The document
is not a chat summary: it is the artefact the owner approves and the agents
execute. Keep the section order; a reader should be able to stop after §3 and
know whether to read on.

```markdown
# <Area> — Refactoring opportunities

**Status:** Analysis, not a decision record. Nothing here is approved.
**Date:** YYYY-MM-DD
**Scope:** the code the component owns, as built.
**Basis:** commit `<sha>`, working tree clean. Every claim read from the
file named; the drifts marked reproduced were confirmed with a throwaway spec;
the numbers in Fx/Fy were measured on <runtime>.
**Parent:** link to the component design. The design states what the
component must do; this document states where the shape costs us.

> Reading this: findings are independent and landable alone; none changes a
> wire contract, status code or outcome the suite pins; where one touches a
> behavioural defect, that is called out and landed as its own commit.

## 1. Method and evidence legend
Three questions; what "Gate" means; what "Reproduced" means.

## 2. The shape today
| Area | File | Lines | What it carries |
(And the two or three numbers that matter: one god class, N declarations of
one shape, N taxonomies.)

## 3. Findings at a glance
| # | Finding | Type | Goal | Priority | Effort | Risk |
E = extensibility, M = maintainability, P = performance, R = readability.

Behavioural drift table: symptom | where | reproduced/by reading.

## 4. Findings in detail
### F1 — <the fact, stated as a cost>
**Evidence.** file:symbol:line; the count; the reproduction output.
**Why it costs.** the concrete consequence (a filter matches nothing; a
value is formatted twice; a parser blocks the loop; a reader edits the dead copy).
**Proposed shape.** the single home, with a sketch or a table; what stays.
**Gate.** the test/bench/architecture check that proves the move.

(Repeat. Each finding is independent.)

## 5. How "behaviour did not move" is proved
The existing suites; the baseline numbers; the new gates; the flake note.

## 6. Sequencing
Wave 0 pin the drifts; Wave 1 grammar/projection; Wave 2 correctness;
Wave 3 shared shapes; Wave 4 performance; Wave 5 composition/deletions.
Name the shared hotspots and the one owner per file.

## 7. What this is expected to buy
Before/after for E/M/P/R. One editable place per fact.

## 8. Deliberately not proposed
The tempting moves you rejected, and why (design decision, wire change,
package edge, SDK surface, out of scope).

## 9. Questions for the owner  →  Decisions (date)
Each question with options, recommendation, what the code does today.
Rewrite as a recorded decision once answered; keep the question visible.

## 10. Execution status
Empty until the batch runs. Then: wave by wave, finding → work item id → what
landed → gate numbers; the concurrent-work note; deliberately left open.
```

## Finding template (the four blocks)

A finding that cannot fill all four blocks is not ready.

1. **Evidence.** Every home, counted, with `file:symbol:line`. If two things
   are supposed to be the same, show both. Include the reproduction output for
   a drift and the measurement for a cost.
2. **Why it costs.** Name the failure the duplication predicts, not "it is
   duplicated". "A renderer that emits `project/` where the others emit
   `proj/` silently moves a path's parent." "The secondary copy omits the
   `active` check, so a disabled rule still applies."
3. **Proposed shape.** The one home, the exact type/function/module, and what
   does **not** change (persisted shapes, wire formats, package edges). If the
   move needs a new package edge, say which and why the value type goes down
   rather than the logic up.
4. **Gate.** The narrow test now, the full gate later. Prefer a property, a
   counter, a source scan or byte equality over a tolerance.

## Priority and effort

| Priority | Test |
|---|---|
| P1 | Removes a whole class of bug or a dominant request cost; do first. |
| P2 | High return on one or two goals; normal batch work. |
| P3 | Readability or a small seam; do after the P1/P2 waves. |
| P4 | Clean-up with no behavioural risk; last. |

Effort is `S` (one sitting), `M` (a wave), `L` (several files + a contract).
Risk is `Low` (internal, tests pin it), `Medium` (a cross-package move or a
security-adjacent change), `High` (would need a behaviour decision).

## Decision record format

Keep the question and the answer together so a future reader sees the fork.

```markdown
1. **Fx — <question as a fork>.**
   **Decision.** <what we will do>.
   **Why.** <the fact that decides it>.
   **Consequences.** <files/APIs that move; what stays>.
   **Revisit if.** <trigger>.
```

If the owner delegates, say so. If the answer is "keep it", record that as a
decision too: a rejected move is not a missing one.

## Work-item body that survives a handoff

The work item is read without the conversation. Include the why, the shape, and
the gate; not only the title.

```text
Title: <area> Fx: <one fact, one home>
Type: task | bug | decision
Priority: 1–4
Description: <the fact> is declared in <places>. <the cost>. Move it to
<home>; keep <what stays>. Evidence: docs/refactor/<area>-refactor.md Fx.
Acceptance: <the observable test>; <the suite> green; build/lint/composite
green.
Deps: discovered-from:<analysis>; depends-on:<decision or prerequisite>.
```

Examples of acceptance that can fail:

- "A saved filter with a pinned field and a sort order round-trips through
  the profile store and resolves on the next report."
- "The parity table includes normalized and unnormalized labels and compares
  `{key, label}`; it contains `empty_label` and `trimmed_label`."
- "One snapshot build computes the index, the lookup table and the cache once;
  N lookups do not rebuild them."
- "No source file outside `src/format.mjs` normalizes a filter key."

## Execution log template

Append to the document after the batch. The log is the evidence a reviewer
reads when the chat is gone.

```markdown
## 10. Execution status

Executed YYYY-MM-DD. Behavioural fixes first; then structural waves.

**Wave 0 — behavioural fixes.** <drift → work item → test>.
**Wave 1 — one grammar/projection.** <finding → work item → what landed>.
**Wave 2 — correctness.** ...
**Wave 3 — shared shapes.** ...
**Wave 4 — performance.** <bench numbers>.
**Wave 5 — composition/deletions.** ...

**Concurrent work.** <other session/commit and how it interacted>.

**Gates.** build 0 · tests N passed / M skipped · lint clean · composite 0 ·
bench <numbers>.

**Left open deliberately.** <finding — why — trigger>.
```

Use the actual numbers. "All green" is not a gate result.

## Compact filled example (one finding, abridged)

```markdown
### F1 — The filter key is normalized in four places and two disagree

**Evidence.** `normalizeKey` in `src/report/rows.mjs:12-19`, a copy in
`src/profile/filters.mjs:31-38`, inline `slug()` in `src/report/csv.mjs:44-49`,
and a fourth branch in `src/config.mjs:22-27`. A tested-but-dead `normalizeKey`
lives in `src/format.mjs:8-15` and is imported only by
`tests/format.test.mjs`.

**Why it costs.** The profile copy trims and lowercases but keeps spaces; the
report copy replaces spaces with hyphens. A saved filter for
`"  Mixed CASE "` is stored as `mixed case` and looked up as `mixed-case`, so
the report returns no rows. A fifth copy will disagree again.

**Proposed shape.** `src/format.mjs` owns `normalizeKey(raw)` and
`formatLabel(raw)`; rows, profile filters, CSV and config import it. Persisted
keys written as `mixed-case` stay unchanged.

**Gate.** Unit cases for padded, mixed-case and punctuated labels; a
composition test that saves a filter through the profile store and renders a
report through `src/compose.mjs`; an architecture test that no module outside
`src/format.mjs` normalizes keys; existing profile/report suites.
```

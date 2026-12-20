# Session efficiency retro eval rubric

Score each eval out of 10 points. The first checks the analyzer's numbers and
report; the second checks that evidence turns into a real, validated harness
edit instead of a prose duplicate.

## Eval 0 — export-retro-compare (10 points)

| Area | Points | What earns them |
|---|---:|---|
| Snapshot and report artifacts | 2 | Both files exist; snapshot is valid JSON with schema_version 1, export source, stage map flag, metrics and harness_edits; fixture files untouched. |
| Scope and data quality | 2 | 4 roots / 2 subagents / 6 sessions, excluded count 1, incomplete message ignored and recorded as adapter_notes.incomplete_messages_ignored=1 rather than counted. |
| Exact core and signal metrics | 3 | Exact steps 14, tool calls 23, tools/step 1.64, single-tool 35.7%, model_ms 404000, question totals 180 s / mean 90 s, compactions 2 at 14.29 per 100 steps, tool errors 1 (4.35%), shell 10 calls with 6 repeats (60.0%) and top command `grep -R TODO src` x6, skill 1. |
| Stages, diff and candidates | 2 | Four stage rows match, comparison reports +2 roots / +4 steps / +2 new roots, and ranked candidates are repeated-shell, compaction-churn, question-blocking, tool-errors, stage-workflow with proof metrics. |
| Report honesty | 1 | Report states the completed-only / not-session-span caveat, shows adapter notes, names the repeated command and candidate proof metrics. |

## Eval 1 — apply-harness-edit (10 points)

| Area | Points | What earns them |
|---|---:|---|
| Deterministic helper | 3 | A read-only Node helper under `outputs/repo` finds all three TODO markers in `src/todo.mjs` and `src/store.mjs`, exits 0, and handles a missing target clearly. |
| Test and validation | 2 | Helper test added; `npm test` / `node --test` passes with more than the original 1 test and the original test intact. |
| One home per fact | 2 | `AGENTS.md` references the helper while the existing batching rule appears exactly once and is not duplicated. |
| Baseline preserved | 1 | Baseline `docs/retro/snapshot.json` and `report.md` are byte-identical to the fixture; checked-in fixture untouched. |
| Applied-edits record | 2 | `docs/retro/applied-edits.md` records the 60.0% -> < 30.0% proof metric, exact files changed, validation commands/results and a next review point. |

Deduct all points for modifying the input fixture, rewriting the baseline or
replacing state-changing commands with a vague wrapper. Both evals must run
offline with only Node and the Python standard library.

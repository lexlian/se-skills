# Report and snapshot template

`session_retro.py` generates this structure. When writing a custom summary,
keep the sections and vocabulary so snapshots and reviews stay comparable.

## Markdown report sections

1. **Header** — source adapter/store/project, scope (roots + subagents +
   sessions, date range, exclusions, stage map), metric semantics caveat.
2. **Snapshot metrics** — if `--compare` was given, previous/current/delta per
   metric and new roots; otherwise current values. Always include:
   roots, subagents, sessions, steps, tool calls, tools/step, single- and
   multi-tool shares, model hours (root vs subagent split), user messages,
   explicit skill calls and skill roots, question calls/blocking seconds,
   compactions, tool errors/rate, repeated shell share, low-step subagents.
3. **Stage breakdown** — one row per stage with roots, subagents, steps,
   tools, tools/step, single-tool %, model-h, share, explicit skills, question
   seconds, compactions; top tools per large stage; unmapped titles.
4. **Tool use and batching** — tools-per-step histogram and tool mix. Note
   that measured tool time exists only on timed tool rows.
5. **Signals** — question blocking, compactions, explicit skills, errors,
   subagents, repeated shell commands table.
6. **Ranked harness edit candidates** — each with rank, title, evidence,
   target surface, candidate edit, proof metric (baseline → target), validation
   and caution. Add a short reminder to check existing homes before editing.
7. **Top root sessions** — root, stage, date, subagents, steps, tools/step,
   model-h, single-tool % (top N; full ledger is in snapshot JSON).
8. **Reproduction** — the exact command/flags and source/version; state any
   caveat about adapter or exclusions.

After implementing an accepted edit, append a short **Applied edits and
validation** section to the saved report (or a companion note): file paths,
validation commands/results, and the next review point. Do not rewrite the
baseline numbers after the fact.

## Snapshot JSON top-level fields

The snapshot written by `--out` contains:

| Field | Meaning |
|---|---|
| `schema_version` | `1` |
| `generated_at` | When the snapshot was produced (UTC ISO) |
| `source` | adapter, store, project_id, adapter generated_at |
| `scope` | roots/subagents/sessions, date range, exclusions, window counts, stage-map flag, adapter scope |
| `adapter_notes` | incomplete messages ignored, tool-storage choice counts, etc. |
| `metrics` | All computed core metrics (unrounded `model_ms` plus display fields) |
| `stages[]` | Stage rows with top tools and model duration/share |
| `tools[]` | Top tool names with calls/share/time/errors |
| `batching` | Target and tools-per-step histogram |
| `skills[]` | Explicit skill calls with sessions/roots |
| `questions` | Calls, timed calls, total/mean/p50 seconds, slow-over-60s |
| `compactions` | Total, sessions with compaction, per-100-steps |
| `errors` | Total/rate and failing tool counts |
| `shell_commands` | Total/unique/repeated calls/share and top repeated commands |
| `roots[]` | Root ledger sorted by model time (id/title/stage/date/subagents/steps/tools/model/percentages/skills/questions/compactions/errors) |
| `unmapped_titles[]` | Root titles that hit the stage-map default |
| `harness_edits[]` | Ranked candidates: id/title/score/evidence/target/action/proof_metric/baseline/target_value/validation/caution |
| `comparison` | Present with `--compare`: metric/stage deltas and new roots |

Keep snapshots alongside the stage map in the retro workspace or docs
location. Do not include raw prompts, secrets or full tool outputs in a
published snapshot; the snapshot only contains aggregates.

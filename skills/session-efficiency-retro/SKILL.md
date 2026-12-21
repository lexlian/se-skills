---
name: session-efficiency-retro
description: Run an evidence-based efficiency retrospective over coding-agent session histories (OpenCode first, plus any harness via a normalized export), then turn the findings into implemented harness improvements in AGENTS.md or scripts/tools. Use whenever the user asks for a session retro or efficiency audit, why agent sessions are slow/expensive or make too many single-tool turns, whether batching or skill-call rules are working, to compare harness efficiency before/after, to mine repeated commands, question waits, compactions, tool errors or explicit skill usage across sessions, or to implement harness fixes from session evidence. Includes a tested OpenCode SQLite adapter, portable export contract, snapshot diffing, rule-based findings and ranked edits with proof metrics. Not for live telemetry dashboards or parsing arbitrary application logs.
license: MIT
metadata:
  version: "1.0.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Session efficiency retro

Session cost is dominated by **turn count and model wait**, not tool execution.
A retrospective should therefore measure what the harness made the agent do —
single-tool steps, repeated probes, blocking questions, compactions, wrong
tools, undiscoverable skills — and then **change the harness** where the
evidence points. Measure first, implement the accepted edit, prove it, and
preserve the baseline for the next retro.

This skill works on OpenCode directly and on other agent harnesses through a
normalized export. The analyzer is a read-only report; it never edits a repo
or becomes live telemetry.

## Quick start

```bash
# Set SKILL_DIR to the directory containing this SKILL.md (e.g. skills/session-efficiency-retro).
SKILL_DIR="<installed-skill-dir>/skills/session-efficiency-retro"

# 1. See which OpenCode projects exist (filter by project_id, never directory).
python3 "$SKILL_DIR/scripts/session_retro.py" --list-projects \
  --db ~/.local/share/opencode/opencode.db

# 2. Run the current retro, excluding the live root and its descendants.
python3 "$SKILL_DIR/scripts/session_retro.py" --adapter opencode \
  --db ~/.local/share/opencode/opencode.db \
  --project-id <project_id> \
  --exclude-session "${OPENCODE_SESSION_ID:-}" \
  --stage-map retro/stage-map.json \
  --compare retro/previous.json \
  --out retro/snapshot-YYYY-MM-DD.json \
  --report retro/report-YYYY-MM-DD.md \
  --suggestions 5

# 3. Other harness: emit the normalized export, then use the same analyzer.
python3 "$SKILL_DIR/scripts/session_retro.py" --adapter export \
  --input export.json --stage-map stage-map.json \
  --compare previous.json --out snapshot.json --report report.md

# 4. Verify the bundled scripts after any change.
python3 "$SKILL_DIR/scripts/selftest.py"
```

If this is the first retro there may be no `--compare` input. Create a stage
map from the root titles (see [adapter-contract.md](references/adapter-contract.md#stage-map))
and save the first snapshot as the baseline. Everything is dependency-free
Python 3 standard library; the OpenCode store is opened read-only.

## Workflow

### 1. Fix the measurement before interpreting it

- **Scope:** for OpenCode, select by `project_id` (worktree sessions have
  directories outside the repo), exclude the active session and descendants
  (`--exclude-session`), and use `--since`/`--until` only for a deliberate
  window. Ask why a session in the report's own store is excluded: the live
  retro session is not a completed historical data point.
- **Semantics:** completed assistant steps only; model time is
  `completed - created`; a tool call is unioned across duplicate storage per
  message, never summed; `time_busy`/`time_idle` and session span are not
  agent effort. These traps are encoded in `scripts/session_retro.py`; do not
  replace them with ad-hoc SQL. For another harness, follow
  [adapter-contract.md](references/adapter-contract.md).
- **Stages:** root-title stages are coarse triage labels. Keep the stage map
  explicit and stable across snapshots; subagents inherit their root's stage.
  Review `unmapped_titles` rather than silently lumping them into a category.
- **Baseline:** if a prior snapshot exists, pass `--compare` and state the
  window and sample size. Do not compare different stage maps or task mixes.

### 2. Read the signals, not just the headline

Read the generated report and snapshot (field definitions and thresholds are
in [metrics-and-signals.md](references/metrics-and-signals.md)):

- **Stage and root concentration:** where do model-hours and tool calls pile
  up? A repeated workflow across roots justifies a thin stage workflow;
  one giant session is an anecdote.
- **Batching:** `tools_per_step` and `single_tool_share_pct` against the
  target ≥ 1.6 / < 50% single-tool. Low batching plus high step count is the
  most direct round-trip lever.
- **Repeated shell commands:** the top repeated commands show a concrete
  candidate for one deterministic helper instead of retyped probes.
- **Questions:** total and mean blocking seconds; long waits are human-clock
  cost and a target for batched decisions with recommended defaults.
- **Compactions:** per 100 steps and sessions affected; treat as context-thrash
  evidence only after checking clustered roots.
- **Skills:** explicit calls are a **floor**, not a census; low counts may be
  discoverability, hidden skills, or skills created after the sessions. Check
  the active harness config before adding anything.
- **Errors and subagents:** top failing tools reveal wrong names/arguments; a
  pile of very short subagents can be focused delegation or spawn overhead.
- **Diff:** use the comparison's metric/stage deltas and new-root list. New
  roots or changed window composition must be named before attributing a
  movement to the harness.

The analyzer's `harness_edits` are **candidates** ordered by simple evidence
rules. They do not know what rules/scripts/skills already exist. Inspect the
workspace before accepting one; an existing rule with low adherence usually
needs a helper, example or gate, not a duplicate paragraph.

### 3. Rank and decide the edit

Select 3–5 candidates to show, then implement the accepted highest-value 1–3
when the user asked to improve/implement/fix the harness. If genuine priority
or ownership is ambiguous, ask once with a recommended default; do not
serialise questions. Follow [harness-edit-playbook.md](references/harness-edit-playbook.md):

- Prefer a deterministic script, test or gate over prose when the fix is
  repeatable; prefer a one-line rule or skill pointer when judgement remains.
- Search `AGENTS.md`, existing skills, scripts, gates and harness config for
  the existing home. One home per fact; no duplicate skill or paragraph.
- Give each accepted edit a **proof metric**, baseline, target and validation
  command. When a project has a tracker (for example beads, GitHub Issues or Jira),
  create/link the finding there rather than leaving an orphan recommendation.
- Keep the edit inside the request's blast radius. Do not sweep unrelated
  dirty files; follow the repository's git/commit policy.

### 4. Implement on the right surface

- **AGENTS.md / instruction rule:** add one concise line near the cost/working
  rules with the baseline and target; link the helper if one exists. Explain
  the reason rather than stacking ALL-CAPS imperatives.
- **Tool or script:** add a deterministic helper under the repo's scripts (or
  skill `scripts/` if generic), with a self-test/spec covering the regression.
  Wire into the aggregate check only when it is a real gate; otherwise point
  to it from AGENTS.md or the owning skill. Run the cheapest gate that proves
  it, escalating to the full aggregate/verify chain when a shared seam or
  generated surface moved.
- **Skill/reference:** update the existing owner (triggers, command map,
  task-start checklist) instead of creating a competing skill; verify the
  active harness advertises it and smoke-test the invocation.
- **Harness config:** change the permission/hook/advertisement setting only
  after confirming the current effective config; record how it was checked.

### 5. Close the loop

1. Run the script's self-test/spec and the relevant repo gates; record exact
   results.
2. Re-run `session_retro.py` after the edit if new session data exists, or
   save the baseline snapshot and state that the target must be checked after
   a comparable future window (for example the next 10 matching roots).
3. Append **Applied edits and validation** to the report (files, commands,
   results, proof metric, next review point). Do not rewrite the baseline.
4. If a skill/adapter changed, re-run `scripts/selftest.py` and add a fixture
   for any new edge case.

## Guardrails

- **Turn/model-wait first.** Tool execution is not the main cost; batching,
  per-turn latency, question blocking and context reload dominate.
- **No fake precision.** Never substitute session span, `time_busy`/`time_idle`
  or summed duplicate tool stores for the defined metrics; never quote an
  improvement without a comparable window and caveat.
- **One home per fact.** Extend existing skills/AGENTS rules/gates instead of
  duplicating them; keep descriptions and rules cheap.
- **Batch only independent calls.** Raising tools/step by hiding dependent or
  state-changing work behind a wrapper is not an efficiency gain.
- **Evidence to action.** Every accepted edit names a proof metric and a
  verification step; every finding has a reproducible command or snapshot.
- **No live telemetry.** This is a periodic, read-only retrospective over
  existing stores or exports.

## References

- [adapter-contract.md](references/adapter-contract.md) — normalized export
  schema, OpenCode store semantics/traps and how to add another harness.
- [metrics-and-signals.md](references/metrics-and-signals.md) — metric
  definitions, rule thresholds, stage interpretation and snapshot diffs.
- [harness-edit-playbook.md](references/harness-edit-playbook.md) — ranking,
  AGENTS.md/script/skill patterns, validation and close-out.
- [report-template.md](references/report-template.md) — report sections and
  snapshot JSON fields.

Scripts: `scripts/session_retro.py` (analyzer/CLI); `scripts/selftest.py`
(assertions + `--write-demo DIR` fixture bundle).

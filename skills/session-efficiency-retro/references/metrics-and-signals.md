# Metrics, signals and how to read them

The analyzer produces a snapshot JSON and a Markdown report. Use the snapshot
for diffs and gates; use the report for people. Every candidate edit carries
the metric that should move so follow-up sessions can falsify the change.

## Core metrics

| Metric | Definition | Why it matters |
|---|---|---|
| Root sessions / subagents / sessions | Root = no parent in scope; subagents = sessions − roots | Shows whether work is parallelised or one long root dominates |
| Completed assistant steps | Number of completed assistant messages in `messages` | Primary unit of model latency; steps cost round-trips |
| Tool calls (union) | Sum of de-duplicated tools per completed step | Activity volume; compare with steps |
| Tools per step | Tool calls / steps | Batching signal. Target in the repo cost rules is ≥ 1.6; lower means adjacent single-call turns |
| Single-tool step % | Steps with exactly 1 tool / steps | The concrete source of round-trip cost; the batching goal is < 50% |
| Model hours | Σ (`completed_ms − created_ms`) / 3.6e6 | Model wait + measured step span; **not** wall clock, human effort or session span |
| User messages | Count of user turns in scope | Effort context; steps per turn varies widely by task |
| Explicit skill calls / skill roots | `skill` tool calls and roots with at least one | Adoption floor only; a skill can inform work without an explicit call |
| Question calls / blocking seconds | `question` tool calls with `ran_ms -> completed_ms` | Human-wait cost; mean and total both matter |
| Compactions | Event count and sessions with compaction; per 100 steps | Context-thrash proxy; context depth is a latency lever |
| Tool errors / rate | Error-flagged tool calls / all calls | Reliability and wrong-tool/schema signals |
| Repeated shell share % | Shell calls whose normalized command (first 200 chars, whitespace collapsed) occurs ≥ 2 times / shell calls | Rediscovery/retyping signal; a target for a wrapper script |
| Subagents < 20 steps | Count of subagent sessions with fewer than 20 completed steps | Small full-session spawns can be overhead if they do not save root context |

**Do not use:** session span, `time_busy`, `time_idle`, `time_suspended`, or
model context tokens as effort without a defined model. Those measure something
else (wall time, overflow counters, context fill). Tool time is measured only
where timed tool rows exist; absent timing is not zero execution time.

## Signals and thresholds used by the rule engine

`session_retro.py` turns measured signals into candidate harness edits. These
are deliberately simple triage rules, not causal laws; verify the local
surface before acting.

| Candidate | Fires when | Evidence to cite | Typical target |
|---|---|---|---|
| `batching` | ≥ 20 steps and (tools/step < 1.6 or single-tool share ≥ 50%) | tools/step, single/multi share, step count | Existing AGENTS.md batching rule; if already present, a helper/command map instead of repeated prose |
| `question-blocking` | ≥ 1 question and (mean wait ≥ 60 s or total wait ≥ 300 s) | calls, timed calls, total/mean/p50 wait, > 60 s count | Batch decisions with recommended defaults in AGENTS.md or stage skill checklist |
| `repeated-shell` | ≥ 10 shell calls and (repeated share ≥ 10% or top command ≥ 5 calls) | shell calls, repeated share, top command x calls x sessions | One deterministic read-only script + pointer; self-test |
| `skill-discoverability` | ≥ 5 roots and (0 explicit calls or skill roots < 30%) | explicit calls, roots, observed skill names | Audit advertised/hidden skills and triggers; no duplicate skill |
| `compaction-churn` | ≥ 1 compaction and (≥ 1 per 100 steps or ≥ 20% sessions compacted) | total, sessions, per-100-steps | Bounded subagents, compact handoff helper, context-check step |
| `tool-errors` | ≥ 20 tool calls and error rate ≥ 1% | error count/rate, top failing tools | Tool-name/argument note, harness validation/retry helper, deterministic test |
| `stage-workflow` | ≥ 4 roots and top stage share ≥ 45% | stage model-h/share, average steps/root, top tools | Thin stage command map over existing scripts/skills; pilot on next root |

Candidates are sorted by score and capped by `--suggestions` (default 5).
Before applying one, check AGENTS.md, skills, scripts and gates for an existing
home. A rule engine does not know that the batching rule already exists; the
right follow-up to an existing rule is usually a deterministic helper, a
sharper proof, or a new hook—not a duplicate paragraph.

## How to interpret stages

A stage is assigned from the root session title (or id) by the stage map;
subagents inherit their root's stage. Use stage totals to find where the
effort concentrates, not to prove that a workflow caused the cost:

- **Concentration:** top stage share and top-3 root share show where a thin
  workflow or command map can pay back. A single giant root is an anecdote;
  repeated roots in the same stage are a workflow signal.
- **Batching inside a stage:** a high-volume stage with low tools/step is a
  better automation target than a small stage with slightly worse batching.
- **Tools mix:** `shell` dominance plus repeated commands often means a
  missing helper or a stale command map. Read dominance plus errors may mean a
  missing tool alias or schema hint.
- **Questions:** blocking runs on the human clock; a handful of long waits can
  exceed tool time. Batching the *decisions* at task start is the usual fix.
- **Skills:** explicit `skill` calls are sparse because many workflows are
  driven by AGENTS.md, prompts and gates. Zero calls is a discoverability
  hypothesis, not proof of zero use. Check the active skill config and when
  the skill was created relative to the sessions.
- **Compactions:** context fill drives latency, but compaction is also a
  recovery mechanism. Inspect compacted roots for repeated exploration or
  oversized context before treating it as waste.
- **Subagents:** a large subagent count with many < 20-step sessions can mean
  good focused delegation or noisy spawns; sample a few to decide.

## Diffing snapshots

Use `--compare previous.json`. The comparison includes:

- deltas for the core metrics (the previous snapshot keeps its precision; the
  report formats numbers for reading);
- stage-level model-hour and share changes;
- new roots since the previous snapshot, with count, steps and model-hours.

Comparison is only a measurement. A harness edit made between snapshots is not
proven to cause a delta until the window is comparable (same task mix/season)
and the edit itself is verified. State the window and sample size beside any
claimed improvement.

## Minimal stage-map example

```json
{
  "by_title": {
    "Product - Console layout refresh": "Product/UI"
  },
  "rules": [
    {"title_prefix": "Comp ", "stage": "Design-code reconciliation"},
    {"title_prefix": "Refactor - ", "stage": "Refactoring"}
  ],
  "default": "Uncategorized"
}
```

Include root titles that change stage mapping over time; never silently relabel
a previous snapshot when comparing. List `unmapped_titles` in the report if a
stage map is partial.

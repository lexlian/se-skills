# Session efficiency retrospective — 2026-12-20

**Generated:** 2026-11-20T00:00:00Z
**Source:** adapter `export`; store `mini-retro/export.json`; project `mini-retro`
**Scope:** 4 roots + 2 subagents = 6 sessions (2026-11-10 → 2026-11-16); 1 excluded session(s); 0 outside the window; stage map: yes.

**Metric semantics.** Completed assistant steps only; model time is completion minus creation; tool calls union inline and part storage per message (adapter responsibility); tool time exists only where timing is present. Session span and `time_busy`/`time_idle` are not agent effort. Explicit skill calls are a floor, not a census.

## Snapshot metrics

| Metric | Value |
|---|---:|
| Root sessions | 4 |
| Subagent sessions | 2 |
| Sessions in scope | 6 |
| Completed assistant steps | 14 |
| Tool calls (union) | 23 |
| Tools / step | 1.64 |
| Single-tool steps % | 35.7 |
| Multi-tool steps % | 64.3 |
| Model hours | 0.11 |
| User messages | 4 |
| Explicit skill calls | 1 |
| Roots using a skill | 1 |
| Question calls | 2 |
| Question blocking seconds | 180.0 |
| Compactions | 2 |
| Tool errors | 1 |
| Tool error rate % | 4.35 |
| Repeated shell calls % | 60.0 |
| Subagents < 20 steps | 2 |

Model time split: root 0.10 h / subagents 0.01 h (9.1% subagent).

## Stage breakdown

| Stage | Roots | Subagents | Steps | Tools | Tools/step | Single-tool % | Model-h | Share | Explicit skills | Question s | Compactions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Feature work | 1 | 1 | 6 | 10 | 1.67 | 33.3 | 0.05 | 46.5% | 0 | 90.0 | 2 |
| Refactoring | 1 | 1 | 4 | 7 | 1.75 | 25.0 | 0.04 | 36.6% | 0 | 90.0 | 0 |
| Documentation | 1 | 0 | 2 | 3 | 1.50 | 50.0 | 0.01 | 8.9% | 1 | 0.0 | 0 |
| Release / infra / tooling | 1 | 0 | 2 | 3 | 1.50 | 50.0 | 0.01 | 7.9% | 0 | 0.0 | 0 |

- **Feature work** top tools: shell x6, read x3, question x1.
- **Refactoring** top tools: read x3, shell x2, grep x1, question x1.
- **Documentation** top tools: skill x1, shell x1, read x1.
- **Release / infra / tooling** top tools: read x2, shell x1.

## Tool use and batching

**Batching:** 1.64 tools/step against target ≥ 1.6; 35.7% single-tool steps, 64.3% multi-tool, 0.0% zero-tool.

| Tools in step | Steps | Share |
|---:|---:|---:|
| 1 | 5 | 35.7% |
| 2 | 9 | 64.3% |

| Tool | Calls | Share | Measured tool time ° | Errors |
|---|---:|---:|---:|---:|
| `shell` | 10 | 43.5% | 0.0 s | 0 |
| `read` | 9 | 39.1% | 0.0 s | 1 |
| `question` | 2 | 8.7% | 180.0 s | 0 |
| `grep` | 1 | 4.3% | 0.0 s | 0 |
| `skill` | 1 | 4.3% | 0.0 s | 0 |

° measured from timed tool rows only; absent timing is not zero execution time.

## Signals

- **Question blocking:** 2 calls, 2 timed, 3.0 min total (180.0 s), mean 90.0 s, p50 90.0 s, 2 over 60 s.
- **Compactions:** 2 across 1 sessions (14.29 per 100 steps).
- **Explicit skill calls:** 1 across 1/4 roots (25.0%): `session-efficiency-retro` x1 (1 roots). Floor, not a census.
- **Tool errors:** 1 in 23 calls (4.35%); leaders: `read` x1.
- **Subagents:** 2 did fewer than 20 completed steps.
- **Shell repetition:** 6 of 10 shell calls (60.0%) repeat an exact command; 5 unique command heads.

| Repeated shell command (first 200 chars) | Calls | Sessions | Roots |
|---|---:|---:|---:|
| `grep -R TODO src` | 6 | 3 | 2 |

**Adapter notes:** incomplete_messages_ignored=1, tool_storage=union per message

## Ranked harness edit candidates

### 1. Replace the dominant repeated shell probe with one script

- **Evidence:** 10 shell calls; 6 (60.0%) repeat a previously issued command; top: 'grep -R TODO src' x6 across 3 sessions.
- **Target:** script under scripts/ (or a skill helper) + one-line pointer in AGENTS.md/skill
- **Candidate edit:** Wrap the dominant read-only probe sequence in a deterministic script that emits its summary in one tool call, with a small self-test. Prefer replacing repeated multi-command probes over wrapping one-off mutating commands.
- **Proof metric:** `repeated_shell_share_pct` baseline 60.0 → target < 30.0% (or fewer shell calls per root)
- **Validation:** Run the script's self-test, use it in the next matching tasks, then re-run the analyzer.
- **Caution:** Only wrap stable read-only probes; never hide state-changing commands behind a vague wrapper.

### 2. Reduce compaction churn and context reloads

- **Evidence:** 2 compactions in 1/6 sessions (16.7%); 14.29 per 100 completed steps.
- **Target:** skill/reference or scripts/ handoff helper
- **Candidate edit:** Inspect the roots with the most compactions. Move broad exploration into bounded subagents, keep root context to decisions/diffs, and add a compact handoff helper or context-check step if compactions cluster in one workflow.
- **Proof metric:** `compactions_per_100_steps` baseline 14.29 → target < 1.0 per 100 steps while preserving outcomes
- **Validation:** Re-run the analyzer and compare compactions per 100 steps and the affected stage's steps/root.
- **Caution:** Compaction can be healthy; treat it as cost only when it clusters in long or reworked sessions.

### 3. Reduce question blocking by batching decisions with a recommendation

- **Evidence:** 2 question calls (2 timed) blocked 3.0 min total; mean 90s, p50 90s; 2 waited over 60s.
- **Target:** AGENTS.md rule or task-start checklist in the relevant stage skill
- **Candidate edit:** Batch decisions into one question call with a recommended default per option before starting. Keep irreversible or judgement-heavy choices open, but ask them together. Add this to AGENTS.md only if absent; otherwise put it in the task-start step of the matching skill/template and reference it.
- **Proof metric:** `question_mean_seconds` baseline 90.0 → target < 60 s mean blocking per call (or fewer timed waits)
- **Validation:** Re-run session_retro.py on future questions; track calls, total blocked seconds and mean wait.
- **Caution:** Fewer calls with the same total wait is not a win; track both mean wait and total time.

### 4. Remove avoidable tool errors

- **Evidence:** 1 tool errors in 23 calls (4.35%); leaders: read x1.
- **Target:** AGENTS.md tool-name/argument note or harness validation/retry helper
- **Candidate edit:** Document canonical tool names and required arguments for the failing tools, or add a small harness check/retry wrapper; encode deterministic argument rules in a test or gate.
- **Proof metric:** `tool_error_rate_pct` baseline 4.35 → target < 1.0%
- **Validation:** Re-run the analyzer and verify the failing invocation shape is handled or documented.

### 5. Extract a thin workflow for the dominant stage (Feature work)

- **Evidence:** Feature work is 0.1 model-h (46.5% of total) across 1 roots; 6 steps/root average; top tools: shell x6, read x3, question x1.
- **Target:** skill/reference command map plus a small script if a repeated probe is involved
- **Candidate edit:** Extract a thin stage workflow over existing scripts/gates (inputs, command map, proof of done) and pilot it on the next matching root. Reuse existing skills before adding a new one; do not add a generic coding skill.
- **Proof metric:** `steps_per_root_in_stage` baseline 6.0 → target Lower on like-for-like tasks in the next matching roots
- **Validation:** Use one frozen matching task or compare comparable roots; track explicit use and steps/root.
- **Caution:** Stage labels come from root titles, so compare like-for-like tasks rather than treating the label as precise accounting.

Before applying: check AGENTS.md, skills, scripts and gates for an existing home; prefer a deterministic script/gate to prose where possible; record the accepted edit and proof metric.

## Top 4 root sessions

| Root session | Stage | Date | Subagents | Steps | Tools/step | Model-h | Single-tool % |
|---|---|---|---:|---:|---:|---:|---:|
| Feature - Todo batch workflow | Feature work | 2026-11-10 | 1 | 6 | 1.67 | 0.05 | 33.3 |
| Refactor - Todo store cleanup | Refactoring | 2026-11-12 | 1 | 4 | 1.75 | 0.04 | 25.0 |
| Docs - Retro notes | Documentation | 2026-11-14 | 0 | 2 | 1.50 | 0.01 | 50.0 |
| Release - Packaging audit | Release / infra / tooling | 2026-11-16 | 0 | 2 | 1.50 | 0.01 | 50.0 |

## Reproduction

```bash
python3 scripts/session_retro.py --adapter export --input export.json \
  --stage-map stage-map.json --out snapshot.json --report report.md
```


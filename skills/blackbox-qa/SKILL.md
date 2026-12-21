---
name: blackbox-qa
description: >
  Run a documentation-driven black-box QA pass against a running application —
  HTTP API, CLI, or web console — producing an isolated harness, a case matrix,
  per-finding one-command reproductions, and a severity-ranked report. Use
  whenever someone asks for black-box, blackbox, doc-only, independent,
  adversarial, acceptance or pre-release QA of a service they did not write;
  when they say "test the API from the docs", "grill the CLI", "QA the web UI
  without reading code", "find contract/doc mismatches", "verify the documented
  behaviour", or "do a smoke/functional/performance pass". Also use when
  converting QA findings into a fix plan, when a test suite is green but the
  documented behaviour is unverified, or when a release needs an independent
  evidence report. Every finding must end with a work-item/ticket ID and a
  re-check record. Do not use for unit-test writing, coverage measurement, or
  Playwright mechanics without a black-box brief.
license: MIT
metadata:
  version: "1.0.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Black-box QA

A black-box pass answers one question: **does the shipped product behave the way
its documentation says it does, when driven only through its public surfaces?**

The value comes from the constraint. If you read the source, you stop testing the
contract and start confirming the implementation — and the report can no longer
be trusted as independent evidence. So the method is built around protecting that
constraint and making it auditable.

## The contract

Before starting, state and record:

- **Surfaces in scope** — API endpoints, CLI verbs, web console screens.
- **Documents that define behaviour** — the ones you will cite.
- **The isolation boundary** — where the app runs, where its state lives.
- **The finding ceiling** — how many findings before you stop and freeze.
- **The closure handle** — a work item/ticket in the repository's tracker (e.g.,
  beads, GitHub Issues, Jira) or a report-local stable `Ticket:` ID when the
  repository has no tracker. A finding is not complete without a work-item/ticket
  ID.

A black-box pass is only as good as the evidence chain: every finding must trace
to a documented sentence and a command anyone can re-run. It is only useful if
it closes: evidence → finding ID → work item/ticket → fix/decision → black-box
re-check.

**Invoke this skill explicitly** (load it with the skill tool) rather than
hand-rolling a QA pass. The skill-local eval assets live under `evals/`
(`evals.json`, `rubric.md`, `fixtures/`, `fixture-baseline.sha256`,
`check_eval.js`); run them when changing the skill or before claiming a process
improvement.

## Record what you read

Open `qa/read-log.md` before the first probe and append one line per file you
open:

```
| file | class | phase | why |
|---|---|---|---|
| docs/cli-reference.md | doc | inventory | CLI command surface |
| src/server.ts | code | finding | ❌ freeze violation |
```

Class is `doc`, `config`, `log`, `code`, or `test`. This is not bookkeeping for
its own sake: it is the only defence against a pass that calls itself black-box
after reading the implementation. If a `code` row appears before the freeze, the
report says grey-box — that is honest, and it is still useful.

## Phase 0 — Contract capture

Enumerate the surface area **from docs only**, before probing anything.

| surface | inventory source | output |
|---|---|---|
| HTTP API | OpenAPI document, API reference, architecture doc | every path × method, auth requirement, documented statuses |
| CLI | `--help` output, command reference, usage guide | every verb, flag, exit code, `--json` shape |
| web UI | screen manifest or route list, design doc, screenshots | every screen, control, state, empty/error case |

Write the inventory to `qa/surface-inventory.md` with a citation per row
(`docs/cli-reference.md §3.1`). A surface with no documented
behaviour is itself a finding — record it as `documentation gap`, not as a bug.

If the docs and the help text disagree, that is finding material. Capture both.

See `references/surface-inventory.md` for the enumeration checklist.

## Phase 1 — Isolated harness

Never run against the project's own state directory, database, or live keys.

- Temp workspace with its own config, data directory, and credentials.
- Ephemeral ports, recorded in one `qa.manifest.json`.
- A deterministic mock upstream for provider/API dependencies.
- Two deliberately broken targets for failover and SSRF-style cases: an
  unreachable address and a link-local address.
- One server start per scenario group, not per probe. Wait on a health endpoint,
  not `sleep`.

`scripts/qa_harness.py` implements init/start/wait/stop/run from a manifest:

```bash
python3 scripts/qa_harness.py init qa.manifest.json      # create workdir, ports, data dirs
python3 scripts/qa_harness.py start qa.manifest.json
python3 scripts/qa_harness.py wait  qa.manifest.json
python3 scripts/qa_harness.py stop  qa.manifest.json
python3 scripts/qa_harness.py run   qa.manifest.json --cases qa/cases.json --out qa/results
```

`run` starts, waits for health, executes the matrix, writes results, and stops.

If the project already ships a probe client (for example
`scripts/test-client.mjs --probes`), **extend it** rather than adding a second
client. One probe surface that survives the session is worth more than a folder
of one-off scripts.

See `references/harness-patterns.md`.

## Phase 2 — The matrix

Cases are data, not commands. A matrix makes coverage legible, makes reruns
cheap, and stops the "one throwaway program per probe" failure mode.

Write `qa/cases.json`:

```json
{
  "base_url": "http://127.0.0.1:18080",
  "default_headers": {"Authorization": "Bearer ${QA_KEY}"},
  "cases": [
    {
      "id": "auth-01",
      "name": "no credential is refused",
      "area": "auth",
      "request": {"method": "GET", "path": "/v1/models"},
      "expect": {"status": 401, "json": {"error.code": "unauthenticated"},
                 "header": {"x-request-id": "*"}}
    }
  ]
}
```

Dimensions to cover, at minimum:

- **auth** — absent, malformed, wrong tenant, revoked, expired.
- **method** — every documented verb per path, plus one undocumented verb.
- **body** — valid, empty, extra field, wrong type, boundary value, oversized.
- **stream** — `stream: true` and `false` where the API supports both.
- **error** — each documented status code reached at least once.
- **entitlement** — allowed, denied, cross-tenant, disabled.
- **lifecycle** — start, reload, restart, shutdown, recovery.
- **web UI** — each screen's happy path, empty state, and one refusal.

Run it:

```bash
python3 scripts/qa_matrix.py qa/cases.json --out qa/results --only auth-*
```

Outputs `results.jsonl` and `results.md` (a pass/fail table), exits non-zero on
failure. `--list` prints the matrix without sending anything, which is how you
review coverage before spending requests.

Aim for ~150–300 named cases for a typical service. If you are writing the
thousandth shell command, the matrix is missing a dimension.

## Phase 3 — Execute and freeze

Execute the matrix, then probe by hand only where the matrix cannot express the
case (timing, concurrency, visual state, multi-step journeys).

Record every finding in `qa/findings.md` before touching source:

```
### F3 — config rollback silently revokes credentials (High)
Documented: `config rollback --to N` "republishes the previous bundle".
Observed:   the rollback drops every key added after N; callers get 401 with no warning.
Repro:      python3 scripts/qa_matrix.py qa/cases.json --only rollback-revoke
Evidence:   qa/results/rollback-revoke.jsonl, qa/evidence/F3-ui.png
Docs:       docs/cli-reference.md §3.6
Work item:  PROJ-123 (or Ticket: QA-003 when no tracker is configured)
Status:     open
```

**Freeze the finding set here.** No product source is read while findings are
still being discovered. If you already read source, say so in the report's
limitations — a mislabelled black-box report is worse than an honest grey-box
one.

After the freeze, open or link **one work item/ticket per finding** in the
project's tracker and put its ID in the finding's `Work item:` or `Ticket:`
line. If the project has no tracker available, assign a stable report-local
`Ticket:` ID and say it is unfiled; never leave a finding with no closure
handle. The work item carries the documented quote, observed behaviour,
one-command repro and evidence path so a later fix does not need the chat.

Then triage. Severity is about blast radius, not about how hard the bug was to
find:

- **High** — silent destruction of state, credentials or money; a documented
  safety property that does not hold; a command that kills the service.
- **Medium** — wrong status/shape, missing enforcement, accounting error,
  recovery that needs a second attempt.
- **Low** — wording, cosmetic, a documented command that is merely awkward.

The highest-yield classes are not validation gaps. They are **silent
destructive defaults, lifecycle/signal handling, and accounting that records a
refusal as a success**. `references/finding-checklist.md` is the distilled list
from real passes — read it before you triage, because it tells you where to
spend the remaining probes.

## Phase 4 — The report

Write `qa/report.md` using the template in `references/report-template.md`.
Eight sections, in this order:

1. Method and isolation (including what you were allowed to read).
2. **Verdict at a glance** — table: area → holds / broken / partial.
3. Functional results, per surface.
4. Findings, severity-ordered, each with a one-command repro.
5. Performance and limits, if in scope.
6. **What held up** — the behaviours you verified as correct.
7. Limitations — what you could not exercise, and why.
8. Remediation status — one row per finding with its Work item/Ticket ID, commit
   or fix, and black-box re-check result.

Section 6 is not politeness. Without it, a later fix round cannot tell which
behaviours were load-bearing, and regressions pass review.

Tag each finding's class (`doc-mismatch`, `destructive-default`, `lifecycle`,
`validation`, `accounting`, `ui-truthfulness`). Across real passes roughly a
quarter of findings are documentation defects — those are cheap to fix and they
are the ones users hit first.

## Phase 5 — Fix plan, in a fresh context

Findings are frozen, so fixes are a separate job:

- `qa/fix-plan.md` — one section per finding, cause hypothesis, fix, test,
  and its Work item/Ticket ID.
- One commit per finding, message citing the finding id and Work item/Ticket ID.
- Re-check **black-box** after each fix: the matrix case must flip, and the
  neighbouring cases must not.
- Record the commit/fix, Work item/Ticket ID and the black-box re-check result
  in the report's §8; close the work item/ticket only when the re-check passes.

Do not fix and test in the same session. Once you start editing, you interpret
every later observation through the code you just changed.

## Red flags

If any of these appear, stop and correct course:

- Shell commands are almost all unique — you are hand-writing a harness.
- The server is restarted per probe, or readiness is a `sleep`.
- The whole gate chain runs more than twice as a substitute for a targeted case.
- A turn exceeds ~100 steps. Split the work; the model is not the bottleneck.
- A finding has no single command that reproduces it.
- A finding has no Work item/Ticket ID or its remediation row lacks the same ID.
- Source files were read before the finding set was frozen.
- The report has no "what held up" section.

## Deliverables — check before you finish

The pass is not done until all six exist:

1. `qa/surface-inventory.md` — every surface, with a citation.
2. `qa/cases.json` (+ runner output) — the matrix, re-runnable in one command.
3. `qa/findings.md` — frozen, severity-ranked, each with documented vs observed,
   a one-command repro and a Work item/Ticket ID.
4. `qa/report.md` — the eight sections, including **what held up** and a
   remediation-status table keyed by finding and Work item/Ticket ID.
5. `qa/read-log.md` — every file opened, classified.
6. `qa/fix-plan.md` — only if fixes were in scope, written in a fresh context.

The skill-local eval assets live under `evals/`: `evals.json`, `rubric.md`,
`fixtures/parceld/`, `fixture-baseline.sha256` and `check_eval.js`. Run
`node skills/blackbox-qa/evals/check_eval.js <run-dir>` after an eval run and
`python3 tools/se_harness.py check` when changing the assets.

If the request did not mention documentation, isolation, or reproducibility,
apply them anyway: they are the method, not the preferences of the person who
asked. A pass that reads the source first is not a black-box pass, whatever the
report calls itself.

## Scope notes

- **API** — start from the OpenAPI document; assert status, body shape, error
  code, headers, and streaming framing.
- **CLI** — start from `--help` and the command reference; assert exit codes,
  stdout/stderr split, `--json` purity, and refusal messages. Exit codes are
  where black-box passes find the most contract breaks.
- **Web UI** — start from the screen manifest or route list; assert what each
  control does to the API, empty/error states, and that displayed values match
  the API. Use a headless browser and keep screenshots as evidence.

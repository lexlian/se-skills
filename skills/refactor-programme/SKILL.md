---
name: refactor-programme
description: Find and execute structural refactors in a real codebase without moving behaviour. Audit the as-built shape, name each duplicated fact with file:line evidence, quantify the cost, write a findings document, settle the decisions with the owner, and deliver the fixes as gated waves. Use when someone asks to find refactoring opportunities, clean up a component or module, reduce duplication, consolidate a seam, make something "the one source of truth", plan or execute a refactor, or says "refactor component X" / "what would you refactor here?". Also use when a feature has just landed and the same fact now has several homes, or when a library is fully tested but no request path calls it. Not for behaviour changes hidden inside a cleanup, ordinary bug fixing with no structural goal, or design-vs-code drift (reconcile the docs first).
license: MIT
metadata:
  version: "1.3.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Refactor programme

**A refactor is a claim that behaviour does not move. The diff is only as good
as the evidence that one fact now has one home.**

This skill exists because the expensive refactors fail in the same places:
a "cleanup" that quietly changes a status code, two agents editing the same
composition root, a duplicated rule that disappears from the shared module
during the move, a performance claim with no measurement, or a tested library
that the request path never calls. None of those show up as a red build until
you look at the shipped path.

The unit of work is a **finding**, not a file. A finding names one fact, every
place that currently owns it, what that costs, the single home it should have,
and the gate that proves the move. A refactor with no gate is a rewrite with a
friendlier name.

| Phase | Read |
|---|---|
| 0. Frame, capture baseline gates, validate evidence | [references/evidence-and-baseline.md](references/evidence-and-baseline.md) |
| 1–2. Read the as-built shape, find the repeated facts, prove the cost | [references/analysis.md](references/analysis.md) |
| 3. Write the findings document | [references/templates.md](references/templates.md) |
| 4–8. Settle the decisions, file the work, execute the waves | [references/execution.md](references/execution.md) |

## Five invariants

1. **Behaviour is the hypothesis; the gate is the proof.** Before touching a
   line, name the test, benchmark, byte comparison or architecture check that
   will fail if behaviour moved. If you cannot name it, stop and define it.
2. **The finding is the unit, not the file.** "Split the big file" is not a
   finding. "The label key is normalized in four places and two disagree" is.
   Files split and rejoin; facts do not.
3. **Fix the drift before you move it.** If two implementations disagree,
   reproduce the disagreement, decide which behaviour is correct, and land the
   fix first — then the consolidation moves already-correct semantics. Moving
   a defect into a shared module makes it harder to see, not easier to fix.
4. **One owner per shared file.** The composition root, a canonical type, or a
   grammar module touched by several findings is sequenced, not merged blind.
   Parallel agents are for file-disjoint work.
5. **Deferred is a decision, not a silent drop.** Every finding ends closed
   with evidence or recorded open with the trigger that reopens it. "We ran out
   of time" is not a status.

## When to use this, and when not

Use it when the code already works and the goal is shape: one fact with one
home, a seam moved to the layer that can own it, a per-request rebuild turned
into a per-snapshot build, a dead-on-the-request-path library either wired or
deleted.

Do **not** use it for:

- **A behaviour change.** That is a feature or a bug. It may be *discovered*
  while refactoring; file it separately and land it first.
- **A design document that does not match the code.** That is a
  reconciliation, not a refactor. If the docs are suspect, reconcile them
  first; this skill assumes the shipped code is the contract.
- **A typo, a rename, or a broken link.** Just fix it.
- **A rewrite.** If the proposed shape changes the wire contract, the status
  codes, or the routing outcome, it is not equivalence-gated. Say so.

The two skills compose: reconcile the docs to the code, then refactor the code
that the reconciliation exposed.

## Phase 0 — Frame the component and the baseline

Before reading, make the frame explicit.

- Name the component and the packages/modules it owns. Read the architecture
  or package graph and the working rules (`AGENTS.md`, `CONTRIBUTING.md`).
  The graph decides where a shared module may live; it is not negotiable to
  make a diff smaller.
- Record the commit you are reading and check the working tree is clean. If it
  is not, separate pre-existing edits from yours; they must not ride into a
  commit.
- Look for another agent or session working in the same tree. `git status`
  changing under you, a file with a fresh mtime you did not edit, or a busy
  `opencode`/editor process is a stop sign: ask the user, or isolate in a
  worktree. Two sessions editing one tree cannot be merged by optimism.
- Find the existing analysis and decision docs. Do not create a second
  tracking system; use the repository's tracker (e.g., beads, GitHub Issues,
  Jira, or equivalent).
- Capture the baseline gates before editing. `scripts/refactor_probe.py
  baseline capture --repo . --out <before.json> --gate build="<cmd>" ...`
  records the commit, dirty paths, exit code and output tails; `baseline
  compare <before.json> <after.json>` proves each pre-existing gate stayed
  green with the same command. See
  [references/evidence-and-baseline.md](references/evidence-and-baseline.md).
  The helper never edits source and exits `1` on a red baseline.

## Phase 1 — Find the repeated facts

Use the code-intelligence index first (`codegraph_status`,
`codegraph_context`, `codegraph_search`, `codegraph_trace`) before a
grep-and-read loop. Then ask the same three questions of every module:

1. **How many truths?** Does one fact — a grammar, a failure class, a header
   name, a denial reason, a key attribute — have more than one place that must
   be edited, or more than one representation that can drift?
2. **Who owns it?** Does the module that decides sit at the edge of the
   package graph, or does a lower layer reach upward, or duplicate a seam
   because it cannot import upward?
3. **How much does a reader hold at once?** Does one class carry I/O, state,
   policy and lifecycle? Does one function interleave transport, accounting
   and telemetry? Does a name mean two things in one scope?

The smell catalogue, the evidence rules, and the measurement protocol are in
[references/analysis.md](references/analysis.md). The highest-value smells
are usually:

- a grammar rendered in many places and parsed in one (or parsed twice, only
  one copy validated);
- one shape hand-projected at every boundary, with a field already dropped in
  one copy;
- a second implementation of a decision (two validators, two extractors, two
  engines, two authorization paths);
- a library that is fully tested and never called on the request path;
- per-request rebuilding of facts that only change when a snapshot installs;
- a value declared once per layer (a key's facts, a request parameter, a
  scope).

**A passing test suite is evidence about the tests, not the product.** Open
the call site. "The function exists" and "the request path runs it" are
different claims.

## Phase 2 — Reproduce and measure before proposing

Two kinds of evidence make a finding land.

**Drift.** When two copies disagree, write a throwaway spec that asserts the
current, disagreeing behaviour, run it, record the output (`"  Mixed CASE "`
saved as `mixed case`, looked up as `mixed-case`: 0 rows returned), then
delete the spec. This separates "a refactor" from "a bug", and it gives the
eventual regression test its shape. Do not leave the scratch spec in the tree.
Before handing the document on, run `scripts/refactor_probe.py evidence check
--repo . --doc <doc>` (and `evidence snapshot` when the cited lines must be
preserved): it resolves every `path:line` / `path:symbol:line` citation outside
fenced code and reports missing files, ambiguous suffixes, malformed ranges and
out-of-range lines. It checks location, not that the cited line still names the
symbol.

**Cost.** When a finding claims performance, measure it with a small script,
not a hunch. State the runtime and the parameters; warm up; average several
rounds; report the unit. A benchmark with no baseline is decoration. Check
whether the cost is on the event loop or offloaded; a parse or hash that blocks
timers is a different finding from one that does not.

If a number cannot be measured cheaply, say "not measured" rather than
inventing one.

**A deletion needs a reproduction too.** Find an input the doomed copy refuses
and the survivor accepts (or the reverse), and run it through both. If you
cannot produce one, you have not proved the two implementations are
equivalent — only that they look similar.

## Phase 3 — Write the findings document

Put the analysis in `docs/` (or the repo's equivalent), never only in chat.
The document is the deliverable the owner approves and the agents execute. It
carries:

- method and evidence legend;
- the shape today (a table of areas, files, line counts, what each carries);
- findings at a glance (priority, effort, risk, goal served);
- one section per finding with **evidence**, **why it costs**, **proposed
  shape**, and **gate**;
- the behavioural drifts found while reading, marked reproduced or by-reading;
- how "behaviour did not move" will be proved;
- sequencing and ownership;
- what this buys;
- deliberately not proposed;
- questions for the owner, later rewritten as recorded decisions;
- an execution log that stays empty until the batch runs.

Use the skeleton and the finding template in
[references/templates.md](references/templates.md). If the repository already
has a refactor or reconciliation document, follow its section order and
vocabulary; the templates here are the default, not a replacement for the
house style. A finding's evidence is `file:symbol:line`, not prose. If a
paragraph is needed to explain why two things are the same, they are not the
same.

Grade honestly. **P1** is the highest return on extensibility, maintainability,
performance or readability; **P4** is a clean-up. Effort `S/M/L` and risk
`Low/Medium` are about this codebase, not about how clever the move feels.

## Phase 4 — Settle the decisions with the owner

A findings document is not a decision record. Some findings contain a real
fork: a cache policy, whether a disabled rule denies a second surface,
whether an unused validator is a supported mode, who owns a shared type. Do
not let a technical default silently become the product answer.

For each question, present:

- **the question as a fork** ("is per-request normalization a deliberate
  property, or may a bounded cache remove it?");
- **two or three options with consequences**, not labels;
- **a recommendation** and what would change it;
- **what the code does today**, so the cost of "keep it" is visible.

Ask coupled questions together; batch independent ones. Record the settled
answers in the document's questions section, titled as decisions with a date,
and keep the original question visible for traceability. A deferred question
names its trigger.

**Gate:** do not file implementation work items until the owner accepts the
decisions or explicitly delegates the choices.

## Phase 5 — File the work in the repository's tracker

Use the repository's existing tracker (e.g., beads, GitHub Issues, Jira, or an
equivalent); do not create a second one. One analysis task, closed when the
document exists. Then split by kind, because a no-behaviour-change programme
must not absorb behaviour:

| Kind | Where it goes | Why |
|---|---|---|
| Structural finding | child work item of the refactor programme | equivalence-gated, revertible alone |
| Behavioural drift | a bug ticket, usually under the component epic | it changes an outcome; give it its own commit and test |
| Decision already made | a closed decision work item | the durable record the work depends on |
| New capability | feature epic, not the refactor programme | it is not an equivalence move |
| Follow-up discovered | a new work item linked `discovered-from` the analysis | it must not get lost in the execution log |

Write acceptance that can fail and name the gate: "a saved filter with a
pinned field and a sort order round-trips through the profile store and
resolves on the next report", not "wire the fields". Add dependencies
(`depends-on`, `discovered-from`) and check for cycles. The full mapping,
tracker-neutral steps, and a beads adapter example are in
[references/execution.md](references/execution.md).

## Phase 6 — Execute in waves

Sequence by dependency and by file ownership, not by finding number.

A wave order that works:

0. **Behaviour first.** Land the reproduced drifts as small fixes with their
   regression tests. The structural moves then carry correct semantics.
1. **One grammar and one projection.** The shared value type and its parser
   go to the lowest package that every consumer already depends on. Move the
   value type down; do not move the deciding logic up.
2. **Correctness consolidation.** The second validator, extractor, join or
   authorization path is deleted or merged; the parity tests now have one
   implementation to compare against. Before deleting, **diff the rule sets**:
   required fields, ordering, scope presence, a size ceiling, the record type,
   an `active` check, fail-closed behaviour when a store is unreachable. Port
   every rule the survivor does not enforce as a bug with a fail-on-old-code
   test, then delete. A "dead" copy can be the only implementation of a
   documented rule; deleting it is then a behaviour change, not a cleanup.
3. **Shared state and taxonomy.** One scope state, one reason table, one
   decision function. These are independent of the grammar wave.
4. **Performance.** Split the expensive step behind a seam, build
   per-snapshot facts once, add the benchmark budget. The cache/threadpool
   policy is the owner's decision, not an implementation detail.
5. **Composition and deletions.** Extract the composition root's inline
   block; delete the dead library, the aliases, the drifted type. Deletions
   go last because they remove names other waves might still use.

Rules that keep the tree mergeable:

- One owner per shared file. The composition root and canonical types are
  never split between agents.
- A subagent gets an exact file list, files it must not touch, the narrow
  validation command, and "do not commit, do not run full gates".
- Do not run a full build or test while agents are editing. Gate once after
  the wave.
- If an agent stalls or oversteps, inspect the diff; keep what is right and
  finish the rest yourself. Never close a work item because an agent said it
  was done.

The wave plan, ownership map, subagent brief, concurrency checklist and
recovery rules are in [references/execution.md](references/execution.md).

## Phase 7 — Prove equivalence

The order is targeted first, full last:

1. The narrow suites for the touched packages.
2. `build` / type check — the package graph and every moved symbol.
3. Full test suite.
4. Lint.
5. The repository's composite gate (boundaries, licences, docs, catalog,
   headers, SBOM, CLI JSON, SDK surface — whatever `verify:all` means here).
6. The benchmark, if a performance finding landed.

Prefer a property to a tolerance. A test that asserts "built once across N
requests" with a counter is stronger than a timing threshold. A source-scan
architecture test ("no key literal outside the grammar module") is stronger
than a review promise. Byte or JSON equality is stronger than "looks the
same".

A single failing run is a hypothesis, not a verdict: re-run the spec in
isolation. If it passes alone and fails in the full suite, name the race
(port, temp dir, timer) and fix the test's resource lifetime; do not call it
green by retrying until it passes by luck.

If lint or the composite gate fails on a file you did not touch and the
failure predates the batch, decide it explicitly. Read the repo's working
rules for the gate policy: where they require a green gate to land, fix the
blocking seam as a separately flagged change (a style-only fix, called out as
unrelated); otherwise report the gate as blocked with the file and rule. A
report is not a substitute where the repo requires the gate. Do not leave a
red gate unmentioned, and do not hide the unrelated fix inside the refactor
diff.

Capture the after state with the same `baseline capture` gate list and compare
it to the before file; paste the actual counts and comparison result into the
findings document and execution log. A gate whose command changed between
captures is not an equivalence proof, and an output hash change is a prompt to
read the delta, not a failure by itself.

## Phase 8 — Log, close, and land

Before reporting:

- Fill the document's execution log: what landed per finding, the numbers,
  what was deliberately left open and why.
- Close each work item with evidence: files, the specific test, the gate
  result. A closed finding that only says "done" is not closed.
- Keep deferred findings open with their trigger.
- Review `git status`; separate pre-existing dirty files from the batch.
- Commit only when the user asks. One focused commit (or one per wave) with
  the document and the code; the message says what fact now has one home.
- Report: findings closed/deferred, gates with numbers, files changed, and
  the exact commands still needed (push, migration, deployment).

A refactor pass is finished when every finding is closed with evidence or
explicitly deferred, and the execution log carries the gate numbers — not when
the diff looks smaller.

## Output artifacts

1. The findings document with evidence, decisions, waves and execution log.
2. Clean baseline capture/compare JSON (before/after) and, when line evidence
   needs preserving, an evidence snapshot; `evidence check` reports citations
   resolve.
3. A clean working tree or a focused commit (only when asked).
4. Work items closed with evidence; deferred ones with triggers.
5. Gate numbers: build, tests, lint, composite, benchmark.
6. A list of what was deliberately not proposed.

## Helper scripts and evals

- `scripts/refactor_probe.py` — `baseline capture|compare` and
  `evidence check|snapshot`; self-tested by `scripts/selftest.py`.
- [references/evidence-and-baseline.md](references/evidence-and-baseline.md) —
  commands, output shape, evidence legend and recording template.
- Skill-local evals and rubric: `evals/evals.json`, `evals/rubric.md`, and the
  `evals/fixtures/tiny-lib/` fixture with checksums in
  `evals/fixture-baseline.sha256`.
- Validate this repository with `python3 tools/se_harness.py check`.

---
name: design-code-reconcile
description: Reconcile a written design or component spec against the shipped codebase, turn every real mismatch into a recorded decision, and deliver the fixes as a tracked epic worked in parallel. Also writes a one-page pre-code design brief (problem, observable contract, alternatives, seam owner, acceptance proofs, tracker handoff) before implementing a new component or feature. Use whenever someone asks to audit a design doc against the code, asks "is this actually implemented?", wants design/code drift analyzed, wants a component spec reconciled or refreshed, wants a tracked epic plus child work items derived from a design, wants a design brief or design decision grilled and recorded before implementation, or wants a design doc written before coding. Also use when a plan claims a capability (roles, caching, multi-tenancy, quotas, exports) that the code only partly wires, or when docs and code must be brought back into agreement after a parallel build.
license: MIT
metadata:
  version: "1.2.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Design ⇄ code reconciliation

**The docs are the roadmap; the code is the product.** A design document is a
set of claims, and a closed issue is a claim too — not a fact. The job is not
to edit prose until it sounds right. It is to prove each claim against the
shipped call site, settle what the product should actually do, and then make
the code and the docs agree.

The loop below exists because the expensive failures are always the same:
a green test suite that proves a library works while the request path never
calls it; a config option that parses but changes nothing; a flag that is
declared but never consulted; a loop that silently drops every record after
the first. None of those show up as a red build. They show up only when you
walk the claim to the composition root.

Read the phase reference before starting that phase; each one carries the
concrete templates and traps.

There are two entry points into the same loop:

- **Post-build reconciliation (default):** there is shipped code and a design
  doc; start at Phase 0, then audit in Phase 1.
- **Pre-code design (new component or feature):** there is no shipped path to
  audit yet; start at Phase 0, write the one-page design brief (the pre-code
  phase below), settle decisions through Phases 2–3, and hand off via Phase 4.
  Once code lands, run Phases 5–7 against the brief's acceptance proofs.

| Phase | Reference |
|---|---|
| Before code: one-page design brief | [references/design-brief.md](references/design-brief.md) |
| 1. Audit claims against code | [references/audit.md](references/audit.md) |
| 2–3. Prior art and decision grilling | [references/decisions.md](references/decisions.md) |
| 4. Tracker handoff: tracked epic and children | [references/tracking.md](references/tracking.md) |
| 5–6. Parallel delivery and verification | [references/parallel.md](references/parallel.md) |

## The three invariants

1. **No implementation before the decision record exists.** If you cannot
   write the decision, its rationale, its prior art, and its consequences in
   one page, you are not ready to code. Writing code first turns an open
   product question into an accidental answer.
2. **No work item without an observable acceptance criterion.** "Wire the
   export path" is not acceptance; "a saved filter returns only matching
   rows, an unknown filter key is refused with `invalid_filter`, and a deleted
   filter is not reapplied on the next run" is. The test should fail on the
   pre-fix code — if it passes both before and after, it is a characterization
   test, not a regression test.
3. **No closeout until the shipped call site is checked.** A merged module,
   an exported function, and a passing unit test are three claims. The
   feature ships only when the composition root calls it end to end.

## Phase 0 — Frame the component and the authority

Before reading code, decide which document wins.

- Name the component and its parent design. Locate the component spec, the
  decision record (or create one), the roadmap, and any audit findings that
  already describe drift.
- Establish precedence explicitly: a later decision record beats an earlier
  component draft; shipped types beat prose examples; the roadmap beats a
  README. Write that sentence down; it prevents circular edits later.
- Read the architecture/package graph and the working rules (`AGENTS.md`,
  `CONTRIBUTING.md`). The package graph decides where code may live, and it
  is not negotiable to make a diff smaller.
- Check the issue tracker's current state through the repository's tracker
  (e.g., beads, GitHub Issues, Jira, or equivalent). Do not create a second
  tracking system.

Stop and ask the user if two documents contradict each other and neither is
obviously newer. Do not pick silently.

## Before code — write the one-page design brief

Use this phase when a new component, capability or significant seam change is
being designed before implementation. If this is a post-build audit of shipped
code, skip to Phase 1. The full template and quality bar are in
[references/design-brief.md](references/design-brief.md).

Write one page covering:

1. **Problem and outcome** — the concrete failure/gap and the observable
   outcome the change creates.
2. **Observable contract** — behaviour/API/CLI/config/screen, invariants and
   error paths, non-goals, and the failure posture for anything unwired
   (startup refusal, `501`/diagnostic, fail closed — never fake success).
3. **Alternatives and decision** — at least one rejected option with its cost,
   prior art adopt/reject notes, and open questions with recommendations.
4. **Seam ownership** — one owner per shared contract/file, producer →
   seam → consumer, and a single composition-root owner.
5. **Acceptance proofs** — criteria that fail before the change, each with a
   test layer, location and command; plus the existing gates that must stay
   green.
6. **Rollout, compatibility and deferral** — order, interim visible behavior,
   deferred items with revisit triggers.
7. **Tracker handoff** — intended tracked epic and child work items,
   dependency edges and the parallel ownership map. Task state stays in the
   tracker, not the brief.

Run Phases 2–3 for product forks before the gate. **Gate:** the user accepts
the brief (or delegates the choices); only then create implementation work
items (Phase 4) or write code. During Phases 5–6 verify the observable contract
and acceptance proofs; if implementation changes the contract, update the
brief and decision record deliberately rather than letting them drift.

## Phase 1 — Audit every claim against the shipped path

Build a **mismatch matrix**, not a vibe report. For each claimed behaviour:
the claim, the expected shape, the actual code path, and `file:line`
evidence. Use the code-intelligence index first (`codegraph_context`,
`codegraph_search`, `codegraph_trace`) before grep-and-read loops.

Walk each claim through four checkpoints, in this order:

1. **Type/contract** — does the canonical type even carry the field?
2. **Producer** — does anything populate it (not just accept it as an
   option)?
3. **Call site** — does the composition root pass the producer's output to
   the consumer?
4. **Decision/observable** — does a request actually change behaviour, and
   is that visible in the response, ledger, audit, or metric?

Classify each row: `implemented`, `implemented differently`, `inert`
(plumbed but never read), `missing`, or `contradicts`. Only the last four
become work. The full taxonomy and the trap list are in
[references/audit.md](references/audit.md).

**A passing suite is evidence about the tests, not about the product.**
Before declaring something done, open the call site. This is the single
highest-value habit in this skill.

## Phase 2 — Research prior art before choosing

For each mismatch that needs a product or architecture decision, search for
how mature systems solve it. Search per decision, not per component:

- the mechanism ("atomic snapshot swap", "external role mapping",
  "incremental sync pagination filters", "offline revocation denylist");
- the product class ("declarative permission sets", "versioned configuration
  bundles", "sidecar configuration reload", "credential rotation");
- the standard ("RFC 7643", "JSON Schema validation", "OpenAPI 3.1").

Record what you adopt **and what you reject**. A decision with no rejected
alternative is usually a preference, not a decision. Prefer primary sources
(standards, vendor docs) over blog summaries.

If web access is unavailable, say so and use local research (the repo's
existing docs, dependencies, and code) — never fabricate a citation.

## Phase 3 — Grill the decisions with the user

This is the phase people skip, and it is why designs drift. Do not assume
requirements, and do not let a technical default quietly become a product
choice.

For each decision, present:

- **The question**, stated as a real fork ("Does authority come from the
  asserted role, or only through an external mapping?").
- **Two or three options** with consequences, not just labels.
- **A recommendation** and what would change it.
- **What the code does today**, so the user sees the cost of "keep it".

Ask decisions one at a time when they interact; batch only independent ones.
Record each settled decision immediately in the decision file — question,
decision, rationale, prior art, consequences, revisit condition. A deferred
decision is still a decision: name the trigger that reopens it.

Full interview script and the decision-record template are in
[references/decisions.md](references/decisions.md).

**Gate:** do not create implementation work items until the user has accepted
the decision set or explicitly delegated the choices to you.

## Phase 4 — Turn the decisions into tracked work

Create one parent tracked epic for the component outcome, then child work
items in the repository's tracker (e.g., beads, GitHub Issues, Jira, or
equivalent). Map the same tree in any tracker — epic, decision items, bugs,
features, chores, deferred items:

- **Decision items** first (the settled choices). They are the contract the
  rest depends on and stay closed as documentation.
- **Bug items** for behaviour the code claims but does not deliver.
- **Feature items** for new capability.
- **Chore items** for docs, integration coverage, and closeout.
- **Deferred items** for out-of-scope work, with a revisit condition; these
  stay open/deferred rather than being silently dropped.

Every child gets an acceptance criterion a reviewer can observe, a priority,
and dependencies (`depends-on`, `discovered-from`). Check for cycles before
implementation. The work-item tree, acceptance-writing rules, and a tracker
adapter example are in [references/tracking.md](references/tracking.md).

**Gate:** the tracked epic and its children must exist before parallel work.
Parallel agents without stable identifiers produce untraceable diffs.

## Phase 5 — Implement contracts first, then fan out

The order is not cosmetic; it is what keeps parallel work mergeable.

1. **Shared contracts alone.** Canonical types, enum/union changes, sealed
   interfaces, the shared format. Every branch touches these, so one owner
   and one sitting.
2. **Non-overlapping package work in parallel.** Assign each subagent an
   explicit file-ownership map: files it owns, files it must not touch,
   read-first modules, the exact API it must export, and the validation
   command. Background mode so you can keep working.
3. **Composition root by exactly one owner — you.** Wiring is where features
   die. Do not let two agents edit the same assembly function.
4. **Integration and docs last.** They depend on the APIs the agents report.

Rules that prevent the usual mess:

- No concurrent `build`/`test` while agents edit; run gates once after.
- Give each agent a reporting contract: files changed, exported API, tests,
  unfinished items, and anything the composition root must wire.
- A failed or limit-hit subagent is not a blocker: inspect the diff, keep
  what is right, finish the rest yourself. Never assume it completed.
- Until a feature is wired end to end, expose an explicit `501`/diagnostic or
  refuse startup. A fake success is worse than a visible gap.

The ownership map, subagent brief, and recovery checklist are in
[references/parallel.md](references/parallel.md).

## Phase 6 — Verify the seam, not just the units

Run the repository's real gates, in this order:

1. `build` — types and package boundaries.
2. `test` — the full suite, not the touched packages.
3. The repo's composite gate (boundary, licences, docs, catalog, headers,
   SBOM — whatever `verify:all` or its equivalent is).
4. **Regression coverage that fails on the old code.** Add integration tests
   under the repo's integration suite when the path is slow or real
   (model loading, server startup, network calls, a database). For decisions
   with no server, a real composition of shipped components still beats a
   mocked decision.

Then re-walk the mismatch matrix. Every row must now be `implemented` or
explicitly deferred with a work item. Rows that are "implemented in a library"
but not called are still open.

## Phase 7 — Update the docs, commit, close the work items

Docs are updated **last**, because before the code lands they are aspiration.

- Update the component contract to the shipped shapes (names, required vs
  optional, error codes, lifecycle). Remove claims that are no longer true
  instead of softening them.
- Update the decision record with the shipped shape and any implementation
  adjustment, including deferred decisions and revisit conditions.
- Reconcile the phase/ordering docs if the implementation moved a boundary.
- Commit only what the work produced; leave unrelated dirty files (a
  pre-existing `AGENTS.md` edit, for example) out unless asked. Commit or
  push only when the user asks.
- Close each work item with **evidence**, not a checkbox: what changed, which
  gate passed, which test proves it. Leave deferred work items deferred.
- Report: decisions made, files changed, validation numbers, work items
  closed, what remains open, and suggested next commands.

## When not to use this

- A typo, a broken link, or a renamed field with no behavioural claim: just
  fix it. Do not spin up an epic.
- A greenfield design with no shipped code: run Phase 0, write the one-page
  design brief, then Phases 2–4 (prior art, grilling, tracked work plan).
  There is nothing to audit against until code lands; return for Phases 5–7
  after implementation.
- A pure refactor with no design document: the tests and the type checker are
  the contract; this loop would add ceremony without evidence.

## Scale the process

- **Small drift** (a wrong field name, a stale diagram): audit + edit +
  one commit. Skip the epic.
- **Medium** (one component, several inert features): full loop; one or two
  subagents.
- **Large** (a component with cross-cutting contracts): full loop, contracts
  first, three or four non-overlapping agents, and a written ownership map
  before anyone starts.

## Output artifacts

A completed pass leaves these behind:

1. A pre-code design brief (for new components/features; see
   [references/design-brief.md](references/design-brief.md)) or a mismatch
   matrix with `file:line` evidence (for post-build reconciliation).
2. A decision record with rationale, prior art, and consequences.
3. A tracked epic with dependency-wired children and observable acceptance.
4. A diff whose composition root actually calls the new code.
5. A validation log (build, tests, composite gate, integration).
6. Updated design docs and closed work items with evidence.

If any artifact is missing, the reconciliation is not finished.

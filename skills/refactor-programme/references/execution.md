# Phases 4–8 — Decisions, filing, waves, gates, closeout

## From findings to tracked work

Use the repository's existing tracker (e.g., beads, GitHub Issues, Jira, or an
equivalent); do not create a second one. Do this only after the owner accepts
the decisions.

1. **Analysis task.** Create one work item carrying the findings document. It
   becomes the `discovered-from` parent for everything else and is closed when
   the document exists and every finding/drift has a child.
2. **Structural children.** For each structural finding, create a child work
   item under the refactor programme work item. Its body names the fact, its
   homes, its cost and the proposed shape; its acceptance is the gate from the
   finding; its dependencies link the analysis (`discovered-from`) and any
   prerequisite or decision (`depends-on`).
3. **Behavioural drift.** File the disagreement as its own bug ticket, usually
   under the component epic, linked `discovered-from` the analysis. Its body
   carries the reproduced output; its acceptance states that both surfaces
   agree or that the denial is tested.
4. **Settled decisions.** Record a consequential choice as a decision work
   item closed with a link to `<doc> §9 decision N`, so the rationale is
   durable.
5. **Check before implementation.** Link dependencies, then check for cycles,
   orphans, and duplicates.

Why the split matters: a refactor programme is defined by **no behaviour
change**. If a bug rides in, the programme can no longer be reverted as a
unit, and the equivalence gate no longer means anything. Put the bug first,
then refactor the corrected code.

Before implementation starts, check:

1. **No cycles.** Every behavioural child reaches a prerequisite/decision.
2. **No orphan.** Every finding in §4 maps to a child or an explicit deferral.
3. **No duplicate.** Two findings that share a home are one work item with two
   acceptance lines, unless they can land independently.

### Adapter example: beads (`bd`)

Only if the repository uses beads. The steps above and the checks below are
unchanged in another tracker; replace the commands with that tracker's
equivalents.

```bash
# the analysis record
bd create "<area> refactor analysis: F1–Fn and the recorded decisions" \
  -t task -p 1 --description "<scope + doc path>" \
  --acceptance "The analysis doc is linked and every finding/drift has a child." --silent
bd update <analysis> --claim
# ... write the doc ...
bd close <analysis> --reason "Analysis complete: <doc path>; findings filed as ..."

# structural children, under the refactor programme
bd create "<area> F1: <one fact, one home>" -t task -p 1 \
  --parent <refactor-programme> \
  --deps discovered-from:<analysis>,depends-on:<prereq> \
  --description "<fact, homes, cost, proposed shape>" \
  --acceptance "<gate>" --silent

# behavioural drift: a bug, not a refactor child
bd create "bug: <the disagreement>" -t bug -p 1 \
  --parent <component-epic> --deps discovered-from:<analysis> \
  --description "Reproduced: <output>." \
  --acceptance "<both surfaces agree / the denial is tested>." --silent

# a settled but consequential choice stays as a closed decision
bd create "Decision: <label>" -t decision -p 1 --description "<q/decision/why>" --silent
bd close <decision> --reason "Recorded in <doc> §9 decision N."
```

## Wave sequencing

Plan by dependency and file ownership, not by finding number.

| Wave | Content | Why here |
|---|---|---|
| 0 | Reproduced drifts, regression tests | Correct semantics before the move |
| 1 | Shared value type + grammar/parser + projection | Everything else consumes it |
| 2 | Second validator/extractor/join/authorizer | Diff its rules, port missing ones as a bug, then consolidate; parity test |
| 3 | Shared scope state / reason table / decision function | Independent of wave 1 |
| 4 | Per-snapshot indexes, cache seam, benchmark | Needs the snapshot shape from wave 1/2 |
| 5 | Composition extraction, dead library, aliases | Deletions last; no other wave uses the names |

A performance finding whose policy is an owner decision (cache vs recompute per
request vs worker pool) splits into a decision work item and an implementation
work item. Do not let the implementer choose the security trade silently.

## Deleting a second implementation

A dead-looking copy is not automatically safe to delete. Before the deletion
work item:

1. **List its rules.** What input does it reject that the survivor accepts?
   Required fields, expiry, empty scopes, a size ceiling, the record type,
   an `active` flag, a synthetic id, fail-closed on a store error.
2. **Test the survivor against each rule.** Use a real record that violates
   it. Do not infer the rule from the library's reputation ("the JSON parser
   rejects duplicate keys" is false unless the parser is configured to).
3. **Port the missing rules first**, as a bug with a regression that fails on
   the pre-fix code. Only then delete the second copy.
4. **If the dead copy is the only implementation of a documented rule, it is
   not dead.** Either wire it (a supported mode) or make the survivor enforce
   the rule; deleting it without either is a behaviour change.

The same discipline applies to a dead config knob: before deleting it, prove
no other consumer reads it; before wiring it, prove the consumer that ignores
it is the bug.

## The ownership map

Write this before spawning. Every file has exactly one owner.

```markdown
| Area | Owner | May edit | Must not touch |
|---|---|---|---|
| grammar/value type | me | src/format.mjs, tests/format.test.mjs | — |
| report projection | agent A | src/report/{render,rows}.mjs, tests/report/* | src/format.mjs, src/config.mjs |
| config taxonomy | agent B | src/config.mjs, tests/config/* | src/report, src/compose.mjs |
| composition | me | src/compose.mjs | — |
| docs/log | me | docs/refactor/* | code |
```

Shared hotspots are sequential: the composition root, the canonical type,
the grammar module. If two agents must touch one, stop and sequence them.

## Subagent brief

```text
Repo: <repo root>
Task: <work item id + one outcome>
Read first: <3–6 contract files>
You own: <exact file list, including tests>
Do NOT touch: <other packages, composition root, docs, other work items>
Deliverable: <exported API + behaviour + test names>
Validate with: <narrow test command>
Do not run the full build/test while other agents edit; do not commit.
Report: files changed, exported symbols, tests, unfinished items, and what
        the composition root must wire.
```

Keep two to four agents. More agents mean more merge surface and more
untraced edits, not more throughput. Background mode lets the owner work on
the composition root or the doc while they run.

## The concurrency hazard

It is common for another session, editor, or agent to be editing the same
working tree. Detect it before fan-out:

- `git status` changes under you, or a file you did not edit has a fresh
  mtime;
- a package manager or test process is running;
- a second agent/editor process is attached to the repo.

If you detect it, **stop and ask the user**, or isolate your work in a git
worktree. Do not revert the other session's files and do not assume it has
finished. If a commit from the other session sweeps one of your edits, that is
a coordination fact to record, not a reason to rewrite history.

## While agents run

- Work on non-overlapping files: the composition root, the doc, the
  integration test.
- Do not run a full build/test; agents rewrite files under it.
- Read the diff as it appears, not only the final report. A claimed file list
  is not proof; `git diff --stat` is.
- If an agent stalls, times out, or oversteps: keep what is correct, finish
  the rest yourself, and never close a work item because the agent said
  "done".

## Gate discipline

The narrow gate runs during the wave; the full gate runs once at the end.

```bash
pnpm exec tsc -b <touched packages>          # or the repo's type check
pnpm vitest run <touched packages>/tests     # or the test runner
# after the last agent:
pnpm run build
pnpm test                                    # full, not touched-only
pnpm run lint
pnpm run verify:all                          # composite gate, if it exists
pnpm run bench:<component>                   # if a performance finding landed
```

Why full tests and not only the touched packages: a cross-package move
changes an import edge, and the consumer's package may not be in your narrow
command. The full suite is the cheapest way to catch the edge you missed.

### Choose the strongest available proof

- **Property over tolerance.** A handshake ("the producer does not emit the
  next unit until the consumer acknowledges") beats a timing threshold. A
  counter ("one build per install across N requests") beats a mean latency.
- **Architecture test over review.** A source scan that forbids a literal or
  a symbol outside its module catches the next author, not just this one.
- **Byte or JSON equality over "looks the same".** Sort keys, compare output.
- **Fail-on-old-code.** A regression test that passes before and after is a
  characterization test; name the new observable (reason code, field,
  refusal) to make it fail on the old path.

### Flakes and races

A single failing run is a hypothesis. Re-run the spec in isolation. If it
passes alone and fails in the full suite, the test owns a resource whose
lifetime is wrong (port, temp dir, timer, server). Fix the lifetime; do not
call it green because a retry passed. Record the flake in the execution log
if it cannot be fixed in the batch.

A gate failure in a file you did not touch is a decision, not noise. Read
the repo's working rules. If they require a green gate to land, fix the seam
that blocks it as a separately flagged change (style-only, called out as
unrelated) and keep it out of the refactor's behavioural diff. If a report is
acceptable, name the file and the rule. A blocked report is not a green gate;
never report "all green" while one gate is red, and never bury an unrelated
fix inside the refactor diff.

## Closeout

1. **Review the diff.** `git status`; separate pre-existing dirty files from
   the batch. A file you did not intend to change is a finding, not noise.
2. **Fill the document's execution log** with the numbers and the deferred
   items.
3. **Close work items with evidence**: what changed, the specific test, the
   gate. Leave deferred work items open with a trigger.
4. **Commit only when the user asks.** One focused commit is fine for a
   cohesive batch; split by wave if the waves are independently revertible.
   The message states the one-fact-one-home outcome, not the file list.
5. **Report** findings closed/deferred, gate numbers, files, and the exact
   commands still needed (push, migration, deployment).

A refactor programme is finished when every finding is closed with evidence
or explicitly deferred, and the execution log carries the gate numbers — not
when the diff looks smaller.

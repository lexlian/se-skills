# Phase 4 — Turning decisions into tracked work

The repository's tracker owns execution state. Use whatever it already uses
(e.g., beads, GitHub Issues, Jira, or an equivalent) and do not create a
second tracking system. Map the tree below onto its work-item types.

## Shape of the tree

```
<epic>  <area>: <outcome>
├── <epic>.1  D-<decision>        decision   (the contract)
├── <epic>.2  D-<decision>        decision
├── <epic>.3  <bug>               bug        depends-on .1, .2
├── <epic>.4  <feature>           feature    depends-on .1
├── <epic>.5  D-<deferred>        decision, deferred
├── <epic>.6  Regression suite    chore      depends-on .3, .4
└── <epic>.7  Align <area> docs   chore      depends-on all
```

Ordering rules:

- Decisions first; implementation depends on them.
- Bugs that share a seam depend on the same decision.
- The integration/regression chore depends on every behavioural child.
- The docs chore depends on everything; it closes last.
- A deferred decision is a work item with `deferred` status, a reason, and a
  revisit trigger. It is not deleted.

## Write acceptance that can fail

Bad: "Wire the export path."
Good:

- A saved filter returns only rows matching every active clause.
- An unknown filter key is refused with `invalid_filter`.
- A deleted filter is not reapplied on the next report run.
- An export that exceeds the configured row limit is refused with
  `export_too_large` instead of silently truncating.

Bad: "Add role mappings."
Good:

- A rule mapped to a tag authorizes a matching item.
- An unmapped tag is denied.
- A rule scoped to a sibling collection does not cover it.
- The two rule engines agree on `{allowed, reason}`.

The test behind each line should fail on the pre-fix code. If it passes both
ways, rewrite the test or drop the criterion.

## Check before implementation starts

1. **No cycles.** Every behavioural child reaches a decision item.
2. **No orphan.** Every mismatch-matrix row maps to a work item or an
   explicit out-of-scope decision.
3. **No duplicate.** Two findings that share a home are one work item with
   two acceptance lines, unless they can land independently.

## Work-item body that survives a handoff

Include the *why*, not only the title:

```markdown
Question: the doc says X; the code does Y; the consequence is Z.
Decision: …
Rationale: …
Prior art: …
Consequences: files/tables/APIs that move.
Acceptance: observable outcomes.
Recorded in docs/design/<area>-decisions.md §N.
```

A future agent picks this up without the conversation. That is the point of
durable tracking.

## Close with evidence

A close reason names what changed and what proves it:

> `filter precedence: single resolver in src/report/filters.mjs; report and
> saved-filter paths call it; tests/report/filters.test.mjs (12) + full suite
> 418 green`

"Done" is not evidence. Neither is "tests pass" without naming the test.

## Adapter example: beads (`bd`)

Only if the repository uses beads. The tree and rules above are unchanged in
another tracker; replace the commands with that tracker's equivalents.

```bash
bd create "<area>: <outcome>" -t epic -p 1 --description "<scope>" --json
bd create "D-<label> — <decision>" -t task -p 0 \
  --description "<question, decision, rationale, prior art, consequences>" \
  --acceptance "<observable criterion>" --json
bd dep add <child> <parent>                 # or --deps discovered-from:<id>
bd children <epic> --json
bd ready --json
bd update <id> --claim --json
bd close <id> --reason "<evidence: files + gate + test>" --json
bd defer <id> --reason "<trigger>"
```

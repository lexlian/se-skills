# Verification design: choose the cheapest proof that can fail

The question is never "what is the largest suite I can run?" It is "what is the
smallest observation that would contradict this change if it were wrong?" Start
there, then add only checks whose failure would indicate a real risk from this
diff.

## 1. Find the observable seam

Write the claim as an input → observable output/effect at a public or
module-level seam:

- "A title longer than `titleMax` becomes its first N characters plus `...`."
- "A tag with spaces and punctuation normalizes to lowercase hyphen-separated
  words."
- "The config exports `archiveAfterDays: 30` and the contract doc lists it."
- "The CLI exits 2 with a usage message on an unknown flag."

Prefer the seam a caller actually uses. A test of a private helper that does
not prove the caller passes the new option is weaker than one call through the
entry point. If the entry point is a CLI/HTTP surface and the project treats it
as integration, use that layer; otherwise a module/unit test is the cheapest
proof.

## 2. Pick the proof layer

| Change type | Cheapest proof | Extra proof only if the diff crosses a seam |
|---|---|---|
| Pure function/rule | Unit test for boundary + old behaviour | Typecheck/lint |
| Parser/serializer/adapter | Table-driven unit cases: valid, invalid, edge | Contract/integration if wire format/files moved |
| Bug fix | One-command reproduction + regression test red before / green after | Targeted suite if touched module is shared |
| Config key/default | Test importing/reading config and asserting default; contract/doc test | Contract + docs + aggregate when config is a shipped contract |
| CLI flag/exit code | Spawn CLI test with flag and assert stdout/stderr/exit | Docs/surface check when command/help/docs changed |
| Schema/event/manifest | Focused contract/schema test; regenerate artifacts | Generated-surface check + aggregate |
| Refactor | Existing or added characterization test passes before and after | Package/aggregate gate when module boundary moved |
| Docs-only | Doc/claim check (links, snippets, surfaces, shipped state, generated files — see [docs-change-checklist.md](docs-change-checklist.md)) | No unit test unless code sample or contract moved |
| UI/flow | Existing component/e2e check for the touched flow | E2E only when flow or repo rule requires it |
| Shared seam/cross-package | Targeted tests + contract/doc checks | Repo's full aggregate, or explicit `not verified` |

Rules that prevent fake proofs:

- Assert the observable result, not merely that a mock was called.
- Use a concrete failing input that distinguishes old and new behaviour.
- Do not mock away the seam under test.
- Keep tests deterministic: fixed inputs, no wall-clock/network unless the
  test is explicitly an integration test with a controlled service.
- Check the boundary and one ordinary case; exhaustive matrices belong to a
  campaign, not a single change.
- When a bug is reported with a sample input, encode that exact sample first.

## 3. Prove red first (and what counts)

For a behaviour change, the new test should fail against the pre-change code for
the expected reason. If the implementation is already written, temporarily
exercise the test against the original code/version/stash or reason from a
shown run — never claim red-first without evidence if you did not observe it.
Record the command and the observable failure in `proof.before`.

For a **bug fix**:

1. Write a one-command reproduction: preferably a tiny script or inline command
   that imports/calls the affected seam, checks the expected behaviour, and
   exits non-zero on the bug with a clear message. Save it if the user asked for
   a re-runnable repro.
2. Run it on the unfixed tree and capture the failure.
3. Convert it into a regression test and run the test before the fix.
4. Apply the minimal fix; rerun both repro and regression test plus the targeted
   static checks.
5. Include the issue/work-item ID from the repository's tracker in the verdict
   record and close that item only when the status is `verified`.

A test that passes on the buggy tree is a characterization test, not a
regression proof. A test that fails only because of a syntax/import error does
not prove the bug either — make sure the assertion fails for the bug's reason.

For a **refactor**, the gate is different: the characterization test or contract
comparison must pass both before and after the move. If it fails before, you have
found existing broken behaviour; stop and record/report it instead of hiding the
change inside the refactor.

For **docs**, the proof is the repo's doc/link/example check plus the claim
checklist: a sentence declaring a capability shipped must be anchored to wired
code (and its old stale sentence must be gone), a surface change must pass the
doc-surface gate, links must resolve, and generated files must be regenerated
rather than hand-edited. A green links check does not prove a shipped-state
claim. See [docs-change-checklist.md](docs-change-checklist.md). If a README
code block is executable, run or compile the snippet; otherwise a doc check is
the evidence and `proof.kind` is `doc-check`.

## 4. Escalate by blast radius

Cost ladder, cheapest first:

1. **Focused proof** at the changed seam (unit/repro/regression/doc check).
2. **Touched-scope static checks** (typecheck/lint/format/syntax) only when
   executable source or scripts changed.
3. **Package/contract checks** when a config key, public API, schema, manifest,
   generated client, CLI flag or doc surface moved.
4. **Full aggregate** (`verify:all`, `make check`, CI chain) only when a shared
   seam, contract, cross-package boundary, release/package artifact or repo rule
   moved. Skipping it for a local internal edit is intended, not lazy.
5. **Integration/e2e** when the repository's own rules require it for the
   touched flow; if the environment lacks a required service/token, report
   `not verified`, name the blocked check, residual risk and next step.

The repository profile is the source of truth for which paths/flags select each
layer. Do not encode a second copy of that rule in prose or bypass it with
`--full` when the profile did not select the aggregate.

## 5. When a required check cannot run

Status is `not verified`, not `verified with caveats`. Put the failed or unrun
required check under `Not verified`, name the concrete blocker (missing token,
unavailable service, missing tool, failing test), record the checks that did
pass under `Checks`, and write a `Next step` that can be executed when the
blocker is removed. Residual risk states what could be wrong in the meantime.

Do not replace a missing runtime check with an unrelated passing test or edit a
gate to skip the blocker. If a gate's own expectation is stale, fix the gate in
a separate recorded change and cite why.

## 6. Composing with other workflows

- A **coverage campaign** (`coverage-programme`) sets project-wide goals/floors,
  ratchets, gap reports and coverage tickets. This skill handles coverage for
  one change: if the repository already has a coverage/diff gate, include it via
  the profile (`--flag coverage` or a changed-path match) and run it; if the
  change needs a new threshold, coverage policy, gap report or repo-wide
  campaign, route that part to `coverage-programme` instead of deciding it here.
- An **independent black-box QA pass** (`blackbox-qa`) tests a running product
  from docs only. This skill verifies a specific change and can link its
  findings/work items in the repository's tracker.
- A **structural refactor programme** (`refactor-programme`) plans multi-wave
  moves and gates. This skill verifies one move within it.
- A **design/code reconciliation** decides what correct behaviour is. Do not use
  this skill to settle a product question; once a decision exists, verify its
  implementation.

## 7. Manual or non-code changes

For documentation, policy, data-only or generated-content changes, state the
observable check that was possible (doc build/link check, schema validation,
diff review against a checklist). Manual observation is valid evidence only
when named precisely and reproducible enough for another person to repeat. If
the change affects required behaviour and no executable check exists, report the
proof gap rather than inventing confidence.

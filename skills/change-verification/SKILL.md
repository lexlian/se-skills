---
name: change-verification
description: Verify a code, config or documentation change with the smallest proof that would fail if the change were wrong, then finish with an explicit verified / not verified verdict, residual risk and next step. Use whenever someone asks what tests to run for this change, how to test or verify a fix or feature, whether a change is done/ready to merge/release, for a minimal test plan or pre-completion check, for a one-command bug reproduction and regression test, or before claiming an agent completed a task. Works for any repository or language through a small command profile and bundles a deterministic planner and record checker. Not for campaign-level coverage programmes, independent black-box QA passes, or structural refactoring audits.
license: MIT
metadata:
  version: "1.2.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Change verification

**Run the smallest proof that can fail, then say honestly whether it passed.**

Two opposite mistakes waste more work than any missing gate: running the full
aggregate suite for a one-file change, and declaring a change done after a
happy-path check that never exercised the changed behaviour. This skill selects
the cheapest sufficient proof for one change, makes behaviour proofs fail before
the change when feasible, escalates only when the blast radius crosses a shared
seam, and ends with an explicit verdict instead of vague confidence.

It is deliberately repository-neutral. It does not assume a language, test
runner or `verify:all` command; read the repository's own scripts and test docs,
describe them once in `.change-verification.json`, and let the planner do the
selection deterministically.

## When to use it

Use for a **single change** when:

- Someone asks "what should I test for this change?", "is this verified?", "can
  I call this done?", how to minimally test a feature/fix, or what checks to run
  before opening a PR, merging or handing work back.
- A bug needs a reproducible failure, a regression test, a minimal fix and
  evidence tying the fix to an issue.
- A contract, config key, CLI flag, schema, event, shared module or doc surface
  moved and the question is how far verification must escalate.
- You are about to report completion and need to state what is verified, what
  is not, and the remaining risk.

Hand these elsewhere instead of duplicating them here:

- Campaign-level coverage goals, ratchets and gap reports → `coverage-programme`.
  For a single change that needs branch/diff coverage, use this skill's
  planner coverage route: run the repository's existing coverage/diff
  gate when the profile selects it; if the change needs new coverage policy,
  thresholds, gap reports or a campaign, hand off to `coverage-programme`.
- Independent documentation-driven QA of a running service → `blackbox-qa`.
- Structural refactor planning and behavioural-equivalence waves → `refactor-programme`.
- Design/spec reconciliation against shipped code → `design-code-reconcile`.

This skill composes their checks for one change; it does not replace them.

## The loop

1. **State the claim in one sentence.** What observable behaviour, contract or
   document should be different? Name the seam where a check can observe it.
2. **Choose the proof.** Pick the cheapest layer that can actually fail if the
   claim is wrong (table below). Prefer one focused check over a broad suite.
3. **Prove red first.**
   - Behaviour change: write or confirm the test that fails on the current code.
   - Bugfix: run a **one-command reproduction** against the unfixed code first,
     then encode the same case as a regression test.
   - Refactor: run the characterization test/gate before and after; it must pass
     both times for the right reason.
   - Docs-only: run the doc/link/example check; add a behaviour test only if a
     code sample or contract changed.
4. **Make the change minimal.** Do not edit checks or tests to turn red into
   green unless the check encodes a wrong expectation; record any such change.
5. **Run the cheapest sufficient set.** Use the repository command profile or
   `scripts/verify_plan.py plan`. Stop at targeted/package checks unless an
   escalation trigger below applies. If a required check fails or cannot run,
   stop treating the change as verified and record why.
6. **Record the verdict.** Include the exact line `Verification: verified` or
   `Verification: not verified`, the proof, checks and outcomes, residual risk,
   and — when anything failed or was unrun — `Not verified:` reasons and a
   concrete next step.

## Choosing the minimum proof

| Change surface | Minimum proof to add/run | Do not do by reflex |
|---|---|---|
| Any behaviour change | A focused test at the observable seam; it fails before and passes after | Full suite when the focused test and static checks are enough |
| Touched executable source | Typecheck/syntax check and lint for the touched code | E2E or packaging for a pure internal edit |
| Public export, type, build entry or asset | Build/compile plus a tiny import/smoke check | Deployment or unrelated integration suites |
| Bug fix | One-command repro + regression test that fails on the old code + minimal fix + targeted gate + issue ID | Closing on a "looks fixed" manual check |
| Refactor (behaviour unchanged) | Characterization/gate passing before and after; typecheck/lint | Writing new feature tests for unchanged behaviour |
| Config key, API, CLI flag, schema, event or manifest | Focused contract/unit test, update the owning contract/doc, run the doc/contract check; escalate to the aggregate only when the profile says the shared seam moved | Updating only code and leaving docs/generated surfaces stale |
| Shared seam, cross-cutting contract or cross-package boundary | Targeted proof + contract/doc check + the repository's aggregate/full gate (or explicitly report it unrun) | Skipping escalation to save time |
| Docs-only | Doc surface/link/example check **plus** the claim checklist in [references/docs-change-checklist.md](references/docs-change-checklist.md) (shipped-state, surfaces, links, generated files, counted baselines) | Wiring a new unit test unless a code sample/contract moved |
| Branch changes in a covered code class | Existing coverage/diff gate if the repository already runs one (profile check or `--flag coverage`); branch coverage policy/campaign work goes to `coverage-programme` | Launching a repo-wide coverage campaign |
| User-visible flow or integration | Repo's e2e/integration check **when available**; if the environment lacks a required service/token, report `not verified` with residual risk | Saying "all green" after skipping integration silently |

**Escalation rule:** run the aggregate/full chain only when a shared seam,
contract/config/schema, public surface, release boundary or repository rule
moved. When you skip an expensive gate that could still hide a defect, name it
under residual risk rather than pretending it does not exist.

## Modes

### Change mode (feature, config, docs)

Failing proof → minimal implementation → selected targeted/package checks →
verdict. For a docs-only change, use `--mode docs`, attach `doc-check` proof
and work [references/docs-change-checklist.md](references/docs-change-checklist.md):
classify each falsifiable claim (shipped state, surface inventory, counted
baseline, link/path, code sample, generated surface), run the repository's
own doc checks (`verify:docs`, `verify:doc-surfaces`, `verify:shipped-state`
where present), and check the stale-claim direction too. A green link/docs
check does not prove a shipped-state claim; say which claims each check covers.
If no executable proof exists for required behaviour (for example a live
external service is unavailable), do not mark it verified; attach the strongest
static/manual evidence as proof and put the unverified behaviour under
`Not verified` and `Residual risk`.

### Bugfix mode

1. Reproduce the bug with **one command** against the unfixed tree; make it
   deterministic and exit non-zero while the bug exists.
2. Encode the same case as a regression test and confirm it fails before the
   fix. A test that passes on the buggy code is a characterization test, not a
   bug proof.
3. Fix minimally, rerun the reproduction and regression test, then run the
   targeted gate(s).
4. Record the issue/work-item ID from the repository's tracker, the
   failing-before and passing-after evidence, and close that item only on
   `Verification: verified`.

### Refactor and documentation modes

Refactor: name the gate that proves behaviour stayed put and run it before and
after. Docs: prove the doc surface changed, links/examples still resolve, and
every moved claim is anchored to the code or stale-claim list — see the
checklist above. When the docs describe generated output, regenerate and diff
rather than editing the generated page.

## Use the bundled planner and record checker

The helper is dependency-free Python 3. It never executes project commands and
never edits files. See [repo-profile.md](references/repo-profile.md) for the
profile schema and [record-and-verdict.md](references/record-and-verdict.md) for
the JSON record schema.

```bash
SKILL_DIR="<path-to-change-verification>"

# Select checks from the repository profile and changed paths/risk flags.
python3 "$SKILL_DIR/scripts/verify_plan.py" plan --repo . \
  --changed src/notes.ts --changed tests/notes.test.ts --changed docs/usage.md \
  --mode change

# Validate a structured verification record; exit 0 only when coherent.
python3 "$SKILL_DIR/scripts/verify_plan.py" check verification.json
```

`plan` prints selected checks cheapest-first with the matching path/flag reason,
then lists expensive checks it deliberately did not select. If the repository
has no `.change-verification.json`, inspect its package scripts, Makefile/justfile,
CI config, test docs and AGENTS/CONTRIBUTING files, then write a small profile
from the reference. Never guess a command: a profile maps real repo commands to
changed paths and risk flags. Pass a risk flag (for example `--flag config` or
`--flag shared-seam`) when the semantic risk is not obvious from a path; the
profile decides which checks that flag triggers.

If the planner selects nothing, do not claim verified. Either the profile has a
gap or the change matches no known check; record that explicitly.

## Verdict record

Write this in the final response, PR/change description or issue comment (or
`verification.json` validated by `check`). Keep it compact and evidence-based:

```markdown
Verification: verified
Change: Add titleMax truncation to formatNote
Proof: added test in tests/notes.test.js (failed before, passes after); command: npm test -- tests/notes.test.js
Checks:
- [unit] `npm test` -> pass: 12 tests passed
- [typecheck] `npm run typecheck` -> pass: exit 0
- [lint] `npm run lint` -> pass: exit 0
Residual risk: none
```

```markdown
Verification: not verified
Change: Add archiveAfterDays default to config
Issue: BUG-142
Proof: unit proof for default 30 is red before/green after; integration not available
Checks:
- [unit] `npm test` -> pass: 11 tests passed
- [contract] `npm run verify:contracts` -> pass: exit 0
- [integration] `npm run test:integration` -> fail: ACME_API_TOKEN is not set
Not verified:
- integration check did not run; live config loading is unproven
Residual risk: environment-specific config loading could fail
Next step: set ACME_API_TOKEN and rerun `npm run test:integration`
```

Rules for the verdict:

- `verified` requires every required check and the proof to pass; no required
  check may be failed, skipped, or unavailable. Low-risk residual risk may still
  be listed explicitly.
- `not verified` must name every failed/unrun requirement in `Not verified` and
  give a concrete next step. Never use softer labels such as "probably works",
  "done except CI", or "should be fine" in place of the verdict.
- For bugfixes include `Issue: <id>` from the repository's tracker (or a
  PR/change ID when no tracker is in use); for any tracker, attach the evidence
  to the issue/work item and leave it open until verified.
- Use the exact status strings the checker expects (`verified` /
  `not verified`); see [record-and-verdict.md](references/record-and-verdict.md)
  for JSON fields and validation rules.

## Guardrails

- **A proof must be able to fail.** A test that passes before and after is not
  proof a bug was fixed. Run the repro/proof on the unfixed code when feasible.
- **Minimum sufficient ≠ hiding risk.** Do not skip a check that can observe
  the changed behaviour; if it is unavailable, say `not verified`.
- **Never weaken checks or tests to go green.** Fix the code or correct a
  genuinely wrong expectation and record that change.
- **One fact, one home.** Read the repository's existing test docs and gates;
  do not invent parallel commands, duplicate coverage campaigns or restate
  other skills' methods.
- **Escalate on blast radius, not anxiety.** Shared seams, contracts, config,
  schemas, cross-package moves and releases justify the aggregate gate; local
  internal edits do not.
- **Close the loop with evidence.** Every claim points to a command/result or a
  concrete manual observation; blocked verification carries a next step.

## References

- [verification-design.md](references/verification-design.md) — proof patterns
  by change type, bugfix/repro recipe, escalation and edge-case failure modes.
- [docs-change-checklist.md](references/docs-change-checklist.md) — docs-only
  and doc-surface change checklist: shipped-state claims, doc surfaces, links,
  generated files, counted baselines and the verdict template.
- [repo-profile.md](references/repo-profile.md) — `.change-verification.json`
  schema, risk flags, mapping any repository/language, helper CLI reference.
- [record-and-verdict.md](references/record-and-verdict.md) — record JSON
  schema, validation rules, examples and Markdown verdict templates.

Scripts: `scripts/verify_plan.py` (planner + record checker); `scripts/selftest.py`
(deterministic self-tests — run after any script/schema edit).

Evals: `evals/evals.json` describes fixture-backed tasks over the small Node ESM
repository in `evals/fixtures/notes-app/`; copy the fixture before running a
task and never edit the checked-in fixture. Run repository validation with
`python3 tools/se_harness.py check` from the repository root.

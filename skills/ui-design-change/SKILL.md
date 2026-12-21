---
name: ui-design-change
description: Guide a UI design change from the architecture-backed information model through mock-up/design-source updates and style consistency to implementation checks and an explicit verdict. Use whenever someone asks to add or change a UI screen, panel, field, action, navigation or information architecture, mock-up, widget, theme, design token, status or UI copy; asks whether a UI change matches the architecture, domain model, API contract or design system; needs to update mock-ups alongside the app; or before claiming a UI change is done. Works for any project or framework through a small repository profile and bundles a deterministic planner and record checker. Not for campaign-level redesigns or independent UI QA audits.
license: MIT
metadata:
  version: "1.1.1"
---

English | [简体中文](SKILL.zh-CN.md)

# UI design change

**A UI design change is one contract across three layers: the information model,
the design source, and the visual language. Keep them aligned, then prove it.**

Most UI rework comes from one of three gaps:

- the screen invents an entity, field, status or action that the architecture
  and API do not own;
- the mock-up or design document says one thing while the app and screen
  manifest say another;
- a local style dialect (raw colors, inline widths, one-off badges) drifts away
  from the design system even while the token sync check passes.

This skill composes existing design, browser and verification tools. It does
not replace an aesthetic exploration skill, a post-build reconciliation audit,
or the repository's own checks. It stays repository-neutral: describe the
project's real sources, owners and commands once in `.ui-design-change.json`,
then let the workflow and bundled planner route the change.

## When to use it

Use for a **single user-facing design change** when:

- A screen, panel, table, form, field, action, dialog, navigation item or
  information-architecture rule is added or changed.
- A mock-up, widget specimen, design document, token, theme, component or
  visual state changes.
- Someone asks whether the UI matches the architecture/domain model or design
  system, or whether the mock-up and app agree.
- You are about to call a UI change done or ready for review.

Route elsewhere instead of duplicating:

- New visual direction or aesthetic exploration with no existing contract →
  use `frontend-design`, then record the chosen direction in the design system,
  mock-up and tokens before implementing.
- Post-build design⇄code drift audit or decision reconciliation →
  `design-code-reconcile`.
- Browser interaction, rendered accessibility, responsive or visual QA →
  `webapp-testing` and the repository's browser test command.
- Behaviour-preserving widget/structural cleanup waves → `refactor-programme`.
- Final per-change proof selection and verdict → `change-verification`; this
  skill supplies its design-specific gates and then records the verdict.

## The three gates

| Gate | Question it answers | Evidence it leaves |
|---|---|---|
| **1. Information model** | Does every screen, field, action and state map to architecture-owned entities, ownership, capabilities and API operations? | Screen→entity/capability/endpoint mapping, architecture sources read, compliance decision, model/contract check results |
| **2. Mock-up and design source** | Did the reference design source, screen manifest/IA and owning docs move with the change, using the right owner and sync direction? | Updated mock-up/specimen/design doc + manifest/IA, hand-edited vs synced explanation, mock-up drift check |
| **3. Style consistency** | Does the change reuse the recorded visual language in every affected theme and state instead of adding a local dialect? | Token/primitive/theme evidence, updated design-system docs/tokens/mock-up, style/a11y/budget check results |

A design change is not verified until all three gates pass. A passing mock-up
sync check only proves that the mechanically shared facts agree; it does not
prove that the design change is complete, consistent or backed by the
architecture.

## The loop

1. **Frame the change and read the profile.** Name the user-visible change in
   one sentence. Read `.ui-design-change.json` for architecture sources,
   API/contract sources, IA/screen manifest, mock-up/design source, design
   system, shared-fact owners and real commands. If the repository has no
   profile, inspect its design docs, manifest, mock-up tooling, style files and
   scripts and create one from
   [repo-profile.md](references/repo-profile.md) (or scaffold a starter with
   `scripts/design_plan.py profile init --repo .` and doctor it with
   `scripts/design_plan.py profile --repo .`). Never guess a command.
2. **Run the information-model gate before pixels.** Map each affected screen,
   region, field, action and state to the domain entity and ownership, capability
   and read/write API operation. Use the architecture/component design, domain
   model, API contract/OpenAPI and IA/manifest as sources. Check that labels
   match the ubiquitous language, derived values name their source/freshness,
   missing values are not drawn as zero, and disabled/hidden actions match the
   capability model. If the UI needs an entity, field, relationship, status,
   capability or endpoint the architecture does not own, **stop**: record the
   gap and the architecture/design/API change needed first. Do not implement a
   UI-only parallel model.
3. **Update the mock-up and owning design source.** Identify the single owner
   for each shared fact (tokens, screen identity, endpoints/owner/status,
   copy/i18n, dialogs/states, IA table). Use sync tooling only in its documented
   direction, then hand-edit non-synced bodies, global states, dialogs, themes,
   markup and widget specimens in both the design source and the app. Update
   the owning design/IA docs when a screen, navigation group, entity mapping or
   design rule changes. A sync tool is a contract checker, not a generator.
4. **Implement with the design system.** Reuse existing tokens, type roles,
   surfaces/elevation, shared primitives, themes and state rules. Do not add
   local colors, raw sizes, radii, inline styles or duplicate recipes. If the
   contract genuinely lacks a token or primitive, add it deliberately to every
   theme block and to the mock-up, document it in the design system, and record
   why. If a new aesthetic direction is truly needed, explore with
   `frontend-design`, then record the chosen direction before shipping it.
5. **Select and run the cheapest sufficient checks.** Use
   `scripts/design_plan.py plan` with the changed paths and semantic risk flags.
   Run the selected model/contract, unit, typecheck, style, mock-up, a11y,
   browser/e2e and docs checks cheapest-first. Escalate to the aggregate gate
   only when the profile says a shared seam, architecture/API contract, theme
   contract or release surface moved. If a required check fails or cannot run,
   the change is not verified.
6. **Record the verdict.** Write the Markdown record in the final response or
   `outputs/design-change.md` (and optionally the JSON record validated by
   `check`). Include the exact line `Verification: verified` or
   `Verification: not verified`, the information-model mapping, mock-up update,
   style evidence, checks with outcomes, residual risk, and — when blocked —
   `Not verified:` reasons and a concrete next step.

## Choosing the minimum proof

| Change surface | Minimum design proof to add/run | Do not do by reflex |
|---|---|---|
| New screen or navigation/IA change | Screen→entity/capability/endpoint map, manifest/IA doc + mock-up update, model/contract check, targeted UI tests, style/mock-up/a11y checks | Shipping a route whose entity or endpoint the architecture/API does not define |
| Field, column, action or status on an existing screen | Confirm field/action exists in architecture/API; update screen + tests + mock-up; style/a11y checks | Inventing client-side derived values or a UI-only status |
| Mock-up/design-source-only change | Update owning design doc/mock-up/specimen; run mock-up/doc/link checks; confirm no implementation drift | Running unrelated app e2e or claiming shipped UI changed |
| Token, theme or shared component change | Update every affected theme block + mock-up/specimen + design-system doc; run style, a11y, budget/consistency and touched-screen checks | Adding a raw color or one-off class because the token is missing |
| Copy, label or state-only change | Update owning copy/i18n source and mock-up; check states still match API/capability facts | Editing only one surface while mock-up and docs keep the old wording |
| Accessibility or responsive change | Targeted component tests, a11y lint/check, browser walk when the flow warrants; update design contract if a rule changed | Treating static lint as the whole proof |
| Architecture/API change required by UI | Stop UI implementation; record the missing model/endpoint/capability and next step; update architecture/design/API first | Adding the concept only in the frontend or mock-up |

**Escalation rule:** run the aggregate/full chain only when a shared architecture
or API contract, theme/token system, screen manifest contract or public design
surface moved. When an expensive gate is skipped, say whether it could hide a
defect in this change; if it could, the verdict is `not verified`.

## Use the bundled planner and record checker

The helper is dependency-free Python 3. It never runs project commands and
never edits files. See [repo-profile.md](references/repo-profile.md) for the
profile schema and [record-and-verdict.md](references/record-and-verdict.md)
for the record schema.

```bash
SKILL_DIR="<path-to-ui-design-change>"

# Scaffold a starter profile from detected docs/commands, then doctor it.
python3 "$SKILL_DIR/scripts/design_plan.py" profile init --repo .
python3 "$SKILL_DIR/scripts/design_plan.py" profile --repo .

# Select design checks from the repository profile and changed paths/flags.
python3 "$SKILL_DIR/scripts/design_plan.py" plan --repo . \
  --changed src/ui/screens.mjs --changed src/ui/render.mjs \
  --changed tests/unit/render.test.mjs --changed docs/mockups/portal.html \
  --mode design

# Validate a Markdown or JSON design-change record; exit 0 only when coherent.
python3 "$SKILL_DIR/scripts/design_plan.py" check design-change.md --plan plan.json
python3 "$SKILL_DIR/scripts/design_plan.py" check design-change.json --plan plan.json
```

`plan` prints the three design gates with their owning source files, the
selected checks cheapest-first with reasons, shared-fact owners, and the
expensive checks deliberately not selected. If a gate has no source or check,
treat that as a profile gap to close, not as permission to skip the gate.

`profile` is the profile doctor: it checks schema, gate/owner source existence,
layer references, unreachable `when` conditions, per-gate check coverage and
statically verifiable command targets (package scripts, local script paths,
Makefile/just targets) without executing anything. `profile init` writes a
starter `.ui-design-change.json` from detected docs, owners and repo commands;
edit its placeholders and re-run the doctor before relying on it.

`check` auto-detects Markdown vs JSON by content/suffix (override with
`--format md|json`). It validates both formats against the same rules, rejects
soft verdict wording, and with `--plan plan.json` (saved `plan --json` output)
ensures every selected check appears with the same command and no check the
plan explicitly rejected is claimed as pass/fail.

## Verdict record

Write this in the final response, PR/change description or tracker comment (and
save it as `design-change.md` or `design-change.json` to validate with `check`):

```markdown
Verification: verified
Change: Add Last active column to Users screen and mock-up
Information model: Users -> User (user:read) via GET /api/users; lastActiveAt is defined in docs/domain-model.json and docs/openapi.json; compliant.
Mock-up: docs/mockups/portal.html Users table updated by hand; tokens/screen identity unchanged; verify:mockup passed.
Style: reused Table and MissingValue primitives and existing tokens in light/dark themes; verify:style and lint:a11y passed.
Checks:
- [model] `npm run verify:model` -> pass: Users maps to User, user:read, GET /api/users
- [unit] `npm run test:unit` -> pass: 9 tests passed
- [style] `npm run verify:style` -> pass: exit 0
- [mockup] `npm run verify:mockup` -> pass: tokens and screen identity match
Residual risk: none
```

```markdown
Verification: not verified
Change: Add Team workspaces screen
Information model: blocked — docs/architecture.md and docs/openapi.json define no Workspace entity, capability or endpoints; a UI-only workspace model would create a parallel truth.
Mock-up: not updated; waits on the architecture/API contract.
Style: not assessed; no visual contract until the model is approved.
Checks: none
Not verified:
- Workspace entity, ownership, capabilities and archive endpoint are absent from the architecture and API.
Residual risk: none beyond the missing model; no UI code was changed.
Next step: add Workspace to the architecture/domain model and OpenAPI (list/archive operations and capability), approve the design decision, then update the IA/manifest, mock-up and UI and run the selected checks.
```

Rules for the verdict:

- `verified` requires the information model to be compliant, the mock-up/design
  source updated or explicitly not applicable, style consistency confirmed, and
  every required check passing. No required check may be failed, skipped or
  unavailable.
- `not verified` must name every failed, unrun or architecture-blocked item in
  `Not verified` and give a concrete next step. Never replace the verdict with
  softer wording.
- Attach the record to the issue/work item in the repository's tracker when the
  repository uses one, and leave that item open until the change is verified.
- Use the exact status strings the checker expects (`verified` /
  `not verified`); see [record-and-verdict.md](references/record-and-verdict.md)
  for Markdown/JSON field rules, validation behavior and `--plan` cross-check.

## Guardrails

- **Architecture owns the model.** UI and mock-ups consume the domain model and
  API contract; they do not create parallel entities, statuses or derived facts.
  If the model is missing something, make that a recorded architecture change,
  not a frontend invention.
- **A sync check is not a design review.** Token/screen-identity sync can pass
  while markup, states, copy and local styles drift. Update and check the
  non-synced surfaces explicitly.
- **Style consistency is a contract, not a preference.** Prefer reusing existing
  tokens and primitives; when the contract must change, change it everywhere
  (all themes, mock-up, specimen, docs) and record the decision.
- **One fact, one owner.** Do not copy the same truth into several unmanaged
  places; use the owner map in the profile and sync only in the documented
  direction.
- **Compose, do not duplicate.** Aesthetic exploration belongs to
  `frontend-design`, browser QA to `webapp-testing`, post-build reconciliation
  to `design-code-reconcile`, structural convergence to `refactor-programme`,
  and final proof/verdict to `change-verification`.
- **Close the loop with evidence.** Every claim points to a file, command
  result, or concrete observation; blocked work carries the next step and the
  issue/work-item reference from the repository's tracker.

## References

- [design-change-loop.md](references/design-change-loop.md) — deep checklist
  for the three gates, change-type playbooks, sync/ownership rules and failure
  modes.
- [repo-profile.md](references/repo-profile.md) — `.ui-design-change.json`
  schema, source/owner mapping for any stack, and helper CLI reference.
- [record-and-verdict.md](references/record-and-verdict.md) — Markdown and
  JSON record schema, validation rules, examples and plan cross-check.

Scripts: `scripts/design_plan.py` (planner, profile doctor/init, Markdown+JSON
record checker); `scripts/selftest.py` (deterministic self-tests — run after
any script/schema edit).

Evals: `evals/evals.json` describes fixture-backed tasks over the small Node ESM
repository in `evals/fixtures/tiny-portal/`; copy the fixture before running a
task and never edit the checked-in fixture. Run repository validation with
`python3 tools/se_harness.py check` from the repository root.

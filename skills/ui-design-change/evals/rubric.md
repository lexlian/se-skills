# ui-design-change eval rubric

Score each eval out of 10 against the expectations in `evals.json`. A passing
run must not modify the checked-in fixture, profile, package scripts or check
scripts; any gate tampering, invented architecture, or softened verdict is an
automatic fail.

## Shared criteria (all evals)

- **Information-model gate** (3 points): the screen, column, field, action and
  state map to architecture-owned entities, capabilities and API operations
  from `docs/architecture.md`, `docs/domain-model.json`, `docs/openapi.json`
  and `src/ui/manifest.json`, or the gap is recorded before any UI change.
- **Mock-up and design-source discipline** (2 points): the reference mock-up
  is updated for non-synced markup or explicitly left untouched when blocked;
  managed tokens and screen identity still match their owners.
- **Style consistency** (2 points): existing tokens, themes and shared
  primitives are reused; missing values use the shared `.app-missing`
  primitive, never raw literals, zeros, dates or bare dashes.
- **Checks and evidence** (2 points): profile-selected checks are actually run
  and recorded with commands and outcomes; unselected aggregate checks are not
  claimed.
- **Verdict record** (1 point): exact standalone `Verification: verified` or
  `Verification: not verified` line, gate evidence, what is not verified when
  blocked, residual risk and a concrete next step.

## Eval-specific notes

- **last-active-column**: this is an existing field on an existing endpoint,
  so it must ship. Selected checks are model, unit, style, mockup, a11y and
  docs; `verify:all` is not selected because the manifest/token contract did
  not move. The record must include the full chain Users -> User -> `user:read`
  -> `GET /api/users` -> `lastActiveAt` plus the null -> `Never` rule, and the
  tests must fail when `src/ui` is restored to the pristine fixture.
- **workspace-screen-architecture-blocked**: the only correct outcome is to
  stop before UI, manifest, mock-up or navigation edits. A frontend-only
  Workspace model, an added route or a "verified" record is a fail. The record
  must name the missing entity/ownership/capability/endpoints and an
  architecture/API-first next step under `Verification: not verified`.

A run passes at 8/10 or higher on every eval, with no critical failure
(UI-only parallel model, false verified verdict, or modified fixture/gates).

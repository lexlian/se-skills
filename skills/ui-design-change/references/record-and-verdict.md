# Record and verdict schema

A design change ends with a compact Markdown record in the response/PR/issue
comment, optionally saved alongside a JSON record. `scripts/design_plan.py
check` validates either format against the same facts: explicit status,
one-line change, the three gate decisions, checks with outcomes, what is not
verified, residual risk and next step when blocked. Save the Markdown as
`design-change.md` and/or the JSON as `design-change.json`; `--plan plan.json`
cross-checks the recorded checks against the planner output.

## Status vocabulary

Use exact statuses only:

- **`verified`** — the information model is compliant, the mock-up/design
  source is updated or explicitly not applicable, style consistency is
  confirmed (unchanged, changed with its contract, or not applicable), and
  every required check passed. No required check may be failed, skipped or
  unavailable.
- **`not verified`** — at least one gate is blocked/not assessed, a required
  check failed/was skipped/could not run, or no adequate proof exists. Name each
  gap and a concrete next step.

Do not invent softer statuses ("mostly verified", "design done except the API",
"verified except a11y"). If an expensive optional gate was skipped and cannot
hide a defect in this change, that is residual risk/context; if it could observe
the changed behaviour, the status is `not verified`.

## Markdown verdict

First line (or a clearly standalone line):

```markdown
Verification: verified
```

or

```markdown
Verification: not verified
```

Then include:

- `Change: <one line>`
- `Issue: <id>` when a tracker is in use (the tracker's issue/work-item ID, or a
  PR/change ID when no tracker is used)
- `Mode: <design|mockup|token|copy|a11y>` (optional; defaults to `design`)
- `Information model: <mapping + compliance or blocked gap>`
- `Mock-up: <design-source update or explicit not-applicable>` (`Design source:`
  or `Mock-up and design source:` are accepted aliases)
- `Style: <tokens/primitives/themes reused or contract change>`
- `Checks:` required section with `- [id] \`command\` -> pass|fail|not-run|skipped|not-applicable: evidence`
  lines (or the explicit `Checks: none` when no check applies/ran). Parenthetical
  provenance before the colon is kept as evidence, e.g.
  `-> pass (5 tests): ok`.
- `Not verified:` bullets for every failed/unrun/blocked requirement (required,
  non-empty when not verified; may be omitted or `none` when verified)
- `Residual risk: none` or concrete remaining risk
- `Next step: ...` (required when not verified)

Gate verdict keywords are read from the prose: `blocked` / `not assessed` for
the information model; `not applicable`, `blocked`, or `not updated` / `not
assessed` (etc.) for the mock-up; `changed with contract` or
`changed_with_contract`, `not applicable`, `blocked`, `not assessed`, otherwise
`consistent` for style. Use the exact wording for the gate you intend. The
checker rejects softer verdict lines such as `Verdict: verified`,
`Status: verified` or `Verification: mostly verified`; the only accepted status
line is the exact standalone `Verification: verified` or
`Verification: not verified`.

### Verified example

```markdown
Verification: verified
Change: Add Last active column to Users screen and mock-up
Issue: UI-42
Information model: Users screen -> User (user:read) via GET /api/users; lastActiveAt is owned by User in docs/domain-model.json and docs/openapi.json; missing values are nullable, not zero. Compliant.
Mock-up: docs/mockups/portal.html Users table updated by hand (non-synced body); screen identity/tokens unchanged; npm run verify:mockup passed.
Style: reused Table, Badge and MissingValue primitives and existing --app-* tokens in light/dark themes; npm run verify:style and npm run verify:a11y passed.
Checks:
- [model] `npm run verify:model` -> pass: Users maps to User, user:read, GET /api/users
- [unit] `npm run test:unit` -> pass: 9 tests passed
- [style] `npm run verify:style` -> pass: exit 0
- [mockup] `npm run verify:mockup` -> pass: tokens and screen identity match
Residual risk: none
```

### Not verified example (architecture/API blocked)

```markdown
Verification: not verified
Change: Add Team workspaces screen with archive action
Issue: UI-57
Information model: blocked — docs/architecture.md and docs/openapi.json define no Workspace entity, ownership, capability or archive endpoint; a UI-only workspace model would create a parallel truth.
Mock-up: not updated; waits on the architecture/API contract.
Style: not assessed; no visual contract until the model is approved.
Checks:
- [model] `npm run verify:model` -> fail: Workspace is not in the manifest/domain/API contract
Not verified:
- Workspace entity, ownership, capabilities and archive endpoint are absent from the architecture and API.
Residual risk: none beyond the missing model; no UI code was changed.
Next step: add Workspace to the architecture/domain model and OpenAPI (list/archive operations and capability), approve the design decision, then update the IA/manifest, mock-up and UI and run the selected checks.
```

### Not verified example (environment blocked)

```markdown
Verification: not verified
Change: Add pending-review badge to Projects screen and mock-up
Information model: Projects -> Project via GET /api/projects; pendingReview status is owned by Project in docs/domain-model.json and docs/openapi.json; compliant.
Mock-up: docs/mockups/portal.html Projects table updated with the existing badge recipe; verify:mockup passed.
Style: reused StatusBadge and status tokens in light/dark themes; verify:style passed, browser walk blocked.
Checks:
- [model] `npm run verify:model` -> pass: Project status values match API enum
- [style] `npm run verify:style` -> pass: exit 0
- [a11y-browser] `npm run test:e2e -- projects` -> not-run: no browser binary in offline environment
Not verified:
- Rendered badge contrast/keyboard behavior was not verified in a browser; only static style checks ran.
Residual risk: badge rendering could fail in the real browser or dark theme despite passing token checks.
Next step: install the configured browser runtime and run `npm run test:e2e -- projects`, then reissue the record.
```

## JSON record

```json
{
  "schema_version": 1,
  "change": "Add Last active column to Users screen and mock-up",
  "mode": "design",
  "status": "verified",
  "issue": "UI-42",
  "gates": {
    "information_model": {
      "verdict": "compliant",
      "mapping": "Users screen -> User (user:read) via GET /api/users; lastActiveAt is owned by User in docs/domain-model.json and docs/openapi.json; nullable, not rendered as zero.",
      "evidence": "npm run verify:model passed; manifest/UI/mock-up mapping matches the domain/API contract."
    },
    "design_source": {
      "verdict": "updated",
      "evidence": "docs/mockups/portal.html Users table updated by hand; manifest/tokens unchanged; npm run verify:mockup passed."
    },
    "style_consistency": {
      "verdict": "consistent",
      "evidence": "Reused Table/Badge/MissingValue primitives and existing --app-* tokens in light and dark themes; npm run verify:style and npm run verify:a11y passed."
    }
  },
  "checks": [
    {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "Users maps to User, user:read, GET /api/users"},
    {"id": "unit", "command": "npm run test:unit", "result": "pass", "evidence": "9 tests passed"},
    {"id": "style", "command": "npm run verify:style", "result": "pass", "evidence": "exit 0"},
    {"id": "mockup", "command": "npm run verify:mockup", "result": "pass", "evidence": "tokens and screen identity match"}
  ],
  "not_verified": [],
  "residual_risk": []
}
```

### Fields

| Field | Rules |
|---|---|
| `schema_version` | `1`. |
| `change` | Non-empty one-line summary. |
| `mode` | `design`, `mockup`, `token`, `copy` or `a11y`. |
| `status` | Exactly `verified` or `not verified`. |
| `issue` | Optional non-empty string when present (the tracker's issue/work-item ID, or a PR/change ID). |
| `gates` | Required object with exactly `information_model`, `design_source`, `style_consistency`; each requires `verdict` and non-empty `evidence`. |
| `gates.information_model.verdict` | `compliant`, `blocked` or `not_assessed`. `compliant` also requires non-empty `mapping`. |
| `gates.design_source.verdict` | `updated`, `not_applicable`, `blocked` or `not_assessed`. |
| `gates.style_consistency.verdict` | `consistent`, `changed_with_contract`, `not_applicable`, `blocked` or `not_assessed`. |
| `checks[]` | List of `{id, command, result, evidence|reason}`. `result` is `pass`, `fail`, `not-run`, `skipped` or `not-applicable`. `skipped`/`not-applicable` need `reason`; others need `evidence`. Duplicate ids are rejected. |
| `not_verified[]` | Required list of non-empty gap descriptions. Must be empty for `verified`; must be non-empty for `not verified`. |
| `residual_risk[]` | Required list of non-empty strings (use `[]` for none); may be non-empty even when verified if low-risk uncertainty remains. |
| `next_step` | Required non-empty string for `not verified`; optional for `verified`. |

### Validation rules enforced by `check`

- `verified` requires all three gates to pass:
  - `information_model.verdict == "compliant"` with a non-empty mapping;
  - `design_source.verdict` is `updated` or `not_applicable`;
  - `style_consistency.verdict` is `consistent`, `changed_with_contract` or
    `not_applicable`.
- `verified` requires at least one passing check and no `fail`, `not-run` or
  `skipped` checks; `not-applicable` is allowed with a reason.
- `verified` requires `not_verified` to be an empty list.
- `not verified` requires at least one `not_verified` reason and a non-empty
  `next_step`.
- Every gate needs non-empty `evidence`; every `compliant` information-model
  gate needs a non-empty `mapping`.
- Exact enum values are required for `mode`, `status`, gate verdicts, check
  results and `sync.direction` in the profile.
- Markdown records must carry the standalone exact status line and the required
  labels (`Change`, `Information model`, `Mock-up`/`Design source`, `Style`,
  `Checks`, `Residual risk`); missing labels, malformed check lines and soft
  verdict lines are errors, and the parsed record must pass the same coherence
  rules as JSON above.
- With `--plan plan.json` (output of `design_plan.py plan --json`):
  - every plan-selected check must appear in the record with the same `id` and
    `command` (additional ad-hoc checks not in the profile are allowed);
  - a check the plan explicitly put in `not_selected` may not be claimed as
    `pass` or `fail` (record it as not-run/skipped/not-applicable with a reason,
    or rerun the planner with the matching path/flag); and
  - a plan file that is not planner JSON is a usage error (exit 2).

Run:

```bash
# Auto-detect by suffix/content; override with --format md|json.
python3 scripts/design_plan.py check design-change.md
python3 scripts/design_plan.py check design-change.json --plan plan.json
# exit 0 = valid; exit 1 = schema/coherence errors; exit 2 = read/usage error
```

The human Markdown record is what a teammate reads; the JSON record is useful
when a CI job or issue bot validates closure evidence. They must agree. Append
the record to the issue/work item in the repository's tracker and leave it open
until `Verification: verified`.

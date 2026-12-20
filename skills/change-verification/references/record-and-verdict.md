# Record and verdict schema

The human-facing record is a short Markdown block; the machine-friendly record
is JSON validated by `scripts/verify_plan.py check`. Both carry the same facts:
explicit status, one-line change, proof, checks with outcomes, what is not
verified, residual risk and next step when blocked.

## Status vocabulary

Use exact statuses only:

- **`verified`** — the required proof and every required check passed. No
  required check may be failed, skipped, or unavailable.
- **`not verified`** — at least one required proof/check failed, was skipped or
  could not run, or no adequate proof exists. Name each gap and a next step.

Do not invent softer statuses ("mostly verified", "verified except CI"). If an
expensive optional gate was skipped and cannot hide a defect in this change,
that is residual risk/context; if it could observe the changed behaviour, the
status is `not verified`.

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
- `Issue: <id>` for bugfixes or when a tracker is in use (the repository
  tracker's issue/work-item ID, or a PR/change ID when no tracker is used)
- `Proof: <kind + command + observed before/after>`
- `Checks:` list of `- [id] \`command\` -> pass|fail|not-run|skipped|not-applicable: evidence`
- `Not verified:` bullets for every failed/unrun requirement (required when not verified)
- `Residual risk: none` or concrete remaining risk
- `Next step: ...` (required when not verified)

Examples:

### Verified feature/docs change

```markdown
Verification: verified
Change: Add titleMax truncation to formatNote
Proof: tests/notes.test.js truncation cases failed on original src/notes.js and pass after the change (`npm test -- tests/notes.test.js`)
Checks:
- [unit] `npm test` -> pass: 12 tests passed
- [typecheck] `npm run typecheck` -> pass: exit 0
- [lint] `npm run lint` -> pass: exit 0
Residual risk: none
```

### Verified bugfix

```markdown
Verification: verified
Change: Normalize tags to lowercase hyphenated words
Issue: BUG-142
Proof: `node scripts/repro-bug-142.mjs` exited 1 before the fix and 0 after; regression test in tests/notes.test.js failed on original src and passes now
Checks:
- [unit] `npm test` -> pass: 10 tests passed
- [typecheck] `npm run typecheck` -> pass: exit 0
- [lint] `npm run lint` -> pass: exit 0
Residual risk: none
```

### Not verified (blocked environment)

```markdown
Verification: not verified
Change: Add archiveAfterDays default to shipped config
Proof: config unit test failed before the key existed and passes after; contract check passes
Checks:
- [unit] `npm test` -> pass: 11 tests passed
- [typecheck] `npm run typecheck` -> pass: exit 0
- [contract] `npm run verify:contracts` -> pass: exit 0
- [integration] `npm run test:integration` -> fail: NOTES_API_TOKEN is not set
Not verified:
- `npm run test:integration` could not run without NOTES_API_TOKEN
Residual risk: live config loading and startup may still reject the new key
Next step: set NOTES_API_TOKEN and rerun `npm run test:integration` (or `npm run verify:all`)
```

## JSON record

```json
{
  "schema_version": 1,
  "change": "Add titleMax truncation to formatNote",
  "mode": "change",
  "status": "verified",
  "issue": "BUG-142",
  "proof": {
    "kind": "failing-test",
    "command": "npm test -- tests/notes.test.js",
    "before": "new truncation assertion failed on original src/notes.js",
    "after": "assertion and existing tests pass",
    "evidence": "tests/notes.test.js added boundary cases; red before, green after"
  },
  "checks": [
    {"id": "unit", "command": "npm test", "result": "pass", "evidence": "12 passed"},
    {"id": "typecheck", "command": "npm run typecheck", "result": "pass", "evidence": "exit 0"},
    {"id": "lint", "command": "npm run lint", "result": "pass", "evidence": "exit 0"}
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
| `mode` | `change`, `bugfix`, `refactor` or `docs`. |
| `status` | Exactly `verified` or `not verified`. |
| `issue` | Required non-empty for `bugfix`; optional otherwise (the tracker's issue/work-item ID when one exists, otherwise a PR/change ID). |
| `proof.kind` | One of `failing-test`, `repro+regression`, `characterization`, `doc-check`, `contract-check`, `build-check`, `static-check`, `other`. |
| `proof.command` | Required for verified records; non-empty command used. |
| `proof.before` | Required for verified `failing-test`, `characterization` and every bugfix (`repro+regression`); describes observed failure on old code. |
| `proof.after` | Required for verified records; observed passing result. |
| `proof.evidence` | Non-empty description tying proof to the changed seam. |
| `checks[]` | List of `{id, command, result, evidence}`. `result` is `pass`, `fail`, `not-run`, `skipped` or `not-applicable`. `skipped`/`not-applicable` need `reason`; others need `evidence`. Duplicate ids are rejected. |
| `not_verified[]` | List of non-empty gap descriptions. Must be empty for `verified`; must be non-empty for `not verified`. |
| `residual_risk[]` | Required list of non-empty strings (use `[]` for none); may be non-empty even when verified if low-risk uncertainty remains. |
| `next_step` | Required non-empty for `not verified`; concrete command/action to unblock. |

### Validation rules enforced by `check`

- `verified` requires at least one passing check and no `fail`, `not-run` or
  `skipped` checks; `not-applicable` is allowed with a reason.
- `verified` requires `proof.command` and `proof.after`; failing-test-style
  proofs and all bugfix records also require `proof.before`.
- `verified` bugfix records require `issue`, `proof.kind: repro+regression`,
  and non-empty `proof.command`, `before` and `after`.
- `not verified` requires at least one `not_verified` reason and `next_step`.
- `proof.kind` and `checks[].result` must use the exact enum values above.

Run:

```bash
python3 scripts/verify_plan.py check verification.json
# exit 0 = valid; exit 1 = schema/coherence errors; exit 2 = read/usage error
```

The human Markdown verdict is what a teammate reads; the JSON record is useful
when a CI job or issue bot wants to validate closure evidence. They must agree.

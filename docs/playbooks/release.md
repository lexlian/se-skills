# Release playbook

English | [简体中文](release.zh-CN.md)

A release is ready when every required evidence category is **observed and
passing**, not when the version number was bumped. This playbook uses
[`tools/release_plan.py`](../../tools/release_plan.py), a profile-driven
planner and record validator that **never executes commands**.

The final record ends with the exact verdict `Release: ready` or
`Release: not ready`. Even a ready verdict is not permission to ship: a human
must approve before any tag, push, publish or deploy.

## Required categories

| Category | Evidence to plan and record |
|---|---|
| `version` | Version string in the owning manifest(s), changelog entry, and tag agree. |
| `scope` | Included changes and explicitly deferred changes are listed; nothing outside scope rode along. |
| `build` | The shippable artifact builds from a clean checkout using repo commands. |
| `verify` | The repository's aggregate checks pass (tests, typecheck, lint, contract/doc gates). |
| `security` | Dependency/secret/licence checks that apply to the repo pass; no new credentials or private data. |
| `docs` | User-facing docs and shipped-state claims match what is released; release notes exist. |
| `smoke` | The built artifact (or a representative run) starts and performs its core happy-path action. |
| `rollback` | A tested or concrete, documented way back to the previous released state exists. |

Gaps in the plan (a required category missing or empty), failed checks,
skipped/not-run checks, or missing evidence block `Release: ready`.

## 1. Configure the profile

`se_harness.py init` scaffolds `.se-harness/release.json`; edit it to contain
the repository's real commands and evidence requirements. Secrets and
credentials must never be embedded in commands or evidence — reference the
secret store or CI job by name instead.

```json
{
  "schema_version": 1,
  "name": "example-service",
  "categories": {
    "version": {
      "checks": [
        {"id": "version-consistency", "command": "python scripts/check_version.py", "description": "manifest, changelog and tag agree"}
      ]
    },
    "scope": {
      "evidence": ["release scope list reviewed by owner"]
    },
    "build": {
      "checks": [
        {"id": "clean-build", "command": "make build", "description": "build from clean checkout"}
      ]
    },
    "verify": {
      "checks": [
        {"id": "aggregate", "command": "make check", "description": "tests, typecheck, lint, contract gates"}
      ]
    },
    "security": {
      "checks": [
        {"id": "deps", "command": "make audit-deps", "description": "dependency vulnerability scan"}
      ]
    },
    "docs": {
      "checks": [
        {"id": "docs-links", "command": "make check-docs", "description": "docs links and shipped-state claims"}
      ],
      "evidence": ["release notes reviewed"]
    },
    "smoke": {
      "checks": [
        {"id": "smoke", "command": "make smoke", "description": "start artifact and run core happy path"}
      ]
    },
    "rollback": {
      "evidence": ["previous release/tag identified; rollback steps documented and owner-approved"]
    }
  }
}
```

Rules:

- Each category has `checks` (objects with unique `id` and `command`, optional
  `description`), `evidence` (non-empty list of strings) or both.
- Commands are non-interactive and copy the repository's real commands. Never
  list a script that does not exist.
- `release_plan.py` validates profile shape but never runs these commands.

## 2. Print the plan

```bash
python3 tools/release_plan.py plan --root . --profile .se-harness/release.json
python3 tools/release_plan.py plan --root . --format json   # machine-readable
```

The plan lists every category, its checks and evidence requirements, and any
`gaps` (missing/empty required categories). Exit code `0` means the profile was
read and the plan printed (even if gaps exist — gaps are listed and will block a
ready verdict). Exit code `2` means usage/profile error.

Run the selected checks in the repository's normal environment (locally or in
the release CI job). Record exact outcomes; a planner plan is not execution.

## 3. Write `.release-check.json`

```json
{
  "schema_version": 1,
  "version": "1.2.0",
  "verdict": "ready",
  "categories": {
    "version": {
      "status": "pass",
      "evidence": "package.json 1.2.0, CHANGELOG 1.2.0 and tag v1.2.0 agree",
      "checks": [
        {"id": "version-consistency", "status": "pass", "evidence": "check_version.py exit 0"}
      ]
    },
    "scope": {
      "status": "pass",
      "evidence": "5 changes listed in release notes; 2 deferred items recorded with triggers"
    },
    "build": {
      "status": "pass",
      "evidence": "make build exit 0 from clean worktree",
      "checks": [
        {"id": "clean-build", "status": "pass", "evidence": "make build exit 0"}
      ]
    },
    "verify": {
      "status": "pass",
      "evidence": "make check exit 0: 412 tests, typecheck, lint, contracts",
      "checks": [
        {"id": "aggregate", "status": "pass", "evidence": "make check exit 0"}
      ]
    },
    "security": {
      "status": "pass",
      "evidence": "no new advisories; secret scan clean",
      "checks": [
        {"id": "deps", "status": "pass", "evidence": "make audit-deps exit 0"}
      ]
    },
    "docs": {
      "status": "pass",
      "evidence": "release notes and README updated; docs links check passed",
      "checks": [
        {"id": "docs-links", "status": "pass", "evidence": "make check-docs exit 0"}
      ]
    },
    "smoke": {
      "status": "pass",
      "evidence": "artifact starts; POST /items -> 201, GET /items -> 200",
      "checks": [
        {"id": "smoke", "status": "pass", "evidence": "make smoke exit 0"}
      ]
    },
    "rollback": {
      "status": "pass",
      "evidence": "previous release v1.1.0 identified; image rollback and DB migration down-step documented"
    }
  },
  "residual_risk": "none known",
  "next_step": "obtain human approval, then tag v1.2.0, push and publish"
}
```

Record rules:

- Required keys: `schema_version` (`1`), `version`, `verdict` (`ready` or
  `not ready`), `categories`, plus non-empty strings `residual_risk` (use
  `"none known"` when clean) and `next_step`.
- Each required category is present, has `status` one of `pass`, `fail`,
  `skip`, `not_run`, and non-empty `evidence`.
- Every check id listed for that category in the profile appears in the
  record's `checks` with `status: "pass"` and non-empty `evidence`.
- A `ready` record with any category not `pass`, any check missing/failed/
  skipped/not run, any missing/empty required profile category, or missing
  evidence yields `Release: not ready` and exit code `1`.
- A record declaring `not ready` yields `Release: not ready` and exit code `1`
  (valid record, not ready to ship). Use `residual_risk` and `next_step` to
  state what is missing and the next action.
- Malformed JSON/schema/profile exits `2`.
- Do not edit a failing check to `pass`. Fix the cause, or record `not ready`
  with the blocker and next step.

## 4. Validate the record

```bash
python3 tools/release_plan.py validate .release-check.json \
  --root . --profile .se-harness/release.json
```

Output ends with exactly one of:

- `Release: ready` — record is consistent and complete; the tool also reminds
  you that human approval is required before tag, push, publish or deploy;
- `Release: not ready` — followed by the concrete blockers.

## 5. Human approval gate

A release agent stops here. Before tagging, pushing a tag, publishing a
package, deploying, or announcing:

1. present the validated `Release: ready` record to a human owner;
2. get explicit approval (record approval in your change tracker/PR; the
   record may include optional `approval: {required, approved_by, approved_at}`
   but validation never substitutes for approval);
3. perform only the approved release action, using the repository's normal
   publishing mechanism and credentials.

If approval is not granted, or a check fails after approval, return to the
record and mark it `not ready` (or fix and re-validate).

## 6. Release and post-release

1. Tag/publish/deploy only the approved version.
2. Run the smoke check against the released artifact/environment.
3. Verify the published artifact metadata and docs link.
4. Record the release URL/tag and final outcome in the tracker.
5. If something fails after publish, follow the documented rollback and open a
   follow-up with the evidence.

## Using the planner in CI

CI can run `plan` with `--format json` to confirm a profile still covers all
required categories, and `validate` on a committed release record to gate a
release job. Because `validate` exits `1` for not-ready/blocked and `0` only
for a valid ready record, the job can fail closed without ever running profile
commands itself.

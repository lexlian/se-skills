# Repository verification profile

Each repository describes its real commands and escalation triggers once in
`.change-verification.json` at the repository root (or pass `--profile FILE`).
The planner is language-agnostic: it matches paths/flags and never runs or
guesses commands. One small profile is enough for any stack.

## Schema

```json
{
  "schema_version": 1,
  "project": "example-notes",
  "checks": [
    {
      "id": "unit",
      "command": "npm run test:unit",
      "kind": "test",
      "cost": "targeted",
      "proves": "behaviour of changed modules",
      "when": {
        "paths": ["src/**", "tests/**"],
        "flags": ["coverage"]
      }
    }
  ],
  "layers": [
    {
      "name": "L1 unit",
      "when": "behavior in a module changed",
      "check": "unit"
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `schema_version` | Must be `1`. |
| `project` | Optional display name. |
| `checks[].id` | Unique non-empty id, also used as `Checks` label in the record. |
| `checks[].command` | Real non-interactive command to run; never executed by the planner. |
| `checks[].cost` | `targeted` (seconds), `package` (bounded), or `full` (aggregate/expensive). |
| `checks[].kind` | Optional label: `test`, `typecheck`, `lint`, `build`, `contract`, `docs`, `coverage`, `integration`, `aggregate`, etc. |
| `checks[].proves` | Optional one-line statement of what failure would mean. |
| `checks[].when` | Optional match conditions; fields are `paths` (globs), `flags` (risk labels) and `always` (boolean). Any match selects the check (OR). |
| `layers` | Optional human-readable layer map shown in the plan output. |

Path globs: `*` and `?` stay within one path segment; `**` spans directories.
A leading `**/` also matches root files (`**/*.md` matches `README.md`).
Paths are repository-relative POSIX paths.

Risk flags are explicit labels passed on the CLI:

```bash
python3 scripts/verify_plan.py plan --repo . --changed src/core/config.ts \
  --changed docs/contract.md --flag config --flag contract
```

Flags are case-insensitive and additive. Use a flag when semantic risk is not
inferable from a path (e.g. a one-line config change that changes a shipped
contract). Keep every trigger in the profile, not in prose rules.

## Creating a profile for a repository

1. Read the repository's own instructions and metadata: `AGENTS.md`,
   `CONTRIBUTING.md`, `docs/testing-strategy.md` or equivalent, `package.json`
   scripts, `Makefile`/`justfile`, `pyproject.toml`, `Cargo.toml`, `go.mod`, CI
   workflow files and existing `verify*`/`check*` scripts.
2. List the real non-interactive commands, cheapest first. Record what each
   proves and whether it is `targeted`, `package` or `full`.
3. Map path globs to each check. Put expensive/aggregate checks behind explicit
   shared-seam/contract/full triggers or paths such as shared core directories.
4. Add `docs`/`contract` checks for the surfaces the repo actually owns; do not
   invent doc gates it does not have. If no check exists for a changed surface,
   that is a verification gap to report, not a fictional command.
5. Commit the profile with the repository so future changes share one source of
   truth. For an ad-hoc check on a repository without a profile, pass
   `--profile` pointing at a temporary profile file.

Typical mapping (use only commands the repository actually exposes):

| Stack | Common commands |
|---|---|
| Node/TypeScript | package scripts such as `npm/pnpm/bun run test`, `... typecheck`, `... lint`, `... verify:*`; aggregate `verify:all` only for shared seams |
| Python | `pytest tests/unit/test_x.py`, `python -m pytest`, `ruff check`, `mypy`, project task runner `check` |
| Go | `go test ./path/...`, `go vet ./...`, `go build ./...` |
| Rust | `cargo test -p pkg`, `cargo check`, `cargo clippy` |

## Running the planner

```bash
python3 scripts/verify_plan.py plan \
  --repo . \
  --profile .change-verification.json \
  --changed src/notes.ts \
  --changed tests/notes.test.ts \
  --mode change \
  [--flag contract] [--json]
```

- `--changed` is repeatable; `--changed-file FILE` reads one path per line
  (blank lines and `#` comments ignored). Paths must stay inside `--repo`.
- `--mode change|bugfix|refactor|docs` changes the proof requirement; default
  `change`. Use `bugfix` for bug fixes, `refactor` for unchanged-behaviour moves
  and `docs` for docs-only edits.
- `--json` prints `schema_version`, `project`, `profile`, `mode`, `changed`,
  `flags`, `selected[]` (with `id`, `command`, `kind`, `cost`, `proves`,
  `reason`), `not_selected[]`, `escalated`, `proof` and `verdict_rule`.
- Exit codes: `0` plan printed, `2` usage/profile/changed-path error. Missing
  profile prints an actionable error; the skill tells you to create one from
  this reference.

## Example: Node/TypeScript

```json
{
  "schema_version": 1,
  "project": "example-notes",
  "checks": [
    {"id": "unit", "command": "npm run test:unit", "kind": "test", "cost": "targeted",
     "proves": "changed behaviour", "when": {"paths": ["src/**", "tests/**"]}},
    {"id": "typecheck", "command": "npm run typecheck", "kind": "typecheck", "cost": "targeted",
     "when": {"paths": ["src/**"]}},
    {"id": "lint", "command": "npm run lint", "kind": "lint", "cost": "targeted",
     "when": {"paths": ["src/**", "scripts/**"]}},
    {"id": "contract", "command": "npm run verify:contracts", "kind": "contract", "cost": "package",
     "when": {"paths": ["src/core/**", "docs/contract.md"], "flags": ["contract", "config", "schema"]}},
    {"id": "docs", "command": "npm run verify:docs", "kind": "docs", "cost": "targeted",
     "when": {"paths": ["docs/**", "README.md"], "flags": ["contract", "config"]}},
    {"id": "verify-all", "command": "npm run verify:all", "kind": "aggregate", "cost": "full",
     "when": {"paths": ["src/core/**"], "flags": ["shared-seam", "contract", "config", "full"]}}
  ]
}
```

## Example: Python

```json
{
  "schema_version": 1,
  "project": "ledger",
  "checks": [
    {"id": "unit", "command": "pytest -q tests/unit", "kind": "test", "cost": "targeted",
     "when": {"paths": ["ledger/**", "tests/unit/**"]}},
    {"id": "typecheck", "command": "mypy ledger", "kind": "typecheck", "cost": "targeted",
     "when": {"paths": ["ledger/**"]}},
    {"id": "lint", "command": "ruff check ledger tests", "kind": "lint", "cost": "targeted",
     "when": {"paths": ["ledger/**", "tests/**"]}},
    {"id": "contract", "command": "python scripts/check_contracts.py", "kind": "contract", "cost": "package",
     "when": {"paths": ["ledger/config.py", "docs/contract.md"], "flags": ["contract", "config"]}},
    {"id": "verify-all", "command": "make check", "kind": "aggregate", "cost": "full",
     "when": {"paths": ["ledger/core/**"], "flags": ["shared-seam", "full"]}}
  ]
}
```

The commands above are templates. Always copy the repository's actual scripts;
if a script does not exist, do not add it to the profile as if it did.

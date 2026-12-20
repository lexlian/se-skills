# Repository design-change profile

Each repository describes its real architecture sources, design sources,
shared-fact owners and checks once in `.ui-design-change.json` at the repository
root (or pass `--profile FILE`). The planner is language-agnostic: it matches
changed paths/flags and never runs or guesses commands. The same profile works
for a server-rendered admin console, a React/Vue SPA, a desktop app, a design
system package or a documentation mock-up set.

## Schema

```json
{
  "schema_version": 1,
  "project": "example-portal",
  "gates": {
    "information_model": {
      "sources": [
        "docs/architecture.md",
        "docs/domain-model.json",
        "docs/openapi.json",
        "docs/information-architecture.md",
        "src/ui/manifest.json"
      ],
      "notes": "Screen manifest rows map each route to entity, capability and endpoints."
    },
    "design_source": {
      "sources": [
        "docs/mockups/portal.html",
        "docs/information-architecture.md",
        "src/ui/manifest.json"
      ]
    },
    "style_consistency": {
      "sources": [
        "docs/design-system.md",
        "src/styles/tokens.css",
        "src/ui/components.mjs",
        "docs/mockups/portal.html"
      ]
    }
  },
  "owners": [
    {
      "fact": "tokens",
      "source": "src/styles/tokens.css",
      "mirrors": ["docs/mockups/portal.html"],
      "sync": {
        "direction": "app->mockup",
        "command": "npm run sync:mockup",
        "check": "npm run verify:mockup"
      }
    },
    {
      "fact": "screen manifest and IA",
      "source": "src/ui/manifest.json",
      "mirrors": ["docs/information-architecture.md"],
      "sync": {
        "direction": "app->mockup",
        "command": "npm run sync:mockup",
        "check": "npm run verify:mockup"
      }
    }
  ],
  "checks": [
    {
      "id": "model",
      "command": "npm run verify:model",
      "kind": "model",
      "gate": "information_model",
      "cost": "targeted",
      "proves": "screen manifest, UI and mock-up use architecture-owned entities, capabilities and API operations",
      "when": {
        "paths": ["src/ui/**", "docs/mockups/**", "docs/openapi.json"],
        "flags": ["model", "screen"]
      }
    },
    {
      "id": "unit",
      "command": "npm run test:unit",
      "kind": "test",
      "gate": "cross-cutting",
      "cost": "targeted",
      "proves": "rendered UI/data behavior for the touched screen",
      "when": {"paths": ["src/ui/**", "tests/**"]}
    },
    {
      "id": "style",
      "command": "npm run verify:style",
      "kind": "style",
      "gate": "style_consistency",
      "cost": "targeted",
      "proves": "tokens, primitives and theme parity have no app-local dialect",
      "when": {
        "paths": ["src/ui/**", "src/styles/**", "docs/mockups/**"],
        "flags": ["style", "tokens", "theme"]
      }
    },
    {
      "id": "mockup",
      "command": "npm run verify:mockup",
      "kind": "mockup",
      "gate": "design_source",
      "cost": "package",
      "proves": "managed mock-up contract (tokens, screen identity) matches the app",
      "when": {
        "paths": ["docs/mockups/**", "src/ui/manifest.json"],
        "flags": ["mockup", "design-source"]
      }
    },
    {
      "id": "a11y",
      "command": "npm run verify:a11y",
      "kind": "a11y",
      "gate": "style_consistency",
      "cost": "package",
      "proves": "static accessibility and semantic checks for changed UI",
      "when": {
        "paths": ["src/ui/**", "docs/mockups/**"],
        "flags": ["a11y"]
      }
    },
    {
      "id": "docs",
      "command": "npm run verify:docs",
      "kind": "docs",
      "gate": "design_source",
      "cost": "targeted",
      "proves": "doc links, design surfaces and shipped-state claims are current",
      "when": {"paths": ["docs/**", "README.md"]}
    },
    {
      "id": "verify-all",
      "command": "npm run verify:all",
      "kind": "aggregate",
      "gate": "cross-cutting",
      "cost": "full",
      "proves": "aggregate static, unit, contract, mock-up, style, a11y and docs chain",
      "when": {
        "paths": ["src/ui/manifest.json", "src/styles/tokens.css"],
        "flags": ["shared-seam", "full", "theme-contract", "manifest-contract"]
      }
    }
  ],
  "layers": [
    {"name": "Gate 1 — information model", "when": "screen/field/action/state", "check": "model"},
    {"name": "Gate 2 — design source", "when": "mock-up/IA/manifest/docs changed", "check": "mockup, docs"},
    {"name": "Gate 3 — style", "when": "screen/token/theme/component changed", "check": "style, a11y"},
    {"name": "Cross-cutting", "when": "source or tests changed", "check": "unit"},
    {"name": "Aggregate", "when": "shared manifest/theme contract or release surface", "check": "verify-all"}
  ]
}
```

### Field reference

| Field | Rules |
|---|---|
| `schema_version` | Must be `1`. |
| `project` | Optional display name. |
| `gates` | Required object with exactly the three keys `information_model`, `design_source`, `style_consistency`. Each has `sources`: a non-empty list of repository-relative files, directories or globs; optional `notes` string. |
| `owners[]` | Optional list of shared-fact owners. `fact` is a unique non-empty label; `source` is the single owning path/glob; optional `mirrors[]`; optional `sync{direction, command, check?}`; optional `notes`. |
| `owners[].sync.direction` | One of `app->mockup`, `mockup->app`, `bidirectional`. Follow the repository's documented direction; never hand-copy the other way. |
| `checks[].id` | Unique non-empty id, also used as the `Checks` label in a record. |
| `checks[].command` | Real non-interactive command; never executed by the planner. |
| `checks[].gate` | Required: `information_model`, `design_source`, `style_consistency` or `cross-cutting`. Groups selected checks under the three gates. |
| `checks[].cost` | `targeted` (seconds), `package` (bounded) or `full` (aggregate/expensive). |
| `checks[].kind` | Optional label: `model`, `contract`, `test`, `typecheck`, `lint`, `style`, `mockup`, `a11y`, `browser`, `docs`, `build`, `aggregate`, etc. |
| `checks[].proves` | Optional one-line statement of what failure would mean. |
| `checks[].when` | Optional match conditions: `paths` (globs), `flags` (risk labels), `always` (boolean). Any match selects the check (OR). |
| `layers[]` | Optional human-readable layer map shown in plan output (`name`, `when`, `check`). |

Path globs: `*` and `?` stay within one path segment; `**` spans directories.
A leading `**/` also matches root files (`**/*.md` matches `README.md`). Paths
and patterns in the profile are repository-relative POSIX paths. The planner
warns when a gate/owner source path or owner mirror is missing on disk; treat
that as a stale profile to fix, not as permission to skip the gate.

Risk flags are explicit labels passed on the CLI. They are case-insensitive and
additive. Use them when semantic risk is not inferable from a path (e.g. a
one-line token change that alters every theme). Typical flags: `model`,
`screen`, `copy`, `tokens`, `theme`, `style`, `mockup`, `design-source`,
`a11y`, `shared-seam`, `full`.

## Profile doctor and starter profile

Run the doctor after creating or editing a profile, and before trusting a plan
on a new repository:

```bash
python3 scripts/design_plan.py profile --repo .
python3 scripts/design_plan.py profile --repo . --json
# exit 0 = valid; exit 1 = doctor findings (errors); exit 2 = usage/load error
```

The doctor is static and never executes profile commands. It reports:

- schema errors from the same validator the planner uses;
- missing gate `sources`, owner `source`/`mirrors`, and layer references to
  unknown check ids;
- unreachable checks: a check with no `when` condition, or one whose path/flag
  conditions cannot select it, plus a warning when checks are reachable only via
  risk flags rather than changed paths;
- gate coverage: every design gate must have at least one check in the profile;
- command targets it can verify statically: package-manager script names
  (`npm run <name>`, `pnpm run`, `bun run`, `yarn`), local script/file paths
  (`node scripts/x.ts`, `python scripts/x.py`, `bash scripts/x.sh`), and
  `make`/`just` targets; shell/env-prefixed commands are unwrapped. Commands it
  cannot resolve statically (e.g. `pnpm --filter pkg test`, `pytest`) are
  reported as `[unverified]`, not as errors;
- warnings for checks that share a command or omit `proves`.

To bootstrap a profile instead of writing it by hand:

```bash
python3 scripts/design_plan.py profile init --repo .          # refuses to overwrite
python3 scripts/design_plan.py profile init --repo . --force  # overwrite
python3 scripts/design_plan.py profile init --repo . --profile config/design.json
```

`init` detects existing docs/design sources and owners, derives check ids,
gates, costs and `when` conditions from `package.json` scripts (or
`Makefile`/`justfile` targets, or `scripts/verify*`/`check*` files) and writes
a starter profile. It deliberately leaves `layers` empty, marks gate notes as
TODO and includes only commands it found in the repository; edit the
placeholders, run the doctor, and commit the result. A starter profile can
still be invalid (for example a gate with no discovered check); the doctor and
`profile init` warnings tell you what to add.

## Creating a profile for a repository

1. Optionally run `profile init --repo .` to discover sources and commands,
   then edit the result; or read the repository's own instructions and
   metadata: `AGENTS.md`,
   `CONTRIBUTING.md`, design/architecture docs, `docs/design/**`, ADRs,
   `package.json` scripts, `Makefile`/`justfile`, `pyproject.toml`,
   `Cargo.toml`, `go.mod`, CI workflow files and existing `verify*`/`check*`
   scripts.
2. Find the real sources for each gate:
   - **information model:** architecture overview, component design, domain
     model/schema, API spec/handlers/generated client, screen manifest/IA;
   - **design source:** reference mock-ups, widget/component specimens, owning
     design/IA docs, manifest;
   - **style:** design-system doc, token/theme files, shared primitive library,
     source-consistency/a11y rules.
3. Record shared facts in `owners`, marking what is synced and in which
   direction. If there is no sync tool, omit `sync`; the owner still tells the
   workflow where truth lives.
4. List the real non-interactive commands cheapest-first. Record what each
   proves, which gate it supports and whether it is `targeted`, `package` or
   `full`. Map path globs and risk flags to each check. Put expensive aggregate
   checks behind shared manifest/theme/contract/release triggers.
5. Do not invent a command or gate the repository does not have. If no check
   exists for a surface, report that as a gap in the record and, when the drift
   recurs, add a deterministic check rather than relying on prose.
6. Run `profile --repo .` until it reports `Status: ok` with no errors (resolve
   warnings where they matter), then commit the profile with the repository so
   future changes share one source of truth. For an ad-hoc check on a repo
   without a profile, pass `--profile` pointing at a temporary profile file.

### Mapping common stacks

Use only commands the repository actually exposes:

| Surface | Typical control |
|---|---|
| Architecture/API compliance | Schema/OpenAPI/client contract test, manifest/model validation, generated-client check |
| Mock-up/design source | Sync/check script for tokens/screen identity plus doc/link and specimen checks |
| Style consistency | Token/source dialect lint, shared-primitive tests, theme parity check, a11y lint |
| Behavior | Targeted component/unit test, typecheck/build |
| Rendered flow | Browser/e2e test or headless walk when the flow warrants |
| Docs/shipped claims | Doc-surface, links, shipped-state and release docs checks |
| Aggregate | Repo's full check chain only when a shared contract/theme/manifest/release moved |

Example commands by stack (templates — copy real scripts from the repo):

- **Node/TypeScript:** `npm run verify:model`, `npm run test:unit`,
  `npm run typecheck`, `npm run verify:style`, `npm run verify:mockup`,
  `npm run verify:docs`, `npm run verify:all`.
- **Python:** `pytest tests/unit/test_ui.py`, `python scripts/check_model.py`,
  `python scripts/check_style.py`, `python scripts/check_docs.py`,
  `make check`.
- **Go/Rust/Java desktop or web UI:** package test/build commands plus custom
  model/contract/style/doc scripts; keep full builds/aggregates behind shared
  contract triggers.

## Modes

`--mode` changes the proof requirement printed by the planner and the record's
`mode` field; it does not waive any gate:

- `design` (default): new/changed screen, panel, field, action, navigation, IA
  or multi-layer UI change. All three gates must be evidenced.
- `mockup`: design source/mock-up-only change. Do not claim shipped UI changed;
  still map to architecture/API and style contract.
- `token`: token/theme/shared primitive/component change.
- `copy`: copy, label, status or state-only change.
- `a11y`: accessibility or responsive change.

## Running the planner

```bash
# Validate the profile first when onboarding or after editing it.
python3 scripts/design_plan.py profile --repo .

python3 scripts/design_plan.py plan \
  --repo . \
  --profile .ui-design-change.json \
  --changed src/ui/screens.mjs \
  --changed docs/mockups/portal.html \
  --flag model \
  --mode design \
  [--json]
```

- `--changed` is repeatable; `--changed-file FILE` reads one path per line
  (blank lines and `#` comments ignored). Paths must stay inside `--repo`.
- `--mode design|mockup|token|copy|a11y` changes the proof requirement; default
  `design`.
- `--json` prints `schema_version`, `project`, `profile`, `mode`, `changed`,
  `flags`, `selected[]` (with `id`, `command`, `kind`, `gate`, `cost`,
  `proves`, `reason`), `not_selected[]`, `escalated`, `gates[]` (questions,
  sources, selected checks, missing sources), `owners`, `profile_gaps`,
  `proof`, `verdict_rule` and `layers`.
- Exit codes: `0` plan printed, `2` usage/profile/changed-path error. Missing
  profile prints an actionable error; create one from this reference.

`plan` shows each gate even when no check matched it, and lists a warning when
a gate has no check defined in the profile, a source/owner path is missing, or
no checks matched the change at all. Those are profile gaps to close. If a gate
selected no check, you still owe explicit evidence for that gate in the record
rather than silently dropping it.

## Example: Python service with server-rendered templates

```json
{
  "schema_version": 1,
  "project": "ledger-ui",
  "gates": {
    "information_model": {
      "sources": ["docs/architecture.md", "docs/domain-model.md", "docs/openapi.yaml", "templates/manifest.json"]
    },
    "design_source": {
      "sources": ["docs/mockups/ledger.html", "docs/ia.md", "templates/manifest.json"]
    },
    "style_consistency": {
      "sources": ["docs/design-system.md", "static/tokens.css", "templates/_components.html"]
    }
  },
  "owners": [
    {"fact": "tokens", "source": "static/tokens.css", "mirrors": ["docs/mockups/ledger.html"],
     "sync": {"direction": "app->mockup", "command": "python scripts/sync_mockup.py", "check": "python scripts/verify_mockup.py"}}
  ],
  "checks": [
    {"id": "model", "command": "python scripts/verify_model.py", "kind": "model", "gate": "information_model",
     "cost": "targeted", "proves": "manifest and UI fields exist in the domain/API contract",
     "when": {"paths": ["templates/**", "docs/mockups/**"], "flags": ["model", "screen"]}},
    {"id": "style", "command": "python scripts/verify_style.py", "kind": "style", "gate": "style_consistency",
     "cost": "targeted", "proves": "templates use tokens/primitives in all themes",
     "when": {"paths": ["templates/**", "static/**", "docs/mockups/**"], "flags": ["style", "tokens", "theme"]}},
    {"id": "docs", "command": "python scripts/verify_docs.py", "kind": "docs", "gate": "design_source",
     "cost": "targeted", "proves": "design/IA docs and links are current",
     "when": {"paths": ["docs/**", "README.md"]}},
    {"id": "tests", "command": "pytest -q tests/ui", "kind": "test", "gate": "cross-cutting",
     "cost": "targeted", "when": {"paths": ["templates/**", "tests/ui/**"]}}
  ]
}
```

Always copy actual repository commands; if a script does not exist, do not add
it to the profile as if it did.

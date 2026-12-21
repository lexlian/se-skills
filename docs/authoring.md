# Authoring skills and evals

This repository keeps judgement in skills, deterministic checks in scripts,
repository commands in profiles, and eval fixtures in-tree. Use this page when
adding or changing a skill.

## When to add a skill

Add a skill only when a phase has:

- a distinct trigger a router can match;
- a distinct artifact or verdict;
- judgement/sequencing that cannot be reduced to a deterministic check.

Do not duplicate an existing phase (QA vs coverage vs per-change proof, or
reconciliation vs refactoring). Route it from `AGENTS.md` and say what it is
*not* for in its description.

## Skill layout

```text
skills/<name>/                    # core; extras live in extras/<name>/
  SKILL.md                        # frontmatter + workflow + guardrails
  references/<topic>.md           # deep detail loaded only when needed
  scripts/<tool>                  # deterministic helpers, dependency-free
  templates/<file>                # copyable skeletons
  evals/
    evals.json                    # frozen prompts / expectations / fixture files
    rubric.md                     # grading rubric for model runs
    fixtures/<fixture>/...        # checked-in inputs for evals
    fixture-baseline.sha256       # hashes of every file under fixtures/
    check_eval.js                 # optional run-dir checker
```

### `SKILL.md` frontmatter

```yaml
---
name: <directory-name>
description: <trigger-oriented description; say when to use and when not to>
license: MIT
metadata:
  version: "1.0.0"
---
```

- `name` must equal the directory name.
- `license` must be `MIT`.
- `metadata.version` must be SemVer; bump it for substantive changes.
- Keep `description` focused on discovery: what the skill does, concrete
  user phrasings, and its boundary.
- Start the body with the core insight and a compact workflow. Move templates
  and traps to `references/` and link them with relative Markdown links that
  resolve to files in the skill directory.
- Keep the skill's scripts path-independent: resolve paths from arguments or
  `Path(__file__)`, never a personal home path. Show users how to set
  `SKILL_DIR` to the installed skill directory rather than hard-coding one.

### Portability and neutrality rules

The validator rejects these patterns in skills and evals:

- private project names or ticket IDs from a specific codebase;
- absolute home directories (`/Users/<name>`, `/home/<name>`, `C:\Users\...`);
- dead workspace paths or private CI commands that only exist in another
  repository;
- specific personal identities or host assumptions.

Also avoid:

- presenting one tracker as mandatory — say "the repository's tracker (e.g.,
  beads, GitHub Issues, Jira)" and keep CLI commands in a labelled adapter
  example;
- language/framework commands as universal requirements (use profiles);
- prose rules where a deterministic script or gate would be stronger.

### Deterministic scripts

- Prefer Python 3 standard library or Node built-ins; no network, no package
  install.
- Never mutate a repository while planning/inspecting.
- Include a selftest (`scripts/selftest.py` or `scripts/selftest.mjs`) when the
  script has non-trivial logic. `se_harness.py check` discovers and runs every
  `selftest.py` / `selftest.mjs` under `skills/*/scripts` and
  `extras/*/scripts`.
- Shell scripts must pass `bash -n`.

## Eval contract

`evals/evals.json`:

```json
{
  "skill_name": "<directory-name>",
  "evals": [
    {
      "id": 0,
      "name": "short-slug",
      "prompt": "A realistic request that points at a repo-relative fixture path.",
      "expected_output": "The artifact and verdict a strong run should produce.",
      "expectations": ["Concrete, verifiable statement.", "Another statement."],
      "files": [
        "skills/<name>/evals/fixtures/<fixture>/README.md"
      ]
    }
  ]
}
```

Rules enforced by `python3 tools/se_harness.py validate`:

1. `skill_name` equals the skill directory name; eval ids are unique integers;
   names are unique slugs; prompts, expected outputs and expectations are
   non-empty.
2. `files` is non-empty, every entry is a repo-relative path that exists and
   lives under that skill's `evals/fixtures/`; prompts and expectations contain
   no home-directory paths.
3. `evals/rubric.md` exists and is substantive (>= 200 characters).
4. `evals/fixtures/` exists with at least one file, and
   `evals/fixture-baseline.sha256` lists **every** file under `fixtures/` with
   its SHA-256 and exact relative path (`fixtures/...`). No unlisted files, no
   missing files, no hash drift.
5. Fixture files must be self-contained and dependency-free where possible.
   They must not refer to dead external workspaces. CI does not call a model;
   fixtures are for frozen model runs and for any deterministic checkers.
6. If a fixture needs a checker, add `evals/check_eval.js` (or Python
   equivalent) and document its usage. Checkers must also be fixture-generic,
   not tied to a private project.

Regenerate the baseline after every fixture change:

```bash
cd skills/<name>/evals
find fixtures -type f | sort | xargs shasum -a 256 > fixture-baseline.sha256
```

## Tools

`tools/se_harness.py` commands:

| Command | Purpose |
|---|---|
| `list` | List core skills and extras with version and description. |
| `validate` | Static repo contract: docs, skills, translations, frontmatter, links, portability, eval schema, fixture baselines, profiles, syntax. |
| `check` | `validate` + executable selftests + JS/Python syntax + unit tests. |
| `init DIR` | Install/merge harness into a project safely and idempotently. |
| `doctor DIR` | Verify an installation against `.se-harness.json`. |

`tools/release_plan.py` has `plan` and `validate`; it never executes profile
commands. Profile templates live in `tools/profiles/`.

## Unit tests

Harness changes need tests under `tests/`. Tests use `tempfile` and never
modify the checkout. They cover validation, translation pairs/links/code-fence
parity, init/merge/update/doctor, release plan gaps and record validation. Run
`python3 tools/se_harness.py check`.

When adding or changing reader docs or skills, keep the Simplified Chinese
sidecars and language links in sync as described in
[docs/translations.md](translations.md).

## Release the repository

Follow [docs/playbooks/release.md](playbooks/release.md). Update `CHANGELOG.md`
and any bumped skill versions, run `python3 tools/se_harness.py check`, fill
`.release-check.json`, validate it, then obtain human approval before tag,
push, publish or deploy.

# Adoption

English | [简体中文](adoption.zh-CN.md)

`se_harness.py init` installs the portable harness into an existing repository
without requiring it to be written in any particular language. It is
idempotent and never clobbers user content or locally modified installs.

## Requirements

- Python 3.10+ to run the harness tools.
- Node 20+ only if you want to run the JavaScript selftests/fixtures in the
  harness checkout; the installed skills are instructions plus optional
  Python/Node scripts.

## Install into a project

```bash
# from the se-skills checkout
python3 tools/se_harness.py init /path/to/your-project

# include the optional extras (for example conda-to-uv)
python3 tools/se_harness.py init /path/to/your-project --with-extras

# choose the project skills directory your agent reads
# (for example .agents/skills, .claude/skills or .opencode/skills)
python3 tools/se_harness.py init /path/to/your-project --skills-dir .claude/skills

# inspect what is installed and whether anything drifted
python3 tools/se_harness.py doctor /path/to/your-project
```

`init` prints what it added, updated, kept or skipped.

## What `init` writes

| Path in the target repo | Behavior |
|---|---|
| `AGENTS.md` | Created from the portable harness rules, or appended/merged using only the managed `se-harness:project` block. Existing user content is preserved. The source repo's optional `se-harness:local` block is stripped. Broken/partial markers are reported and the file is left untouched. |
| `.agents/skills/<name>/` | Core skills copied without their `evals/` tree. With `--with-extras`, extras are installed too. An existing non-empty directory not recorded in the manifest is treated as unmanaged and left untouched. |
| `.change-verification.json` | Starter profile from `tools/profiles/change-verification.json`, only if missing. |
| `.ui-design-change.json` | Starter profile from `tools/profiles/ui-design-change.json`, only if missing. |
| `.se-harness/release.json` | Starter release profile from `tools/profiles/release.json`, only if missing. |
| `.se-harness.json` | Install manifest: schema version, skills directory, skill versions and SHA-256 of every installed file. |

The starter profiles are skeletons: edit the commands to the repository's real
scripts before relying on them. The skills explicitly instruct agents to report
a missing check rather than invent one.

## Update behavior

Re-running `init` after pulling a newer `se-skills`:

- an installed file whose current hash still matches the manifest is updated
  from the source skill;
- a file modified locally (hash differs from the manifest) is **kept** and
  reported as modified; the harness does not overwrite it;
- an unmanaged file or directory not recorded in `.se-harness.json` is kept
  and reported as a conflict;
- obsolete files that were installed by the harness and are still unmodified
  are removed; modified obsolete files are kept and reported;
- the managed project block in `AGENTS.md` is replaced; all other content is
  untouched;
- existing profiles are never overwritten.

To adopt an upstream change to a locally modified skill file, merge it by hand
(or remove the modified file from the skill directory and re-run `init`). To
reset an entire skill, delete its installed directory, remove its entry under
`skills` in `.se-harness.json`, and re-run `init`.

## Doctor

`doctor` checks:

- `.se-harness.json` exists, parses and matches the installed layout;
- every manifest-listed file exists with the recorded hash (modified or
  missing files are errors);
- installed `SKILL.md` frontmatter matches the manifest name/version;
- `AGENTS.md` contains a well-formed managed project block;
- the three starter profiles exist and parse as JSON;
- unexpected files inside installed skill directories are reported as warnings.

Exit code is `0` when healthy and `1` when any error is found.

## Configuring profiles

- **Per-change verification:** `.change-verification.json` (see
  `skills/change-verification/references/repo-profile.md`). Plan with
  `python3 .agents/skills/change-verification/scripts/verify_plan.py plan --repo . --changed <path>`.
- **UI design changes:** `.ui-design-change.json` (see
  `skills/ui-design-change/references/repo-profile.md`). Check with
  `python3 .agents/skills/ui-design-change/scripts/design_plan.py profile --repo .`.
- **Release readiness:** `.se-harness/release.json` (see
  [playbooks/release.md](playbooks/release.md)). Plan with
  `python3 tools/release_plan.py plan --root .`.

Keep profiles committed with the repository so every agent and CI job reads the
same commands. Do not put fabricated commands into a profile; a missing check
is a gap to report.

## Optional local-environment block

The published `AGENTS.md` ships without a local-environment block. If your
repository carries machine-specific notes (local-only paths, CPU architecture,
a local proxy), keep them in a separate, uncommitted
`<!-- se-harness:local:start --> ... <!-- se-harness:local:end -->` block:
`init` strips that block when copying the rules and never requires it. Keep
portable rules out of it, and do not publish it.

## Uninstall

1. Delete the installed skill directories (or the whole skills dir if nothing
   else lives there) and `.se-harness.json`.
2. Remove the `<!-- se-harness:project:start --> ... <!-- se-harness:project:end -->`
   block (and the appended `## Project profile` heading if it is now empty)
   from `AGENTS.md`.
3. Delete any profiles you no longer want (`.change-verification.json`,
   `.ui-design-change.json`, `.se-harness/release.json`).
4. Leave `.release-check.json` records in place if they are part of your
   release history.

## Keeping the harness checkout healthy

```bash
python3 tools/se_harness.py validate
python3 tools/se_harness.py check
```

`validate` is static and fast; `check` adds skill selftests, script syntax
checks and the harness unit tests. Both run offline in CI.

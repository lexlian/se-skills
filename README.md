# se-skills

[![CI](https://github.com/lexlian/se-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/lexlian/se-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

English | [简体中文](README.zh-CN.md)

**se-skills** is a portable **software-engineering harness for AI coding agents**:
one `AGENTS.md` router rule set, eight phase skills, deterministic checks,
repo-local profiles, fixture-backed evals, and a release-readiness planner.

The goal is to ship correct, maintainable software quickly with minimal human
intervention. Agents do the work; evidence decides when it is done.

```text
AGENTS.md  →  routes a task to one phase skill  →  skill judgement + sequencing
profiles   →  the repository's real commands     →  deterministic tools + checks
evals      →  frozen prompts, fixtures, rubric    →  keeps skills honest in CI
```

## Why se-skills?

- **Portable by contract.** Markdown skills and dependency-free scripts stay
  tracker-neutral, carry no personal paths or machine settings, and validate
  their own portability.
- **Deterministic gates.** Static validation, fixture hashes, executable
  selftests and unit tests run offline; CI never calls a model.
- **Evidence over assertions.** Changes end with `Verification: verified` or
  `Verification: not verified`; releases end with `Release: ready` or
  `Release: not ready` and still need human approval.
- **Bilingual and agent-readable.** English sources ship with Simplified
  Chinese sidecars whose language links and fenced code blocks are checked for
  parity.

## What is in the harness

| Area | Skill / asset | What it owns |
|---|---|---|
| Design | [`design-code-reconcile`](skills/design-code-reconcile/SKILL.md) | One-page pre-code design brief, design ⇄ code audit, recorded decisions, tracker handoff |
| UI design | [`ui-design-change`](skills/ui-design-change/SKILL.md) | Screen → entity/capability/endpoint map, design-source and style contract, verdict record |
| Coding & fixes | [`change-verification`](skills/change-verification/SKILL.md) | Per-change proof selection, bug reproduction, checks, `Verification: verified / not verified` |
| Refactoring | [`refactor-programme`](skills/refactor-programme/SKILL.md) | As-built audit, `file:line` findings, owner decisions, equivalence-gated waves |
| Independent QA | [`blackbox-qa`](skills/blackbox-qa/SKILL.md) | Documentation-driven passes over a running API/CLI/UI, frozen findings, one-command repros |
| Coverage | [`coverage-programme`](skills/coverage-programme/SKILL.md) | Honest baseline, risk-based goal and enforced floor, ratchet, behavioural gap tests |
| Code gates | [`enhance-code-gates`](skills/enhance-code-gates/SKILL.md) | Mine closed issues for recurring root causes and ship proven static or semantic gates |
| Harness retro | [`session-efficiency-retro`](skills/session-efficiency-retro/SKILL.md) | Evidence-based session-cost review, ranked harness edits, proof metrics |
| Release | [release playbook](docs/playbooks/release.md) + [`tools/release_plan.py`](tools/release_plan.py) | Profile-driven release check plan and `Release: ready / not ready` record validation |
| Extra (opt-in) | [`extras/conda-to-uv`](extras/conda-to-uv/SKILL.md) | Prove a conda → uv migration before removing the old environment |

There is deliberately **no generic "write code" skill**: `AGENTS.md` owns the
coding loop and `design-code-reconcile` / `change-verification` supply the
design brief and proof discipline. Testing is split by concern, not duplicated:
per-change proof → `change-verification`; independent QA → `blackbox-qa`;
project-wide coverage → `coverage-programme`; recurrence prevention →
`enhance-code-gates`.

## Quick start

Requirements: Python 3.10+; Node 20+ for the JavaScript selftests/evals.

```bash
git clone https://github.com/lexlian/se-skills.git
cd se-skills

python3 tools/se_harness.py list       # list skills and extras
python3 tools/se_harness.py validate   # static contract, portability, eval & fixture checks
python3 tools/se_harness.py check      # validate + deterministic selftests + unit tests
```

## Adopt it in a repository

```bash
python3 /path/to/se-skills/tools/se_harness.py init /path/to/your-project
# optional
python3 /path/to/se-skills/tools/se_harness.py init /path/to/your-project --with-extras
python3 /path/to/se-skills/tools/se_harness.py doctor /path/to/your-project
```

`init` is safe and idempotent:

- creates or merges a managed `<!-- se-harness:project:start -->` block in
  `AGENTS.md` — content outside the block is never touched and a partial or
  broken marker is reported instead of guessed;
- installs core skills to `.agents/skills/<name>/` (fixtures/evals are not
  copied into consumer repos);
- scaffolds missing `.change-verification.json`, `.ui-design-change.json` and
  `.se-harness/release.json` profiles from `tools/profiles/`;
- records installed file hashes in `.se-harness.json`;
- never overwrites a locally modified skill file or an unmanaged skill
  directory. Re-running `init` updates only files whose installed hash is
  unchanged and reports anything it skipped.

See [docs/adoption.md](docs/adoption.md) for the layout, profile setup,
updates and uninstall notes.

## Lifecycle

[`docs/lifecycle.md`](docs/lifecycle.md) maps each phase — design, coding,
fix, testing, QA, refactoring, coverage, gates, release, harness retro — to its
route, required evidence and exit verdict. Every completed change ends with an
explicit `Verification: verified` or `Verification: not verified`; release
readiness ends with `Release: ready` or `Release: not ready` and still requires
a human approval gate before tag, push, publish or deploy.

## Release planning

[`tools/release_plan.py`](tools/release_plan.py) is profile-driven and never
executes commands. It selects the checks for the eight required categories
(`version`, `scope`, `build`, `verify`, `security`, `docs`, `smoke`,
`rollback`) and validates `.release-check.json` records. Any gap, failure,
skip or missing evidence blocks `Release: ready`.

```bash
python3 tools/release_plan.py plan --root . --profile .se-harness/release.json
python3 tools/release_plan.py validate .release-check.json \
  --root . --profile .se-harness/release.json
```

The full runbook is in [docs/playbooks/release.md](docs/playbooks/release.md).

## Repository layout

```text
AGENTS.md                  portable router + coding loop + project/local blocks
skills/<name>/             SKILL.md, references/, scripts/, templates/, evals/
extras/<name>/             optional, not installed by default
tools/se_harness.py        list | validate | check | init | doctor
tools/release_plan.py      plan | validate (never runs commands)
tools/profiles/            starter profiles copied by `init`
docs/                      lifecycle, adoption, authoring, provenance, release playbook
tests/                     deterministic harness and release-planner tests
.github/workflows/ci.yml   runs `python3 tools/se_harness.py check`
```

## Evals

Every published skill carries `evals/evals.json`, `evals/rubric.md`,
`evals/fixtures/` and `evals/fixture-baseline.sha256`. `validate` enforces:

- schema and unique IDs;
- every eval lists checked-in fixture files that exist (no home-directory
  workspaces, no dead prompts);
- every fixture file matches its SHA-256 baseline and nothing is unlisted;
- no private project names, host paths or dead workspace references.

CI never calls a model. Fixtures and deterministic scripts are exercised
offline; rubric-backed model runs use the frozen prompts when a team chooses to
run them. See [docs/authoring.md](docs/authoring.md) for the eval contract.

## Portability and licences

- Skills are tracker-neutral: "work item/ticket in the repository's tracker",
  with beads/`bd`, GitHub Issues, Jira or a JSON export only as examples.
- No personal paths, proxy settings or machine details appear in skills.
- Everything is MIT licensed unless a file says otherwise.
- Snapshot provenance and drift boundaries are recorded in
  [docs/provenance.md](docs/provenance.md).

## FAQ

### What is se-skills?

`se-skills` is a portable software-engineering harness for AI coding agents. It
combines an `AGENTS.md` router, eight Markdown phase skills (`SKILL.md`),
deterministic Python/Node tooling, repo-local profiles, fixture-backed evals,
translated documentation and a release-readiness planner under the MIT licence.

### Which coding agents does it work with?

Any agent that reads `AGENTS.md` or repository instruction files and can load
Markdown skills. `init` installs skills to `.agents/skills/<name>/` by default;
use `--skills-dir` for layouts such as `.claude/skills` or `.opencode/skills`.
There is no proprietary runtime or API key requirement.

### How is it different from a prompt library or an awesome list?

It is an executable contract, not just prompts. `tools/se_harness.py` validates
routing, frontmatter, links, portability, eval schemas and fixture hashes;
`check` runs deterministic selftests and unit tests; phase skills define
artifacts and explicit verdicts; and `tools/release_plan.py` enforces release
evidence categories.

### Does it call an LLM or need API keys?

No. CI and `python3 tools/se_harness.py check` run offline deterministic checks
only. Evals ship frozen prompts, rubrics and fixtures so teams can run
rubric-backed model evaluations when they choose to.

### Is it tied to a task tracker or stack?

No. Skills are tracker-neutral and accept any work item or ticket source;
beads/`bd`, GitHub Issues, Jira and JSON exports are adapter examples only.
Commands, paths and skill names stay portable across repositories.

### Is documentation available in Chinese?

Yes. Start with [README.zh-CN.md](README.zh-CN.md) or
[AGENTS.zh-CN.md](AGENTS.zh-CN.md); translated docs and `SKILL.zh-CN.md`
sidecars sit beside their English sources. See
[docs/translations.md](docs/translations.md) for coverage and sync rules.

### What are the requirements and licence?

Python 3.10+ for the harness CLI. Node 20+ is required for the JavaScript
selftests and evals. Everything is MIT licensed unless a file says otherwise.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and
[docs/authoring.md](docs/authoring.md). Before opening a PR run:

```bash
python3 tools/se_harness.py check
```

Translation conventions and sync rules are in [docs/translations.md](docs/translations.md).

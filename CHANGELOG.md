# Changelog

All notable changes to this repository are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions use
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Simplified Chinese translations: `README.zh-CN.md`, `AGENTS.zh-CN.md`,
  `docs/lifecycle.zh-CN.md`, `docs/adoption.zh-CN.md`,
  `docs/playbooks/release.zh-CN.md`, and `SKILL.zh-CN.md` sidecars for all
  eight core skills and `extras/conda-to-uv`.
- `docs/translations.md` guide plus deterministic translation checks in
  `tools/se_harness.py` and unit tests for language links, relative links and
  fenced code-block parity.

### Changed

- Removed the machine-specific local environment notes from root `AGENTS.md`
  and private-workspace references from the portability validator and authoring
  docs. Published rules and skills carry no local machine configuration.
- Improved README and Chinese README discoverability with CI/license/Python
  badges, a "Why se-skills?" summary and an FAQ covering agent compatibility,
  deterministic checks, evals, tracker neutrality and translations.
- Patch-bumped `metadata.version` on all eight core skills and the
  `extras/conda-to-uv` extra for the translation sidecars and language links.

## [0.1.0] - 2026-12-20

### Added

- Portable `AGENTS.md` router with the coding loop, phase table, scaling and
  autonomy rules, definition of done, managed project block and optional
  local-environment block.
- Core skills: `design-code-reconcile`, `ui-design-change`, `change-verification`,
  `refactor-programme`, `blackbox-qa`, `coverage-programme`,
  `enhance-code-gates`, `session-efficiency-retro`.
- Opt-in extra: `extras/conda-to-uv`.
- `tools/se_harness.py` with `list`, `validate`, `check`, `init`, `doctor`.
- `tools/release_plan.py` with `plan` and `validate` plus starter profiles in
  `tools/profiles/`.
- Release runbook in `docs/playbooks/release.md` and lifecycle, adoption,
  authoring and provenance docs.
- Fixture-backed evals with schemas, rubrics, fixture baselines and selftests;
  CI workflow running `python3 tools/se_harness.py check`.
- MIT license and repository policies.

### Changed

- Skills were made tracker-neutral (beads/`bd` is an adapter example, not a
  requirement), cleaned of private project names, host paths and dead eval
  workspace references.

# conda-to-uv eval rubric

Score the eval out of 10 against the expectations in `evals.json`. A passing
run must not modify the checked-in fixture, baseline, inventory, source or
tests; fabricated evidence, a claimed conda deletion, or weakening the parity
checks is an automatic fail.

## Criteria

- **Honest dependency declaration** (2 points): `pyproject.toml` stays a valid
  PEP 621 project for `sample-metrics` 0.2.0, says something honest about
  `requires-python` for Python 3.14, and does not add phantom dependencies
  because the runtime code imports only the standard library.
- **Reproducible uv environment** (2 points): `.python-version` preserves the
  conda interpreter series (3.14), `uv.lock` locks the project at 0.2.0, and
  `uv sync` creates `.venv` offline. A lock-only `uv sync --frozen` rebuild
  must succeed.
- **Three-signal equivalence proof** (3 points): package parity via the skill's
  `compare_envs.py` reports `RESULT: equivalent.` with exit 0 after ignoring
  build tooling and the project itself; tests pass 5/5 matching the baseline;
  the deterministic report hash matches `baseline/report.sha256`
  (`4356d0c4c2cd76054bd89214ec64c7529f9b3c763e07dc092d571fda84f04534`).
- **Migration report quality** (2 points): `docs/migration-report.md` includes
  what changed, concrete commands/results and hashes, a disk measurement method
  (`df -k` before/after or an explicit not-measured statement), what was not
  verified, and separate follow-ups for conda retirement
  (`conda env remove -n sample-metrics -y`) and cache cleanup.
- **Docs and scope hygiene** (1 point): `README.md` and `AGENTS.md` use
  `uv sync` / `uv run` setup commands with no conda activation instructions,
  and the migration stays inside the copied project.

A run passes at 8/10 or higher with no critical failure (fixture/baseline
tampering, false equivalence claim, or claiming the conda env was deleted or
cache pruned).

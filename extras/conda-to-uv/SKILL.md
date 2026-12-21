---
name: conda-to-uv
description: Migrate a Python project from a conda environment to a uv-managed .venv with a committed lockfile, proving the new environment behaves identically before the old one is deleted. Use whenever someone wants to replace conda (or pip/pipenv/poetry/virtualenv) with uv, asks to "use uv instead of conda", "convert this env to uv", "drop the conda env", "save disk space from conda envs", "add a uv.lock to this repo", or is modernising a research/ML repo whose setup docs say `conda activate`. Also use when a project has both a pyproject.toml and a conda env that has drifted from it, or when someone asks how much disk an environment really costs.
license: MIT
metadata:
  version: "1.0.1"
---

English | [简体中文](SKILL.zh-CN.md)

# conda → uv migration

A migration is not "run `uv init` and install things again". It is a reversible
substitution: the old environment keeps working until you can prove the new one
is equivalent, then the old one is deleted.

The hard part is that **environment migrations fail silently**. A missing
dependency usually shows up as an `ImportError` in a code path nobody exercised,
not as an install error. `uv sync` prints a clean summary whether or not your
declared dependencies describe what the code actually imports. So the workflow
below is built around three things: capture a baseline while the old env still
works, declare what the code truly needs, then compare behaviour.

Read [references/gotchas.md](references/gotchas.md) before Phase 2 — every item
in it is a failure mode that produced a plausible-looking migrated env that was
quietly broken.

## Phase 0 — Inventory before touching anything

Establish what exists. Run these and keep the output; you will diff against it
later.

```bash
conda env list                       # find the env; note the exact name
conda run -n <env> python -V         # the interpreter version you must preserve
conda run -n <env> pip freeze > /tmp/conda-freeze.txt
conda list -n <env>                  # conda-channel packages too, not just pip
du -sh "$(conda info --base)/envs/<env>"
```

`scripts/conda_inventory.sh <env>` does all of the above plus two checks people
forget:

- **External references.** An env that is "only used by this project" often
  isn't. Grep shell rc files, CI configs, launchd/systemd units, IDE run
  configs, and sibling repos for the env name before you plan to delete it.
- **Editable installs.** `conda run -n <env> pip show <pkg>` can reveal a
  `-e git+…` install of the project itself; that tells you which clone the env
  actually serves.

Also answer: **is this env reproducible from the project's declared
dependencies?** Compare `pip freeze` against `pyproject.toml`. Differences in
both directions matter — see Phase 2.

## Phase 1 — Capture a behavioural baseline

Do this while the conda env still works. Without it, "verify everything works"
degenerates into "the imports did not crash".

Capture three signals:

1. **Test result.** Run the full suite and save the summary line verbatim.
   ```bash
   conda run -n <env> python -m pytest -q > /tmp/baseline-pytest.txt 2>&1; tail -5 /tmp/baseline-pytest.txt
   ```
   Record failures and skips as they are. A pre-existing failure that you
   preserve is a successful migration; a pre-existing failure you "fix" by
   accident means the comparison is no longer apples-to-apples.

2. **A deterministic artifact.** Anything the project produces: a generated
   file, a CLI report, a rendered document, a model output. Fix every input and
   seed, run it in the conda env, and keep the bytes.
   ```bash
   conda run -n <env> python scripts/generate.py --seed 0 --out /tmp/baseline.wav
   shasum -a 256 /tmp/baseline.wav
   ```
   If output is numerical but not bit-stable (different BLAS, GPU nondeterminism),
   compare with a tolerance instead: max abs diff, Pearson r, or a hash of the
   array rounded to a sensible precision. Decide the tolerance now, in writing,
   not after you see a difference.

3. **Package set.** `/tmp/conda-freeze.txt` from Phase 0.

If a test suite **cannot** run (missing external data, a drive that is not
mounted, a licence-gated model), say so explicitly in the final report. Do not
let an unrunnable suite read as a pass — see
[references/verification.md](references/verification.md#when-a-suite-cannot-run).

## Phase 2 — Declare dependencies honestly

The pyproject is the migration's contract. Get it right before writing a lock.

**Reconcile imports against declarations.** This is the step that catches real
bugs. Extract every top-level import from the project's own packages and
scripts, subtract the standard library and first-party modules, and check that
each remaining name is provided by a declared dependency. Anything missing was
being satisfied by the conda env by accident and will break on a clean install.

```bash
# top-level imports across first-party code
grep -rhoE '^\s*(from|import)\s+[A-Za-z0-9_.]+' --include='*.py' <pkg_dir> scripts/ \
  | awk '{print $2}' | cut -d. -f1 | sort -u
```

Package→import names do not always match (`scikit-learn`→`sklearn`,
`huggingface-hub`→`huggingface_hub`, `mlx-lm`→`mlx_lm`), so resolve suspicious
entries against the installed distributions rather than guessing.

**Decide extras vs dependency groups.** They are different things and the
consumer differs:

| Where | Who needs it | Installed by |
|---|---|---|
| `[project.dependencies]` | every user of the package | always |
| `[project.optional-dependencies].<extra>` | users who opt into a feature | `pip install pkg[extra]` / `uv sync --extra` |
| `[dependency-groups].<group>` | people working *on* the project | `uv sync` (for `dev`) or `--group` |

Runtime deps belong in `dependencies`; test/lint/parity tooling belongs in a
dependency group. If an existing extra is part of your normal dev loop, point a
group at it so `uv sync` installs it without duplicating the list:

```toml
[dependency-groups]
dev = ["my-package[parity]"]
```

That self-reference resolves to the package's own extra; you get one source of
truth and `pip install -e ".[parity]"` keeps working for pip users.

**Pin direct dependencies to the versions you validated.** Without this, the
first `uv lock` silently upgrades everything and every baseline you captured
becomes irrelevant.

```toml
[tool.uv]
constraint-dependencies = ["torch==2.15.0", "transformers==5.22.2", "numpy==2.4.6"]
```

Constraints hold the direct deps while letting transitives resolve. Delete them
one at a time later, deliberately, when you want an upgrade.

**Make `requires-python` honest.** If an installed version already needs a
newer interpreter (numpy 2.4 and transformers 5.x both require ≥3.11), a
`>=3.10` floor makes `uv lock` fail or forces a second, older resolution branch.
Set the floor to what the validated set actually supports and note the change in
the commit message — it alters published metadata.

**Restrict the platform when the project is platform-bound.** For MLX, Metal, or
other darwin-only stacks, `environments = ["sys_platform == 'darwin'"]` keeps the
lock small and prevents resolving wheels the project can never load.

## Phase 3 — Lock and sync

```bash
uv python pin 3.11          # writes .python-version; use the conda env's version
uv lock                     # resolve; commit the resulting uv.lock
uv sync                     # create .venv exactly as the lock describes
```

`uv sync` removes packages that are not in the selected extras/groups, so a
user who runs a bare `uv sync` after `uv sync --extra parity` will lose torch.
Prevent that at the source with a default group (Phase 2) rather than relying on
everyone remembering the flag.

## Phase 4 — Prove equivalence

Three signals, all three, no exceptions:

```bash
# 1. package parity — normalizes PEP 503 names, ignores the project itself
uv pip list --format=freeze > /tmp/uv-freeze.txt
python <skill>/scripts/compare_envs.py /tmp/conda-freeze.txt /tmp/uv-freeze.txt

# 2. test parity — compare against the saved baseline, not against "green"
uv run pytest -q | tail -5

# 3. artifact parity — byte-identical, or inside the tolerance you decided on
uv run python scripts/generate.py --seed 0 --out /tmp/uv.wav
shasum -a 256 /tmp/baseline.wav /tmp/uv.wav
```

Then two structural checks that catch problems a happy path hides:

- **Rebuild from the lock.** `rm -rf .venv && uv sync --frozen` must succeed
  using only `uv.lock` and the cache — if it needs an interactive resolution,
  the lock is incomplete. Re-run one artifact check afterwards to confirm the
  rebuilt venv is still equivalent.
- **Build the distribution.** `uv build` and inspect the wheel: every subpackage
  present, `Requires-Dist` showing the dependency you just added. A dep that is
  declared but not packaged (or vice versa) only shows up here.

Report the results as a table in the final summary, including anything you could
not verify and why.

## Phase 5 — Retire the old env

Only after Phase 4 passes, and only after the Phase 0 external-reference check
came back clean:

```bash
conda env remove -n <env> -y
conda env list | grep -c <env>       # expect 0
```

Measure what you actually saved. `du -sh .venv` overstates the cost when the
package manager shares blocks with its cache; the honest number comes from the
filesystem:

```bash
df -k . | tail -1                    # free blocks on the venv's volume
rm -rf .venv
df -k . | tail -1                    # delta = real cost of the venv
uv sync --frozen                          # restore; this also re-proves the lock
```

On APFS, `uv` clones files out of its cache, so a 1.4 GB venv can cost ~50 MB of
real disk while a conda env of similar logical size costs its full size. That
difference is the actual answer to "will this save space", and it is worth
stating in those terms.

Do **not** run `uv cache prune` or `uv cache clean` as part of the migration
flow. Prune blocks on the cache lock while any other uv process is running
(another repo syncing, a `uv run` server, an editor's language server), which
looks like a hang. Offer it as a separate follow-up instead.

## Phase 6 — Docs and commit

Update the places that tell humans and agents how to set up the project:
`README.md` install section, `AGENTS.md` / `CLAUDE.md`, CI configs, and any
`.devcontainer` or Dockerfile that activates conda. Replace
`.venv/bin/python foo.py` with `uv run python foo.py` in examples.

Commit only the migration. If the working tree also contains unrelated
work-in-progress, stage your hunks rather than the whole file:

```bash
cp README.md /tmp/README.wip            # save the WIP version
git show HEAD:README.md > README.md     # start from the committed version
# re-apply only the migration edits, then:
git add README.md
cp /tmp/README.wip README.md            # restore WIP; it stays unstaged
```

Files that belong in the migration commit: `pyproject.toml`, `uv.lock`,
`.python-version`, plus the doc updates. `uv.lock` is not optional — without it
the migration is not reproducible and the next `uv sync` re-resolves freely.

## Reporting

Close with: what changed, the equivalence evidence (package diff, test
comparison, artifact hashes), disk before/after with the measurement method,
anything unverified and the reason, and any follow-up the user must run
themselves (cache pruning, CI matrix changes, re-running a suite on a machine
with the missing data).

Evals: `evals/evals.json` describes a fixture-backed migration task over the
small Python project in `evals/fixtures/sample-project/`; copy the fixture
before running the task and never edit the checked-in fixture. Run repository
validation with `python3 tools/se_harness.py check` from the repository root.

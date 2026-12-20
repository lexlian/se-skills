# Gotchas that produce a plausible but broken migration

Each entry is a failure that leaves `uv sync` exiting 0 and the venv looking
healthy. They are ordered by how expensive they are to discover late.

## 1. A dependency satisfied by the conda env but never declared

The classic. Someone ran `pip install mlx-lm` once, six months ago, because an
import failed. It is in the env, it works, and it is in nobody's metadata. On a
clean machine the package installs fine and dies on first import.

Symptom: `ModuleNotFoundError` at runtime, long after the migration "succeeded",
often in a code path the tests do not cover.

Detection is mechanical — extract top-level imports from first-party code and
resolve them against the declared dependency set. Distribution names and import
names diverge often enough that you should confirm against the installed
metadata rather than pattern-match by eye:

| import | distribution |
|---|---|
| `sklearn` | `scikit-learn` |
| `huggingface_hub` | `huggingface-hub` |
| `mlx_lm` | `mlx-lm` |
| `cv2` | `opencv-python` |
| `PIL` | `pillow` |
| `yaml` | `pyyaml` |
| `torch` / `torchaudio` | `torch` / `torchaudio` (same) |

The same check in reverse matters too: a declared dependency the code never
imports is either dead weight or a sign the declaration is stale.

## 2. `tool.uv.default-extras` does not exist

Extras are not installed by default and there is no setting that makes them so.
The field name that sounds right (`default-extras`) is rejected:

```
unknown field `default-extras`, expected one of ... `default-groups` ...
```

Two supported ways to get the behaviour people want:

- Move the requirements into a `[dependency-groups]` entry and let
  `default-groups` (default: `["dev"]`) install it, or set it explicitly:
  `[tool.uv] default-groups = ["dev", "test"]`.
- Keep the published extra and point the `dev` group at the package's own extra:
  `[dependency-groups] dev = ["my-package[parity]"]`. One source of truth, and
  pip users still get `pip install -e ".[parity]"`.

## 3. `uv sync` is exact, not additive

`uv sync` makes the environment match the lockfile *for the selected
extras/groups*, and removes everything else. That is the documented behaviour —
"extraneous packages" are removed unless you pass `--inexact`.

Consequence: any teammate who runs a bare `uv sync` after syncing with an extra
loses that extra's packages. Fix it in configuration (default group), not in
documentation.

## 4. `requires-python` lower than the dependency set allows

A stale floor (`>=3.10`) combined with a modern dependency set fails at lock time
with a confusing resolution error, or silently produces a second resolution
branch for the older interpreter in which every pinned version is different.

Check what the validated versions actually require (numpy ≥2.3 needs 3.11,
transformers 5.x needs 3.11) and raise the floor. Raise it in the commit message
too — it is a change to published metadata, not just local config.

## 5. The lockfile pins whatever index the machine was configured with

`uv.lock` records full wheel URLs. If the author's global `~/.config/uv/uv.toml`
points at a mirror (for example a regional package index), that mirror is baked
into every entry. The repo is then not portable to someone who cannot reach it,
and CI elsewhere gets slow installs for no reason.

Decide deliberately: accept it (fine for a personal repo) or declare the index
in the project so the lock is explicit about where it comes from. Either way,
say which one you did.

## 6. Constraining too much or too little

No constraints: a fresh `uv lock` months later resolves newer versions and your
parity baselines stop meaning anything.

Blanket constraints on every transitive: the lock becomes a fossil that cannot
take a security patch without a hand-edited list.

Constrain the direct dependencies only. Transitives should be free to move
within the ranges those direct deps declare.

## 7. Verifying with "it imported" instead of behaviour

`uv run python -c "import my_package"` proves the interpreter can find the
package. It proves nothing about numerics, defaults, or optional code paths — the
things an environment migration can genuinely break (different BLAS, different
transitive version, different default flags).

Always keep a deterministic artifact from the old env and compare bytes or a
declared tolerance.

## 8. Reading a clean exit as a pass

`uv sync` printing `Checked 121 packages in 12ms` means "the venv matches the
lock", not "the project works". The summary line is a statement about the
lockfile's consistency with itself.

## 9. `du` lies about the venv's real cost on APFS

`du -sh .venv` reports logical size. uv clones files out of its cache
(`clonefile` on APFS) or hardlinks them, so the marginal disk cost can be two
orders of magnitude smaller. Measure with `df -k` across a delete, as in Phase 5
of SKILL.md, before claiming a saving.

## 10. `uv cache prune` looks like a hang

It waits on the cache lock, which any concurrent uv process holds — another
repo's `uv sync`, a running `uv run` server, an IDE language server, a second
terminal. If it does not return promptly, check `ps aux | grep uv`; do not stack
retries. It is a housekeeping action, not part of a migration, and belongs in a
separate step the user schedules.

## 11. Deleting the conda env before checking who else uses it

`conda env remove` is irreversible in practice (`conda` keeps no snapshot). An
env named after one repo is routinely referenced from another repo's shell
script, a launchd job, or a notebook kernel. Grep for the name across the home
directory and any mounted work volumes before removing it.

Also check for `-e` editable installs of a *different* clone than the one in
front of you; removing the env removes the only link to that code.

## 12. Migrating a dirty working tree

Staging `pyproject.toml` and `README.md` wholesale sweeps unrelated
work-in-progress into a "migration" commit, which makes the migration
unreviewable and the WIP hard to find later. Stage hunks; see the partial-staging
recipe in Phase 6.

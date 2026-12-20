# Proving the migrated environment is equivalent

The migration is a substitution. It is only safe once you can show the two
environments produce the same behaviour, not merely that both install.

## The three signals

| Signal | What it catches | How |
|---|---|---|
| Package set | missing/extra/upgraded deps, undeclared imports | freeze diff with PEP 503 normalization |
| Test result | logic and import breakage across the suite | same command, compare the summary line to the baseline |
| Deterministic artifact | numerics, defaults, serialization, RNG | byte hash, or a documented tolerance |

Any two of the three is not enough. Package parity missing a dep that only one
test path uses looks identical to a clean install. Tests passing while the
generated file differs in the last decimal place is a dropped precision
setting. Artifact matching while a different set of packages is installed means
you got lucky on this input.

## Package-set comparison

Naive diffing of `pip freeze` and `uv pip list` produces noise:

- PEP 503 name normalization: `PyYAML`/`pyyaml`, `prompt_toolkit`/`prompt-toolkit`,
  `Jinja2`/`jinja2`.
- The project appears as `-e git+…` in a pip-installed conda env and as
  `my-package==0.1.0` in a uv venv.
- Build-backend packages (`setuptools`, `wheel`) differ by design and do not
  affect runtime.

`scripts/compare_envs.py` normalizes names, ignores the project itself and
build tooling, and exits non-zero only on a real difference (missing package,
extra package, or version mismatch). Treat its output as the authoritative
package-parity result.

## Choosing the artifact check

**Bit-identical** is available more often than people expect and is the strongest
signal. Same input, same seed, same dtype, CPU execution: two environments with
the same numerical stack usually reproduce exactly. Compare with
`shasum -a 256`, or `np.array_equal` for arrays you load directly.

**Tolerance-based** is required when the stack legitimately differs:

- different BLAS/accelerate backend or thread count,
- GPU kernels with nondeterministic reductions,
- different torch/mlx minor versions.

Decide the tolerance *before* running the new environment, and write it down.
Choosing it after seeing the delta turns verification into rationalisation.
Sensible defaults: `max_abs < 1e-2` for fp32 pipeline-level output, Pearson
`r > 0.99` for waveforms, exact equality for token ids and shapes.

Always also compare **structural properties** that a tolerance hides: shape,
dtype, sample rate, channel count, token count. A 2 % RMS difference inside a
tolerance is fine; a silently downmixed mono file is not.

## When a suite cannot run

Sometimes the baseline itself is limited: the reference data lives on an
unmounted external drive, a model is licence-gated, a service is unavailable.

Do not skip this quietly and do not "fix" it by deleting the tests. Instead:

1. Run the suite anyway and capture the exact failure signature.
2. Run it again after the migration; confirm the signature is *identical*
   (same number of errors, same root cause).
3. Report it as **unverified**, with the reason and what is needed to verify
   later.

"The suite fails the same way before and after" is a legitimate result — it
proves no regression — but it is not "the suite passes", and saying so is
misleading. A migration report that omits this distinction is worse than no
report, because it makes the unverified area look covered.

## Rebuild check

The lockfile is only trustworthy if it can rebuild the environment alone:

```bash
rm -rf .venv
uv sync --frozen     # no re-resolution allowed
```

`--frozen` fails instead of silently re-resolving if `pyproject.toml` and
`uv.lock` have drifted. A second artifact check after the rebuild confirms the
restored venv is the same one you verified.

## Distribution check

```bash
uv build --out-dir /tmp/dist
unzip -l /tmp/dist/*.whl            # every subpackage present?
unzip -p /tmp/dist/*.whl '*.dist-info/METADATA' | grep -E '^(Requires-Dist|Requires-Python|Provides-Extra)'
```

This is where an undeclared dependency (gotcha 1) becomes visible in the
published artifact, and where a setuptools package-discovery setting that only
worked in editable mode shows up.

## What to report

A table, not prose:

| Check | Result |
|---|---|
| Package set | identical, 119/119 third-party packages |
| Tests | 3 failed / 4 skipped / 4 errors — identical to baseline (external drive unmounted) |
| Artifact | bit-identical (sha256 match, max abs diff 0.0) |
| Rebuild from lock | 0.6 s, artifact still identical |
| Wheel metadata | `Requires-Dist: mlx-lm` present |

Plus the disk numbers with their measurement method, and the list of things you
did not verify.

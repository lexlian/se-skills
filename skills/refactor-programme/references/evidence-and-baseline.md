# Baseline gates and file:line evidence helpers

The two things every refactor retypes are the **before/after gate capture** and
the **file:line evidence check**. `scripts/refactor_probe.py` makes both
repeatable and stores machine-readable evidence without becoming a test runner
or rewriting source.

It is dependency-free Python 3, never edits repository files, and uses the
system shell only for `baseline capture` because real gates are usually
pipelines.

## Capture the baseline before touching code

Pick the repository's real gates from `AGENTS.md`, `package.json`,
`Makefile`/`justfile` or the testing doc. Capture their exact outcome at the
commit you are analysing, before any refactor edit:

```bash
SKILL_DIR="<path-to-refactor-programme>"
python3 "$SKILL_DIR/scripts/refactor_probe.py" baseline capture \
  --repo . --out "$TMPDIR/refactor-before.json" --label "before wave 1" \
  --gate build="pnpm run build" \
  --gate unit="pnpm run test:unit" \
  --gate composite="pnpm run verify:all"
```

The JSON records the git commit/branch, dirty paths, each command verbatim,
exit code, duration, output hashes and output tails. `capture` exits `1` when
any gate fails (the file is still written); fix or isolate a red baseline
before refactoring. It never hides which gate was already broken.

Run the same gate list after the wave with `--out "$TMPDIR/refactor-after.json"`
and compare:

```bash
python3 "$SKILL_DIR/scripts/refactor_probe.py" baseline compare \
  "$TMPDIR/refactor-before.json" "$TMPDIR/refactor-after.json" --json
```

`compare` exits `0` only when every pre-existing gate is green in both
captures, still uses the same command, and did not disappear. Output counts may
change because tests were added; the comparison reports `output_changed`
without failing, and reports added gates separately. A previously passing gate
that now fails (`regressed`), a changed command (`command-changed`), a missing
gate, or a non-green baseline exits `1`. Archive both JSON files with the
findings document or execution log when the evidence must outlive the chat.

## Validate file:line evidence in the findings document

Findings cite `path:symbol:line`. Markdown citations such as
`src/report/rows.mjs:12` or package-relative `report/src/rows.mjs:12-18` can
be checked after edits or during review:

```bash
python3 "$SKILL_DIR/scripts/refactor_probe.py" evidence check \
  --repo . --doc docs/refactor/reporting-refactor.md
```

The helper scans every citation outside fenced code blocks, resolves repository,
`packages/…` and `docs/…` paths (and unique path suffixes), and rejects missing
files, ambiguous suffixes, malformed ranges and out-of-range lines. It cites
line lists (`:445,504,528`), ranges (`:115-124`, `:1–2`) and paths with or
without the `packages/` prefix. Alignment is not checked at the symbol level:
the reviewer still confirms the cited line contains the named symbol.

To preserve the exact cited lines for a hand-off or audit snapshot:

```bash
python3 "$SKILL_DIR/scripts/refactor_probe.py" evidence snapshot \
  --repo . --doc docs/refactor/reporting-refactor.md \
  --out "$TMPDIR/refactor-evidence.json"
```

The snapshot stores the resolved path, line numbers, verbatim line text and a
SHA-256 per citation. Snapshot before and after a wave if the document's line
references are expected to move; a changed hash is evidence to re-check, not a
gate failure by itself.

## Recording the result

Use the actual numbers in the findings document and execution log:

```markdown
**Baseline gates (commit `abc1234`, working tree clean):**
`pnpm run build` exit 0; `pnpm run test:unit` exit 0 (1,204 passed / 12 skipped,
312 files); `pnpm run verify:all` exit 0.
**After wave N:** same commands, all exit 0; unit now 1,211 passed / 12 skipped;
`baseline compare` equivalent (added gates: none).

**Evidence:** `evidence check` reports 38/38 citations resolve at the gate;
snapshot saved beside this document.
```

## Self-test and skill-local evals

Run the deterministic self-test from the repository root after changing the
script:

```bash
python3 skills/refactor-programme/scripts/selftest.py
```

The skill-local eval prompts, fixture and rubric live in `evals/evals.json`,
`evals/fixtures/tiny-lib/` and `evals/rubric.md`; checksums for the fixture
files are in `evals/fixture-baseline.sha256`. Validate the repository with
`python3 tools/se_harness.py check`. The helper's `baseline`/`evidence`
commands are self-contained, and the prompt evals remain the behavioural
benchmark for the whole workflow.

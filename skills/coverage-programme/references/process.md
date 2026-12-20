# The coverage programme

This is the long form of the six phases in `SKILL.md`. Read §1–§4 before
touching a config; read §5 when the number is below the goal.

## 1. Scope: decide what "the code" means

A coverage percentage is a fraction, and most bad coverage numbers are bad
denominators. Before measuring anything, write down four lists:

| List | Include | Exclude, with the reason |
|---|---|---|
| **Source** | Code that ships and runs in production | Tests, fixtures, mocks, stories |
| **Generated** | — | Codegen output, protobuf stubs, migrations, snapshots |
| **Third-party** | — | `vendor/`, `node_modules/`, copied upstream files |
| **Non-executable** | — | `.d.ts`, type-only modules, pure re-export barrels |

The test is not "is it a `.ts` file" but **"if this file is wrong, can a user
be hurt?"** If yes, it belongs in the denominator. If no, it belongs in
`exclude` with a comment.

Three specific traps:

- **Type-only modules.** `export interface Foo {}` never executes. V8 may
  report `total: 0`, which some tools render as 0% and others as 100%. Decide
  once: exclude `**/*.d.ts`; leave type-only `.ts` files in and let the
  ratchet treat `total: 0` as "must stay 100%" (see §4.1).
- **Barrels.** `export * from './x'` is either trivially covered or trivially
  not, and it tells you nothing. Exclude pure re-export `index.ts` files, but
  only after checking they contain no logic.
- **Generated code.** It is usually long, branchy and untested. Including it
  makes the number look terrible and the campaign hopeless. Exclude it, and
  make sure the generator is tested instead.

Write the lists into `coverage.config.json` (`sourceRoots`, `include`,
`exclude`) and into the repository docs. A reviewer must be able to answer
"why is this file not in the report?" from the config alone.

## 2. Baseline: one honest measurement

Measure on a **clean tree**. An uncommitted refactor is measured as if it were
the product, and the baseline you commit will describe a tree that never
existed.

Record, in the thresholds file's `$comment` or the PR:

- the command (`vitest run --coverage`, `c8 npm test`, …)
- the tool and version (`@vitest/coverage-v8@4.1.12`, `c8@10`, …)
- the commit
- the date
- the four totals (lines, branches, functions, statements)

Do not judge the first number. A repo at 31% is not a failure; a repo at 31%
with no gate is. The first number's only job is to become the floor.

**Verify the denominator before you trust the numerator.** Compare the number
of files in the report with the number of source files you expect. If the
report has 40 files and `src/` has 120, the runner only measured what the tests
imported (`all: false` in c8/nyc, or no `coverage.include` in Vitest). That is
the single most common way to get a flattering, useless number. The gate's
denominator check exists for this reason; run it before the first commit.

## 3. Goals: two numbers, chosen by risk

A **goal** is where the code should get to. A **floor** is what the gate
enforces today. They are different numbers with different owners, and
conflating them is why coverage programmes get switched off.

### Choosing the goal

Start from consequence, not from an industry slogan:

| Code class | Lines | Branches | Reasoning |
|---|---|---|---|
| Money, auth, authz, irreversible data | 95 | 90 | A defect is asymmetric; the branch is where the defect lives |
| Request path, adapters, parsers, state machines | 90 | 85 | Default target: behaviour is reachable and observable |
| CLI, UI, formatting, reporting | 80 | 75 | Wide surface; assertions are expensive and brittle |
| Glue / composition roots | measured | not per-file gated | Covered by integration; unit-testing wiring is theatre |
| Generated, vendored, type-only | excluded | excluded | Not ours to test |

Two rules that matter more than the exact numbers:

1. **Branch coverage is the one that finds defects.** A line with `if (x)` is
   "covered" when the line runs, even if `x` is always true. Set the branch
   goal close to the line goal (5 points is a reasonable gap) and read partial
   branches first during a campaign.
2. **A goal is per code class, not per repository.** One global 90% lets a
   critical payment module sit at 60% while a 3,000-line formatting layer
   carries the average.

### Staged adoption

If the baseline is far below the goal, do **not** set the floor at the goal.
The first CI run is red, someone adds an exclusion, and the gate loses
authority. Instead:

1. **Week 0 — measure and freeze.** Scope fixed, floor committed at the real
   baseline (one outcome of slack, see §4.1). The gate is now a ratchet.
2. **Week 1 — patch gate at the goal.** New and changed code must meet
   90/85. The bleeding stops even while the total is low.
3. **Weeks 2+ — campaigns by risk.** Pick the highest-consequence group below
   goal, close its gaps, raise its floor. Do not campaign alphabetically or by
   file size.
4. **Finish — align the floors with the goals.** When a group meets the goal,
   its floor becomes the goal. When every group does, the goal is real.

This sequence is the difference between "we have a coverage target" and "we
have a coverage programme". The first is a number; the second is a direction.

## 4. The gate

Three checks, in this order. Each answers a question the others cannot.

### 4.1 The ratchet (total coverage)

`coverage-thresholds.json` stores a floor per group and, optionally, per file.
`verify-coverage.mjs` compares the report with it.

Rules that make it a ratchet rather than a threshold:

- **Floors are derived from counts.** A floor is one outcome of slack
  (`covered - 1`) expressed as the exact percentage that count represents. It
  is therefore a value the measurement can actually equal. `floor(percent) - 1`
  is not: on 31 branch outcomes it produces 92 while the only reachable values
  are 90.32 (28/31) and 93.55 (29/31), so the gate flaps on one outcome with
  the code unchanged.
- **Tolerance scales with the denominator.** One outcome of slack is granted
  only at 20+ outcomes (≤5%). On a one-line file, one outcome is the whole
  file, so the floor is 100%.
- **Nothing to cover requires 100%.** A type-only module with `total: 0` gets
  a 100% floor. A 0 floor would let it grow an executable line, untested.
- **`--update` raises; `--force` lowers.** Lowering a floor is legitimate after
  a move (see §4.4), but it must be a separate, reviewed act. Put the reason in
  the commit message.
- **A measured group with no floor fails.** A new package cannot grant itself
  a free 0%. The same applies per file inside a group that opts into per-file
  floors.
- **`--prune` removes floors for files that no longer exist.** The gate reports a
  stale floor as a failure ("has a floor but is no longer measured"), so a
  rename cannot linger silently; `--update --prune` is the reviewed fix. Without
  it a deleted file's floor stays forever and the file looks stricter than it is.

Per-file floors are worth it for the groups where a single file can hide: a
critical module at 40% inside a package at 92%. Do not per-file gate
everything on day one; it turns every refactor into a thresholds edit. Start
with the group, add per-file floors for the files that matter, and let the gap
report carry the rest.

### 4.2 The denominator check

Every file `discoverSources()` finds must appear in the report. A file that is
missing is a failure, not an omission:

```
src/new-adapter.ts: not in the report — check coverage.config.json include/exclude,
                    or the suite never loaded it
```

The usual causes are an `include` that does not cover a new directory, a
dynamic `import()` the runner cannot see, or a coverage provider configured
with `all: false`. All three are fixable; silence is not.

### 4.3 Patch coverage (the diff)

`verify-coverage-diff.mjs` asks about the **added executable lines** of a
change, not the file and not the total:

- 90% of changed lines, 85% of their branch outcomes.
- 80/80 for a file the change creates.
- A comment, blank line or type alias is not executable, so it is not debt.
- A file absent from the report counts every added line as a gap — a new module
  cannot enter at 0% because the runner never saw it.

The diff gate is what makes a low-coverage legacy repo adoptable: you do not
have to fix the past to stop making the future worse.

### 4.4 Re-baselining after a move

Splitting or moving a file changes denominators and per-file keys. The gate
will go red even though no behaviour lost its test. That is correct: the
thresholds describe a tree that no longer exists.

The procedure:

1. Confirm the drop is a move, not a loss: compare the uncovered lines before
   and after, not just the percentages. `coverage-gaps.mjs` gives the lines.
2. Run `--update --force` on the **committed** refactor, never on a dirty tree.
3. Diff the thresholds file. Every large drop must map to moved code. A drop
   with no move is a real hole — do not accept it.
4. Say which in the commit message: "provider/sse.ts fell 5.8 points because
   the grammar moved to core/sse.ts, whose floor now carries it."

### 4.5 CI order

The order matters because a red suite and a coverage number answer different
questions:

1. `test` — the suite must pass. A failing suite still writes a report
   (`reportOnFailure: true`), but the job must fail here first.
2. `coverage` — the instrumented run, producing `json-summary` + `lcov`.
3. `verify:coverage` — the ratchet and denominator.
4. `verify:coverage-diff` — the patch gate, against the PR base. This needs
   full history (`fetch-depth: 0`) or the base ref fetched explicitly.
5. Upload `coverage/` as an artifact with `if: always()` — a red run's report
   is the most useful one.

Do not run the suite twice for the ratchet if the instrumented run already
produced the report; chain them (`vitest run --coverage && node …`) and keep
the plain `test` script for the fast local loop.

## 5. The campaign: from percentage to tests

The gate says "below". The gap report says "these lines". The campaign turns
the second into tests. The detailed method is in
[gap-analysis.md](gap-analysis.md); the loop is:

1. **Rank by risk, then by deficit.** A payment adapter missing 12 branches
   outranks a formatter missing 200 lines.
2. **Read the uncovered lines and the partial branches.** Do not start from the
   test file; start from the code.
3. **Classify each gap:** reachable behaviour, defensive/error path,
   configuration matrix, integration seam, or dead code. Each has a different
   response (see gap-analysis.md §2).
4. **Write the smallest test at the highest seam** that reaches the condition
   and asserts the observable result.
5. **Re-measure the specific line.** If it did not flip, the test reaches a
   different path or the line is unreachable. Both are findings.
6. **File defects.** A campaign finds real bugs because it forces someone to
   read the untested branch. Fix, add a regression test, close the issue.
7. **Raise the floor** for the group you improved. The ratchet records the
   gain; without that step the next change can give it back.

Stop when the group meets the goal, or when the remaining gaps are classified
as unreachable and deleted. "We ran out of time" is a status, not a goal.

## 6. Reporting: what the number cannot see

A coverage report that only states a percentage is misleading. Report:

- **Scope and exclusions**, with reasons.
- **The four totals** and the delta since the last report.
- **The weakest groups**, with their risk class.
- **Patch coverage** for the period (what new code achieved).
- **Defects found** by the campaign, and their regression tests.
- **What is not measured**: integration paths, external services, generated
  code, and the difference between "executed" and "asserted".

The last item is not a disclaimer; it is the honest boundary of the metric. If
the team needs to know whether the assertions are meaningful, that is mutation
testing (Stryker, PIT, mutmut), not more line coverage.

## 7. Other languages

The scripts in this skill consume `coverage-summary.json` + `lcov.info`, which
is the common pair in the JS/TS ecosystem. The *programme* is language-neutral;
only the adapter changes:

| Ecosystem | Command | Ratchet input |
|---|---|---|
| Python | `pytest --cov --cov-report=lcov --cov-report=json` | coverage.py JSON has a different shape; use lcov, or convert the JSON |
| Go | `go test ./... -coverprofile=cover.out` | `go tool cover -func` for totals; `gcov2lcov` for lcov |
| Java/Kotlin | JaCoCo `report` + `check` | JaCoCo XML/CSV; `jacoco:check` thresholds are absolute, so a ratchet script is still needed |
| Rust | `cargo llvm-cov --lcov --output-path lcov.info` | lcov |
| .NET | `dotnet test --collect:"XPlat Code Coverage"` / coverlet `--format lcov` | lcov |

Whatever the tool, keep the three properties: a committed floor that only
rises, a denominator check, and a patch gate on added executable lines. A
native threshold that anyone can lower in the same commit is a dashboard, not
a gate.

## 8. Failure modes, and what they usually mean

| Symptom | Likely cause | Response |
|---|---|---|
| Gate red on day one | Floor set at the goal, not the baseline | Staged adoption (§3) |
| Gate green, bugs still ship | Assertions are weak; lines are executed, not checked | Read the tests; add branch cases; consider mutation testing |
| Gate flaps with no code change | Unreachable floor, order-dependent test, or a dirty tree | Count-derived floors (§4.1); fix the test; re-baseline clean |
| Number drops after a refactor | Code moved, denominators changed | Re-baseline with evidence (§4.4) |
| New file fails with "no floor" | By design | `--update`, then review the diff |
| A file is missing from the report | Include/exclude mismatch or `all: false` | Fix the scope; the denominator check should catch it |
| Coverage run is slow | Instrumentation overhead | V8 provider, run coverage on CI, merge shards |
| Everyone ignores the gate | It fails for reasons unrelated to their change | Patch gate, per-file floors only where they matter, clear messages |

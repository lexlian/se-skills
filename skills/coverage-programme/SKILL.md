---
name: coverage-programme
description: Establish and run a project-wide test coverage programme: measure an honest baseline, set a risk-based goal and an enforced floor, wire the gate into CI, then close gaps with behavioural tests instead of assertion-free line hits. Use when someone asks how much of the code is tested, wants a coverage target or threshold, needs coverage to stop regressing, has a failing coverage gate or ratchet, wants to raise coverage, wants to find untested code, or is choosing or configuring coverage tooling (Vitest/V8, Istanbul, c8, Jest, Bun, Codecov, Stryker). Includes a TypeScript/JavaScript playbook and runnable ratchet, patch-coverage and gap-report scripts. Not for writing one test with no coverage goal, or for a tool benchmark with no repository to measure.
license: MIT
metadata:
  version: "1.0.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Coverage programme

**Coverage tells you which behaviour nobody exercised. It does not tell you
which behaviour nobody checked.** A line is "covered" by a test that calls it
and asserts nothing; a branch is "covered" by a fixture that never reaches the
condition that matters. Treat the percentage as a searchlight, not a score.

This skill is a programme, not a config snippet: measure honestly, set **two**
numbers (a goal and a floor), wire a gate that cannot be lowered silently, then
close gaps by writing tests at the seam where the behaviour is observable.

## When to use this, and when not

Use it when:

- There is no coverage number, or the number is not trusted ("it says 80% but
  we keep shipping bugs").
- A target has been handed down ("get us to 90%") and someone has to make it
  real without turning the suite into theatre.
- Coverage regressed after a refactor, or the gate is red and nobody knows
  whether that is a real hole or moved code.
- A team is choosing between Vitest/V8, Istanbul, c8, Jest, Bun, Codecov or a
  mutation tester, and wants the trade-offs rather than a vendor page.
- New code keeps arriving untested while the global percentage stays flat.

Do **not** use it for:

- Writing a single test that happens to raise a number. That is the
  [gap-analysis](references/gap-analysis.md) step, and it needs a goal first.
- A pure tool benchmark with no repository to measure. Pick the tool from
  [typescript.md](references/typescript.md) §1 and stop.
- Proving assertions are meaningful. Coverage says "executed"; mutation
  testing says "asserted". They are complementary, not substitutes.

## The shape of the programme

| Phase | Outcome | Read |
|---|---|---|
| 0. Scope | A written answer to "what counts as source, and what is excluded because it is generated, vendored or type-only" | [process.md](references/process.md) §1 |
| 1. Baseline | One number, measured on a clean tree, with tool, version and date | [process.md](references/process.md) §2 |
| 2. Goals | A risk-based **goal** per code class, and a **floor** the current tree can actually meet | [process.md](references/process.md) §3 |
| 3. Gate | Ratchet + denominator check + patch coverage, wired into CI | [process.md](references/process.md) §4 |
| 4. Campaign | Gap report → behavioural tests → defects filed → floors raised | [gap-analysis.md](references/gap-analysis.md) |
| 5. Report | What improved, what is still excluded, and what the number cannot see | [process.md](references/process.md) §6 |

The runnable tooling is in [`scripts/`](scripts/). It is dependency-free and
reads the portable pair most coverage tools already emit: a
`coverage-summary.json` (per-file line/branch/function/statement counts) and an
`lcov.info` (line hits and branch outcomes). That pair is the seam — any tool
that produces it can be gated the same way.

## Non-negotiables

1. **Measure the shipped sources, not the repository.** Test files, fixtures,
   generated code, vendored dependencies, build output and type-only modules
   either distort the denominator or make the number move with unrelated work.
   Write the include/exclude down; a later reader must be able to tell why a
   file is absent.
2. **A gate that cannot fail is a dashboard.** It must exit non-zero, run in
   CI, and be checked on the diff as well as the total. A percentage nobody
   blocks on decays.
3. **Floors rise automatically; they fall only by an explicit reviewed act.**
   A threshold in a config file can be lowered in the same commit that drops
   the coverage. A committed ratchet plus `--update` (raise) / `--force`
   (lower, with a reason) makes the drop visible.
4. **Patch coverage is the gate that stops the bleeding.** A 47k-line repo
   stays at "83%" while a new 200-line adapter ships untested. Ask about the
   *added executable lines*, not the file and not the total.
5. **Never buy coverage.** No assertion-free calls, no testing private helpers
   to reach a line, no `ignore` comment without a reason, no excluding the hard
   module to make the graph prettier. Each of those raises the number and
   lowers the information.
6. **A test that did not flip the number did not test the thing.** After
   adding a test, re-measure the specific line or branch. If it did not move,
   either the test reaches a different path or the line is unreachable — both
   are findings, not failures to hide.
7. **A defect found while covering is a deliverable.** File it, fix it, and
   keep a regression test. Coverage campaigns find real bugs precisely because
   they force someone to read the untested branch.
8. **Re-baseline after a move, and say so.** Splitting a file changes
   denominators. Lowering a floor is legitimate when code moved; it is not
   legitimate when behaviour lost its test. The commit message must say which.

## The two numbers

Most coverage programmes fail by having one number. A **goal** is where the
code should get to; a **floor** is what must not regress today. Conflating them
means the first commit is red, someone disables the gate, and the goal becomes
decoration.

| | Goal | Floor (ratchet) |
|---|---|---|
| What it is | The target for a code class | The measured baseline, enforced |
| Who owns it | Engineering lead / owner | The gate |
| Can it be below the other? | Yes, at the start | No — it may only rise |
| Used by | `coverage-gaps`, planning | `verify-coverage`, CI |
| Typical value | 90 lines / 85 branches | whatever the tree measures now |

A risk-based default, not a universal law:

| Code class | Lines | Branches | Why |
|---|---|---|---|
| Money, auth, authz, data loss | 95 | 90 | A defect is asymmetric; the branch is the defect |
| Request path, adapters, parsers | 90 | 85 | The common target; behaviour is reachable |
| CLI, UI, formatting | 80 | 75 | Wide surface, assertions are expensive |
| Glue / composition roots | measured | not per-file gated | Covered by integration, not units |
| Generated, vendored, type-only | excluded | excluded | Not ours to test; counting them lies |

**Staged adoption when the baseline is far below the goal.** Do not set the
floor at the goal on day one.

1. Measure, fix the scope, commit the floor at the real baseline.
2. Add the **patch** gate at the goal (90/85). New code stops making it worse.
3. Run campaigns on the highest-risk packages, raising each package floor as it
   crosses a threshold.
4. Only when every package meets the goal does the *package* floor equal it.

## Quick start: TypeScript + Vitest

The full playbook — V8 vs Istanbul, monorepos, path aliases, decorators, Bun,
Jest, c8 — is in [typescript.md](references/typescript.md). The short version:

```bash
# 1. Install the provider pinned to the installed test runner, not a floating major.
pnpm add -D @vitest/coverage-v8@$(node -p "require('vitest/package.json').version")

# 2. Copy the scripts into the project (they are dependency-free ESM).
mkdir -p scripts/coverage
cp <skill>/scripts/*.mjs <skill>/scripts/*.json scripts/coverage/

# 3. Describe the scope once.
cp <skill>/scripts/coverage.config.example.json coverage.config.json

# 4. Measure. The first run is the baseline; do not judge it yet.
pnpm vitest run --coverage
node scripts/coverage/verify-coverage.mjs --update

# 5. Gate it.
node scripts/coverage/verify-coverage.mjs          # ratchet
node scripts/coverage/verify-coverage-diff.mjs --base origin/main
node scripts/coverage/coverage-gaps.mjs            # what to test next
```

```jsonc
// package.json
{
  "scripts": {
    "coverage": "vitest run --coverage",
    "verify:coverage": "vitest run --coverage && node scripts/coverage/verify-coverage.mjs",
    "verify:coverage-diff": "node scripts/coverage/verify-coverage-diff.mjs",
    "coverage:gaps": "node scripts/coverage/coverage-gaps.mjs"
  }
}
```

CI needs the base ref for the patch gate (`fetch-depth: 0`, or the platform's
equivalent). The templates — config, thresholds file, GitHub Actions job, PR
checklist — are in [templates.md](references/templates.md).

## What "done" looks like

- A committed `coverage.config.json` whose include/exclude a reviewer can
  defend, and a `coverage-thresholds.json` with a `$comment` saying when it was
  measured.
- `verify:coverage` green on `main`, and a red run when any floor is missed, a
  measured file has no floor, or a source file is missing from the report.
- `verify:coverage-diff` green on the PR, measuring **added executable** lines
  only (90/85; 80 for a file the PR creates).
- A gap report that names line numbers, not just percentages, and a campaign
  plan ordered by risk rather than by the largest file.
- Every floor at or above the goal, or a recorded reason why not.
- Defects the campaign found are closed with a regression test, not just a
  commit message.

## References

- [process.md](references/process.md) — scope, baseline, goals, ratchet rules,
  CI order, campaign loop, reporting, other languages.
- [typescript.md](references/typescript.md) — Vitest/V8 vs Istanbul, c8, Jest,
  Bun, monorepos, source maps, aliases, decorators, the traps that make a TS
  number wrong.
- [gap-analysis.md](references/gap-analysis.md) — turning uncovered lines and
  partial branches into behavioural tests; classification; worked examples;
  anti-patterns.
- [templates.md](references/templates.md) — config, thresholds, CI, PR
  checklist, baseline report.

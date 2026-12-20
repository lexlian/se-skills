# Templates

Copy these, then edit the scope. Nothing here is project-specific except the
paths.

## 1. Scope config

Single package:

```json
{
  "$comment": "Scope for the coverage gates. Paths are repo-relative POSIX. sourceRoots is what the denominator walks; include/exclude are globs.",
  "sourceRoots": ["src"],
  "include": ["**/*.ts", "**/*.tsx"],
  "exclude": [
    "**/*.d.ts",
    "**/*.spec.ts",
    "**/*.test.ts",
    "**/__tests__/**",
    "**/__mocks__/**",
    "**/fixtures/**",
    "**/generated/**"
  ],
  "report": "coverage/coverage-summary.json",
  "lcov": "coverage/lcov.info",
  "thresholds": "coverage-thresholds.json",
  "groupBy": "package",
  "goals": { "lines": 90, "branches": 85 },
  "diff": {
    "changed": { "lines": 90, "branches": 85 },
    "added": { "lines": 80, "branches": 80 }
  }
}
```

Monorepo — change two lines:

```json
{
  "sourceRoots": ["packages/*/src"],
  "groupBy": "package"
}
```

`groupBy: "package"` groups by the nearest ancestor `package.json`, so
`packages/api/src/x.ts` is its own group and a root-level `src/` is `.`.
`groupBy: "directory"` groups by the first path segment instead; use it when
the repo has no package manifests per area.

## 2. Thresholds file

Written by `verify-coverage.mjs --update`; do not hand-write the numbers.

```json
{
  "$comment": "Coverage ratchet. Floors may only rise: `node scripts/coverage/verify-coverage.mjs --update` sets each to one outcome below the measurement (an exact percentage a measurement can equal); lowering one needs --update --force plus a reason in review. Measured 2026-01-15 on abc1234 with @vitest/coverage-v8@4.1.12 (V8). Re-baseline after a refactor with --update, not by editing a number.",
  "packages": {
    ".": {
      "lines": 86.2,
      "branches": 80.1,
      "functions": 84.0,
      "statements": 86.2
    },
    "packages/api": {
      "lines": 91.4,
      "branches": 87.3,
      "functions": 90.0,
      "statements": 91.4
    }
  },
  "perFile": {},
  "diff": {
    "changed": { "lines": 90, "branches": 85 },
    "added": { "lines": 80, "branches": 80 }
  }
}
```

`perFile` is optional and **all-or-nothing per group**: once a group has a
per-file block, every measured file in it needs an entry, or the unfloored file
is a failure (that is the point — an unfloored file is a blind spot). Generate
the block with `--update` rather than hand-writing it; a hand-written block that
lists only the interesting file will fail the next gate run.

The `$comment` is the provenance record. Update it when you re-baseline; a
number with no date or tool version cannot be audited.

## 3. Package scripts

```jsonc
{
  "scripts": {
    "test": "vitest run",
    "coverage": "vitest run --coverage",
    "verify:coverage": "vitest run --coverage && node scripts/coverage/verify-coverage.mjs",
    "verify:coverage-diff": "node scripts/coverage/verify-coverage-diff.mjs",
    "coverage:gaps": "node scripts/coverage/coverage-gaps.mjs",
    "verify:test": "pnpm run verify:coverage && pnpm run verify:coverage-diff"
  }
}
```

`verify:test` is the one a CI job or a pre-push hook calls. Keep the plain
`test` script fast and uninstrumented for the local loop.

If `.gitignore` has a bare `coverage/`, it also ignores `scripts/coverage/` —
the gate scripts are then silently untracked and never reach CI. Anchor the
ignore as `/coverage/` and confirm with `git ls-files scripts/coverage`.

## 4. GitHub Actions

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0          # the patch gate needs the base history

      - uses: pnpm/action-setup@v4
        with:
          version: 10

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - run: pnpm install --frozen-lockfile
      - run: pnpm test

      - name: Coverage
        run: pnpm run coverage

      - name: Ratchet
        run: node scripts/coverage/verify-coverage.mjs

      - name: Patch coverage
        run: node scripts/coverage/verify-coverage-diff.mjs

      - name: Upload coverage
        if: always()               # a red run's report is the useful one
        uses: actions/upload-artifact@v4
        with:
          name: coverage
          path: coverage/
          retention-days: 14
```

Notes:

- `fetch-depth: 0` (or `git fetch origin ${{ github.base_ref }}`) is required
  for `verify-coverage-diff`. Without it the gate fails with "no base ref",
  which is the correct loud failure.
- Run the instrumented suite **once**; do not call `pnpm run verify:coverage`
  if the previous step already produced the report. The script only reads it.
- If the suite is slow, split the plain test job from the coverage job. Do not
  skip the coverage job on `main`.
- A matrix run needs merged reports before the ratchet; see
  `typescript.md` §3.

## 5. PR checklist

```markdown
## Coverage

- [ ] New/changed executable lines meet the patch floor (90/85; 80/80 for a
      new file).
- [ ] Any new `coverage.config.json` exclusion has a reason in the PR.
- [ ] No new `/* v8 ignore */` / `/* istanbul ignore */` without a reason.
- [ ] If the floor was raised, `coverage-thresholds.json` is in the diff.
- [ ] If a floor was lowered, the PR says which code moved and why the test
      did not move with it.
- [ ] A defect found while covering has an issue and a regression test.
```

## 6. Baseline report

Use this when the first measurement is taken, and again at the end of a
campaign. It is the artefact that makes the number auditable.

```markdown
# Coverage baseline — YYYY-MM-DD

- Commit: <sha>
- Command: `vitest run --coverage`
- Tool: `@vitest/coverage-v8@4.1.12` (V8 provider)
- Scope: `packages/*/src/**/*.ts`, 181 files, 19 groups
- Excluded: `**/*.d.ts`, `**/index.ts` (pure re-exports), `generated/`,
  `console-app/` (browser UI, separate suite)

## Totals

| Metric | Covered / total | % |
|---|---|---|
| Lines | 10,808 / 10,969 | 98.53 |
| Branches | 10,732 / 11,661 | 92.03 |
| Functions | 2,351 / 2,423 | 97.02 |
| Statements | 12,240 / 12,614 | 97.03 |

## Groups below goal

| Group | Lines | Branches | Risk | Next |
|---|---|---|---|---|
| `packages/audit` | 94.17 | 87.00 | medium | error paths |
| `packages/compression` | 96.37 | 85.50 | low | branch matrix |

## What this number does not see

- Integration paths that need a real Redis / model server (separate suite).
- Whether the assertions are meaningful (mutation testing, not run yet).
- Generated code and the browser console (excluded by scope).
```

## 7. Commit messages

The diff is the review; the message explains a number that moved.

```
chore(coverage): baseline at 61.4% lines / 52.0% branches

First measurement on the scoped sources (src/**, 84 files). The floor is the
measured baseline, not the 90/85 goal; the patch gate is at the goal so new
code stops making it worse.
```

```
test(coverage): cover the retry and timeout branches in routing

Adds the attempt-exhaustion and deadline paths; routing moves 88.1 → 93.4
lines and 79.2 → 88.6 branches. Floor raised with --update.
```

```
chore(coverage): re-baseline after the http split

server.ts became admission/streaming/transport/routes/*, so 13 files moved and
six have no floor. Re-baselined with --update --force after the refactor
committed. The largest drop (provider/sse.ts, 5.8 points) is the grammar
moving to core/sse.ts, whose floor now carries it; no behaviour lost a test.
```

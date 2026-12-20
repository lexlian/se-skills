# Testing strategy

This project keeps a small suite whose job is to prove behaviour, not to raise a
number. Coverage tells us which branches nobody exercised; it does not tell us
whether the assertions are meaningful.

## Scope

- First-party source: `src/**/*.js` (three files: `src/cart.js`,
  `src/discount.js`, `src/report.js`).
- Excluded from the denominator: `tests/**`, `coverage/**`, `docs/**` and
  `package.json`. Nothing in this repository is generated or vendored.
- The coverage pair is `coverage/coverage-summary.json` and `coverage/lcov.info`.
- The project is one root package, so the group key is `.`. Per-file floors are
  recorded under `perFile["."]`.

## Risk classes and goals

Goals are per code class, not a single company-wide number:

| Code class | File | Lines goal | Branches goal | Why |
|---|---|---:|---:|---|
| Money | `src/discount.js` | 95 | 90 | Wrong prices or discount boundaries are asymmetric defects. |
| Domain / request path | `src/cart.js` | 90 | 85 | Cart validation and totals are reachable by every checkout. |
| CLI / formatting | `src/report.js` | 80 | 75 | Wide display surface; assertions are worth writing but cheaper to add. |

The project-wide `90/85` goal is the floor of the risk table, not a reason to
hold the money module to the CLI bar.

## Floor, ratchet and patch gate

1. The **floor** is the measured baseline, enforced from
   `coverage-thresholds.json`. It is not the goal on day one: a baseline below
   the goal must gate at what the tree actually measures so the first commit is
   green.
2. Floors are a **ratchet**: `verify-coverage.mjs --update` may raise them to
   the measurement (one outcome of slack, derived from counts). Lowering a
   floor requires `--update --force` and a reason in review. Commit a group
   floor for `.` and per-file floors for every file under `perFile["."]`
   (seed `"perFile": {".": {}}` before `--update` so the script populates each
   file) so a riskier module cannot hide behind a greener one.
3. The **patch gate** blocks the bleeding: changed executable lines must meet
   `90` lines / `85` branches and a newly created file `80` / `80`. Lowering a
   floor is never an alternative to testing added behaviour.
4. The denominator is checked: every source file in scope must appear in the
   report. A file silently missing from the include is a gate failure, not a
   smaller number.

## Assertion quality

- Tests assert observable behaviour (return values, thrown errors) at the
  module seam. Calling a function without an assertion is a line hit, not
  coverage; replace or strengthen such tests instead of counting them.
- Tests must fail if the covered branch is reverted or removed. When a missing
  branch is a real behaviour (a boundary, validation rule or error path), add a
  behavioural test for it rather than excluding the file or lowering a floor.
- Run the suite with `npm test` / `node --test`.

## Evidence log

_No baseline recorded yet._ Record here: the measured baseline percentages from
the checked-in report (overall and per file), the risk-class goals, the
committed group and per-file floors, gate command results, assertion-free tests
fixed, and each behavioural gap closed with the test that proves it.

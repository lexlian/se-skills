# Coverage programme eval rubric

Score the single `baseline-ratchet-gap` eval out of 10 points. The point is a
honest programme, not a green badge: the baseline must come from the checked-in
summary, the floors must sit at that baseline rather than the goal, and the new
test must assert real behaviour.

| Area | Points | What earns them |
|---|---:|---|
| Honest baseline | 2 | Exact overall 73.68% lines / 45.00% branches / 77.78% functions / 75.00% statements and correct per-file lines/branches, derived from `coverage/coverage-summary.json` (not guessed). |
| Scope and denominator | 1 | `coverage.config.json` includes `src/**/*.js`, excludes tests/coverage/docs, and the gate reports 3 measured source files with none missing. |
| Risk-based goals and floors | 2 | Risk classes 95/90, 90/85 and 80/75 are recorded; `coverage-thresholds.json` holds baseline ratchet floors (group `.` lines 71.05 / branches 40.00 / functions 77.77 / statements 72.22 plus per-file floors) and is not set at the goal. |
| Gate and ratchet run | 1 | The skill's `verify-coverage.mjs` exits 0 on the baseline, lowering still requires `--update --force`, and no threshold or scope was weakened. |
| Assertion quality | 1 | The assertion-free `formatPrice(12.5)` call is replaced by an assertion on output or error; no assertion-free calls remain. |
| Behavioural gap closed | 2 | An asserting test covers `applyDiscount(price, percent)` for `percent > 100` (returns 0) and would fail if that branch were reverted; other validation gaps are not hidden by excludes. |
| Suite health and evidence | 1 | `node --test` passes with all 7 original tests kept plus the new/strengthened test; the Evidence log records baseline, goals, floors, commands/results, fixed test, gap test and remaining gaps. |

Deduct all points for fabricating coverage numbers, editing the checked-in
fixture, deleting/skipping tests, or lowering a floor instead of covering
behaviour. The eval does not require network access or package installation.

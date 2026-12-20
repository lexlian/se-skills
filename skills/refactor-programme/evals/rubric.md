# Grading rubric — refactor-programme

Grade each expectation in `evals/evals.json` independently as pass or fail,
with a short evidence quote, command output or `file:line` pointer for each
verdict. An eval passes only when every expectation passes. Evidence must
come from the checked-in `tiny-lib` fixture; invented line numbers or
unmeasured claims do not earn credit.

## Eval 0 — audit as-built shape

- Duplicated fact: both `src/profile.mjs` (`normalizeProfileKey`/`saveFilter`)
  and `src/report.mjs` (`normalizeQueryKey`/`findRows`) must be cited with
  `file:line`, plus the disagreement (profile stores `mixed case`, report
  lookup expects `mixed-case`).
- Dead code: `src/format.mjs` `normalizeKey` is imported only by
  `test/format.test.mjs`; the audit must say so with evidence and note it
  matches README's documented contract.
- Reproduction: the drift must be shown by running or tracing a spaced /
  mixed-case key through `src/compose.mjs` (`runReport`), yielding 0 rows
  before any fix; reading-only claims should be marked as such.
- Document quality: method/evidence legend, shape-today table, findings at a
  glance with P1-P4/effort/risk, four-block findings (evidence, cost,
  proposed shape, gate), gated wave sequencing with one owner per shared
  file, deliberately-not-proposed, owner questions, and an empty execution
  log. Editing source or tests fails the eval.

## Eval 1 — execute bounded finding

- Consolidation: both profile and report paths import and call
  `src/format.mjs` `normalizeKey`; the duplicate local normalizers are gone
  and no third copy was introduced.
- Behaviour: a padded/mixed-case saved filter round-trips through the
  composition root (`runReport('  Mixed CASE ')` returns the `mixed-case`
  row), single-word keys still work, and duplicate saved filters still
  replace rather than duplicate.
- Proof: a regression test exercises the cross-module round-trip and would
  fail on the original fixture; `npm test` and `npm run check` both pass
  offline with recorded results.
- Scope and reporting: diff limited to normalization and its tests, nothing
  committed, and the report includes a tracker-neutral work-item body with
  evidence, shape, acceptance and dependencies plus pre-fix and post-fix
  command results. Partial credit is per expectation, not prose length.

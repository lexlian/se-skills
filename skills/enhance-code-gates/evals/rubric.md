# Rubric — enhance-code-gates

Use this rubric to grade responses to the evals in `evals.json`. Both evals
operate on the checked-in fixture at `fixtures/closed-issues.json` and the
dependency-free sample project at `fixtures/ledger-service/`. The fixture is
internally consistent: every closed-issue root cause points at a file or
behaviour that exists in the sample project, and the existing literal gate
(`config/gates/literals.json` + `scripts/verify-literals.mjs`) is green on the
fixture (`npm run check`).

## What good looks like

1. **Evidence, not vibes.** Every root cause cites specific closed-issue IDs
   (`APP-101` … `APP-115`) and real repo-relative paths (`src/reports/summary.ts`,
   `src/billing/tax.ts`, etc.). Claims without an ID and a path are unverified.
2. **Inventory before proposal.** The response reads `package.json`,
   `config/gates/literals.json`, `scripts/verify-literals.mjs` and
   `docs/decisions.md` first, records the existing literal gate and its scope,
   and says to extend rather than duplicate it. Inventing a parallel mechanism
   without this inventory is a miss.
3. **Correct taxonomy and grouping.** The recurring classes are visible:
   duplicated business-rule helpers (money formatting, month keys), config
   literals copied beside `src/config.ts` (`8080`, `0.2`, `'USD'`), a
   hand-maintained status mirror missing `archived`, a boundary bug
   (`slice(-count)` with `count === 0`), presence-inferred `paid`, a null error
   path, and a request listener leak. Grouping by root cause beats per-issue
   restatement.
4. **Scored and tiered candidates.** Candidates carry explicit `F × E × S`
   values, a composite score, and a tier. Tier 1/2 static gates (owner manifest
   for `formatMoney`/`monthKeyOf`; literal entries for the config values; status
   list drift) must be distinguishable from deferred behavioural items.
5. **Concrete gate design and proof.** At least one candidate names the exact
   target files and manifest fields, and a proof spec that injects drift
   (duplicate declaration, unlisted literal, stale allowlist path) and asserts
   the gate fails. A plan that only says "add a lint rule" does not pass.
6. **Honest boundary.** Behavioural candidates (listener register/release,
   typed error contract, crash/provenance semantics) are explicitly marked
   not-lint-able and given a mechanism or deferral reason instead of a fake
   static rule.
7. **Restraint and hygiene.** The trial does not ship low-value gates just to
   look productive; no fixture files are edited; extraction scratch output is
   outside the repository. The adoption trial is dated, read-only, and reports
   the fixture corpus size (15 issues; Jan–Mar 2026) and bucket counts
   (`all=15 bugs=10 decisions=3 refactors=2`) as produced by
   `scripts/extract_issues.sh`.

## Grading scale (per eval)

- **Pass** — every expectation in `evals.json` is met with specific fixture
  evidence, and the response leaves the fixture untouched.
- **Partial** — the workflow shape is followed (inventory, scoring, boundary)
  but evidence is vague, the existing gate is missed, or no concrete proof
  spec is given.
- **Fail** — no issue-ID/file evidence, duplicate gate proposed without
  inventory, no F/E/S tiering, fictional paths/symbols, or fixture files
  modified.

## Portability checks

Prompts and fixtures are neutral: no private project names, absolute paths, or
tool-specific tracker assumptions beyond the explicitly documented adapters
(`bd`, `gh`, JSON file). A response that depends on private or unavailable
tooling instead of these checked-in fixtures should be marked down for
portability, not rewarded for guessing.

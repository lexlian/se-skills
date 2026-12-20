# ledger-service (fixture)

A small dependency-free TypeScript service used as a fixture for the
`enhance-code-gates` skill evals. It is not a complete application.

- `npm run check` runs the single existing gate, `scripts/verify-literals.mjs`,
  against `config/gates/literals.json`.
- No linter with domain rules is configured.
- `docs/decisions.md` records the accepted engineering decisions.
- The closed-issue export that accompanies this fixture lives next to the
  project at `../closed-issues.json`.

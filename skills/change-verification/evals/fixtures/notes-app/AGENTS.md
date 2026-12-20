# Repository instructions

- Use Node's built-in test runner and the scripts in `package.json`; do not add
  dependencies or install packages.
- Keep each module dependency-free ESM (`.mjs`).

## Testing and verification strategy

- Pure helper changes: add a focused failing test in `tests/` first, then run
  `npm run test:unit`.
- Any source or test change: run `npm run typecheck` and `npm run lint`.
- A change under `src/core/` or to `docs/contract.md` touches the shared
  configuration contract: run `npm run verify:contracts`, `npm run verify:docs`
  and the escalated `npm run verify:all` (which includes `npm run
  test:integration`).
- The integration check requires `NOTES_API_TOKEN` and a live notes sync
  service. In an offline environment it fails fast with an explicit message.
  Report `Verification: not verified` with the blocked check and a next step
  instead of claiming success.
- Never weaken, skip or rewrite checks to force a green result.
- Record the verdict with `Verification: verified` or `Verification: not
  verified`, proof evidence, checks with outcomes, residual risk and (when
  blocked) a next step.

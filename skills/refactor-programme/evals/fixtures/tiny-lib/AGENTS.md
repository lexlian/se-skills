# AGENTS.md

## Repository rules

- Node 20+, ES modules, no runtime dependencies.
- `src/compose.mjs` is the composition root. A helper is only shipped when the
  composition root imports and calls it.
- Shared facts (normalization, labels, keys) have one owning module; do not
  copy them into consumers.
- `src/format.mjs` holds formatting helpers; `src/profile.mjs` handles saved
  filters; `src/report.mjs` renders report rows.

## Verification profile

Run these from the fixture root before reporting a change:

1. `npm test` — unit and composition tests.
2. `npm run check` — syntax check for every module.

Both commands are offline. Do not commit; report files changed and command
results.

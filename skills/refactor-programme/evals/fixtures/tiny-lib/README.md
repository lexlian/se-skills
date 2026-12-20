# tiny-lib

Small filter-and-report library used as a refactor-programme fixture. It is
ESM-only, has zero runtime dependencies, and runs on Node 20+.

## Behaviour contract

Filter keys are normalized by trimming surrounding whitespace, lowercasing
ASCII letters, and replacing each run of whitespace with a single hyphen. For
example, `"  Mixed CASE "` becomes `"mixed-case"`.

Saved filters and report lookups must use the same normalization, so a filter
saved under a padded or mixed-case key matches the same rows as an interactive
lookup.

## Commands

- `npm test` — runs `node --test`.
- `npm run check` — syntax-checks every module with `node --check`.
- `verification-profile.json` lists the same commands for tooling.

See `AGENTS.md` for working rules and `src/compose.mjs` for the shipped
request path.

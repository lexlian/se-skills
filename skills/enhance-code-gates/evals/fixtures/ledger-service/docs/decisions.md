# Decisions

- **D-001** (2026-01-05, accepted): Money is stored as integer minor units.
  `formatMoney` in `src/billing/format.ts` is the only formatter.
- **D-002** (2026-01-06, accepted): All runtime configuration lives in
  `src/config.ts`. Modules must not read `process.env` directly or copy
  configuration literals such as currency, tax rate or port.
- **D-003** (2026-01-07, accepted): Parse and lookup failures return typed
  errors from API boundaries, never `null`.

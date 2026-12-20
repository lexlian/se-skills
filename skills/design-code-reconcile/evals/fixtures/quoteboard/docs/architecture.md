# Quoteboard architecture

Quoteboard is an ES-module-only Node project with zero runtime dependencies.
Tests use the built-in `node --test` runner (`npm test`).

## Modules

| File | Role |
|---|---|
| `src/config.mjs` | Defaults and config merging. |
| `src/pricing.mjs` | Line-total arithmetic. |
| `src/report.mjs` | CSV formatting helpers. |
| `src/compose.mjs` | The single composition root: reads config, computes a quote, renders CSV. |

## Rules

- `src/compose.mjs` is the only place where config, pricing and reporting are
  wired together. Helpers are not a shipped feature until the composition root
  calls them.
- Keep shared behaviour in one module; do not duplicate pricing or report
  formatting rules.
- Any new persisted state (for example saved filters) needs a config key,
  an owner in this table, and a composition-root call.

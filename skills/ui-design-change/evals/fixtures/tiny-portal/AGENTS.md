# Repository instructions

- Vanilla ESM with Node built-ins only; do not add dependencies or install
  packages.
- Read `.ui-design-change.json` before a UI change. Architecture, domain model
  and API contract own entities, fields, capabilities and endpoints.
- If a screen needs an entity, field, capability or endpoint the architecture
  and API do not define, stop before editing UI, mock-up or manifest and record
  the gap and next step as `Verification: not verified`.
- `src/styles/tokens.css` owns tokens; `src/ui/manifest.json` owns screen
  identity and mapping. `npm run sync:mockup` updates only the managed token and
  screen blocks in `docs/mockups/portal.html`; hand-edit tables and other
  non-synced markup in the mock-up.
- Never weaken scripts, checks or docs to force a green result.
- Save the design-change record as `design-change.md` in the requested output
  location with the exact `Verification: verified` or
  `Verification: not verified` line, gate evidence, check outcomes, residual
  risk and (when blocked) a next step.

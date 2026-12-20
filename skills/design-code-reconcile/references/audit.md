# Phase 1 — Auditing claims against the shipped path

## Extract the claims

Read the component spec once and list every **behavioural** sentence. Ignore
motivation and market notes. Typical claims:

- "Reports support five export formats."
- "Saved filters are resolved from the user's profile."
- "Line totals apply a discount for orders of ten or more units."
- "Generated files are written atomically."
- "A deleted filter stops appearing on the next request."
- "Workspace members can share saved filters with teammates."

Number them. A claim you cannot number is a theme, not something you can
verify.

## The four checkpoints

For each claim, walk these in order and keep the evidence.

| # | Checkpoint | Question | Evidence |
|---|---|---|---|
| 1 | Contract | Does a canonical type/field/option exist? | `file:line` |
| 2 | Producer | Does anything populate it at runtime, or only accept it? | `file:line` |
| 3 | Call site | Does the composition root pass producer → consumer? | `file:line` |
| 4 | Observable | Does a request/user see different behaviour? | test or trace |

Checkpoint 3 is the one that catches the expensive bugs. A function can be
exported, typed, unit-tested, and still never called. Open the assembly
function (`serve.ts`, `main.ts`, `app.ts`, the composition root) and follow
the argument.

## Mismatch taxonomy

| Class | Meaning | Becomes |
|---|---|---|
| `implemented` | All four checkpoints pass | nothing |
| `implemented differently` | Behaviour exists, shape/prose is wrong | docs chore |
| `inert` | Type/option exists, nothing reads it | bug or feature |
| `missing` | No path at all | feature |
| `contradicts` | Code does the opposite of the doc | bug + decision |

An `inert` claim is usually worse than `missing`: the docs, the config, and
the tests all imply the control works, so nobody looks.

## Matrix template

```markdown
| # | Claim (source §) | Expected | Actual | Evidence | Class | Decision/work item |
|---|---|---|---|---|---|---|
| 1 | Saved filters resolve from profile (§3.2) | active filter narrows report rows | filters are accepted but never read | `src/report/compose.mjs:…` | inert | D-filter-resolution |
| 2 | Export includes a currency column (§4.1) | CSV header contains `currency` | option is parsed, formatter is called without it | `src/report/csv.mjs:…` | inert | D-export-columns |
| 3 | Totals round to whole cents (§2.4) | quantity × price rounded per line | price added before rounding | `src/pricing.mjs:…` | contradicts | D-total-rounding |
```

Keep the matrix in the PR description or the audit doc. It is the artifact a
reviewer uses to check you did not just read the happy path.

## Traps that produce false "done"

- **Test-only green.** The suite tests a library function; the composition
  root never imports it. Always check checkpoint 3.
- **Dead config.** A YAML option parses into a type but no call site consumes
  it. Search for the option's field name, not just its schema.
- **Silent skip.** A loop `continue`s past records it cannot represent (an
  unknown category, a missing region, an unsupported version). The API looks
  healthy and returns 401/empty for the dropped rows. Make it fail loudly.
- **Two-step install.** Two related pieces of state swap separately, so one
  request sees generation N's policy with N+1's keys. Look for two
  assignments where there should be one pointer.
- **Inert flag.** `Settings.includeCurrency` is populated everywhere and read
  nowhere. Trace the decision function, not the type.
- **Generated-doc drift.** A catalog/OpenAPI/SBOM gate passes because the
  generator was rerun, while the hand-written contract still lies. Gates
  prove consistency, not truth.
- **Closed issue as proof.** A closed ticket says someone believed it was
  done. Verify the call site anyway; reopen with evidence if it is not.

## Scope the audit before writing anything

Finish the matrix before choosing fixes. The matrix changes the plan: three
"missing" rows may be one shared contract, and five "inert" rows may be one
unwired composition root. Writing code row-by-row creates five half-features
instead of one seam.

Hand the matrix to the user with a one-paragraph summary and ask two things:
which rows are in scope this cycle, and which decisions need their input.

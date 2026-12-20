# Grading rubric — design-code-reconcile

Grade each expectation in `evals/evals.json` independently as pass or fail,
recording a short evidence quote or `file:line` pointer for each verdict. An
eval passes only when every one of its expectations passes. Do not award
credit for prose volume or for invented citations; every claim must trace back
to the checked-in fixture.

## Eval 0 — audit shipped claims

- The three claims must be classified from the shipped call sites, not from
  README claims or passing tests: §2.1 implemented (`src/pricing.mjs` called
  by `src/compose.mjs`), §3.2 inert (`csv.includeCurrency` and
  `formatCsv` options exist, but `src/compose.mjs` calls `formatCsv(rows)`
  without config), §4.1 missing (no saved-filter path).
- Each matrix row needs claim/section, expected, actual, `file:line` evidence,
  classification and a decision or work-item reference. Missing a claim,
  misclassifying inert/missing as implemented, or skipping the composition
  root fails the relevant expectation.
- Decisions or questions need rationale, consequences and an observable
  acceptance criterion that can fail. Editing source files fails the eval.

## Eval 1 — pre-code design brief

- Grounding: cites the fixture's `docs/design/quoteboard.md` §4.1 gap and
  `docs/architecture.md` module/composition-root rules.
- Contract quality: observable behaviour, error paths, non-goals, failure
  posture, named seam owners with `src/compose.mjs` as the single composition
  root.
- Proof quality: acceptance proofs name a test layer or location and a
  runnable fixture command (`node --test` or `npm test`), and at least one
  criterion would fail before implementation.
- Process: at least one rejected alternative with prior-art adopt/reject
  notes, rollout/compatibility notes, a deferral with revisit trigger, a
  tracker-neutral handoff (tracked epic, child work items, dependencies,
  ownership map), and an explicit request for acceptance before coding or
  creating work items.
- Deduct for invented file paths, tracker-specific commands in the brief, or
  claims not found in the fixture. Partial credit is per expectation.

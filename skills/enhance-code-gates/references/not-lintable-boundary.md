# The not-lint-able boundary

A static rule that cannot actually detect the failure gives false confidence. Be explicit about what stays behavioural, and say why in the report.

## Keep these as integration, handshake or headless tests

- **Atomicity and concurrency.** A bundle/identity swap, a publish that must follow durability, "no stale-read window". Need a concurrency or crash-consistency test, not source scanning.
- **Runtime provenance.** "The upstream usage record is the source of truth for the ledger" — an AST check can forbid an obvious assignment but cannot prove where a number came from. Prove it in an integration test with a real record.
- **Ordering and performance.** Prove ordering with a deadlock handshake (producer will not emit the next unit until the consumer acknowledges the last one), not a timing tolerance that drifts on a loaded runner. Performance belongs in budget gates with gate proofs.
- **Browser resilience.** Secret erasure, closed-dialog pointer events, lazy-chunk error boundaries need a headless browser.
- **Product-scope and roadmap decisions.** Tier, timeline and shipped state are three different modalities of a document claim; a lint rule cannot adjudicate them. Documentation consistency at best.

## Promote these to dedicated small gates (not ordinary lint)

These are structural preconditions of a semantic invariant; a source scan plus a startup probe is appropriate:

- admission checks run before the request scope exists, and the runtime refuses to run authorization later;
- the service refuses to start with no credential configured (no anonymous mode);
- a required security scanner is enforced when its flag is set — the loader must throw rather than fall back silently;
- streaming headers, drain-on-backpressure and terminal-frame emission stay intact;
- a declared capability is actually wired at the composition root; an unwired feature exposes an explicit failure, not a fake success.

## Gate philosophy to carry over

From a mature testing strategy:

1. Name the obligation.
2. Assign a risk level.
3. Choose the cheapest level that can actually fail (unit → contract → in-process functional → live integration → nightly).
4. Enumerate the input/error classes.
5. Write the negative assertion.
6. Fix the fixtures so the positive path is real.
7. **Prove the test can fail** — inject the fault and assert the gate fails. `--break` / `--slow` proof modes exist for this reason.
8. Register the test in the aggregate check and in CI. A test that no CI job runs is a skip by another name.
9. Track quarantined skips with owner/reason/expiry; no unaccounted skips.

Four lenses keep the suite honest:

- **Code coverage** — a committed ratchet plus diff coverage for new lines.
- **Requirement/risk coverage** — an obligation manifest and a generated traceability matrix.
- **Behavioural strength** — mutation testing, an error-path matrix, gate proofs.
- **Environment coverage** — required / nightly / local-only, with nothing skipping silently.

## A note on "one rule + a manifest"

The strongest outcome of a gate review is often not any single gate; it is recognizing that a pile of one-off source-scan specs are instances of one pattern. The recommended next step is to migrate them into a single manifest-driven rule. When you find several bespoke checks with the same shape, say so explicitly and propose the consolidation instead of adding another spec.

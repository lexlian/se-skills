# Semantic verification: choosing a mechanism that can actually fail

A lint rule is the cheapest gate for a *source-shape* property. It cannot prove a runtime property. This reference covers the rest of the toolkit so that "not lint-able" becomes a positive choice, not a shrug.

## The selection test

Before choosing anything, write the property as one falsifiable sentence:

> "If someone changed **X**, this check would fail with **Y**."

If you cannot name both X and Y, the check is probably assertion-free coverage, a doc statement, or a test that never runs. A common pattern in closed-issue corpora: many bug fixes add a spec while only a minority cite an aggregate gate — the specs that never prove they can fail are claims that can drift.

Then ask: *what is the cheapest level that can detect X?* Start at the lowest rung and stop at the first level that can fail:

1. **Type-level** — make an invalid state unrepresentable.
2. **Static source scan** — literal or owner manifest (the main skill).
3. **Conformance / parity** — two implementations must agree over a shared corpus.
4. **In-process functional** — real server, ephemeral port, mock upstream.
5. **Integration / resilience** — real dependencies, restart, crash, two instances.
6. **Headless browser** — visible state, focus, secrets, lazy failures.
7. **Nightly / soak** — long-running and load-dependent properties.

## Mechanisms and what they really detect

| Mechanism | Detects | Cannot detect | Typical example |
|---|---|---|---|
| **Type widening** | A call site omitting a required fact; a guessed fallback silently defaulting | Whether a value is correct at runtime | Adding a required identifier to a row type makes hand-built rows that omit it a compile error |
| **Conformance / parity spec** | Two implementations drifting apart; a new branch breaking byte/set equality | Whether the shared rule itself is right | Two currency or period helpers compared over a shared corpus until one owner remains |
| **Handshake test** | Ordering and backpressure bugs — the producer withholds the next unit until the consumer acknowledges the last | Timing regressions that still order correctly | A buffering implementation deadlocks the test; a p99 threshold would pass on a fast runner |
| **Startup / config probe** | A deployment that would silently run unpoliced or anonymously | A correctly configured deployment that later loses its credential | Refusing to start with no credential configured, asserted by a live startup check |
| **Integration with real dependencies** | Provenance and durability — upstream usage records reaching the ledger, revision surviving a restart | Source-level intent | A ledger spec seeded with a real upstream usage block; a durable counter surviving a restart with real data |
| **Crash / rotation consistency** | Partial writes, publish-before-durable, anchored chains | The happy path | A log rotation that anchored its chain head before it hit disk; only a boundary-triggered integration test caught it |
| **Headless browser** | Secret erasure, closed-dialog pointer events, lazy-chunk error boundary, real console flow | Server-side correctness | A key moved out of `sessionStorage`/query string, a dialog focus fix, an error boundary on a lazy chunk |
| **Generated-artifact compare** | Hand-maintained lists drifting from a canonical export | A wrong canonical export | A declared phase list vs a catalog vs a console manifest; CLI help or schema snapshots |
| **Mutation / fault injection** | A test whose assertion never runs, a gate that passes no matter what | Behaviour nobody thought to mutate | Gate proof flags (`--break`, `--slow`) and coverage of malformed rule fields |

## Anti-patterns to call out explicitly

- **A timing tolerance as an ordering proof.** Compare on a loaded runner and a buffering implementation passes. Use a handshake.
- **An assertion-free line hit.** Coverage says the line ran, not that the behaviour is right. Add a negative assertion.
- **Re-baselining a red threshold.** When coverage or a gate goes red, fix the cause; explain any floor move in the commit message with evidence that code moved.
- **An env-gated test no CI job runs.** That is a skip by another name. Register the flag in the CI matrix, or mark it as a deliberate local-only check in the skip register.
- **A free-form checklist as enforcement.** If a doc says "remember to update these three lists", make it a generated list or a gate.
- **A test that only exercises the happy path of a new seam.** Adding a producer to a seam fails first at coarse selectors and partial records; test a second producer and an unrecognized record shape.
- **A static rule that cannot see the failure.** If the same fact has two different names (a browser copy that cannot import the backend package), a symbol-name scan cannot flag it. Name the limitation and use a conformance spec on the arithmetic instead.

## Procedure

1. State the falsifiable property.
2. Find the cheapest mechanism in the ladder that can detect a violation.
3. Write the negative assertion first; make the fixture real.
4. Prove the check fails by injecting the fault (a `--break` mode, a temporary second declaration, a stopped dependency).
5. Register it in the aggregate check and CI; record environment requirements and quarantined skips.
6. In the report, pair each static gate with the semantic checks that cover what it cannot see — and say which cases you deliberately left behavioural.

## Relationship to the lint gates

The two are complementary, not alternatives. A canonical-owner gate keeps a helper from being duplicated; a conformance spec proves the single helper's output is still correct. A literal gate keeps a config value in one place; a startup probe proves the service refuses a bad deployment. Ship both when the bug class has both a source shape and a runtime consequence.

# Recurring root-cause taxonomy (checklist)

Ten categories distilled from a large closed-issue corpus (bugs, refactor findings and decision records) across TypeScript codebases. Use as a checklist when grouping bugs; a real corpus will have its own mix. Each row names the signature, typical evidence, and whether a static gate fits.

| # | Category | Signature | Typical evidence | Static gate fit |
|---:|---|---|---|---|
| 1 | **Fact with more than one home drifts** | A concept (config value, error taxonomy, pricing rule, formatter) gets 3–5 hand-rolled copies; they disagree | Refactor and consolidation findings; multiple near-identical helpers with slightly different branches | **Yes** — owner manifest + literal allowlist |
| 2 | **Producer dropped across a seam** | A producer exists, but a coarse selector or partial record silently loses it; fail-open | Bug cluster where a field is populated upstream and omitted by a hand-built record or filter | Partly — shape/param scans; mostly behavioural |
| 3 | **Re-derived business rules disagree** | The same rule is recomputed in several readers with different fallbacks; a hand-built row omits a required field | Bug reports showing two views of the same number disagree; duplicated rule helpers | **Yes** — canonical owner + widen the type so omission fails compilation |
| 4 | **Lifecycle, unwind and containment** | Resource acquired before a possible throw with release at only two sites; listener never removed; unbounded `.push`; cleanup method with no production caller | Leak and cleanup bugs; resource registered on one path, released on another; dead cleanup helpers | Partly — register/release pairing and dead-cleanup gates (Tier 2) |
| 5 | **Boundary / sentinel arithmetic** | `slice(-0)` keeps everything; `Infinity - Infinity = NaN` kills a tiebreak; split at first separator; dated window drops its first segment | Edge-case bugs whose fix adds a guard for zero, negative, sentinel or empty-segment input | **Yes** — AST rules; ordering itself via handshake |
| 6 | **Config/context ignored; boundaries inferred** | Hardcoded literal beside a configured value; status inferred from a value's presence; required claim not enforced; prefix matched with `includes()` | Bug where a config change had no effect, or a boundary accepted input it should reject | **Yes** — literal gate, structured-error gate, required-claim gate |
| 7 | **Durable state / generation discipline** | In-memory counter vs cached revision; publish before durable; absent value coerced to a semantic default | Crashed or restarted process serves stale state; duplicate side effects after restart | No — concurrency/transactional behaviour |
| 8 | **Library / wire-format misuse and list drift** | Library-specific options object reaches a different client; hand-maintained mirrors of a canonical export | Client/server incompatibility; a list in one file missing entries present in the canonical one | **Yes** — wire-form gate; extend generated-list gates |
| 9 | **Gate / test harness hygiene** | Fixed port collides with a developer process; test uses the wrong HTTP method; coverage floors flap; one-off regression instead of a structural gate | Flaky CI or a test that passes without exercising the behaviour; repeated manual checklist steps | **Yes** — literal gate covers the fixed port; harness hygiene gate |
| 10 | **Durable design invariants** | Principles stated as must/never/always in ADRs: auth before scope, no anonymous mode, records must come from a real source, a declared capability is wired | ADR/decision records with absolute wording; incidents that violate a stated principle | Mostly behavioural — dedicated startup probes, not ordinary lint |

## The structural gap to look for

In many projects, **every domain rule lives in bespoke `verify-*` scripts or unit specs, while the general linter is hygiene-only**. Consequences:

- a developer editing source gets no immediate domain feedback;
- each new invariant is added as a bespoke one-off spec;
- specs are invisible to the lint command, so contributors don't know they exist.

That is the pitch for this skill: convert the recurring *shape* into one rule with a manifest. Quantify the gap when you report it — count how many bug resolutions cite a new/changed spec versus an aggregate gate, rather than asserting the gap from intuition.

## Generalizable lessons worth repeating in reports

- When adding a producer to a seam, read **what selects it** and **what carries it**, not just where it plugs in.
- A fact with more than one derivation site will eventually disagree with itself; collapse derivations *and* widen the type.
- Register a resource's release at acquisition (one LIFO cleanup stack); prove every cleanup hook has a production caller.
- A sentinel is not a number and zero is not "the last N".
- Status/outcome must be decided from a typed classification, never inferred from whatever value is present.
- A required claim or field must be declared on the seam and enforced at every boundary; "the library checks it if present" is not validation.
- A monotonic value that outlives a process must come from durable state; "reasonable default" for an absent value is a semantic change.
- Any hand-maintained mirror of a canonical export must be generated or gated.
- Prove ordering with a handshake, not a timing tolerance.

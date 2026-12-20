# Phases 2–3 — Prior art and decision grilling

## Search before you choose

One search per decision. Good query shapes:

| Need | Query |
|---|---|
| A mechanism | `<mechanism> prior art`, `<mechanism> design`, `<mechanism> RFC` |
| A product precedent | `<vendor> <feature> documentation`, `<vendor> permission sets` |
| A standard's rules | `RFC 7644 PUT pagination filter`, `JSON Schema validation` |
| A failure mode | `<mechanism> pitfalls`, `<mechanism> security considerations` |

Record four things for every source: the mechanism, the source, what you
adopt, what you reject and why. A decision with no rejected alternative is a
preference.

Prefer primary sources — standards bodies, vendor docs, source code — over
summaries. If the network is unavailable, use the repo's dependencies and
existing docs and say that you did; never invent a citation.

## The grilling script

For each decision, write a short brief before asking:

```markdown
### D-<label> — <the fork in one sentence>

**Context.** What the doc claims, what the code does, and the concrete
failure this causes today.

**Options.**
- A. <option> — consequence, operational cost, precedent.
- B. <option> — consequence, operational cost, precedent.
- C. Keep current behaviour — what breaks, and who notices.

**Recommendation.** <option>, because <reason tied to the product, not to
implementation convenience>. It changes if <condition>.

**Consequences if chosen.** Tables/config/APIs that move; what gets deferred.
```

Ask the user with the options visible. Do not bury the fork in a paragraph
and ask "does this look good?".

### What to ask the user vs decide yourself

Ask when the answer changes product behaviour, trust boundaries, or
operational burden:

- Who is allowed to grant authority?
- Is a source authoritative or advisory?
- Is a capability in v1 or deferred?
- One workspace per account, or multi-workspace?
- What happens during an outage: fail open, fail closed, or degrade visibly?

Decide and recommend when it is a technical means to an already-agreed end
(caching strategy, index shape, internal module split). Say that you are
deciding it and why.

### Deferral is a decision

A deferral needs a name, a reason, a revisit trigger, and a visible interim:

```markdown
**Decision.** Defer scheduled report delivery; reports run on demand only
this cycle.

**Why.** Background scheduling and delivery retries are a larger change than
the saved-filter fix this component needs.

**Revisit when** a workspace needs a report delivered without an interactive
request.

**Interim.** A request for scheduled delivery is refused with
`not_supported` and names the missing capability. No report is silently
dropped.
```

An indefinite "later" with no trigger is how a known bug becomes a permanent
feature.

## Decision-record template

One file per component, e.g. `docs/design/<area>-decisions.md`:

```markdown
# <Area> — <Name>: Technical Decisions

**Date:** YYYY-MM-DD
**Status:** Recorded. Where this conflicts with the dated component draft,
this document wins.
**Contract:** [<area>.md](<area>.md)
**Related decisions:** D…, D…
**Related audit findings:** F…, F…

## Decision index

| Label | Decision | Work item | Status |
|---|---|---|---|
| `D-…` | one line | `<epic>.1` | Decided |
| `D-…` | one line | `<epic>.2` | Deferred |

## 1. <Decision title>

**Context.** The claim, the code, the failure.

**Decision.** What the system will do, in the present tense.

**Why.** Product reason, trust boundary, or operational constraint.

**Prior art.** Named systems/standards, and what we take from each.

**Consequences.** Types, APIs, tables, config, tests, migration.

## 2. …

## Rejected alternatives

| Alternative | Why rejected |
|---|---|

## Effect on the written contracts

- Which sections of the component doc move, and how.
```

Write each section as the decision settles. A decision record reconstructed
from memory at the end quietly rewrites history.

## Keep decisions and tasks separate

The decision record contains no task list. The tracked epic owns execution
state. Mixing them is how a doc starts saying "in progress" and stops being
a contract.

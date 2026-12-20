# Phases 1–2 — Reading the as-built shape and proving the cost

## Reading order

1. **The frame.** Architecture/package graph, working rules, the component's
   design doc, the decision record, the existing analysis docs. You are
   reading the *shipped* code; the design is a claim list, not a description.
2. **The entry points.** The composition root, the request path, the public
   exports. These tell you what is actually reachable.
3. **The seams.** The modules the component exports to others, and the modules
   it imports from below. A seam repeated on both sides of a package boundary
   is usually a finding.
4. **The tests.** Names and assertions, not just counts. A heavily tested
   function with no call site is a finding, not a comfort.

Use the code-intelligence index before a grep loop:

```
codegraph_status
codegraph_context "<component or feature>"
codegraph_search "<symbol>"
codegraph_trace "<from>" "<to>"
codegraph_callers / codegraph_callees / codegraph_impact
```

Then open the file to confirm the detail. The index tells you where to read;
it does not replace reading the call site.

## The three questions, expanded

### 1. How many truths?

One fact should have one editable home. Look for:

- **A grammar with many renderers and one parser.** Paths, URLs, slugs,
  cache keys, canonical JSON, error envelopes. Count the renderers; check
  whether the parser is the only validating copy. Renderers agree today by
  inspection only; nothing fails when one changes.
- **A shape projected by hand at every boundary.** The same six fields spread
  into a chain, a record, a claim set, a ledger row, a response. The
  compiler cannot see a missing optional spread, so one copy has already
  dropped a field.
- **A fact declared once per layer.** A record's attributes in the store, the
  request options, the config input, the CLI flags and the API body. A new
  attribute edits five files and silently cannot be set from two surfaces.
- **A taxonomy derived twice.** Two validation paths, two failure matrices,
  two label normalizers. The tests compare `ok` but not the reason code, so
  the output diverges invisibly.
- **Aliases.** Four exported names for one function; each alias has its own
  test, which pins the duplication.

### 2. Who owns it?

The package graph decides where a shared truth may live. If two packages both
need a value type but neither may import the other, move the **value type**
down to the common dependency; do not move the deciding logic up, and do not
copy the type.

Signs of a misplaced seam:

- a composition root builds a domain tree (a category tree, route table,
  lookup set) that the domain package should own and test;
- a transport module parses a credential or a domain grammar;
- a lower layer duplicates an interface because the upward import is
  forbidden;
- an option is passed through three layers and used at one.

### 3. How much does a reader hold at once?

- A class that owns file I/O, mutable state, policy assembly, a lifecycle
  counter and a directory is five objects in one. `refresh()` that constructs
  a throwaway copy of the whole class is the tell.
- A function that interleaves transport, accounting, telemetry and policy is
  not a unit. The test that slices the source by handler name is a tell.
- A name that means two things in one scope (`startedAt` for uptime and for
  request latency; `total` for a row count and for a formatted amount) is a
  readability defect that the compiler cannot catch.

## The smell catalogue

Use this as a prompt, not a checklist to force. A finding needs evidence, a
cost and a single proposed home; if two smells share a home, they are one
finding.

| Smell | Typical evidence | Usually becomes |
|---|---|---|
| Grammar rendered N times, parsed once/twice | N `parts.push`/template literals; one strict parser | One type + render/parse/cover module in the common package |
| Shape hand-projected everywhere | 8–12 spread literals of the same fields | One builder; projections delegate |
| Second implementation of a decision | two validators/extractors/engines/authorizers | Delete or merge; parity test on the *shipped* one |
| Tested but dead on the request path | export used only by its spec; no composition-root call | Harvest its rules first; then delete, or wire it and test through the root |
| Taxonomy duplicated | two reason-code tables/branches | One pure function both callers use |
| Per-request rebuild of snapshot facts | index/set/`Intl` built inside a request | Build on install; count-based test |
| God class | I/O + state + policy + lifecycle in one | Source / snapshot / façade split |
| Value declared per layer | record fields, request options, scopes | One facts type composed by each layer |
| Four aliases | `a()`, `b()`, `c()` all call one function | One name; delete aliases and their tests |
| Duplicated control-flow state | two scopes with the same five methods | One state object both spread |
| Two decision paths | route table vs a callback | One decision function; route and stream call it |
| Aliased/dead type | exported, unused, drifted union | Delete, or make it the only definition |

## Evidence rules

- Cite `path:symbol:line`. A line number that shifts is fine; a claim with no
  file is not evidence.
- Read the actual code, not the design doc. Mark a design claim as a claim
  until you have found the call site.
- **"Exists" ≠ "is called".** Search for the call site, not the definition.
  A fully tested library can be dead on the request path; that is a finding,
  not a detail.
- **A dead copy may enforce a rule the live path does not.** Before proposing
  deletion, list what the dead implementation refuses (missing expiry, empty
  scope, wrong record type, an unreachable denylist) and test whether the
  survivor refuses the same inputs. The dead copy is often the stricter one,
  and deleting it silently changes the contract.
- **Coarse selectors and partial records.** When a fact is added to an
  existing seam, read what *selects* the seam (a phase key, a plugin name, a
  route) and what *carries* it (the request object, the record). A filter keyed
  on the wrong selector silently drops the second producer; a record shaped
  before the new field carries no query.
- **Count, don't generalize.** "Eight renderers" is checkable; "lots of
  duplication" is not.
- **Mark what you did not verify.** A by-reading drift is weaker than a
  reproduced one; say which.

## Reproducing a drift

Write a throwaway spec beside the code, assert the current disagreeing
behaviour, run it, copy the exact output into the finding, delete the spec.

```
reproduced: profile saved "  Mixed CASE " as "mixed case";
            report lookup normalized it to "mixed-case" and matched 0 rows.
reproduced: 2 include rules + 1 exclude rule compile to {2,1}, hydrate to {1,0}.
```

That output does three jobs: it proves the finding, it tells the owner the
product consequence, and it is the skeleton of the regression test Wave 0
will land. If you cannot reproduce it, downgrade the finding to "by reading"
and let the owner decide.

## Measurement protocol

Only measure when the finding claims performance.

- Use the shipped implementation and shipped parameters (the real input
  size, the real record count, the real tree shape).
- State the runtime and the machine-independent facts: Node version, rounds,
  warm-up, the size of the input.
- Warm up, then average several rounds. Report the unit (`ms per lookup`,
  `µs per item`, `bytes`).
- Measure the **cold** and **warm** path separately when a cache is proposed;
  an amortized mean hides the first-request cost.
- Check whether the work blocks the event loop or is offloaded. A synchronous
  parse that holds off a 1 ms timer is a different finding from one on a
  worker.
- Write the measurement into the document *and* a bench/page the repo can
  rerun. A number in chat is not a budget.

If the cost cannot be measured cheaply, write "not measured" and say what
would measure it. Never quote a plausible-sounding number.

## Scale

- **Small** (one module, one duplicated fact): read, write one finding, land
  one commit. Skip the programme.
- **Medium** (one component, 5–10 findings): full document, 2–3 waves, one or
  two agents.
- **Large** (several packages, shared contracts, performance): full document,
  a decision pass, a contract wave, three or four non-overlapping agents, and
  an ownership map before anyone starts.

## Reading checklist

- [ ] Component and packages named; package graph read; working rules read.
- [ ] Commit recorded; working tree clean or pre-existing edits identified.
- [ ] No other session/agent editing the tree (or isolated in a worktree).
- [ ] Entry points and composition root walked; every new seam traced to a
      call site.
- [ ] The three questions asked of every module in scope.
- [ ] Every finding has `file:line`, a cost, a single home and a gate.
- [ ] Drifts reproduced (or marked by-reading); measurements run (or marked
      unmeasured).
- [ ] Behavioural findings separated from structural ones.

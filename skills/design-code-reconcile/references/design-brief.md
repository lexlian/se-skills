# Before code — the one-page design brief

Use this phase when the code you are designing does not exist yet (or the
change is large enough that the acceptance contract is still prose): a new
component, a new cross-cutting capability, a new authorization model or a
significant redesign of an existing seam. The brief is the input to
implementation and the contract the later verification checks against; it is
not a second design document or a task list.

The post-build loop (Phases 1–7) audits shipped claims. The pre-code path is:

1. **Phase 0 — Frame authority.** Name the component, parent design, decision
   record/roadmap, package graph and tracker. State which document wins.
2. **Write the brief** with the template below. Keep it to one page. Settle
   product forks with Phase 2 (prior art) and Phase 3 (grilling); record every
   settled/rejected/deferred choice in the decision record, not only here.
3. **Gate:** the user accepts the brief or explicitly delegates the open
   choices. Until then, no implementation code and no implementation work
   items.
4. **Phase 4 — Tracker handoff.** Turn the brief's seam ownership, observable
   contract and acceptance proofs into the tracked epic and child work items;
   task state lives in the tracker, not the brief.
5. **Phases 5–7 — Build, verify, update docs.** Implement contracts first,
   keep the composition root with one owner, and verify each acceptance proof
   fails on the pre-fix path where one exists. If implementation changes the
   contract, update the brief/decision record deliberately — never let code
   and brief silently diverge.

## Template (copy this, keep it to one page)

```markdown
# Design brief: <component or change>

**Date:** YYYY-MM-DD  **Owner:** <name/agent>  **Status:** Draft | Decided
**Parent design / authority:** <links; state which doc wins on conflict>
**Related decisions:** <D-… / decision-record links or "none yet">

## 1. Problem and outcome
<The concrete failure or gap today, who is affected, and the outcome this
change makes observable. One short paragraph. No solution steps.>

## 2. Observable contract
- Behaviour / API / CLI / config / screen: <what a consumer can observe>
- Invariants and error paths: <refusals, status codes, audit/ledger fields>
- Non-goals: <what is explicitly out of scope>
- Failure posture: <fail closed, loud startup refusal, 501/diagnostic, or
  degrade visibly — never silent success>

## 3. Alternatives and decision
| Option | Consequences / cost | Verdict |
|---|---|---|
| A … | … | Chosen / Rejected — why / Deferred — revisit when … |
| B … | … | … |

**Prior art (adopt / reject):**
- <mechanism / standard / product> — adopt <part>; reject <part> because …

**Recommendation / open questions:** <what changes if …>

## 4. Seam ownership
| Package / file | Owner | Produces → consumes at this seam |
|---|---|---|
| <package-or-file> | <one owner> | <producer → seam → consumer> |

- Canonical contract owner: <type/schema/wire/format file or "none yet">
- Composition root owner (single): <serve.ts / app.ts / wire.ts …>
- Cross-lane dependencies: <what must land before fan-out>

## 5. Acceptance proofs
| Observable criterion (must fail before the fix) | Layer / test location | Command / gate |
|---|---|---|
| <A valid X does Y; invalid X is refused with code Z> | <unit / integration / shell / browser / gate> | `<command>` |
| <The composition root wires producer → consumer> | <integration / seam> | `<command>` |

- Existing suites/gates that must stay green: <build, full test, verify:all,
  contract/manifest/doc gates>
- Out of scope to prove now: <what the brief does not claim>

## 6. Rollout, compatibility and deferral
- Migration / rollout order: <…>
- Compatibility break or deprecation: <… or none>
- Interim visible behaviour for unwired pieces: <refusal / 501 / warning>
- Deferred items and revisit triggers: <item — revisit when …>

## 7. Tracker handoff
- Tracked epic: <outcome title>
- Children: decision D-…, bug/feature …, docs/closeout chore …
- Dependencies: <depends-on edges; no cycles>
- Parallel ownership map: <agent → files owned / must not touch>
- Docs to update after code lands: <component doc, decisions, spec>
```

## Quality bar

- **One page.** If it needs more, the problem is not framed yet; split the
  change or write a design doc and keep the brief as its contract summary.
- **Observable, not procedural.** "A deleted filter is not reapplied on the
  next run", not "add a deleted flag". Implementation steps belong in work
  items and code.
- **At least one real alternative.** With the rejected reason and a revisit
  trigger for deferrals. A brief with no rejected option is a preference.
- **Named seam owner.** Every shared contract has one owning file/lane and the
  composition root has one owner. "Everyone wires it" is not ownership.
- **Proof that can fail.** Each acceptance proof names the observable, the
  layer/test location and the command; it must fail before the change (or be
  explicitly marked as a gate/contract check that pins a new invariant).
- **Authority stated.** If two existing docs conflict, say which wins and why
  (Phase 0); do not let the brief silently become a third authority.
- **No status tracking in the brief.** Once accepted, it is a contract. Work
  item status, assignment and progress live in the tracker; settled decisions
  live in the decision record. Changes to the contract get a dated edit and a
  note in the decision record.

## Compact example (shape, not a full brief)

```markdown
# Design brief: Saved report filters

**Date:** 2026-12-20  **Status:** Decided
**Parent design / authority:** docs/design/reporting.md; the 2026-12-12
decision record wins over the older draft.
**Related decisions:** D-filter-scope, D-filter-storage

## 1. Problem and outcome
A filter sent with a report request changes the rows in that response but is
discarded afterwards, so every repeat visit rebuilds the same filter by hand.
A saved filter must round-trip through the profile store and change the rows
of a later report request.

## 2. Observable contract
- `POST /filters` stores a named filter for the calling user; `GET /reports?filter=<id>`
  renders only rows matching every active clause.
- An unknown filter key is refused with `invalid_filter`; a filter id that the
  caller does not own returns 404.
- A profile store without a schema version refuses startup and names the
  store path.
- Non-goals: sharing filters between users, scheduled exports.

## 3. Alternatives and decision
| Option | Consequences / cost | Verdict |
|---|---|---|
| Browser-local storage | no server change, device-local, lost on new device | Rejected — not authoritative |
| Profile-store records | schema version bump, survives device changes | Chosen |
| Server-side shared filters | membership and ownership rules needed | Deferred — revisit when teams ask to share |

**Prior art (adopt/reject):** JSON Schema for filter shape — adopt validation
of clause keys; reject remote `$ref` because filters must validate offline.

## 4. Seam ownership
| Package / file | Owner | Produces → consumes at this seam |
|---|---|---|
| src/report/filters.mjs | contracts | parseFilter → validated filter |
| src/profile/store.mjs | storage | saved filter record → filter reader |
| src/report/render.mjs | rendering | rows + filter → filtered rows |
| src/server.mjs | composition | wires store, filters and renderer |

## 5. Acceptance proofs
| Observable criterion | Layer / test location | Command / gate |
|---|---|---|
| Saved filter round-trips and narrows later report rows | integration | `npm test` |
| Unknown filter key refused with invalid_filter | unit | `npm test` |
| Existing report rendering stays green | unit + full | `npm test` |

## 6. Rollout, compatibility and deferral
- Filters are stored only after the profile schema version is accepted;
  requests without a filter keep current behaviour.
- Profile records written by older versions remain readable.
- Deferred: sharing filters between users — revisit when a workspace asks
  for a shared filter list.

## 7. Tracker handoff
- Tracked epic: Saved report filters
- Children: D-filter-scope, D-filter-storage, feature (filter store and
  reader), chore (integration test), chore (align reporting doc + decisions).
- Dependencies: feature depends-on both decisions; tests depend-on feature;
  docs depend-on all.
```

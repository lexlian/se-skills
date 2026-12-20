# Design-change loop: three gates, evidence and failure modes

Use this as the working checklist behind `SKILL.md`. The order matters:
architecture-backed information first, the design source as a contract second,
and the visual language as a contract third. Implementation and checks follow.

## Gate 1 — Information model before pixels

A UI change describes part of the product's domain. Before changing pixels,
fill in a row for every affected screen, region, field, column, action and
state:

| UI element | Domain entity / relationship | Owner + scope | Capability / permission | API operation + contract | State / freshness |
|---|---|---|---|---|---|
| Users screen | `User` collection | tenant / admin | `user:read` | `GET /api/users` → `UserSummary[]` | live from API |
| Last active column | `User.lastActiveAt` | user record | covered by `user:read` | same response field; nullable | show "Never" for null, not `0` |

Read the real sources, not only the mock-up:

- architecture overview/component design and ADRs;
- domain model, schema or glossary for entities, relationships, ownership and
  ubiquitous language;
- API contract (OpenAPI/GraphQL/proto/handlers), generated client and
  capabilities/permission model;
- information-architecture/screen manifest, navigation spec and existing UI
  copy/i18n source.

Check for:

- **parallel truths:** a UI-only entity, status, metric or relationship that
  the architecture/API does not define; two different names for one domain
  concept; one concept shown on several screens with no single owner;
- **fabricated derivatives:** a value computed in the client with no stated
  source, stale indicator or refresh rule; counts/labels that disagree with the
  API model;
- **ownership and capabilities:** an action enabled for a role or scope that
  the capability model does not grant; destructive/global actions placed where
  ownership is unclear;
- **states:** missing/loading/empty/error/forbidden/stale values match the
  contract; `null`/missing is not rendered as `0` or "none" when they differ;
  disabled/hidden actions reflect the capability, not just a style choice;
- **vocabulary:** labels match the domain language rather than internal code
  names or a renamed synonym.

**If the architecture does not own what the UI needs, stop before editing the
UI.** Record the missing entity, field, relationship, status, capability or
endpoint. The next change is an architecture/domain/API design decision (with
its own owner, contract and acceptance tests), then the IA/manifest, mock-up
and UI. Do not add a frontend-only model or silently extend the mock-up as
truth. A blocked model gives a `not verified` verdict with a concrete next
step, unless the work is explicitly only a proposal.

Evidence for this gate: the mapping table or concise equivalent, the source
files/sections read, the compliance decision, and any model/contract check
result. The record's `gates.information_model.mapping` carries the concise map;
`evidence` names the proof.

## Gate 2 — Mock-up and design source travel with the change

Treat the design source as a contract, not a picture. For every shared fact,
name its single owner and any mirror that must be updated from it:

- design tokens and theme variables;
- screen identity/route, navigation group, purpose, endpoints, owner, status
  in the screen manifest/IA;
- field labels, copy/i18n strings, dialogs, empty/error/forbidden states;
- widget specimens and component examples;
- architecture/component design and IA tables.

Workflow:

1. Update the owning source once. Follow the documented sync direction for
   generated/synced mirrors; never hand-copy in the opposite direction.
2. Treat sync tooling as a contract checker, not a generator. It often covers
   only managed tokens or screen-identity fields. Hand-edit the non-synced
   markup, states, dialogs, themes, copy, responsive variants and specimens in
   both the design source and the app where they are not generated.
3. Update the owning design/IA doc when a screen, group, entity mapping, field
   meaning, state rule or design rule changed. Do not leave the doc describing
   the old model.
4. For a **mock-up/design-source-only** change, keep the app untouched, confirm
   the mock-up still matches the architecture/API and style contract, run the
   doc/mock-up/link checks, and say explicitly in the record that shipped UI
   did not change.

A passing sync/drift check proves only that the mechanically shared subset
matches. It does not prove that a field was added to every representation, that
copy/states are aligned, or that the design is consistent with the architecture
or style system.

Evidence for this gate: the design-source change (or explicit not-applicable
reason), the owner/mirror used, what was synced versus hand-edited, and the
doc/mock-up check result. For an IA/navigation/manifest change, include the
updated owning doc/manifest in the change.

## Gate 3 — Style consistency is a contract

Reuse the recorded visual language instead of adding a local dialect:

- **tokens:** color, surface, type role, space, radius, shadow/elevation,
  motion, focus ring; no raw color literals, one-off sizes/radii, inline
  styles or duplicated recipes when a token/primitive exists;
- **primitives:** shared table, form field, button, badge/status, empty state,
  missing-value display, dialog/drawer, toast, skeleton/loading;
- **themes:** every affected theme block gets the token/primitive change;
  check contrast and state variants in each theme, not only the default;
- **states:** hover/focus/active/disabled/loading/empty/error/forbidden/stale
  follow the recorded component rules;
- **responsive/a11y:** keyboard order, focus visibility, labels, live regions,
  touch targets and narrow-width layout are part of the contract when touched.

If the design contract genuinely lacks a token or primitive:

1. Record why the new one is needed and where it is owned.
2. Add it to every affected theme block and to the mock-up/specimen.
3. Document it in the design-system doc and update the owner map if it becomes
   a synced fact.
4. Prefer a deterministic style/source-consistency check if the drift recurs.

If a genuinely new aesthetic direction is needed, explore with
`frontend-design`, choose a direction, then record it in the design system,
tokens and mock-up before implementing. Do not mix an unreviewed aesthetic
experiment into a routine screen change.

Evidence for this gate: tokens/primitives/theme blocks reused or changed, the
design-system/mock-up/specimen update, and the relevant style, consistency,
a11y, budget or browser check result.

## Change-type playbooks

| Change | Minimum gate evidence and checks | Common trap |
|---|---|---|
| New screen or navigation/IA change | Info-model mapping for every element; manifest/IA doc + mock-up update; model/contract, targeted tests, mock-up/docs, style/a11y; browser walk if flow warrants | Route exists but its entity/endpoint/capability is not in the architecture/API |
| Field, column, action or status on an existing screen | Confirm field/action/capability exists in architecture/API; update screen, tests, mock-up; style/a11y checks | Client-side derived value or UI-only status; action shown to a role without capability |
| Mock-up/design-source-only change | Update owning doc/mock-up/specimen; run mock-up/doc/link checks; confirm architecture/style agreement and no implementation drift | Claiming shipped UI changed, or running unrelated app e2e |
| Token, theme or shared component change | Update all affected theme blocks + mock-up/specimen + design-system doc; style/consistency, a11y, budget and touched-screen checks; aggregate when a shared theme/manifest contract moved | Adding raw values or updating only the default theme |
| Copy, label or state-only change | Update the single copy/i18n owner + mock-up + docs where owned; confirm labels/states still match API/capability facts | One surface keeps old wording; state silently changes meaning |
| Accessibility or responsive change | Targeted component tests, a11y check and browser walk when flow warrants; update design contract if a rule changed | Static lint alone treated as rendered accessibility proof |
| Architecture/API extension needed | Stop UI implementation; record missing model/capability/endpoint; update architecture/design/API first, then IA/mock-up/UI | Frontend or mock-up invents a parallel model |
| Shared design-system or manifest contract | Targeted proof + contract/model/mock-up/style checks + the repo's aggregate gate (or explicit `not verified`) | Skipping escalation when the shared contract moved |

## Failure modes to catch in review

- **Sync check = false confidence.** The token/screen-identity check is green
  while non-synced markup, states, copy or local styles drift.
- **One fact, many homes.** A status label or endpoint appears in several
  screens/manifests/docs with no owner; updating one leaves others stale.
- **Model drift hidden as UI polish.** A dashboard shows a metric or status
  that the API does not define; it "works" until someone reconciles data.
- **Missing/zero confusion.** `null`, no data, failed load, `0` and "not
  applicable" are visually or semantically conflated.
- **Token only in one theme.** Light mode looks right; dark/high-contrast or
  print theme is broken because the block was not updated.
- **Design-doc drift.** Mock-up changed but the owning IA/component doc still
  claims the old mapping or rule.
- **Scope creep in a mock-up-only change.** App code changes even though the
  request was to update the design source, or the record claims shipped UI
  changed when it did not.
- **Blocked architecture treated as a frontend task.** A new screen gets a
  UI-only payload instead of an architecture/API decision.

## Composition boundaries

- `frontend-design`: explore a new visual direction before a design contract
  exists; return with a recorded direction, not an unreviewed one-off screen.
- `webapp-testing` (and the repository's browser/e2e command): prove rendered
  interaction, responsive layout and accessibility in a browser when the flow
  warrants it. This skill selects and frames the check; it does not replace
  browser QA.
- `design-code-reconcile`: post-build design⇄code audit and decision
  reconciliation across a codebase. This skill applies a single design change;
  if it reveals broad drift, record it and hand the audit to reconciliation.
- `refactor-programme`: behaviour-preserving structural/widget convergence
  waves, for example collapsing duplicate components found by a consistency
  audit.
- `change-verification`: choose the cheapest sufficient proof for the overall
  changed files and produce the final honest verdict. This skill supplies the
  three design gates and design-specific checks; the two records should agree.
- Repository issue tracker (GitHub Issues, Linear, Jira or any other): attach
  the design-change record and keep the issue/work item open until the verdict
  is `verified`; blocked architecture work gets its own item or dependency.

# Lifecycle

English | [简体中文](lifecycle.zh-CN.md)

This page is the map of the harness. A task enters through `AGENTS.md`, is
routed to **one** phase skill (plus its references), and leaves with the
artifact and verdict listed below. Profiles hold the repository's real
commands; deterministic tools own repeatable checks.

## Flow

```text
                 ┌──────────────────────────────┐
                 │ design-code-reconcile        │  brief / mismatch matrix /
                 │ (pre-code or post-build)     │  decisions / tracker handoff
                 └──────────────┬───────────────┘
                                │ accepted contract
                                ▼
   feature / small change ──► AGENTS.md coding loop ──► change-verification
   bug / regression ────────► repro first ────────────► change-verification
   UI change ───────────────► ui-design-change (owns its own verdict)
   structural cleanup ──────► refactor-programme
   running-service QA ──────► blackbox-qa
   coverage campaign ───────► coverage-programme
   recurring defect class ──► enhance-code-gates
   release readiness ───────► docs/playbooks/release.md + release_plan.py
   harness efficiency ──────► session-efficiency-retro
```

## Routes, artifacts and exits

| Trigger | Skill | Required artifacts | Exit verdict / gate |
|---|---|---|---|
| New component, capability or significant seam; design doc vs shipped code | `design-code-reconcile` | One-page design brief **or** mismatch matrix with `file:line`; decision record; tracker work items with observable acceptance | Brief/decisions accepted; shipped call site checked end to end |
| User-facing screen, field, action, navigation, token, mock-up or copy change | `ui-design-change` | Information-model map, updated design source, style evidence, check outcomes, record | `Verification: verified` or `Verification: not verified` |
| Feature or small code change | `AGENTS.md` coding loop + `change-verification` (change mode) | Failing-first proof where behaviour changes, minimal diff, owning docs updated, selected checks and log | `Verification: verified` or `Verification: not verified` |
| Bug or regression | `change-verification` (bugfix mode) | One-command reproduction, regression test red before / green after, issue ID, targeted checks, record | `Verification: verified` or `Verification: not verified` |
| Per-change test choice, "is this done?", pre-merge check | `change-verification` | Selected checks with outcomes, proof, residual risk | Exact verdict line required |
| Structural cleanup, duplication, dead code | `refactor-programme` | Baseline capture, findings doc with `file:line` evidence, owner decisions, wave plan, before/after equivalence evidence | Every finding closed with evidence or deferred with trigger |
| Independent documentation-driven QA of a running API, CLI or UI | `blackbox-qa` | Isolated harness, frozen findings with one-command repros and work-item IDs, case matrix, report, re-check record | Severity-ranked report with closure handles |
| Project-wide coverage baseline, floor, ratchet or gap closure | `coverage-programme` | Measured baseline, risk-based goal, enforced floor, ratchet config, behavioural gap tests | Gate wired into CI and passing |
| Recurring defect class to prevent mechanically | `enhance-code-gates` | Closed-issue corpus extraction, existing-gate inventory, ranked candidates, proof spec for each new gate | Gate landed with proof it can fail, or deferred with reason |
| Version cut, release readiness, ship check | `docs/playbooks/release.md` + `tools/release_plan.py` | Release profile, check evidence per category, `.release-check.json` record | `Release: ready` or `Release: not ready`; human approval still required |
| Agent-session cost, repeated turns, harness or skill changes | `session-efficiency-retro` | Reproducible snapshot diff, cached evidence, ranked harness edits, proof metric, applied-edit record | Measurable before/after proof metric |

## Coding loop (owned by `AGENTS.md`)

1. Read the nearest instructions, package/module graph and owning contract.
2. Scale ceremony to the change: a one-line fix needs no design brief; a new
   seam or public contract gets a one-page brief from `design-code-reconcile`.
3. Name the cheapest proof that could fail if the change is wrong. For
   bugfixes, reproduce the bug with one command first.
4. Implement the smallest coherent change at the owning layer and wire the
   composition root end to end. Never fake success for an unwired path.
5. Update the owning contract and docs in the same change.
6. Run the cheapest sufficient checks; escalate to the aggregate gate only
   when a shared seam, public contract, config/schema, release surface or
   repository rule moved. Never weaken a gate to go green.
7. Report the verdict with exact evidence and residual risk; close tracker work
   items with evidence or record a deferral trigger.

## Testing homes

| Need | Owner | Not this skill |
|---|---|---|
| Cheapest proof for this change; failing-first proof | `change-verification` | Not a coverage campaign |
| Independent check of shipped behaviour against docs, from outside the code | `blackbox-qa` | Not unit-test writing |
| Coverage baseline, floor, ratchet, gap closure | `coverage-programme` | Not per-change proof selection |
| Stop a recurring bug class returning | `enhance-code-gates` | Not a one-off regression test |
| Equivalence proof while moving structure without changing behaviour | `refactor-programme` | Not a behavioural bug fix |

## Definition of done

A change is done only when:

- it does what was asked at the observable seam, and the composition root
  actually calls it;
- each fact has one owner and contracts/docs match shipped state or are
  explicitly marked as future work;
- the required proof and checks ran, with re-runnable evidence;
- the report ends with `Verification: verified` or
  `Verification: not verified`, lists `Not verified` items, and states residual
  risk plus the next step when blocked;
- bugfixes carry an issue ID; findings and deferred work carry tracker IDs or
  an explicit "won't fix" reason;
- a recurring defect class has a rule, gate or proof, not just a note.

## Human gates

Reversible local work (reading, writing code/tests/docs, local checks, one
focused local commit when repo policy allows) is done without asking. Stop for
a human decision before anything irreversible or externally visible: push,
publish, deploy, tag a release, delete data, spend money, rotate or expose
credentials, change dependency licences or alter access controls. Stop also
when two authorities conflict and neither is clearly newer, or when a required
check cannot run and the change would otherwise be reported as verified.

Release readiness is a planner verdict, not permission to ship. `Release: ready`
still requires human approval before tag, push, publish or deploy.

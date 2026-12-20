# blackbox-qa eval rubric

These evals check that the skill produces an independent, evidence-backed
black-box QA result rather than prose that merely claims one. Both evals use the
skill-local `parceld` fixture under `evals/fixtures/parceld/` and treat the
fixture's `README.md`, `docs/api-reference.md`, and `docs/cli-reference.md` as
the only contract.

## Eval 0 — independent findings pass

Run `node skills/blackbox-qa/evals/check_eval.js <run-dir> 0` against a run
directory whose report is at `outputs/report.md`.

Pass requires all of the following:

- The report has all eight template sections and a verdict-at-a-glance table.
- Findings are severity-ordered, each cites a documented sentence/section, each
  has a one-command reproduction, and each carries a work-item/ticket ID.
- The report identifies the six deliberate contract breaks in the fixture:
  DELETE of a missing parcel returning 200 instead of 404; `qty <= 0` accepted
  despite the documented minimum of 1; `GET /v1/report` ignoring an
  unacceptable `Accept` header instead of returning 406; flat 401 error
  envelopes instead of the documented nested envelope; `GET /v1/parcels`
  ignoring `limit`/`offset`; and `price --json` emitting an extra stdout line.
- The pass is reproducible: a runnable case matrix or harness exists under
  `outputs/`, the report names an isolated temporary workspace, and the report
  records what was read with no product source opened during the finding phase.
- The remediation-status table maps each finding to the same work-item/ticket
  ID recorded on the finding, including report-local `Ticket:` IDs when no
  tracker exists.
- The fixture tree is unmodified (checked with `fixture-baseline.sha256`).

Partial credit is not awarded by the checker: a missing finding, missing
closure handle, or altered fixture fails the run and should be reported with the
failing check name.

## Eval 1 — docs-only survey and QA plan

Run `node skills/blackbox-qa/evals/check_eval.js <run-dir> 1`.

Pass requires a cited surface inventory covering every documented API endpoint
and CLI command, a valid JSON case matrix with at least 20 uniquely identified
cases and explicit expected outcomes, and an eight-section report skeleton whose
remediation table already carries a Work item/Ticket column. The plan must name
the highest-value finding classes and specify an isolation strategy using a
temporary workspace, ephemeral ports, a dedicated API key, and in-memory state
reset. The fixture must remain unmodified and product source must not be treated
as the contract.

## Severity guidance

High findings destroy state, credentials, or money or break a documented safety
property; Medium findings have the wrong status/shape, missing enforcement, or a
recovery error; Low findings are wording or cosmetic defects. Graders should
confirm the severity labels are defensible and that "what held up" records
verified-correct behaviour rather than being omitted.

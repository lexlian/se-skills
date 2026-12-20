# Finding checklist

Distilled from real black-box QA passes across HTTP APIs, CLIs, and web UIs.
Use it to decide where the remaining probes go: the highest-value classes are
near the top, and they are not the ones a unit suite would catch.

Work down the list, asking the probe question at each surface. A "yes" to any
question is a candidate finding; confirm it against the documentation before
recording it.

## 1. Silent destructive defaults (highest value)

- Does a "rollback", "restore", "reset", "sync" or "activate" command delete
  credentials, keys, grants, or configuration that the caller did not name?
- Does a read-shaped request (GET, `--dry-run`, `--check`) mutate state?
- Does sending back the object a GET returned clear or overwrite it (the
  GET → PUT round-trip)?
- Does a malformed value get accepted, stored, and then break every later read
  (poisoned bundle, bad role, invalid path)?
- Is a destructive default protected by `--force` or an explicit confirmation?

## 2. Lifecycle and signals

- Does the documented reload signal reload, or terminate?
- Does graceful shutdown finish in one signal, or need a second?
- Does the process exit non-zero when drain times out?
- Does a restart preserve or lose staged state? Is that documented?
- Does a cold start with no cached state work for every documented mode?
- Does a config change require a restart where the docs say live, or vice versa?

## 3. Accounting truthfulness

- Is a refused/blocked request recorded as a success in the ledger or metrics?
- Is a local rate-limit refusal counted as an upstream error?
- Does a budget reservation dwarf the configured limit, refusing everything?
- Does a cross-currency or cross-window close use a frozen or a floating rate?
- Does usage metadata from the upstream survive to the billed record?
- Does a dropped record leave any aggregate signal, or only a per-row log line?

## 4. Documentation and contract mismatches

- For every status code in the reference table: can it actually be produced?
- For every documented command: does it parse and do something?
- Is a documented flag accepted anywhere in the argument list?
- Does `--json` produce only JSON on stdout, with logs on stderr?
- Do two sections of the same document agree with each other?
- Is a documented concept named consistently (two things with one name)?
- Is a "next step" hint correct for the refusal it accompanies?
- **Is the error envelope the same shape in every class?** A nested
  `{error:{code,message}}` on validation errors and a flat `{code,message}` on
  authentication errors is the classic version: a smoke test with a valid key
  never sees it.
- **Is documented pagination implemented?** Send `limit=1` on a collection with
  three items and count them. `limit`, `offset`, `page`, `cursor`, `sort`.
- **Is a documented filter actually a filter?** Ask for one value and check the
  response contains only that value — not that the call succeeded.

## 5. Validation and boundaries

- Empty body, empty array, empty string, zero, negative, max integer.
- Wrong type where the schema says integer/boolean.
- Extra field, unknown field, duplicate field.
- Path traversal, absolute path, nonexistent path in a path-typed flag.
- Oversized body, deeply nested JSON, invalid UTF-8.
- Trailing slash, double slash, URL-encoded separator, case variation.

## 6. Auth, tenancy and entitlement

- No credential, malformed credential, revoked credential, expired credential.
- Cross-surface credential reuse: a credential valid on one surface (for example
  the CLI or UI) used against another (for example the HTTP API), and the
  reverse.
- Cross-tenant identifier in path, body, header, and query.
- Disabled, entitled, or not-entitled resource.
- Permission denied for a lower role, and the same action allowed for a higher.
- Does a 401 leak whether the key exists? Does a 404 leak cross-tenant existence?

## 7. Streaming and transport

- Is the stream actually incremental (no buffering), with the documented
  anti-buffering header?
- Is the terminal frame present? Is an error mid-stream distinguishable from a
  normal end?
- Does compression change the bytes or only the headers?
- Does a client that disconnects mid-stream leak the upstream request?
- Are request ids present on every response, including errors?

## 8. UI truthfulness (when a web UI is in scope)

- Does every displayed value come from the API field it claims?
- Are columns mapped to the right field (count under "state")?
- Are identifiers rendered raw where a name exists?
- Does an empty state say "none" rather than render a zero?
- Does the UI offer an action the API cannot perform, or hide one it can?
- Does a confirmation dialog prefill the exact string it asks you to type?
- Do error banners distinguish "not verified" from "verification failed"?
- Do localized strings end in the wrong punctuation or mix languages?

## 9. Closure discipline

- Every finding has a stable finding ID (`F1`, `F2`, …), a `Work item:` or
  `Ticket:` ID, and a matching row in the remediation-status table.
- With a tracker (e.g., beads, GitHub Issues, Jira), create/link a work item
  before finalizing the report; without one, assign a report-local `Ticket:` ID
  and state it is unfiled.
- The work item carries the documented quote, observed result, one-command
  repro and evidence path; a fix commit cites both the finding ID and
  work-item/ticket.
- Re-check black-box after the fix and record the observation; close the
  work-item/ticket only on a passing re-check.
- A finding with no closure handle is an incomplete finding, not a minor one.

## 10. Severity rubric

| Severity | Test |
|---|---|
| High | destroys state/credentials/money, breaks a documented safety property, or kills the service |
| Medium | wrong status or shape, missing enforcement, accounting error, recovery needs a retry |
| Low | wording, cosmetics, awkward-but-working command |

Do not downgrade a destructive default because it "only happens on rollback".
Blast radius, not likelihood of the command being used.

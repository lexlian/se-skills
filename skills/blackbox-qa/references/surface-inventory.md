# Surface inventory (docs only)

Build this before probing. It is the map that makes coverage legible, and it is
also a finding source: a surface with no documented behaviour is a documentation
gap worth reporting.

Write `qa/surface-inventory.md` as tables, one row per surface, with a citation.
If a surface appears in a help output but not in the reference, record both
values — the disagreement is the finding.

## HTTP API

Sources, in order of authority:

1. OpenAPI document (`docs/openapi.json`, `/openapi.json`, `/docs`).
2. API reference page.
3. Architecture doc for the request path and cross-cutting behaviour.
4. Component design docs for a subsystem's contract.

| path | method | auth | documented statuses | request shape | response shape |
|---|---|---|---|---|---|
| `/v1/items` | GET | bearer | 200, 401 | — | list |
| `/v1/jobs` | POST | bearer | 201, 400, 401, 429, 503 | object | object |

For each row, note:

- **Auth family** — bearer, admin token, none, either.
- **Tenancy** — does the identifier come from the credential, a header, or the
  body?
- **Streaming** — is there a `stream` flag, and does the response shape differ?
- **Idempotency** — is there a key header?
- **Documented error codes** — the machine-readable `code`, not only the status.
- **Headers promised** — request id, retry-after, rate-limit, anti-buffering.

Cross-cutting dimensions the path table will not show:

- Content negotiation (`Accept`, `Content-Type`, compression).
- Pagination and sorting parameters.
- Size limits and their error shape.
- Versioning prefix and whether an unprefixed path is documented.

## CLI

Sources: `--help`, `help <verb>`, the command reference, the quickstart, the
runbook that uses it.

| verb | subcommand | flags | exit codes | stdout vs stderr | `--json` shape |
|---|---|---|---|---|---|

Per verb, note:

- **Required arguments** and whether they are positional, flag, or env.
- **Path-typed flags** — the docs usually say "path", and that is testable.
- **Offline vs online** modes.
- **Destructive verbs** and their confirmation flag.
- **Documented exit codes** — `0`, `1`, `2`, `3` often mean different things.
- **`--json`** — is it promised to be machine-parseable alone on stdout?

The highest-yield CLI cases are exit codes, `--json` purity, and destructive
verbs. A CLI that exits 0 on a failure is invisible to a shell script, which is
how it reaches production.

## Web UI

Sources: screen manifest or route list, the UI design doc, screenshots in the
repo.

| screen | controls | API calls | empty state | error state | permission |
|---|---|---|---|---|---|

Per screen, note:

- **Primary action** and what it does to the API.
- **Data source** — which endpoint fills each column.
- **Empty and error states** — is there a documented one?
- **Destructive controls** and their confirmation.
- **Cross-screen journeys** — "create an item on the list screen, open its
  detail screen, and see it on the summary screen".

A UI finding is a mismatch between three things: what the API returns, what the
screen claims, and what the design doc says. Capture all three.

## Config and environment

Sources: config schema, example configs, environment reference.

| key | type | default | required | effect | validation |
|---|---|---|---|---|---|

Probe: unset required key, wrong type, unknown key, out-of-range value, and a key
whose default is unsafe (no credential family, public listener with static keys).

## What to do with the inventory

1. Mark each row `untested` → `pass` / `fail` / `gap`.
2. Turn rows into matrix cases (`qa/cases.json`) — one case per behaviour, not
   per endpoint.
3. When a row cannot be tested because it is undocumented, record a
   `documentation gap` finding instead of guessing the behaviour.

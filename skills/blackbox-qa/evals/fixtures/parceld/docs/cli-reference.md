# parceld CLI reference

Invoke as `node bin/parceld.mjs <command> [flags]`.

## Global rules

- Unknown commands, unknown flags, missing required flags and invalid flag
  values exit with code `2` and print a diagnostic to stderr.
- Successful commands exit with code `0` (except `health`, which uses `3` for
  an unhealthy or unreachable server).
- Diagnostics and logs always go to stderr.
- `--json` contract: with `--json`, stdout contains **exactly one** JSON value
  (a single object, one line) and nothing else — no preamble, no log lines, no
  trailing text. A script must be able to pipe stdout straight into
  `JSON.parse`.

## Commands

### `version`

Print `parceld 1.0.0` to stdout and exit `0`. Does not take `--json`.

### `price --weight <kg> --zone <zone> [--json]`

Compute a shipping price in cents.

- `--weight` — positive number of kilograms (`> 0`).
- `--zone` — one of `metro`, `regional`, `remote`.

Formula:

```
price_cents = zone_base + 100 * ceil(weight_kg)
zone_base: metro = 500, regional = 750, remote = 1200
```

Example: `--weight 2.3 --zone metro` gives `500 + 100 * 3 = 800`.

Without `--json`, stdout is `<price_cents> cents`, for example `800 cents`.

With `--json`, stdout is exactly one line:

```json
{"weight_kg":2.3,"zone":"metro","price_cents":800}
```

Exit codes: `0` success; `2` missing/invalid flag or unknown zone.

### `health --url <url> [--json]`

Call `GET <url>/healthz`.

- Healthy: the request returns HTTP `200` with JSON body `{"status":"ok"}`.
  Exit `0`.
- Unhealthy or unreachable (non-200, bad body, connection error, timeout):
  exit `3`.

Without `--json`, a healthy check prints `ok` to stdout; a failed check prints
a diagnostic to stderr.

With `--json`, stdout is exactly one JSON object in both cases:
`{"status":"ok"}` with exit `0`, or `{"status":"unhealthy"}` with exit `3`.
Diagnostics for the failure case go to stderr.

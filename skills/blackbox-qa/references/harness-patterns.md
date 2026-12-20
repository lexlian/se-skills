# Harness patterns

A black-box pass is only as good as its isolation and its reproducibility. These
patterns come from passes where the harness was rebuilt from scratch every time —
the single largest source of wasted steps.

## Isolation boundary

Create a workspace that the application cannot confuse with its real one:

```
/tmp/qa-<app>-<date>/
├── config/        # copied or generated config, never the repo's
├── data/          # the app's data dir, deleted between scenario groups
├── logs/          # serve.log, one file per start
├── evidence/      # screenshots, response captures
└── qa.resolved.json
```

Rules:

- **Never** point the app at the repository's `data/`, an existing database, or
  a live key.
- Copy the config, then edit it. Do not mutate the checked-in config.
- One data directory per scenario group; delete and recreate it to reset.
- Record the workspace path in the report. If a finding is disputed, the
  workspace is the evidence.

## Ports

- Allocate ephemeral ports at `init`, persist them, and use the same pair for
  every case in a group. Hard-coded ports collide with the developer's own
  running instance and with the next agent.
- Put the port in one manifest; never repeat `18080` in thirty commands.

## Readiness

Poll the health endpoint; do not `sleep`.

```python
deadline = time.time() + 30
while time.time() < deadline:
    if probe(health) in (200, 204):
        break
    time.sleep(0.25)
else:
    fail("server never became healthy; see logs/serve.log")
```

A `sleep 5` is both slower and less reliable than 20 polls at 250 ms, and it
hides the case where the server crashed at startup.

## Upstream substitutes

For a service that calls a provider, a database, or another service:

- **Mock upstream** — deterministic responses, recorded fixtures, controllable
  latency and error injection. Point the app at it with config, not code.
- **Dead target** — an address that always refuses (`http://127.0.0.1:9`) to
  test failover and timeout handling.
- **Link-local target** — `http://169.254.169.254` or similar to test SSRF-style
  egress refusal. The expected result is a refusal, never a request.
- **Slow target** — a listener that accepts and never responds, for timeout and
  cancellation cases.

State clearly in the report which behaviours are mock-only. A mock upstream
cannot prove real-provider latency or translation correctness.

## Server lifecycle

- One start per scenario group, not per probe.
- Start in its own process group so `stop` can kill children.
- Redirect stdout+stderr to one log file; the log is evidence.
- After a lifecycle test (reload, restart, signal), re-run the health probe
  before continuing. A "passing" case against a dead server is a false positive.
- Keep a `stop` for the finally branch even when the run fails.

`scripts/qa_harness.py` implements all of this from a manifest.

## Probe surface

One client, extended, beats a folder of one-off scripts:

- If the repo already has a probe/test client, add a `--probes` mode to it.
- Every finding should reduce to one command against that client.
- The client should print machine-readable results (JSON lines) so the matrix
  runner and the report can consume them.
- Keep the probe client dependency-free enough to run on a cold machine.

## Evidence

Capture, per finding:

- the exact request (method, path, headers with secrets redacted, body)
- the exact response (status, headers, body excerpt)
- a timestamp
- for web UI findings, a screenshot with a stable name (`F3-after-save.png`)
- for CLI findings, the command and both streams (`stdout`, `stderr`, exit code)

Store under `evidence/` with the finding id in the filename. A finding without
evidence is an opinion.

## Concurrency and load

If performance is in scope, run it as a separate scenario with its own data
directory:

- sequential latency (p50/p95) with a fixed sample count
- streaming: time-to-first-token and inter-token latency, not just total
- concurrency at 1, 8, 32 — watch for error rate, not only latency
- a soak long enough to expose a leak; report memory with the harness named
- label every number as harness-side or server-side

Do not mix load into the functional matrix: the failures become ambiguous.

## Timing budget

A typical pass:

| stage | target |
|---|---|
| inventory | 20–40 min, docs only |
| harness + first start | 15–30 min |
| matrix authoring | 45–90 min for 150–300 cases |
| execution | minutes, plus manual journeys |
| report | 30–60 min |

If execution is taking hours, the matrix is incomplete and you are hand-writing
cases. Stop and add dimensions.

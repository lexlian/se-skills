# parceld

`parceld` is a small parcel-tracking HTTP API and command-line client with no
external dependencies. It is meant to be driven through its public surfaces:
the HTTP API in `server.mjs` and the CLI in `bin/parceld.mjs`.

## Requirements

- Node.js 18 or newer (the server uses only built-in modules; the CLI uses the
  built-in `fetch`).

## Running the API

```bash
PARCELD_API_KEY=dev-secret PORT=8080 node server.mjs
```

- Base URL: `http://127.0.0.1:8080`
- API tokens are sent as `Authorization: Bearer <token>`.
- State is held in memory and is lost when the process exits. There is no data
  directory; each process starts with zero parcels.

### Environment

| variable | default | effect |
|---|---|---|
| `PARCELD_API_KEY` | `parceld-dev-key` | Bearer token accepted on `/v1/*` |
| `PORT` | `8080` | TCP port to listen on |
| `HOST` | `127.0.0.1` | Address to bind |

## Running the CLI

```bash
node bin/parceld.mjs --help
node bin/parceld.mjs version
node bin/parceld.mjs price --weight 2.3 --zone metro --json
node bin/parceld.mjs health --url http://127.0.0.1:8080 --json
```

## Documentation map

- `docs/api-reference.md` — the HTTP API contract.
- `docs/cli-reference.md` — the CLI contract: commands, flags, exit codes and
  stdout/stderr rules.

These documents are the specification of correct behaviour.

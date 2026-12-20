# parceld HTTP API reference

## Conventions

- Base path: all resource endpoints live under `/v1`.
- Auth: every `/v1/*` endpoint requires `Authorization: Bearer <token>`, where
  `<token>` matches `PARCELD_API_KEY`. A missing or wrong token is
  `401 unauthenticated`. `GET /healthz` requires no credential.
- Request bodies are JSON with `Content-Type: application/json`. Malformed JSON
  is `400 invalid_json`.
- Success responses are JSON with `Content-Type: application/json`, except
  `DELETE`, which returns `204 No Content` with an empty body.
- Error envelope: **every** non-2xx response, including `401`, has the body

  ```json
  {"error": {"code": "<machine-code>", "message": "<human readable>"}}
  ```

- Error codes: `unauthenticated`, `validation_error`, `invalid_json`,
  `not_found`, `not_acceptable`.

## Endpoints

### `GET /healthz`

No auth. Readiness probe.

- `200` — `{"status": "ok"}`

### `POST /v1/parcels`

Create a parcel.

Request body:

| field | type | required | rules |
|---|---|---|---|
| `recipient` | string | yes | non-empty, trimmed |
| `qty` | integer | no | default `1`; must be an integer of at least `1` |
| `zone` | string | yes | one of `metro`, `regional`, `remote` |

A `qty` of `0`, a negative number, a fractional number, or a non-number is
`400 validation_error`. A missing/empty `recipient` or unknown `zone` is also
`400 validation_error`.

- `201` — `{"parcel": {"id": "p_1", "recipient": "Ada", "qty": 1, "zone": "metro", "status": "created"}}`
- `400` — `validation_error` or `invalid_json`
- `401` — `unauthenticated`

New parcels always start with `status: "created"` and an id of the form `p_<n>`.

### `GET /v1/parcels`

List parcels, paginated.

Query parameters:

| parameter | type | default | rules |
|---|---|---|---|
| `limit` | integer | `20` | `1`–`100`; maximum number of parcels returned |
| `offset` | integer | `0` | `>= 0`; number of parcels to skip |

Response:

```json
{"parcels": [], "limit": 20, "offset": 0, "total": 0}
```

`limit` and `offset` in the response echo the effective values, and `total` is
the total number of stored parcels before paging. Parcels are returned in
creation order (oldest first).

- `200` — page object as above
- `401` — `unauthenticated`

### `GET /v1/parcels/{id}`

Fetch one parcel.

- `200` — `{"parcel": {...}}`
- `404` — `not_found`
- `401` — `unauthenticated`

### `PATCH /v1/parcels/{id}`

Change a parcel's status.

Request body: `{"status": "in_transit" | "delivered"}`. Any other value is
`400 validation_error`.

- `200` — `{"parcel": {...}}` with the updated status
- `400` — `validation_error` or `invalid_json`
- `404` — `not_found`
- `401` — `unauthenticated`

### `DELETE /v1/parcels/{id}`

Delete a parcel.

- `204` — deleted; empty body
- `404` — `not_found` when no parcel has that id
- `401` — `unauthenticated`

### `GET /v1/report`

Aggregate report over stored parcels.

Content negotiation: if the request includes an `Accept` header that does not
accept `application/json` (for example `Accept: text/csv`), the server rejects
it with `406 not_acceptable`. Requests with no `Accept` header, or with
`Accept: application/json`, `Accept: application/*` or `Accept: */*`, return
`200`.

Response:

```json
{"total_parcels": 1, "total_qty": 2,
 "by_status": {"created": 1, "in_transit": 0, "delivered": 0}}
```

`total_qty` is the sum of `qty` across all stored parcels.

- `200` — report object
- `406` — `not_acceptable`
- `401` — `unauthenticated`

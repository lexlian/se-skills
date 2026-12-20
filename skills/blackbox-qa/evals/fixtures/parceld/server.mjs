#!/usr/bin/env node
// parceld HTTP API — dependency-free Node.js server for black-box QA exercises.
import http from "node:http";

const API_KEY = process.env.PARCELD_API_KEY || "parceld-dev-key";
const PORT = Number(process.env.PORT || 8080);
const HOST = process.env.HOST || "127.0.0.1";

const parcels = new Map();
let nextId = 1;
const ZONES = new Set(["metro", "regional", "remote"]);
const STATUSES = new Set(["in_transit", "delivered"]);

function sendJson(res, status, body) {
  const text = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(text),
  });
  res.end(text);
}

function sendError(res, status, code, message) {
  sendJson(res, status, { error: { code, message } });
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = "";
    req.setEncoding("utf8");
    req.on("data", (chunk) => {
      raw += chunk;
      if (raw.length > 1024 * 1024) reject(new Error("body too large"));
    });
    req.on("end", () => resolve(raw));
    req.on("error", reject);
  });
}

function summary() {
  const out = {
    total_parcels: parcels.size,
    total_qty: 0,
    by_status: { created: 0, in_transit: 0, delivered: 0 },
  };
  for (const p of parcels.values()) {
    out.total_qty += p.qty;
    if (p.status in out.by_status) out.by_status[p.status] += 1;
  }
  return out;
}

const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, `http://${req.headers.host || "localhost"}`);
    const path = url.pathname;
    const method = (req.method || "GET").toUpperCase();

    if (method === "GET" && path === "/healthz") {
      return sendJson(res, 200, { status: "ok" });
    }

    if (!path.startsWith("/v1/")) {
      return sendError(res, 404, "not_found", "route not found");
    }

    const auth = req.headers.authorization || "";
    const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : null;
    if (token !== API_KEY) {
      // Deliberate contract drift: flat envelope instead of the documented nested one.
      return sendJson(res, 401, {
        code: "unauthenticated",
        message: "missing or invalid API token",
      });
    }

    if (method === "POST" && path === "/v1/parcels") {
      let body;
      try {
        const raw = await readBody(req);
        body = raw === "" ? {} : JSON.parse(raw);
      } catch {
        return sendError(res, 400, "invalid_json", "request body is not valid JSON");
      }
      if (body === null || typeof body !== "object" || Array.isArray(body)) {
        return sendError(res, 400, "validation_error", "body must be a JSON object");
      }
      const recipient = typeof body.recipient === "string" ? body.recipient.trim() : "";
      if (!recipient) {
        return sendError(res, 400, "validation_error", "recipient must be a non-empty string");
      }
      if (!ZONES.has(body.zone)) {
        return sendError(res, 400, "validation_error", "zone must be metro, regional, or remote");
      }
      let qty = body.qty === undefined ? 1 : body.qty;
      if (typeof qty !== "number" || !Number.isInteger(qty)) {
        return sendError(res, 400, "validation_error", "qty must be an integer");
      }
      // Deliberate contract drift: qty <= 0 is accepted despite the documented minimum of 1.
      const parcel = {
        id: `p_${nextId++}`,
        recipient,
        qty,
        zone: body.zone,
        status: "created",
      };
      parcels.set(parcel.id, parcel);
      return sendJson(res, 201, { parcel });
    }

    if (method === "GET" && path === "/v1/parcels") {
      // Deliberate contract drift: limit/offset are ignored and not echoed.
      const all = [...parcels.values()];
      return sendJson(res, 200, { parcels: all, total: all.length });
    }

    const parcelMatch = path.match(/^\/v1\/parcels\/([^/]+)$/);
    if (parcelMatch) {
      const id = decodeURIComponent(parcelMatch[1]);
      const existing = parcels.get(id);

      if (method === "GET") {
        if (!existing) return sendError(res, 404, "not_found", "parcel not found");
        return sendJson(res, 200, { parcel: existing });
      }

      if (method === "PATCH") {
        if (!existing) return sendError(res, 404, "not_found", "parcel not found");
        let body;
        try {
          const raw = await readBody(req);
          body = raw === "" ? {} : JSON.parse(raw);
        } catch {
          return sendError(res, 400, "invalid_json", "request body is not valid JSON");
        }
        if (!body || typeof body !== "object" || !STATUSES.has(body.status)) {
          return sendError(res, 400, "validation_error", "status must be in_transit or delivered");
        }
        existing.status = body.status;
        return sendJson(res, 200, { parcel: existing });
      }

      if (method === "DELETE") {
        if (!existing) {
          // Deliberate contract drift: documented 404, observed 200.
          return sendJson(res, 200, { deleted: true });
        }
        parcels.delete(id);
        res.writeHead(204);
        return res.end();
      }
    }

    if (method === "GET" && path === "/v1/report") {
      // Deliberate contract drift: Accept is ignored, so no 406 is ever returned.
      return sendJson(res, 200, summary());
    }

    return sendError(res, 404, "not_found", "route not found");
  } catch (err) {
    if (!res.headersSent) {
      sendError(res, 500, "internal", "unexpected server error");
    } else {
      res.end();
    }
  }
});

server.listen(PORT, HOST, () => {
  console.error(`parceld listening on http://${HOST}:${PORT}`);
});

for (const signal of ["SIGTERM", "SIGINT"]) {
  process.on(signal, () => server.close(() => process.exit(0)));
}

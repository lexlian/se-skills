import test from "node:test";
import assert from "node:assert/strict";
import { missingValue } from "../src/ui/primitives.mjs";
import { renderUsers } from "../src/ui/users.mjs";
import { renderProjects } from "../src/ui/projects.mjs";

test("renders Users columns and rows with scoped headers", () => {
  const html = renderUsers([
    {
      id: "u1",
      name: "Ada Lovelace",
      email: "ada@example.test",
      role: "admin",
      lastActiveAt: "2026-01-15T09:30:00Z",
    },
  ]);
  assert.match(
    html,
    /<th scope="col">Name<\/th><th scope="col">Email<\/th><th scope="col">Role<\/th>/,
  );
  assert.match(
    html,
    /<td>Ada Lovelace<\/td><td>ada@example\.test<\/td><td>admin<\/td>/,
  );
});

test("renders Projects with status badge and missing description primitive", () => {
  const html = renderProjects([
    { id: "p1", name: "Apollo", status: "active", description: "Rollout plan" },
    { id: "p2", name: "Borealis", status: "archived", description: null },
  ]);
  assert.match(
    html,
    /<th scope="col">Name<\/th><th scope="col">Status<\/th><th scope="col">Description<\/th>/,
  );
  assert.match(html, /<span class="app-badge">Active<\/span>/);
  assert.match(html, /<span class="app-badge">Archived<\/span>/);
  assert.match(html, /<span class="app-missing">No description<\/span>/);
});

test("missingValue renders the shared span only for nullish or empty input", () => {
  assert.equal(missingValue(null, "Never"), '<span class="app-missing">Never</span>');
  assert.equal(missingValue("", "Never"), '<span class="app-missing">Never</span>');
  assert.equal(missingValue("2026-01-15T09:30:00Z", "Never"), "2026-01-15T09:30:00Z");
});

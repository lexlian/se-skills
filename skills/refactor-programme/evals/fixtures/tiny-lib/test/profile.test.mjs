import test from "node:test";
import assert from "node:assert/strict";
import { createProfile, findFilter, saveFilter } from "../src/profile.mjs";

test("saveFilter trims and lowercases the key", () => {
  const profile = createProfile("demo");
  const saved = saveFilter(profile, { key: "  Mixed CASE ", label: "Mixed Case" });
  assert.equal(saved.key, "mixed case");
  assert.equal(findFilter(profile, "  MIXED CASE ").label, "Mixed Case");
});

test("saveFilter replaces an existing key", () => {
  const profile = createProfile("demo");
  saveFilter(profile, { key: "urgent", label: "First" });
  saveFilter(profile, { key: "URGENT", label: "Second" });
  assert.equal(profile.filters.length, 1);
  assert.equal(findFilter(profile, "urgent").label, "Second");
});

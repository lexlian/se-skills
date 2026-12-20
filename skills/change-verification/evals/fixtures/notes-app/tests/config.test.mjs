import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_CONFIG, resolveConfig } from "../src/core/config.mjs";

test("ships default storage settings", () => {
  assert.equal(DEFAULT_CONFIG.storageDir, "notes");
  assert.equal(DEFAULT_CONFIG.maxTags, 20);
});

test("resolveConfig merges overrides without mutating defaults", () => {
  const resolved = resolveConfig({ maxTags: 5 });
  assert.equal(resolved.maxTags, 5);
  assert.equal(resolved.storageDir, "notes");
  assert.equal(DEFAULT_CONFIG.maxTags, 20);
});

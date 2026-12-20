import test from "node:test";
import assert from "node:assert/strict";
import { formatLabel, normalizeKey } from "../src/format.mjs";

test("normalizeKey trims, lowercases and hyphenates whitespace runs", () => {
  assert.equal(normalizeKey("  Mixed CASE "), "mixed-case");
  assert.equal(normalizeKey("a\t  b"), "a-b");
});

test("formatLabel collapses whitespace", () => {
  assert.equal(formatLabel("  Mixed   Case "), "Mixed Case");
});

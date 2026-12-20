import test from "node:test";
import assert from "node:assert/strict";
import { findRows, renderSavedReport } from "../src/report.mjs";

const ROWS = [
  { key: "mixed-case", label: "Mixed Case", amount: 12 },
  { key: "urgent", label: "Urgent", amount: 40 },
];

test("findRows normalizes the query key", () => {
  assert.deepEqual(findRows(ROWS, "  Mixed CASE "), [ROWS[0]]);
});

test("renderSavedReport matches an already-normalized saved key", () => {
  assert.deepEqual(renderSavedReport(ROWS, { key: "mixed-case" }), [ROWS[0]]);
});

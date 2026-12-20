import test from "node:test";
import assert from "node:assert/strict";
import { DEMO_ROWS, runReport } from "../src/compose.mjs";

test("runReport finds rows for a single-word key", () => {
  assert.deepEqual(runReport("Urgent"), [DEMO_ROWS[1]]);
});

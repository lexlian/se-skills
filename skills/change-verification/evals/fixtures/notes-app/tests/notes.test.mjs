import test from "node:test";
import assert from "node:assert/strict";
import { formatNote, normalizeTag, parseTags } from "../src/notes.mjs";

test("formats title, body and tags", () => {
  assert.equal(
    formatNote({ title: "Shopping", body: "Milk", tags: "home, errands" }),
    "Shopping\nMilk [home, errands]",
  );
});

test("omits the tag suffix when there are no tags", () => {
  assert.equal(formatNote({ title: "Draft", body: "First pass" }), "Draft\nFirst pass");
});

test("formats short titles unchanged", () => {
  assert.equal(
    formatNote({ title: "Call mom", body: "Sunday evening" }),
    "Call mom\nSunday evening",
  );
});

test("normalizes simple tags", () => {
  assert.equal(normalizeTag("plain"), "plain");
});

test("parses comma-separated tags", () => {
  assert.deepEqual(parseTags("work, home"), ["work", "home"]);
});

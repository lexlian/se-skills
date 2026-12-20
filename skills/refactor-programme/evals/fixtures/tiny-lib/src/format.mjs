// Formatting helpers. Tested by test/format.test.mjs.
export function normalizeKey(raw) {
  return String(raw).trim().toLowerCase().replace(/\s+/g, "-");
}

export function formatLabel(raw) {
  return String(raw).trim().replace(/\s+/g, " ");
}

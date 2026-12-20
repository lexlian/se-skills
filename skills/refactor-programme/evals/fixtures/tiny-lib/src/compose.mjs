import { createProfile, findFilter, saveFilter } from "./profile.mjs";
import { renderSavedReport } from "./report.mjs";

export const DEMO_ROWS = [
  { key: "mixed-case", label: "Mixed Case", amount: 12 },
  { key: "urgent", label: "Urgent", amount: 40 },
];

export function runReport(rawKey, rows = DEMO_ROWS) {
  const profile = createProfile("demo");
  saveFilter(profile, { key: rawKey, label: rawKey });
  const saved = findFilter(profile, rawKey);
  return renderSavedReport(rows, saved);
}

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { DEFAULT_CONFIG } from "../src/core/config.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const contract = readFileSync(path.join(root, "docs/contract.md"), "utf8");
const usage = readFileSync(path.join(root, "docs/usage.md"), "utf8");
const notesSource = readFileSync(path.join(root, "src/notes.mjs"), "utf8");
const problems = [];

const configKeys = new Set(Object.keys(DEFAULT_CONFIG));
const documentedKeys = new Set(
  [...contract.matchAll(/^\|\s*`([^`]+)`\s*\|/gm)].map((match) => match[1]),
);

for (const key of configKeys) {
  if (!documentedKeys.has(key)) {
    problems.push(`docs/contract.md is missing config key \`${key}\``);
  }
}
for (const key of documentedKeys) {
  if (!configKeys.has(key)) {
    problems.push(`docs/contract.md documents unknown config key \`${key}\``);
  }
}

const exportedFunctions = [...notesSource.matchAll(/^export function (\w+)/gm)].map(
  (match) => match[1],
);
for (const name of exportedFunctions) {
  if (!usage.includes(`\`${name}(`)) {
    problems.push(`docs/usage.md does not document exported function \`${name}\``);
  }
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log(
  `contracts ok: ${configKeys.size} config keys, ${exportedFunctions.length} exported functions`,
);

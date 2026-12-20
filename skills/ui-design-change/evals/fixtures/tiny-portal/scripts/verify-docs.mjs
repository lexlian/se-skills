import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (rel) => readFileSync(path.join(root, rel), "utf8");
const problems = [];

const manifest = JSON.parse(read("src/ui/manifest.json"));
const ia = read("docs/information-architecture.md");
const rows = ia
  .split("\n")
  .filter((line) => line.startsWith("|"))
  .slice(2)
  .map((line) =>
    line
      .split("|")
      .slice(1, -1)
      .map((cell) => cell.trim()),
  );

if (rows.length !== manifest.screens.length) {
  problems.push(
    `docs/information-architecture.md has ${rows.length} screen rows but manifest has ${manifest.screens.length}`,
  );
}
for (const screen of manifest.screens) {
  const expected = [
    screen.title,
    `\`${screen.route}\``,
    screen.nav_group,
    screen.entity,
    `\`${screen.capability}\``,
    `\`${screen.endpoint}\``,
  ];
  const found = rows.some((row) => expected.every((cell, index) => row[index] === cell));
  if (!found) {
    problems.push(`docs/information-architecture.md is missing the row for screen ${screen.id}`);
  }
}

const designSystem = read("docs/design-system.md");
const documentedTokens = new Set(
  [...designSystem.matchAll(/^\|\s*`(--app-[a-z0-9-]+)`\s*\|/gm)].map((match) => match[1]),
);
const tokenCss = read("src/styles/tokens.css");
const definedTokens = new Set([...tokenCss.matchAll(/(--app-[a-z0-9-]+)\s*:/g)].map((m) => m[1]));
for (const token of definedTokens) {
  if (!documentedTokens.has(token)) {
    problems.push(`docs/design-system.md is missing token ${token}`);
  }
}
for (const token of documentedTokens) {
  if (!definedTokens.has(token)) {
    problems.push(`docs/design-system.md documents unknown token ${token}`);
  }
}

for (const rel of [
  "README.md",
  "AGENTS.md",
  "docs/architecture.md",
  "docs/design-system.md",
  "docs/information-architecture.md",
]) {
  const text = read(rel).replace(/```[\s\S]*?```/g, "");
  for (const match of text.matchAll(/\[[^\]]*\]\(([^)]+)\)/g)) {
    const target = match[1].trim().split(/\s+/)[0].split("#")[0];
    if (!target || /^[a-z]+:/i.test(target)) {
      continue;
    }
    if (!existsSync(path.resolve(path.dirname(path.join(root, rel)), target))) {
      problems.push(`${rel}: broken link ${match[1]}`);
    }
  }
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log("docs ok: IA rows, token table and links match their owners");

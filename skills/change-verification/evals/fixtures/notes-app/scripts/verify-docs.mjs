import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const markdownFiles = [];

function collect(target) {
  const full = path.join(root, target);
  if (!existsSync(full)) {
    return;
  }
  if (statSync(full).isDirectory()) {
    for (const entry of readdirSync(full)) {
      collect(path.join(target, entry));
    }
  } else if (target.endsWith(".md")) {
    markdownFiles.push(target);
  }
}

for (const entry of ["README.md", "AGENTS.md", "docs"]) {
  collect(entry);
}

const problems = [];
let linksChecked = 0;

for (const rel of markdownFiles.sort()) {
  const text = readFileSync(path.join(root, rel), "utf8").replace(/```[\s\S]*?```/g, "");
  for (const match of text.matchAll(/\[[^\]]*\]\(([^)]+)\)/g)) {
    const raw = match[1].trim().split(/\s+/)[0];
    if (!raw || raw.startsWith("#") || /^[a-z]+:/i.test(raw)) {
      continue;
    }
    const target = raw.split("#")[0];
    if (!target) {
      continue;
    }
    linksChecked += 1;
    const resolved = path.resolve(path.dirname(path.join(root, rel)), target);
    if (!existsSync(resolved)) {
      problems.push(`${rel}: broken link ${raw}`);
    }
  }
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log(`docs ok: ${linksChecked} links checked`);

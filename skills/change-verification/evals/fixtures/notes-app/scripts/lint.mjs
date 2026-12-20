import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const problems = [];

function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = path.join(dir, entry);
    if (statSync(full).isDirectory()) {
      walk(full);
    } else if (full.endsWith(".mjs")) {
      const rel = path.relative(root, full);
      const text = readFileSync(full, "utf8");
      if (!text.endsWith("\n")) {
        problems.push(`${rel}: missing final newline`);
      }
      text.split("\n").forEach((line, index) => {
        if (/[ \t]+$/.test(line)) {
          problems.push(`${rel}:${index + 1}: trailing whitespace`);
        }
        if (line.includes("\t")) {
          problems.push(`${rel}:${index + 1}: tab character`);
        }
      });
    }
  }
}

for (const dir of ["src", "tests"]) {
  walk(path.join(root, dir));
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log("lint ok");

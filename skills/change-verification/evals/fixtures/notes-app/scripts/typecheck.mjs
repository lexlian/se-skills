import { execFileSync } from "node:child_process";
import { readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const files = [];

function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = path.join(dir, entry);
    if (statSync(full).isDirectory()) {
      walk(full);
    } else if (full.endsWith(".mjs")) {
      files.push(full);
    }
  }
}

for (const dir of ["src", "scripts", "tests"]) {
  walk(path.join(root, dir));
}

for (const file of files.sort()) {
  execFileSync(process.execPath, ["--check", file], { stdio: "inherit" });
}

console.log(`typecheck ok: ${files.length} files`);

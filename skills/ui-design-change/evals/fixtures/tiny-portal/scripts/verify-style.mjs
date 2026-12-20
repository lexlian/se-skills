import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (rel) => readFileSync(path.join(root, rel), "utf8");

const tokensCss = read("src/styles/tokens.css");
const designSystem = read("docs/design-system.md");
const problems = [];

function tokensIn(blockSelector) {
  const block = tokensCss.match(
    new RegExp(`${blockSelector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\{([^}]*)\\}`),
  );
  if (!block) {
    return null;
  }
  const map = new Map();
  for (const match of block[1].matchAll(/(--app-[a-z0-9-]+)\s*:\s*([^;]+);/g)) {
    map.set(match[1], match[2].trim());
  }
  return map;
}

const light = tokensIn(":root");
const dark = tokensIn('[data-theme="dark"]');
if (!light || light.size === 0) {
  problems.push("src/styles/tokens.css must define --app-* tokens in :root");
}
if (!dark || dark.size === 0) {
  problems.push('src/styles/tokens.css must define --app-* tokens in [data-theme="dark"]');
}
if (light && dark) {
  for (const [name, value] of light) {
    if (!dark.has(name)) {
      problems.push(`token ${name} is missing from [data-theme="dark"]`);
    } else if (!value || !dark.get(name)) {
      problems.push(`token ${name} has an empty value`);
    }
  }
  for (const name of dark.keys()) {
    if (!light.has(name)) {
      problems.push(`token ${name} is defined only in [data-theme="dark"]`);
    }
  }
}

function walk(dir) {
  const results = [];
  for (const entry of readdirSync(path.join(root, dir))) {
    const rel = path.join(dir, entry);
    if (statSync(path.join(root, rel)).isDirectory()) {
      results.push(...walk(rel));
    } else if (rel.endsWith(".mjs")) {
      results.push(rel);
    }
  }
  return results;
}

for (const rel of walk("src/ui")) {
  const source = read(rel);
  if (/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/.test(source)) {
    problems.push(`${rel}: raw color literal found; use --app-* tokens`);
  }
  if (/\bstyle\s*=/.test(source)) {
    problems.push(`${rel}: inline style attribute found`);
  }
  for (const match of source.matchAll(/class(?:Name)?\s*=\s*["'`]([^"'`$]+)["'`]/g)) {
    for (const cls of match[1].split(/\s+/).filter(Boolean)) {
      if (!designSystem.includes(`.${cls}`)) {
        problems.push(`${rel}: class ${cls} is not documented in docs/design-system.md`);
      }
    }
  }
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log(`style ok: ${light.size} tokens in both themes`);

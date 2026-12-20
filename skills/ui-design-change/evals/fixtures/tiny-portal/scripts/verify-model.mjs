import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const readJson = (rel) => JSON.parse(readFileSync(path.join(root, rel), "utf8"));

const domain = readJson("docs/domain-model.json");
const openapi = readJson("docs/openapi.json");
const manifest = readJson("src/ui/manifest.json");
const problems = [];

const renderers = {
  users: await import("../src/ui/users.mjs"),
  projects: await import("../src/ui/projects.mjs"),
};

if (!Array.isArray(manifest.screens) || manifest.screens.length === 0) {
  problems.push("src/ui/manifest.json must define at least one screen");
}

for (const screen of manifest.screens ?? []) {
  const label = `screen ${screen.id ?? "(missing id)"}`;
  const entity = domain.entities?.[screen.entity];
  if (!entity) {
    problems.push(`${label}: entity ${screen.entity} is not in docs/domain-model.json`);
    continue;
  }
  if (!domain.capabilities?.includes(screen.capability)) {
    problems.push(`${label}: capability ${screen.capability} is not defined`);
  }
  if (entity.capability !== screen.capability) {
    problems.push(`${label}: capability ${screen.capability} does not match entity ${screen.entity}`);
  }

  const [method, endpointPath] = String(screen.endpoint ?? "").split(" ");
  const operation = openapi.paths?.[endpointPath]?.[String(method ?? "").toLowerCase()];
  if (!operation) {
    problems.push(`${label}: endpoint ${screen.endpoint} is not in docs/openapi.json`);
  } else {
    const schema =
      operation.responses?.["200"]?.content?.["application/json"]?.schema ?? {};
    const ref = schema.items?.$ref ?? schema.$ref ?? "";
    if (!ref.endsWith(`/${screen.entity}`)) {
      problems.push(`${label}: ${screen.endpoint} does not return ${screen.entity}`);
    }
  }

  const renderer = renderers[screen.id];
  if (!renderer) {
    problems.push(`${label}: no UI renderer module maps this screen`);
    continue;
  }
  if (!Array.isArray(renderer.COLUMNS) || renderer.COLUMNS.length === 0) {
    problems.push(`${label}: renderer must export a non-empty COLUMNS list`);
    continue;
  }
  for (const column of renderer.COLUMNS) {
    if (!(column.key in entity.fields)) {
      problems.push(`${label}: rendered field ${column.key} is not defined on ${screen.entity}`);
    }
  }
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log(`model ok: ${manifest.screens.length} screens map to architecture/domain/API contracts`);

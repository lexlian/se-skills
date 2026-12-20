import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { markerPair, renderManagedScreens, renderManagedTokens } from "./sync-mockup.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = readFileSync(path.join(root, "docs/mockups/portal.html"), "utf8");
const problems = [];

function block(name, syntax) {
  const [startMarker, endMarker] = markerPair(name, syntax);
  const start = html.indexOf(startMarker);
  const end = html.indexOf(endMarker, start + startMarker.length);
  if (start === -1 || end === -1) {
    return null;
  }
  return html.slice(start + startMarker.length, end).trim();
}

const tokens = block("tokens", "css");
if (tokens === null) {
  problems.push("docs/mockups/portal.html is missing the managed tokens block");
} else if (tokens !== renderManagedTokens()) {
  problems.push("managed tokens block drifted from src/styles/tokens.css; run npm run sync:mockup");
}

const screens = block("screens", "html");
if (screens === null) {
  problems.push("docs/mockups/portal.html is missing the managed screens block");
} else if (screens !== renderManagedScreens()) {
  problems.push("managed screens block drifted from src/ui/manifest.json; run npm run sync:mockup");
}

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log("mockup ok: managed tokens and screen identity match the app");

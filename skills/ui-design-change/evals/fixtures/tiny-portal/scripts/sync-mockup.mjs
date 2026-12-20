import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const mockupPath = path.join(root, "docs/mockups/portal.html");

export function renderManagedTokens() {
  return readFileSync(path.join(root, "src/styles/tokens.css"), "utf8").trim();
}

export function renderManagedScreens() {
  const manifest = JSON.parse(readFileSync(path.join(root, "src/ui/manifest.json"), "utf8"));
  const groups = new Map();
  for (const screen of manifest.screens ?? []) {
    if (!groups.has(screen.nav_group)) {
      groups.set(screen.nav_group, []);
    }
    groups.get(screen.nav_group).push(screen);
  }
  const sections = [...groups.entries()].map(([group, screens]) => {
    const links = screens
      .map(
        (screen) =>
          `      <a href="${screen.route}" data-screen="${screen.id}">${screen.title}</a>`,
      )
      .join("\n");
    return `    <section data-nav-group="${group}">\n      <h2>${group}</h2>\n${links}\n    </section>`;
  });
  return `<nav class="app-nav" aria-label="Primary">\n${sections.join("\n")}\n  </nav>`;
}

export function markerPair(name, syntax) {
  return syntax === "css"
    ? [`/* managed:${name}:start */`, `/* managed:${name}:end */`]
    : [`<!-- managed:${name}:start -->`, `<!-- managed:${name}:end -->`];
}

export function replaceManagedBlock(html, name, content, syntax = "html") {
  const [startMarker, endMarker] = markerPair(name, syntax);
  const start = html.indexOf(startMarker);
  const end = html.indexOf(endMarker, start + startMarker.length);
  if (start === -1 || end === -1) {
    throw new Error(`mock-up is missing managed:${name} markers`);
  }
  return (
    html.slice(0, start + startMarker.length) +
    `\n${content}\n` +
    html.slice(end)
  );
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  let html = readFileSync(mockupPath, "utf8");
  html = replaceManagedBlock(html, "tokens", renderManagedTokens(), "css");
  html = replaceManagedBlock(html, "screens", renderManagedScreens(), "html");
  writeFileSync(mockupPath, html);
  console.log("mockup synced: tokens and screens");
}

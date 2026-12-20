import { renderUsers } from "../src/ui/users.mjs";
import { renderProjects } from "../src/ui/projects.mjs";

const problems = [];

function checkMarkup(name, html) {
  if (!/<table class="app-table">/.test(html)) {
    problems.push(`${name}: missing .app-table`);
  }
  const headers = [...html.matchAll(/<th\b([^>]*)>/g)];
  if (headers.length === 0) {
    problems.push(`${name}: table has no headers`);
  }
  for (const match of headers) {
    if (!/scope="col"/.test(match[1])) {
      problems.push(`${name}: header is missing scope="col"`);
    }
  }
  for (const match of html.matchAll(/<span class="app-missing">([^<]*)<\/span>/g)) {
    if (match[1].trim() === "") {
      problems.push(`${name}: missing-value span has no text`);
    }
  }
  if (/\bnull\b|\bundefined\b/.test(html.replace(/data-[a-z-]+="[^"]*"/g, ""))) {
    problems.push(`${name}: rendered output leaks null or undefined`);
  }
  for (const row of html.matchAll(/<tr>([\s\S]*?)<\/tr>/g)) {
    const cells = [...row[1].matchAll(/<t[hd]\b[^>]*>/g)].length;
    if (cells !== headers.length) {
      problems.push(`${name}: row has ${cells} cells but table has ${headers.length} headers`);
    }
  }
}

checkMarkup(
  "Users",
  renderUsers([
    {
      id: "u1",
      name: "Ada Lovelace",
      email: "ada@example.test",
      role: "admin",
      lastActiveAt: "2026-01-15T09:30:00Z",
    },
    {
      id: "u2",
      name: "Grace Hopper",
      email: "grace@example.test",
      role: "member",
      lastActiveAt: null,
    },
  ]),
);

checkMarkup(
  "Projects",
  renderProjects([
    { id: "p1", name: "Apollo", status: "active", description: "Rollout plan" },
    { id: "p2", name: "Borealis", status: "archived", description: null },
  ]),
);

if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}

console.log("a11y ok: scoped headers, complete rows and missing-value text");

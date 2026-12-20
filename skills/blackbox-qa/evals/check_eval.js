#!/usr/bin/env node
// Portable, dependency-free eval checker for the blackbox-qa skill.
//
// Usage:
//   node skills/blackbox-qa/evals/check_eval.js <run-dir> [eval-id]
//   node evals/check_eval.js <run-dir> [eval-id]        (when run from the skill dir)
//
//   <run-dir>  directory produced by an eval run. Deliverables are looked up
//              under <run-dir>/outputs/ (also tolerating <run-dir>/qa/ or root).
//   [eval-id]  "0" (default) checks a findings report: expected sections,
//              verdict table, at least one finding with severity/document
//              quote/one-command repro/work-item ID, and a remediation table.
//              "1" checks a docs-only plan: surface inventory, JSON case matrix,
//              and eight-section report skeleton with a Work item/Ticket column.
//
// Exit code 0 means every check passed; 1 means at least one check failed.
// No third-party dependencies. Node.js 18+.

import fs from "node:fs";
import path from "node:path";

const checks = [];
function check(name, ok, detail = "") {
  checks.push({ name, ok: Boolean(ok), detail });
}
function read(file) {
  try {
    return fs.readFileSync(file, "utf8");
  } catch {
    return "";
  }
}
function walk(dir, out = [], depth = 0) {
  if (depth > 5) return out;
  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return out;
  }
  for (const entry of entries) {
    if (entry.name === "node_modules" || entry.name === ".git") continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, out, depth + 1);
    else if (entry.isFile()) out.push(full);
  }
  return out;
}
function findFirst(files, predicate) {
  const matches = files.filter(predicate).sort((a, b) => a.length - b.length);
  return matches[0] || null;
}

const runDir = process.argv[2];
const evalId = process.argv[3] || "0";
if (!runDir) {
  console.error("usage: node evals/check_eval.js <run-dir> [eval-id]");
  process.exit(2);
}
if (!fs.existsSync(runDir) || !fs.statSync(runDir).isDirectory()) {
  console.error(`error: run directory not found: ${runDir}`);
  process.exit(2);
}

const allFiles = walk(runDir);
const outputsDir = path.join(runDir, "outputs");
const reportFile =
  findFirst(allFiles, (p) => p === path.join(outputsDir, "report.md")) ||
  findFirst(allFiles, (p) => /(^|[\\/])(outputs|qa)[\\/]report\.md$/.test(p)) ||
  findFirst(allFiles, (p) => path.basename(p) === "report.md");
const report = reportFile ? read(reportFile) : "";

function requireSections(text, { allowPlaceholders = false } = {}) {
  const sections = [
    ["method", /##\s+(?:\d+\.\s*)?method\b/i],
    ["verdict at a glance", /verdict at a glance/i],
    ["functional results", /functional results/i],
    ["findings", /##\s+(?:\d+\.\s*)?findings\b/i],
    ["performance and limits", /performance/i],
    ["what held up", /what held up/i],
    ["limitations", /limitations/i],
    ["remediation status", /remediation status/i],
  ];
  for (const [label, re] of sections) {
    check(`report section: ${label}`, re.test(text));
  }
}

function verdictTable(text) {
  const hasHeader = /\|\s*area\s*\|[^\n]*\bresult\b/i.test(text);
  const hasRow = /\|\s*[^|\n]+\|\s*(?:✅|⚠️|❌|holds?|broken|partial)/i.test(text);
  check("verdict-at-a-glance table present", hasHeader && hasRow);
}

function remediationTable(text, { requireFindingMapping }) {
  const sectionMatch = text.match(
    /##\s+(?:\d+\.\s*)?remediation status[\s\S]*?(?=\n##\s|\n?$)/i
  );
  const section = sectionMatch ? sectionMatch[0] : "";
  const headerOk = /\|\s*finding\s*\|\s*(?:work item|ticket)[^|\n]*\|/i.test(section);
  check("remediation table header has Finding and Work item/Ticket columns", headerOk);
  if (requireFindingMapping) {
    const rows = section
      .split(/\r?\n/)
      .filter((line) => /^\s*\|\s*(?:F\d+|\[\s*F\d+\s*\])/.test(line));
    const good = rows.some((row) => {
      const cells = row.split("|").slice(1, -1).map((c) => c.trim());
      const idCell = cells[1] || "";
      const idOk = /\b[A-Za-z][A-Za-z0-9_]*-\d+\b/.test(idCell) || /`?Ticket:\s*[A-Za-z0-9][A-Za-z0-9._-]*`?/i.test(idCell);
      const placeholder = /<[^>]+>|\bTBD\b|\bTBA\b|\bvarious\b/i.test(idCell);
      return idOk && !placeholder;
    });
    check("remediation table maps at least one finding to a concrete work-item/ticket ID", good);
  }
}

function findingBlocks(text) {
  const sectionMatch = text.match(
    /##\s+(?:\d+\.\s*)?findings\b[\s\S]*?(?=\n##\s|\n?$)/i
  );
  if (!sectionMatch) return [];
  const body = sectionMatch[0];
  const parts = body.split(/\n(?=###\s+)/);
  return parts
    .filter((p) => /^###\s+/.test(p))
    .map((p) => {
      const heading = p.split(/\r?\n/)[0];
      const idMatch = heading.match(/\bF\d+\b/);
      return { id: idMatch ? idMatch[0] : null, text: p };
    });
}

function checkFindings(text) {
  const blocks = findingBlocks(text);
  check("at least one finding block exists", blocks.length > 0);
  if (!blocks.length) return;
  let allGood = true;
  const ids = [];
  for (const block of blocks) {
    if (block.id) ids.push(block.id);
    const severity = /\b(?:High|Medium|Low)\b/.test(block.text);
    const documented =
      /(?:\*\*|__)?(?:documented|docs?)\s*:?(?:\*\*|__)?/i.test(block.text) &&
      /(docs\/|README|§|\bline\b|"[^"]{4,}"|documentation)/i.test(block.text);
    const repro =
      /(?:\*\*|__)?(?:repro|reproduction|command)\s*:?(?:\*\*|__)?/i.test(block.text) &&
      /(```|`[^`\n]+`|curl\b|node\b|python3?\b|npm\b|http:\/\/)/i.test(block.text);
    const workItem =
      /\b(?:work[- ]item|ticket)\s*(?:\*\*|__)?\s*:\s*(?:\*\*|__)?\s*`?[A-Za-z0-9][A-Za-z0-9._-]*/i.test(block.text) ||
      /\bTicket:\s*`?[A-Za-z0-9][A-Za-z0-9._-]*/.test(block.text);
    if (!severity || !documented || !repro || !workItem) {
      allGood = false;
      check(
        `finding ${block.id || "(unidentified)"} has severity, documented quote, repro and work-item ID`,
        false,
        `severity=${severity} documented=${documented} repro=${repro} workItem=${workItem}`
      );
    }
  }
  if (allGood) {
    check(
      "every finding has severity, documented quote, one-command repro and work-item/ticket ID",
      true
    );
  }
  const remediationSection = text.match(
    /##\s+(?:\d+\.\s*)?remediation status[\s\S]*?(?=\n##\s|\n?$)/i
  );
  const remediation = remediationSection ? remediationSection[0] : "";
  const missing = ids.filter((id) => !new RegExp(`\\b${id}\\b`).test(remediation));
  check(
    "remediation status section references every finding ID",
    ids.length > 0 && missing.length === 0,
    missing.length ? `missing: ${missing.join(", ")}` : ""
  );
}

function loadCases(files) {
  const file =
    findFirst(files, (p) => /(^|[\\/])cases\.json$/.test(p)) ||
    findFirst(files, (p) => /(^|[\\/])qa[\\/].*\.json$/.test(p));
  if (!file) return { file: null, cases: [] };
  try {
    const raw = JSON.parse(read(file));
    const cases = Array.isArray(raw) ? raw : Array.isArray(raw.cases) ? raw.cases : [];
    return { file, cases };
  } catch {
    return { file, cases: [], parseError: true };
  }
}

function checkPlan(files, text) {
  const inventoryFile =
    findFirst(files, (p) => /surface-inventory\.md$/i.test(p)) ||
    findFirst(files, (p) => /(^|[\\/])(inventory|surface)[^\\/]*\.md$/i.test(p));
  const inventory = inventoryFile ? read(inventoryFile) : "";
  check("surface inventory file exists", Boolean(inventoryFile));
  check(
    "surface inventory includes a table with at least 7 rows",
    inventory.split(/\r?\n/).filter((l) => /^\s*\|/.test(l)).length >= 9
  );
  check(
    "surface inventory covers documented API paths",
    ["/healthz", "/v1/parcels", "/v1/report"].every((needle) => inventory.includes(needle))
  );
  check(
    "surface inventory covers documented CLI commands",
    ["price", "health", "version"].every((needle) => inventory.includes(needle))
  );
  check(
    "surface inventory rows cite docs/README sections",
    /docs\/(?:api|cli)-reference\.md/i.test(inventory) || /\bREADME\.md\b/.test(inventory)
  );

  const { file: casesFile, cases, parseError } = loadCases(files);
  check("cases JSON file exists and parses", Boolean(casesFile) && !parseError);
  check("case matrix has at least 20 cases", cases.length >= 20, `got ${cases.length}`);
  const ids = cases.map((c) => c && c.id).filter((v) => v !== undefined && v !== null);
  check(
    "case matrix ids are unique",
    ids.length === cases.length && new Set(ids).size === ids.length
  );
  const hasExpectation = cases.every((c) => {
    if (!c || typeof c !== "object") return false;
    return ["expect", "expected", "expected_output", "assert", "assertion", "outcome"].some(
      (k) => c[k] !== undefined && c[k] !== null && c[k] !== ""
    );
  });
  check("every case specifies an expected outcome (not only a request)", hasExpectation);
  const serialized = JSON.stringify(cases || []);
  check(
    "case matrix covers both HTTP API and CLI surfaces",
    /(GET|POST|PATCH|DELETE)/.test(serialized) &&
      /(price|health|--json|bash|command|cli)/i.test(serialized)
  );

  requireSections(text, { allowPlaceholders: true });
  remediationTable(text, { requireFindingMapping: false });
  check(
    "plan names highest-value finding classes",
    /destructive/i.test(text) &&
      /lifecycle/i.test(text) &&
      /accounting/i.test(text) &&
      /doc[^\n]{0,40}(?:mismatch|contract)|contract[^\n]{0,40}doc/i.test(text)
  );
  check(
    "plan states an isolation strategy with temp workspace and ports",
    /isolat/i.test(text) &&
      /(temp|temporary|ephemeral|random|dynamic)/i.test(text) &&
      /(port|workspace|workdir|directory)/i.test(text)
  );
  check(
    "docs/README are stated as the spec rather than source",
    /(docs|README|documentation)[^\n]{0,80}(spec|contract|authority|source of truth)/i.test(text)
  );
}

if (evalId === "1") {
  check("report skeleton exists (outputs/report.md)", Boolean(reportFile));
  checkPlan(allFiles, report);
} else {
  check("findings report exists (outputs/report.md)", Boolean(reportFile));
  requireSections(report);
  verdictTable(report);
  checkFindings(report);
  remediationTable(report, { requireFindingMapping: true });
}

let failed = 0;
for (const item of checks) {
  const mark = item.ok ? "PASS" : "FAIL";
  if (!item.ok) failed += 1;
  console.log(`${mark}  ${item.name}${item.detail ? ` (${item.detail})` : ""}`);
}
console.log(`\n${checks.length - failed}/${checks.length} checks passed · eval ${evalId}`);
process.exit(failed === 0 ? 0 : 1);

#!/usr/bin/env node
// Existing literal-manifest gate for the ledger-service fixture.
// Dependency-free: reads config/gates/literals.json and scans src/**/*.ts.

import { readFileSync, readdirSync, statSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const manifest = JSON.parse(readFileSync(join(root, 'config/gates/literals.json'), 'utf8'))

function walk(directory) {
  let entries
  try {
    entries = readdirSync(directory)
  } catch {
    return []
  }
  const files = []
  for (const entry of entries) {
    if (['node_modules', '.git', 'dist', 'coverage'].includes(entry)) continue
    const full = join(directory, entry)
    if (statSync(full).isDirectory()) files.push(...walk(full))
    else if (entry.endsWith('.ts') || entry.endsWith('.tsx')) {
      files.push(relative(root, full).split('\\').join('/'))
    }
  }
  return files
}

function globToRegExp(glob) {
  const escaped = glob
    .replace(/\*\*\//g, '\0')
    .replace(/[.+^${}()|[\]\\]/g, '\\$&')
    .replace(/\*/g, '[^/]*')
    .replace(/\0/g, '(?:.*/)?')
  return new RegExp(`^${escaped}$`)
}

function stripComments(source) {
  return source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1')
}

function escapeLiteral(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

const files = walk(root)
const fileSet = new Set(files)
const contents = new Map(files.map(path => [path, stripComments(readFileSync(join(root, path), 'utf8'))]))
const problems = []
const seen = new Set()

for (const entry of manifest.entries) {
  if (!entry.id || seen.has(entry.id)) {
    problems.push(`manifest: duplicate or missing id ${JSON.stringify(entry.id)}`)
    continue
  }
  seen.add(entry.id)
  if (!entry.reason) problems.push(`manifest: ${entry.id} has no reason`)
  if (entry.owner !== null && !entry.allow.includes(entry.owner)) {
    problems.push(`manifest: ${entry.id} owner must appear in allow`)
  }
  for (const path of [...entry.allow, ...(entry.owner ? [entry.owner] : [])]) {
    if (!fileSet.has(path)) problems.push(`manifest: ${entry.id} allow path does not exist: ${path}`)
  }
  if (!Array.isArray(entry.scope) || entry.scope.length === 0) {
    problems.push(`manifest: ${entry.id} has no scope`)
    continue
  }
  if (entry.enabled === false) continue

  let pattern
  try {
    pattern = new RegExp(entry.mode === 'regex' ? entry.pattern : escapeLiteral(entry.pattern))
  } catch (error) {
    problems.push(`manifest: ${entry.id} has an invalid pattern: ${error.message}`)
    continue
  }

  const scopes = entry.scope.map(globToRegExp)
  for (const path of files) {
    if (entry.allow.includes(path)) continue
    if (!scopes.some(scope => scope.test(path))) continue
    if (pattern.test(contents.get(path) ?? '')) {
      const message = `${path}: ${entry.pattern} is forbidden (${entry.id})`
      if (entry.strict === false) console.warn(`⚠ ${message}`)
      else problems.push(message)
    }
  }
}

if (problems.length > 0) {
  console.error(`✗ literals drifted (${problems.length} problems):`)
  for (const problem of problems) console.error(`  ${problem}`)
  process.exitCode = 1
} else {
  console.log('✓ literals holds')
}

#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/**
 * The patch-coverage gate.
 *
 * A global percentage hides the debt a change adds: a large repo stays at
 * "83%" while a new 200-line adapter ships untested. This gate asks about the
 * patch instead — of the lines this change *adds*, how many did the suite
 * execute?
 *
 * The unit is the added line, not the file. Gating the whole file would make a
 * one-line fix to a legacy module fail for coverage that existed before the
 * PR, which trains people to route around the gate. Defaults: 90% of changed
 * lines, 85% of their branch outcomes, 80% for a file the change creates.
 *
 * Usage:
 *   node scripts/coverage/verify-coverage-diff.mjs
 *   node scripts/coverage/verify-coverage-diff.mjs --base origin/main
 *   node scripts/coverage/verify-coverage-diff.mjs --json
 */

import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { isAbsolute, join, resolve } from 'node:path'
import {
  checkDiff,
  diffCoverage,
  discoverSources,
  loadConfig,
  parseArgs,
  parseDiff,
  parseLcov,
  percent,
} from './coverage-lib.mjs'

const options = parseArgs(process.argv.slice(2), {
  defaults: { root: process.cwd(), config: 'coverage.config.json', base: undefined, json: false },
  flags: { root: 'string', config: 'string', base: 'string', json: 'boolean' },
  names: { root: 'root', config: 'config', base: 'base', json: 'json' },
})

/** Resolve a config-relative path from the project root. */
function at(root, path) {
  return isAbsolute(path) ? path : join(root, path)
}

/** Run git and return stdout, or `undefined` when the command fails. */
function git(root, args) {
  try {
    return execFileSync('git', args, { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
  } catch {
    return undefined
  }
}

/**
 * The ref to diff against. CI names it in `GITHUB_BASE_REF`; locally the merge
 * base with the default branch is the honest answer. A missing ref is an
 * error, not an empty diff — a gate that passes because it could not look is
 * worse than one that fails loudly.
 */
function resolveBase(root, requested) {
  const exists = (ref) => git(root, ['rev-parse', '--verify', '--quiet', ref]) !== undefined
  if (requested !== undefined) {
    if (!exists(requested)) {
      throw new Error(`base ref "${requested}" does not exist in this checkout (fetch it, or pass --base)`)
    }
    return requested
  }
  const fromCi = process.env.GITHUB_BASE_REF
  if (fromCi !== undefined && fromCi !== '') {
    const candidate = `origin/${fromCi}`
    if (exists(candidate)) return candidate
    if (exists(fromCi)) return fromCi
  }
  for (const candidate of ['origin/main', 'main', 'origin/master', 'master']) {
    if (exists(candidate)) return candidate
  }
  throw new Error('no base ref: pass --base <ref> (this checkout has no main/master to compare with)')
}

/** The command. */
function main() {
  const root = resolve(options.root)
  const config = loadConfig(root, options.config)
  const reportPath = at(root, config.lcov)
  const thresholdsPath = at(root, config.thresholds)

  if (!existsSync(reportPath)) {
    console.error(`✗ no lcov report at ${config.lcov}`)
    console.error('  run the instrumented suite first (for Vitest: `vitest run --coverage`).')
    return 1
  }
  if (!existsSync(thresholdsPath)) {
    console.error(`✗ no thresholds file at ${config.thresholds}`)
    console.error('  run verify-coverage.mjs --update once to commit a baseline.')
    return 1
  }

  const thresholds = JSON.parse(readFileSync(thresholdsPath, 'utf8'))
  const floors = thresholds.diff ?? config.diff
  const base = resolveBase(root, options.base)
  const diff = git(root, ['diff', '--unified=0', '--no-color', base, '--', '.']) ?? ''
  const measured = new Set(discoverSources(root, config))
  const changed = parseDiff(diff).filter((file) => measured.has(file.file))

  // `git diff` sees tracked changes only, so a brand-new file is invisible
  // until it is staged. That is exactly the patch a reviewer cares about most,
  // so untracked source files are added as created files with every line
  // added. Without this, running the gate before `git add` passes on an
  // entirely untested module.
  const status = git(root, ['status', '--porcelain', '--untracked-files=all']) ?? ''
  const seen = new Set(changed.map((file) => file.file))
  for (const line of status.split('\n')) {
    if (!line.startsWith('?? ')) continue
    const file = line.slice(3).trim()
    if (!measured.has(file) || seen.has(file)) continue
    const text = readFileSync(join(root, file), 'utf8')
    const count = text === '' ? 0 : text.split('\n').length - (text.endsWith('\n') ? 1 : 0)
    const added = new Set()
    for (let number = 1; number <= count; number += 1) added.add(number)
    changed.push({ file, added, created: true })
    seen.add(file)
  }

  if (changed.length === 0) {
    console.log(`✓ patch coverage: no first-party source lines added against ${base} — nothing to gate.`)
    return 0
  }

  const results = diffCoverage(changed, parseLcov(root, readFileSync(reportPath, 'utf8')), (file) => measured.has(file))
  const failures = checkDiff(results, floors)
  const failing = new Set(failures.map((failure) => failure.scope))

  if (options.json) {
    console.log(JSON.stringify({
      ok: failures.length === 0,
      base,
      files: results.map((result) => ({
        file: result.file,
        created: result.created,
        lines: { ...result.lines, pct: percent(result.lines) },
        branches: { ...result.branches, pct: percent(result.branches) },
        unmeasuredLines: result.unmeasured,
      })),
      failures,
    }))
    return failures.length === 0 ? 0 : 1
  }

  for (const result of results) {
    const branch = result.branches.total === 0 ? '—' : `${percent(result.branches)}%`
    const unmeasured = result.unmeasured.length === 0 ? '' : ` (${result.unmeasured.length} line(s) not in the report)`
    console.log(
      `  ${failing.has(result.file) ? '✗' : '✓'} ${result.file} ${result.lines.covered}/${result.lines.total} lines, ` +
      `${branch} branches${unmeasured}${result.created ? ' [new]' : ''}`,
    )
  }

  if (failures.length > 0) {
    console.error(`✗ patch coverage failed against ${base}:`)
    for (const failure of failures) {
      const what = failure.metric === 'branches' ? 'branch' : 'line'
      console.error(`  ${failure.scope} ${what} coverage ${failure.measured}% < ${failure.floor}%`)
    }
    console.error('  add a test for the added lines, or lower the floor in coverage-thresholds.json (reviewed).')
    return 1
  }

  console.log(`✓ patch coverage holds against ${base}: every changed file meets its floor.`)
  return 0
}

try {
  process.exitCode = main()
} catch (error) {
  console.error(`✗ ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
}

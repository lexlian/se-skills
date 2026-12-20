#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/**
 * What to test next, from the report the suite already wrote.
 *
 * The gate decides whether the goal is met; it does not say *where* the missing
 * lines are, which is the only question a person or an agent asks next. This
 * prints that, grouped and ordered by how much is missing.
 *
 * It is a report, not a gate: it always exits 0 (unless it cannot read the
 * report) and changes nothing.
 *
 *   node scripts/coverage/coverage-gaps.mjs
 *   node scripts/coverage/coverage-gaps.mjs --group packages/api
 *   node scripts/coverage/coverage-gaps.mjs --group packages/api --files 5
 *   node scripts/coverage/coverage-gaps.mjs --all --json
 */

import { existsSync, readFileSync } from 'node:fs'
import { isAbsolute, join, resolve } from 'node:path'
import {
  loadConfig,
  measure,
  parseArgs,
  parseLcov,
  parseSummary,
  percent,
  ranges,
} from './coverage-lib.mjs'

const options = parseArgs(process.argv.slice(2), {
  defaults: {
    root: process.cwd(),
    config: 'coverage.config.json',
    group: undefined,
    files: 8,
    all: false,
    json: false,
    targetLines: undefined,
    targetBranches: undefined,
  },
  flags: {
    root: 'string',
    config: 'string',
    group: 'string',
    package: 'string',
    files: 'number',
    all: 'boolean',
    json: 'boolean',
    'target-lines': 'number',
    'target-branches': 'number',
  },
  names: {
    root: 'root',
    config: 'config',
    group: 'group',
    package: 'group',
    files: 'files',
    all: 'all',
    json: 'json',
    'target-lines': 'targetLines',
    'target-branches': 'targetBranches',
  },
})

/** Resolve a config-relative path from the project root. */
function at(root, path) {
  return isAbsolute(path) ? path : join(root, path)
}

/** The short display name for a file inside a group. */
function shortName(file, group) {
  if (group === '.' || !file.startsWith(`${group}/`)) return file
  return file.slice(group.length + 1)
}

/** The command. */
function main() {
  const root = resolve(options.root)
  const config = loadConfig(root, options.config)
  const targetLines = options.targetLines ?? config.goals.lines
  const targetBranches = options.targetBranches ?? config.goals.branches

  const reportPath = at(root, config.report)
  const lcovPath = at(root, config.lcov)
  if (!existsSync(reportPath) || !existsSync(lcovPath)) {
    console.error('✗ no report: run the instrumented suite first (for Vitest: `vitest run --coverage`).')
    return 1
  }

  const view = measure(root, config, parseSummary(root, readFileSync(reportPath, 'utf8')))
  const lcov = parseLcov(root, readFileSync(lcovPath, 'utf8'))
  const groups = view.groups
    .filter((group) => options.group === undefined || group.group === options.group)
    .filter((group) => options.all || options.group !== undefined
      || percent(group.lines) < targetLines
      || percent(group.branches) < targetBranches)

  if (groups.length === 0) {
    console.log(options.group === undefined ? '✓ every group meets the goal.' : `✓ ${options.group} meets the goal.`)
    return 0
  }

  const report = groups.map((group) => {
    const files = group.files
      .map((file) => {
        const record = lcov.get(file.file)
        const uncoveredLines = [...(record?.lines.entries() ?? [])]
          .filter(([, hits]) => hits === 0)
          .map(([line]) => line)
        const branchLines = [...(record?.branches.entries() ?? [])]
          .filter(([, bucket]) => bucket.covered < bucket.total)
          .map(([line]) => line)
        return {
          file: file.file,
          lines: percent(file.lines),
          branches: percent(file.branches),
          uncoveredLines,
          branchLines,
          missingLines: Math.max(0, file.lines.total - file.lines.covered),
          missingBranches: Math.max(0, file.branches.total - file.branches.covered),
        }
      })
      .sort((left, right) =>
        (right.missingLines + right.missingBranches) - (left.missingLines + left.missingBranches))
      .slice(0, options.files)
    return {
      group: group.group,
      lines: percent(group.lines),
      branches: percent(group.branches),
      needLines: Math.max(0, Math.ceil((targetLines / 100) * group.lines.total) - group.lines.covered),
      needBranches: Math.max(0, Math.ceil((targetBranches / 100) * group.branches.total) - group.branches.covered),
      files,
    }
  })

  if (options.json) {
    console.log(JSON.stringify(report, null, 2))
    return 0
  }

  for (const entry of report) {
    console.log(
      `\n## ${entry.group}  lines ${entry.lines}% (+${entry.needLines} to ${targetLines})  ` +
      `branches ${entry.branches}% (+${entry.needBranches} to ${targetBranches})`,
    )
    for (const file of entry.files) {
      console.log(`  ${shortName(file.file, entry.group)}  ${file.lines}% lines / ${file.branches}% branches`)
      if (file.uncoveredLines.length > 0) console.log(`    uncovered lines: ${ranges(file.uncoveredLines)}`)
      if (file.branchLines.length > 0) console.log(`    partial branches: ${ranges(file.branchLines)}`)
    }
  }
  return 0
}

try {
  process.exitCode = main()
} catch (error) {
  console.error(`✗ ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
}

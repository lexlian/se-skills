#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/**
 * The coverage ratchet.
 *
 * Reads the report the suite just wrote and compares it with the committed
 * floors. Floors are a ratchet: `--update` may raise them to what was measured,
 * and only `--force` may lower one — an explicit, reviewable act rather than a
 * silent edit in the same commit that dropped the coverage.
 *
 * The gate also proves its own denominator: every first-party source file is
 * expected in the report, so a file that quietly falls out of the coverage
 * include is a failure rather than a smaller number nobody notices.
 *
 * Usage:
 *   node scripts/coverage/verify-coverage.mjs                  # gate (CI)
 *   node scripts/coverage/verify-coverage.mjs --update         # raise the ratchet
 *   node scripts/coverage/verify-coverage.mjs --update --force # accept a drop (reviewed)
 *   node scripts/coverage/verify-coverage.mjs --update --prune # drop floors for deleted files
 *   node scripts/coverage/verify-coverage.mjs --json
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { isAbsolute, join, resolve } from 'node:path'
import {
  checkCoverage,
  loadConfig,
  measure,
  parseArgs,
  parseSummary,
  percent,
  raiseFloors,
} from './coverage-lib.mjs'

const options = parseArgs(process.argv.slice(2), {
  defaults: { root: process.cwd(), config: 'coverage.config.json', update: false, force: false, prune: false, json: false },
  flags: {
    root: 'string',
    config: 'string',
    update: 'boolean',
    force: 'boolean',
    prune: 'boolean',
    json: 'boolean',
  },
  names: {
    root: 'root',
    config: 'config',
    update: 'update',
    force: 'force',
    prune: 'prune',
    json: 'json',
  },
})

/** Resolve a config-relative path from the project root. */
function at(root, path) {
  return isAbsolute(path) ? path : join(root, path)
}

/** Print a failure in the shape the other gates use. */
function printFailure(scope, metric, floor, measured) {
  console.error(`  ${scope} ${metric}: ${measured}% < ${floor}%`)
}

/** The command. */
function main() {
  const root = resolve(options.root)
  const config = loadConfig(root, options.config)
  if (config.groupBy !== 'package' && config.groupBy !== 'directory') {
    throw new Error(`coverage.config.json: groupBy must be "package" or "directory", not "${config.groupBy}"`)
  }

  const reportPath = at(root, config.report)
  const thresholdsPath = at(root, config.thresholds)

  if (!existsSync(reportPath)) {
    console.error(`✗ no coverage report at ${config.report}`)
    console.error('  run the instrumented suite first (for Vitest: `vitest run --coverage`).')
    return 1
  }

  const summaryFiles = parseSummary(root, readFileSync(reportPath, 'utf8'))
  const view = measure(root, config, summaryFiles)

  // A report copied from another checkout (or generated with a different
  // include) has absolute keys that do not resolve here. Updating the ratchet
  // from it would write an empty or partial floor, which looks like a green
  // gate and protects nothing. Refuse instead of guessing.
  if (options.update && view.files.length === 0) {
    console.error(`✗ the report at ${config.report} has no file matching the scope`)
    console.error('  run the instrumented suite in this checkout; a report copied from another path will not match.')
    return 1
  }
  if (options.update && view.missing.length > 0) {
    console.error(`✗ the report is missing ${view.missing.length} source file(s):`)
    for (const file of view.missing.slice(0, 10)) console.error(`  ${file}`)
    if (view.missing.length > 10) console.error(`  … and ${view.missing.length - 10} more`)
    console.error('  run the instrumented suite in this checkout before updating the ratchet.')
    return 1
  }

  if (options.update) {
    const current = existsSync(thresholdsPath)
      ? JSON.parse(readFileSync(thresholdsPath, 'utf8'))
      : { packages: {}, perFile: {}, diff: config.diff }
    const { next, changes } = raiseFloors(current, view, { force: options.force, prune: options.prune })
    next.diff = next.diff ?? config.diff
    // The provenance record belongs in the file, not only in the review. Keep
    // an existing comment (a human may have added the tool and totals), and
    // write the rule on first creation.
    if (next.$comment === undefined) {
      next.$comment =
        `Coverage ratchet, first measured ${new Date().toISOString().slice(0, 10)}. ` +
        'Floors may only rise: --update sets each to one outcome below the measurement ' +
        '(an exact percentage a measurement can equal); lowering one needs --update --force ' +
        'plus a reason in review. Re-baseline after a refactor with --update, not by editing a number.'
    }
    const output = {
      $comment: next.$comment,
      packages: next.packages,
      perFile: next.perFile,
      diff: next.diff,
    }
    writeFileSync(thresholdsPath, `${JSON.stringify(output, null, 2)}\n`)
    if (changes.length === 0) {
      console.log('✓ the ratchet already matches the measurement')
    } else {
      console.log(`✓ updated the ratchet (${changes.length} value${changes.length === 1 ? '' : 's'}):`)
      for (const change of changes) console.log(`  ${change}`)
    }
    return 0
  }

  if (!existsSync(thresholdsPath)) {
    console.error(`✗ no thresholds file at ${config.thresholds}`)
    console.error('  run this once with --update to commit a baseline.')
    return 1
  }

  const thresholds = JSON.parse(readFileSync(thresholdsPath, 'utf8'))
  const { failures, unlisted, unlistedFiles, stale } = checkCoverage(view, thresholds)
  const missing = view.missing

  if (failures.length === 0 && unlisted.length === 0 && unlistedFiles.length === 0 && stale.length === 0 && missing.length === 0) {
    if (options.json) {
      console.log(JSON.stringify({
        ok: true,
        groups: view.groups.length,
        files: view.files.length,
        total: view.total,
      }))
      return 0
    }
    console.log(
      `✓ coverage holds: ${view.groups.length} group${view.groups.length === 1 ? '' : 's'}, ` +
      `${view.files.length} files, ${percent(view.total.lines)}% lines, ${percent(view.total.branches)}% branches.`,
    )
    const below = view.groups.filter(
      (group) => percent(group.lines) < config.goals.lines || percent(group.branches) < config.goals.branches,
    )
    if (below.length > 0) {
      console.log(
        `  ${below.length} group${below.length === 1 ? '' : 's'} below the ` +
        `${config.goals.lines}/${config.goals.branches} goal — run coverage-gaps for the lines to test.`,
      )
    }
    return 0
  }

  console.error('✗ coverage failed:')
  for (const failure of failures) printFailure(failure.scope, failure.metric, failure.floor, failure.measured)
  for (const name of unlisted) console.error(`  ${name}: measured but has no floor — run with --update`)
  for (const file of unlistedFiles) console.error(`  ${file}: measured but has no per-file floor — run with --update`)
  for (const file of stale) console.error(`  ${file}: has a floor but is no longer measured — run with --update --prune`)
  for (const file of missing) {
    console.error(`  ${file}: not in the report — check coverage.config.json include/exclude, or the suite never loaded it`)
  }
  console.error('  a floor may only rise (--update); lowering one needs --update --force and a reason in review.')
  return 1
}

try {
  process.exitCode = main()
} catch (error) {
  console.error(`✗ ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
}

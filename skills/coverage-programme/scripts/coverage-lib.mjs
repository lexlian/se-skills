// SPDX-License-Identifier: MIT
/**
 * Coverage arithmetic shared by the three gates in this directory.
 *
 * The contract is deliberately narrow: a `coverage-summary.json` with one row
 * per file (`lines`/`branches`/`functions`/`statements`, each `{total, covered}`)
 * and an `lcov.info` with `DA`/`BRDA` records. Vitest, c8, nyc and Jest can all
 * emit that pair, which is why the gate is not tied to one runner.
 *
 * Everything here is dependency-free ESM so it runs on any supported Node
 * without a build step, in a repository that has no test tooling installed yet.
 */

import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { dirname, isAbsolute, join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

/** The four metrics a summary row carries. */
export const METRICS = ['lines', 'branches', 'functions', 'statements']

/** Defaults for a single-package TypeScript project. */
export const DEFAULTS = {
  sourceRoots: ['src'],
  include: ['**/*.ts', '**/*.tsx', '**/*.mts', '**/*.cts', '**/*.js', '**/*.jsx', '**/*.mjs', '**/*.cjs'],
  exclude: [
    '**/*.d.ts',
    '**/*.spec.*',
    '**/*.test.*',
    '**/__tests__/**',
    '**/__mocks__/**',
    '**/fixtures/**',
    '**/dist/**',
    '**/build/**',
    '**/coverage/**',
  ],
  report: 'coverage/coverage-summary.json',
  lcov: 'coverage/lcov.info',
  thresholds: 'coverage-thresholds.json',
  groupBy: 'package',
  goals: { lines: 90, branches: 85 },
  diff: { changed: { lines: 90, branches: 85 }, added: { lines: 80, branches: 80 } },
}

/**
 * Config keys the loader accepts, so a typo fails instead of being ignored.
 * `$`-prefixed keys are documentation (`$comment`, `$schema`), not settings.
 */
const CONFIG_KEYS = new Set([
  'sourceRoots',
  'include',
  'exclude',
  'report',
  'lcov',
  'thresholds',
  'groupBy',
  'goals',
  'diff',
])

/** Convert a platform path to the POSIX form the thresholds file uses. */
export function toPosix(path) {
  return path.split(sep).join('/')
}

/** The measured percentage, 0–100 with two decimals. Empty is complete. */
export function percent(counts) {
  if (counts === undefined || counts.total === 0) return 100
  return Math.round((counts.covered / counts.total) * 10000) / 100
}

/** Sum covered/total pairs. */
export function addCounts(left, right) {
  return { total: left.total + right.total, covered: left.covered + right.covered }
}

/** Sum every metric of many rows. */
export function sumMetrics(rows) {
  const total = {
    lines: { total: 0, covered: 0 },
    branches: { total: 0, covered: 0 },
    functions: { total: 0, covered: 0 },
    statements: { total: 0, covered: 0 },
  }
  for (const row of rows) {
    for (const metric of METRICS) total[metric] = addCounts(total[metric], row[metric])
  }
  return total
}

/**
 * The ratchet value for a measurement.
 *
 * Derived from the **counts**, not the percentage: one outcome of slack
 * (`covered - 1`) expressed as the exact percentage that count represents,
 * rounded down to two decimals. The result is therefore always achievable — a
 * measurement at `covered - 1` passes, one at `covered - 2` fails — which a
 * `floor(percent) - 1` cannot promise. On a file with 31 branch outcomes that
 * naive rule produced 92 while the only reachable values were 90.32 (28/31)
 * and 93.55 (29/31), so the gate flapped on one outcome with the code
 * unchanged.
 *
 * Percentages are kept rather than raw counts because they still resist
 * dilution: adding untested code raises `total`, so the same `covered` count
 * scores lower and fails.
 */
export function ratchetFloor(counts) {
  // Nothing to cover means nothing may be left uncovered: if the file later
  // grows an executable line, a 0 floor would let it in untested.
  if (counts.total === 0) return 100
  // One outcome of tolerance absorbs a measurement that flips with test order,
  // but on a tiny denominator that outcome can be the whole file (1/1), so it
  // only applies once it is a small fraction: 1/20 = 5% at the threshold.
  const tolerance = counts.total >= 20 ? 1 : 0
  const target = Math.max(0, counts.covered - tolerance)
  return Math.floor((target / counts.total) * 10000) / 100
}

/** Compile a glob with `**`, `*` and `?` into an anchored RegExp. */
export function globToRegExp(glob) {
  let source = '^'
  for (let index = 0; index < glob.length; index += 1) {
    const character = glob[index]
    if (character === '*') {
      if (glob[index + 1] === '*') {
        index += 1
        if (glob[index + 1] === '/') {
          index += 1
          source += '(?:.*/)?'
        } else {
          source += '.*'
        }
      } else {
        source += '[^/]*'
      }
      continue
    }
    if (character === '?') {
      source += '[^/]'
      continue
    }
    if ('\\^$.|+()[]{}'.includes(character)) source += `\\${character}`
    else source += character
  }
  return new RegExp(`${source}$`)
}

/** Does a POSIX path match any of the patterns? */
export function matchesAny(path, patterns) {
  return patterns.some((pattern) => globToRegExp(pattern).test(path))
}

/** The directory a source root can start walking from. */
function startDirectory(root, pattern) {
  const wildcard = pattern.search(/[*?]/)
  if (wildcard === -1) return join(root, pattern)
  const literal = pattern.slice(0, wildcard)
  const slash = literal.lastIndexOf('/')
  return slash === -1 ? root : join(root, literal.slice(0, slash))
}

/** Directories that are never source, even under a broad source root. */
const SKIP_DIRECTORIES = new Set(['node_modules', '.git', 'coverage', '.next', '.turbo', '.cache'])

/** Recursively collect files below a directory, as POSIX paths from `root`. */
function walk(root, directory, into) {
  let entries
  try {
    entries = readdirSync(directory, { withFileTypes: true })
  } catch {
    return
  }
  for (const entry of entries) {
    if (entry.isDirectory()) {
      if (SKIP_DIRECTORIES.has(entry.name)) continue
      walk(root, join(directory, entry.name), into)
      continue
    }
    if (!entry.isFile()) continue
    into.add(toPosix(relative(root, join(directory, entry.name))))
  }
}

/**
 * Every first-party source file the coverage include should measure.
 *
 * This walk is deliberately independent of the report: the gate's denominator
 * check needs a list of files that *should* appear, not the list that did.
 */
export function discoverSources(root, config) {
  const roots = config.sourceRoots ?? DEFAULTS.sourceRoots
  const include = (config.include ?? DEFAULTS.include).map(globToRegExp)
  const exclude = (config.exclude ?? DEFAULTS.exclude).map(globToRegExp)
  const rootMatchers = roots.map((pattern) => {
    const clean = pattern.replace(/\/+$/, '')
    return clean === '.' || clean === '' ? /^.*$/ : globToRegExp(`${clean}/**`)
  })

  const found = new Set()
  for (const pattern of roots) {
    walk(root, startDirectory(root, pattern), found)
  }

  return [...found]
    .filter((file) => rootMatchers.some((matcher) => matcher.test(file)))
    .filter((file) => include.some((matcher) => matcher.test(file)))
    .filter((file) => !exclude.some((matcher) => matcher.test(file)))
    .sort()
}

/** Normalise a summary or lcov path to a repo-relative POSIX path. */
export function normaliseFile(root, file) {
  let value = String(file).trim()
  if (value.startsWith('file://')) value = fileURLToPath(value)
  const absolute = isAbsolute(value) ? value : resolve(root, value)
  return toPosix(relative(root, absolute))
}

/**
 * The group a measured file belongs to: the nearest ancestor directory with a
 * `package.json` (a monorepo package), or its first path segment when
 * `groupBy` is `directory`. The root package is `.`.
 */
export function groupOf(root, file, groupBy = 'package', cache = new Map()) {
  if (groupBy === 'directory') {
    const parts = file.split('/')
    return parts.length > 1 ? parts[0] : '.'
  }
  let directory = dirname(join(root, file))
  const visited = []
  for (;;) {
    const known = cache.get(directory)
    if (known !== undefined) {
      for (const entry of visited) cache.set(entry, known)
      return known
    }
    visited.push(directory)
    if (existsSync(join(directory, 'package.json'))) {
      const name = toPosix(relative(root, directory)) || '.'
      for (const entry of visited) cache.set(entry, name)
      return name
    }
    const parent = dirname(directory)
    if (parent === directory || relative(root, parent).startsWith('..')) {
      for (const entry of visited) cache.set(entry, '.')
      return '.'
    }
    directory = parent
  }
}

/** Load `coverage.config.json`, merging it over the defaults. */
export function loadConfig(root, path = 'coverage.config.json') {
  const file = isAbsolute(path) ? path : join(root, path)
  if (!existsSync(file)) return { ...DEFAULTS }
  const parsed = JSON.parse(readFileSync(file, 'utf8'))
  for (const key of Object.keys(parsed)) {
    if (key.startsWith('$')) continue
    if (!CONFIG_KEYS.has(key)) throw new Error(`${path}: unknown key "${key}"`)
  }
  return {
    ...DEFAULTS,
    ...parsed,
    goals: { ...DEFAULTS.goals, ...(parsed.goals ?? {}) },
    diff: {
      changed: { ...DEFAULTS.diff.changed, ...(parsed.diff?.changed ?? {}) },
      added: { ...DEFAULTS.diff.added, ...(parsed.diff?.added ?? {}) },
    },
  }
}

/** One summary row, normalised. */
function rowOf(root, key, row) {
  return {
    file: normaliseFile(root, key),
    lines: row.lines ?? { total: 0, covered: 0 },
    branches: row.branches ?? { total: 0, covered: 0 },
    functions: row.functions ?? { total: 0, covered: 0 },
    statements: row.statements ?? { total: 0, covered: 0 },
  }
}

/** Parse `coverage-summary.json`; the `total` key is ignored and recomputed. */
export function parseSummary(root, text) {
  const raw = JSON.parse(text)
  const files = []
  for (const [key, row] of Object.entries(raw)) {
    if (key === 'total') continue
    files.push(rowOf(root, key, row))
  }
  return files
}

/**
 * Build the measured view: only files the scope says are ours, grouped, with
 * package aggregates. Report rows outside the scope are ignored on purpose —
 * a tool that measured `dist/` should not add it to the denominator.
 */
export function measure(root, config, summaryFiles) {
  const discovered = discoverSources(root, config)
  const allowed = new Set(discovered)
  const cache = new Map()
  const files = summaryFiles
    .filter((file) => allowed.has(file.file))
    .map((file) => ({ ...file, group: groupOf(root, file.file, config.groupBy, cache) }))

  const groups = new Map()
  for (const file of files) {
    const group = groups.get(file.group)
    if (group === undefined) groups.set(file.group, [file])
    else group.push(file)
  }

  const measuredGroups = [...groups.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([name, rows]) => ({ group: name, files: rows, ...sumMetrics(rows) }))

  const reported = new Set(files.map((file) => file.file))
  const missing = discovered.filter((file) => !reported.has(file))

  return {
    discovered,
    files,
    groups: measuredGroups,
    missing,
    total: sumMetrics(files),
  }
}

/** A shortfall: what the floor asked for and what was measured. */
export function compareRow(scope, row, floor, failures) {
  for (const metric of METRICS) {
    const minimum = floor?.[metric]
    if (minimum === undefined) continue
    const measured = percent(row[metric])
    if (measured < minimum) failures.push({ scope, metric, floor: minimum, measured })
  }
}

/**
 * The ratchet check. A measured group with no floor is a failure, not a pass:
 * a new package cannot buy itself a free 0% floor. The same applies to a file
 * inside a group that opts into per-file floors. A floor for something that is
 * no longer measured is also a failure: a threshold that describes nothing is
 * a claim nobody is checking, and it hides a rename until the next campaign.
 */
export function checkCoverage(view, thresholds) {
  const failures = []
  const unlisted = []
  const unlistedFiles = []
  const stale = []

  for (const group of view.groups) {
    const floor = thresholds.packages?.[group.group]
    if (floor === undefined) unlisted.push(group.group)
    else compareRow(group.group, group, floor, failures)

    const perFile = thresholds.perFile?.[group.group]
    if (perFile === undefined) continue
    for (const file of group.files) {
      const fileFloor = perFile[file.file]
      if (fileFloor === undefined) unlistedFiles.push(file.file)
      else compareRow(file.file, file, fileFloor, failures)
    }
  }

  const groups = new Set(view.groups.map((group) => group.group))
  for (const name of Object.keys(thresholds.packages ?? {})) {
    if (!groups.has(name)) stale.push(`${name} (whole group)`)
  }
  for (const [name, files] of Object.entries(thresholds.perFile ?? {})) {
    const measured = new Set(
      (view.groups.find((group) => group.group === name)?.files ?? []).map((file) => file.file),
    )
    for (const file of Object.keys(files)) {
      if (!measured.has(file)) stale.push(file)
    }
  }

  return { failures, unlisted, unlistedFiles, stale }
}

/**
 * Raise floors to what was measured. A floor only moves up unless `force` is
 * set; `prune` removes entries for files and groups that are no longer
 * measured (a deleted file, a renamed package), which is the only way to keep
 * the file from growing stale.
 */
export function raiseFloors(current, view, options = {}) {
  const { force = false, prune = false } = options
  const next = {
    ...current,
    packages: { ...(current.packages ?? {}) },
    perFile: { ...(current.perFile ?? {}) },
    diff: current.diff,
  }
  const changes = []

  for (const group of view.groups) {
    const floor = { ...(next.packages[group.group] ?? {}) }
    for (const metric of METRICS) {
      const value = ratchetFloor(group[metric])
      const previous = floor[metric]
      if (previous === undefined || value > previous || force) {
        if (previous !== value) changes.push(`${group.group} ${metric}: ${previous ?? '—'} → ${value}`)
        floor[metric] = value
      }
    }
    next.packages[group.group] = floor

    const perFile = next.perFile[group.group]
    if (perFile === undefined) continue
    const files = { ...perFile }
    for (const file of group.files) {
      const fileFloor = { ...(files[file.file] ?? {}) }
      for (const metric of METRICS) {
        const value = ratchetFloor(file[metric])
        const previous = fileFloor[metric]
        if (previous === undefined || value > previous || force) {
          if (previous !== value) changes.push(`${file.file} ${metric}: ${previous ?? '—'} → ${value}`)
          fileFloor[metric] = value
        }
      }
      files[file.file] = fileFloor
    }
    next.perFile[group.group] = files
  }

  if (prune) {
    const groups = new Set(view.groups.map((group) => group.group))
    for (const name of Object.keys(next.packages)) {
      if (!groups.has(name)) {
        delete next.packages[name]
        delete next.perFile[name]
        changes.push(`${name}: pruned (no longer measured)`)
      }
    }
    for (const [name, files] of Object.entries(next.perFile)) {
      const measured = new Set((view.groups.find((group) => group.group === name)?.files ?? []).map((file) => file.file))
      for (const file of Object.keys(files)) {
        if (!measured.has(file)) {
          delete files[file]
          changes.push(`${file}: pruned (no longer measured)`)
        }
      }
    }
  }

  return { next, changes }
}

/** One source file's hit data from `lcov.info`. */
export function parseLcov(root, text) {
  const files = new Map()
  let current

  for (const raw of text.split('\n')) {
    const line = raw.trim()
    if (line.startsWith('SF:')) {
      const file = normaliseFile(root, line.slice(3))
      current = { file, lines: new Map(), branches: new Map() }
      files.set(file, current)
      continue
    }
    if (current === undefined) continue
    if (line === 'end_of_record') {
      current = undefined
      continue
    }
    if (line.startsWith('DA:')) {
      const [number, count] = line.slice(3).split(',')
      const at = Number(number)
      if (Number.isFinite(at)) current.lines.set(at, Number(count ?? 0))
      continue
    }
    if (line.startsWith('BRDA:')) {
      // line,block,branch,taken — `taken` is `-` when the branch never ran.
      const [number, , , taken] = line.slice(5).split(',')
      const at = Number(number)
      if (!Number.isFinite(at)) continue
      const bucket = current.branches.get(at) ?? { covered: 0, total: 0 }
      bucket.total += 1
      if (taken !== undefined && taken !== '-' && Number(taken) > 0) bucket.covered += 1
      current.branches.set(at, bucket)
    }
  }

  return files
}

/** The added lines of one changed file. */
export function parseDiff(text) {
  const files = []
  let current
  // `--- /dev/null` precedes the `+++ b/…` of the same file, so the marker is
  // held until the file header arrives — applying it immediately would mark
  // the previous file as created.
  let pendingCreated = false

  for (const line of text.split('\n')) {
    if (line.startsWith('--- ')) {
      pendingCreated = line === '--- /dev/null'
      continue
    }
    if (line.startsWith('+++ b/')) {
      current = { file: line.slice(6), added: new Set(), created: pendingCreated }
      pendingCreated = false
      files.push(current)
      continue
    }
    if (line.startsWith('+++ /dev/null')) {
      current = undefined
      pendingCreated = false
      continue
    }
    if (current === undefined) continue

    const hunk = /^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@/.exec(line)
    if (hunk === null) continue
    const start = Number(hunk[1])
    const count = hunk[2] === undefined ? 1 : Number(hunk[2])
    for (let index = 0; index < count; index += 1) current.added.add(start + index)
  }

  return files.filter((file) => file.added.size > 0)
}

/**
 * Restrict a report to the added lines of a diff.
 *
 * Only *executable* added lines count. A report's `DA` records list statement
 * lines, so a comment, a blank line or a type alias must not be asked for a
 * test. The exception is a file absent from the report: that is a file the
 * suite never measured, so every added line is a gap.
 */
export function diffCoverage(diff, lcov, isMeasured) {
  const results = []
  for (const file of diff) {
    if (!isMeasured(file.file)) continue
    const record = lcov.get(file.file)
    const lines = { total: 0, covered: 0 }
    const branches = { total: 0, covered: 0 }
    const unmeasured = []

    if (record === undefined) {
      lines.total = file.added.size
      unmeasured.push(...file.added)
      results.push({ file: file.file, created: file.created, lines, branches, unmeasured })
      continue
    }

    for (const line of file.added) {
      const hits = record.lines.get(line)
      if (hits === undefined) continue
      lines.total += 1
      if (hits > 0) lines.covered += 1
      const branch = record.branches.get(line)
      if (branch !== undefined) {
        branches.total += branch.total
        branches.covered += branch.covered
      }
    }

    results.push({ file: file.file, created: file.created, lines, branches, unmeasured })
  }
  return results
}

/**
 * Gate the patch: a changed file must reach `changed`, a created file `added`.
 * A file with no added executable line is not gated — there is nothing to
 * test — but is still reported so the run is not silent.
 */
export function checkDiff(results, floors) {
  const failures = []
  for (const result of results) {
    if (result.lines.total === 0) continue
    const floor = result.created ? floors.added : floors.changed
    compareRow(result.file, {
      lines: result.lines,
      branches: result.branches,
      functions: { total: 0, covered: 0 },
      statements: { total: 0, covered: 0 },
    }, floor, failures)
  }
  return failures
}

/** Compress line numbers into ranges: `[3,4,5,9]` → `3-5, 9`. */
export function ranges(lines) {
  const sorted = [...new Set(lines)].sort((left, right) => left - right)
  const parts = []
  let start
  let previous
  for (const line of sorted) {
    if (start === undefined) {
      start = line
      previous = line
      continue
    }
    if (previous !== undefined && line === previous + 1) {
      previous = line
      continue
    }
    parts.push(start === previous ? `${start}` : `${start}-${previous}`)
    start = line
    previous = line
  }
  if (start !== undefined) parts.push(start === previous ? `${start}` : `${start}-${previous}`)
  return parts.join(', ')
}

/** Parse `--flag value`, `--flag=value` and boolean `--flag` pairs. */
export function parseArgs(argv, spec) {
  const parsed = { ...spec.defaults }
  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv[index]
    if (!argument.startsWith('--')) throw new Error(`unexpected argument "${argument}"`)
    const equals = argument.indexOf('=')
    const name = equals === -1 ? argument.slice(2) : argument.slice(2, equals)
    const definition = spec.flags[name]
    if (definition === undefined) throw new Error(`unknown argument "--${name}"`)
    if (definition === 'boolean') {
      parsed[spec.names[name]] = true
      continue
    }
    const value = equals === -1 ? argv[index + 1] : argument.slice(equals + 1)
    if (value === undefined) throw new Error(`--${name} needs a value`)
    if (equals === -1) index += 1
    parsed[spec.names[name]] = definition === 'number' ? Number(value) : value
  }
  return parsed
}

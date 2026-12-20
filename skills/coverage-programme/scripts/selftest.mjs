#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/**
 * Self-test for the coverage arithmetic. Run after editing coverage-lib.mjs:
 *
 *   node scripts/coverage/selftest.mjs
 *
 * It pins the rules that are easy to "simplify" back into a bug: the
 * count-derived floor, the small-denominator tolerance, the empty file, and
 * the diff parser's treatment of created files and non-executable lines.
 */

import assert from 'node:assert/strict'
import {
  diffCoverage,
  globToRegExp,
  parseDiff,
  percent,
  ranges,
  ratchetFloor,
} from './coverage-lib.mjs'

// A row with nothing to measure is complete, not empty.
assert.equal(percent({ total: 0, covered: 0 }), 100)
assert.equal(percent({ total: 4, covered: 1 }), 25)

// One outcome of slack, expressed as an achievable percentage.
assert.equal(ratchetFloor({ total: 31, covered: 29 }), 90.32)
assert.equal(ratchetFloor({ total: 20, covered: 20 }), 95)
assert.equal(ratchetFloor({ total: 19, covered: 19 }), 100)
assert.equal(ratchetFloor({ total: 1, covered: 1 }), 100)
assert.equal(ratchetFloor({ total: 0, covered: 0 }), 100)

// The point of the count-derived floor: one outcome passes, two fail.
const floor = ratchetFloor({ total: 31, covered: 29 })
assert.ok(percent({ total: 31, covered: 28 }) >= floor)
assert.ok(percent({ total: 31, covered: 27 }) < floor)

// Globs.
assert.ok(globToRegExp('**/*.ts').test('a/b.ts'))
assert.ok(!globToRegExp('**/*.ts').test('a/b.js'))
assert.ok(globToRegExp('src/**').test('src/a/b.ts'))
assert.ok(!globToRegExp('src/**').test('lib/a.ts'))

// Ranges.
assert.equal(ranges([9, 3, 4, 5]), '3-5, 9')
assert.equal(ranges([1]), '1')

// A created file's added lines, and a modified file's new side.
const diff = parseDiff([
  'diff --git a/src/new.ts b/src/new.ts',
  '--- /dev/null',
  '+++ b/src/new.ts',
  '@@ -0,0 +1,3 @@',
  'diff --git a/src/old.ts b/src/old.ts',
  '--- a/src/old.ts',
  '+++ b/src/old.ts',
  '@@ -10,2 +10,3 @@',
].join('\n'))
assert.equal(diff.length, 2)
assert.equal(diff[0].file, 'src/new.ts')
assert.equal(diff[0].created, true)
assert.deepEqual([...diff[0].added], [1, 2, 3])
assert.equal(diff[1].created, false)
assert.deepEqual([...diff[1].added], [10, 11, 12])

// Only executable added lines count; a file absent from the report is a gap.
const lcov = new Map([[
  'src/old.ts',
  {
    file: 'src/old.ts',
    lines: new Map([[10, 1], [12, 0]]),
    branches: new Map([[10, { covered: 2, total: 2 }], [12, { covered: 0, total: 2 }]]),
  },
]])
const results = diffCoverage(diff, lcov, (file) => file.endsWith('.ts'))
const old = results.find((result) => result.file === 'src/old.ts')
assert.deepEqual(old.lines, { total: 2, covered: 1 })
assert.deepEqual(old.branches, { total: 4, covered: 2 })
const created = results.find((result) => result.file === 'src/new.ts')
assert.equal(created.unmeasured.length, 3)
assert.equal(created.lines.total, 3)
assert.equal(created.lines.covered, 0)

console.log('✓ coverage-lib self-test passed')

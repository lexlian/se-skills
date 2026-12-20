# TypeScript / JavaScript playbook

The programme is language-neutral; this file is the adapter for a TS/JS repo.
Read §1 to choose a tool, §2–§3 for Vitest (the default), and §4–§7 only for
the runner you actually use.

## 1. Choosing the tool

| Tool | Coverage engine | Emits summary + lcov | Best for | Watch out for |
|---|---|---|---|---|
| **Vitest** | V8 or Istanbul | Yes (`json-summary`, `lcov`) | Vite/ESM/TS projects; the default here | `coverage.include` must list files, or only imported files are measured |
| **Jest** | Istanbul | Yes (`json-summary`, `lcov`) | Existing CJS/ts-jest codebases | Slower; `collectCoverageFrom` is the denominator |
| **c8** | V8 (Node) | Yes (`json-summary`, `lcov`) | `node:test`, plain ESM, no bundler | `--all` is required to include unimported files |
| **Bun test** | Bun/JSC | lcov only (no json-summary as of 1.4) | Fast local runs | The ratchet scripts need a summary; keep the gated run on Node/Vitest |
| **nyc** | Istanbul | Yes | Legacy Jest/Mocha | Largely superseded by c8/Vitest |
| **Codecov / Coveralls** | hosted | — | Cross-repo dashboards, PR comments | Uploads source; a network dependency in the gate; not a substitute for a local ratchet |
| **StrykerJS** | mutation | — | "Are the assertions meaningful?" | Slow; run nightly or on a critical module, not every PR |
| **Qodo Cover** | LLM-generated tests | — | Test suggestion | AGPL; check the licence boundary before adopting |

Decision rule:

- Vite or ESM + TS → **Vitest**, V8 provider.
- Plain Node + `node:test` → **c8**.
- Existing Jest suite → **Jest**, Istanbul, and do not migrate just for coverage.
- Bun runtime → **Bun test** locally, but run the gate on Vitest/Node until Bun
  emits a summary the gate can read.
- Any of the above → **StrykerJS** only after line/branch coverage is stable.

Do not add Codecov/Coveralls to make the gate work. They render a number; they
do not enforce a ratchet, and a gate that needs the network is a gate that
fails on a plane.

## 2. Vitest: the config that measures the right files

```ts
// vitest.config.ts
import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    coverage: {
      provider: 'v8',                       // or 'istanbul' (see §2.1)
      include: ['src/**/*.{ts,tsx}'],       // the denominator, including unimported files
      exclude: [
        'src/**/*.d.ts',
        'src/**/*.spec.ts',
        'src/**/*.test.ts',
        'src/**/__tests__/**',
        'src/**/__mocks__/**',
        'src/**/fixtures/**',
        'src/**/generated/**',
      ],
      reporter: ['text-summary', 'json-summary', 'lcov'],
      reportsDirectory: 'coverage',
      reportOnFailure: true,                // a red suite still tells you which path it reached
    },
  },
})
```

The two lines that decide whether the number is honest:

- **`include`** is the denominator. In Vitest 3+, files matching `include` are
  measured even when no test imports them. Without it (or with an older
  `all: false`), a repo with 120 source files and 40 imported ones reports a
  beautiful percentage over 40 files.
- **`exclude`** is the scope decision from `process.md` §1. Every entry needs a
  reason; "it lowered the number" is not one.

Keep the floors **out** of this file. `coverage.thresholds` is an absolute
number a developer can lower in the same commit that drops the coverage.
Vitest's `thresholds.autoUpdate` is convenient, but it rewrites the config, so
the review diff shows a number change rather than a coverage change. Use
`coverage-thresholds.json` + `verify-coverage.mjs` instead; the floors are
reviewed as data and `--update` can only raise them.

### 2.1 V8 vs Istanbul

Start with **V8**. It uses the runtime's native coverage and remaps through
source maps, so it is fast and has little effect on the test run.

Switch to **Istanbul** when the branch numbers look impossible:

- Decorators (legacy `experimentalDecorators`) emit `__decorate` helpers whose
  branches you cannot reach from application code.
- Heavy transpilation (down-levelled `async`, class fields, private methods)
  produces helper branches that V8's block coverage maps imprecisely.
- You need branch counts that line up with the source expression a developer
  sees, and V8 reports a different total than you expect.

Compare both on one package before switching. The number will move; that is
the point. Record which provider the baseline used in the thresholds
`$comment`, because a provider change is a re-baseline event.

### 2.2 Monorepos

Two workable shapes:

1. **One root config, projects.** Vitest's `test.projects` runs each package
   with its own environment, and coverage is merged into one report.
   `coverage.include` stays at the root (`packages/*/src/**/*.ts`). This is the
   simplest gate: one report, one ratchet, grouped by nearest `package.json`.
2. **Per-package runs, merged.** Each package emits lcov, CI merges with
   `lcov-result-merger` or `istanbul-merge`. More moving parts; use it only
   when packages genuinely need different runners.

`coverage.include` is resolved from the config file's directory, not from each
project. A per-package `include: ['src/**']` inside a root config is a common
way to measure nothing.

### 2.3 Path aliases

If `tsconfig.json` has `paths`, mirror it in `resolve.alias` (or use
`vite-tsconfig-paths`). Otherwise the report keys on the alias path and the
thresholds file will not match the source file:

```
coverage key: @app/billing/src/charge.ts
thresholds:   packages/billing/src/charge.ts     ← never matches
```

The gate will report the file as "not in the report" or "no floor" — a loud
failure, which is the point, but the fix is the alias.

### 2.4 Source maps

Vitest transforms TS on the fly, so coverage usually maps back to `src/`
without a build. If you test built output (`lib/`, `dist/`), emit source maps
with `sourcesContent`:

```jsonc
// tsconfig.json
{ "compilerOptions": { "sourceMap": true, "inlineSources": true } }
```

A report that points at `lib/*.js` while the thresholds key on `src/*.ts` is a
mapping failure, not a coverage failure. Check one `SF:` record in `lcov.info`
before debugging percentages.

## 3. The traps that make a TS number wrong

| Trap | What you see | Fix |
|---|---|---|
| Only imported files measured | 95% over 40 of 120 files | `coverage.include` (Vitest 3+) / `all: true` (c8/nyc) |
| Type-only module at 0% | A file with `export type` drags the average | Exclude `*.d.ts`; `total: 0` is 100% in the ratchet |
| Pure barrel at 0% or 100% | `index.ts` re-exports dominate the file count | Exclude pure re-export barrels after checking them |
| Aliased imports | "not in the report" or duplicate keys | Mirror `tsconfig.paths` in `resolve.alias` |
| Decorators | Branch totals larger than the source suggests | Istanbul provider, or exclude generated helpers |
| `const enum` | The enum file disappears or shows 100% | It is inlined; do not gate it |
| JSX conditionals | Branch count includes compiled `createElement` paths | Istanbul, or accept and document the inflation |
| Dynamic `import()` | A lazily loaded module missing from the report | Ensure a test triggers it; the denominator check catches the rest |
| Sharded runs | Each shard reports a fraction | Merge reports before gating; never gate a shard |
| Worker/child processes | Coverage from the child is missing | `NODE_V8_COVERAGE` + c8, or Istanbul's merge |
| `skipFull: true` | Fully covered files vanish from the report | Do not use it for the gated run; it breaks the denominator check |
| `.gitignore` has `coverage/` | `scripts/coverage/` is silently untracked | Anchor it as `/coverage/`; check `git ls-files scripts/coverage` |

## 4. c8 and `node:test`

```jsonc
// package.json
{
  "scripts": {
    "coverage": "c8 --reporter=text --reporter=json-summary --reporter=lcov --all --src=src node --test"
  }
}
```

- `--all` includes files no test imported. Without it c8 measures only the
  loaded modules.
- `--src=src` sets the root the report keys are relative to; keep it aligned
  with `coverage.config.json`'s `sourceRoots`.
- c8's `check-coverage` thresholds are absolute. Use `verify-coverage.mjs` for
  the ratchet and c8 only to produce the report.
- For TS, run through `tsx` or `ts-node` and keep source maps on; c8 remaps
  from them.
- Node's built-in `--experimental-test-coverage` can emit lcov in recent
  versions, but the reporter surface changes between majors. c8 is the stable
  path for the summary.

## 5. Jest

```js
// jest.config.js
module.exports = {
  collectCoverage: true,
  collectCoverageFrom: ['src/**/*.{ts,tsx}', '!src/**/*.d.ts', '!src/**/index.ts'],
  coverageReporters: ['text', 'json-summary', 'lcov'],
  coverageDirectory: 'coverage',
  coverageThreshold: {
    global: { lines: 90, branches: 85, functions: 90, statements: 90 },
  },
}
```

- `collectCoverageFrom` is the denominator. Jest measures only imported files
  unless this is set.
- `coverageThreshold` is absolute and lives in the config; keep it as a local
  guard if you like, but the committed ratchet is the CI gate.
- `coveragePathIgnorePatterns` is the exclusion list; prefer
  `collectCoverageFrom` negations, which are easier to read.
- `ts-jest` with `isolatedModules` is faster but loses type information; it
  does not change coverage mapping.

## 6. Bun

```toml
# bunfig.toml
[test]
coverage = true
coverageThreshold = 0.9
coverageSkipTestFiles = true
coverageReporter = ["text", "lcov"]
coveragePathIgnorePatterns = ["**/*.d.ts", "**/dist/**", "**/generated/**"]
```

Bun is excellent for the fast local loop. For the gate:

- Bun emits text and lcov reporters; it does not emit the
  `coverage-summary.json` shape these scripts read (check the reporter list for
  your Bun version). Either keep the gated run on Vitest/Node, or write a small
  lcov → summary adapter and test it.
- `coverageThreshold` is a single global number; it cannot express per-group
  floors or a ratchet.
- Verify the branch total against Vitest on the same package before trusting a
  Bun baseline. Different engines count branches differently; a baseline is
  only comparable within one engine.

## 7. Mutation testing, when coverage is not enough

Coverage answers "was this code executed?". Mutation testing answers "would a
test notice if this code were wrong?". They are complementary:

```bash
pnpm add -D @stryker-mutator/core @stryker-mutator/vitest-runner
npx stryker run
```

```jsonc
// stryker.conf.json
{
  "testRunner": "vitest",
  "mutate": ["src/**/*.ts", "!src/**/*.spec.ts", "!src/**/*.d.ts"],
  "thresholds": { "high": 80, "low": 60, "break": 50 },
  "concurrency": 4,
  "reporters": ["html", "clear-text", "progress"]
}
```

- Start with the critical module, not the whole repo. A full run is hours.
- Run it nightly or on a label, not on every PR.
- A low mutation score with high coverage means the tests execute but do not
  assert. That is a test-quality problem, not a coverage problem — do not
  respond by adding more line coverage.

## 8. Keeping the run fast

- Prefer the V8 provider; Istanbul instruments every file.
- Run coverage on CI and on demand, not in the watch loop.
- `skipFull` is tempting locally but breaks the denominator check; use it only
  for an interactive report, never for the gated run.
- Exclude fixtures, stories, generated code and vendored trees before tuning
  concurrency.
- If the suite is sharded, merge reports first; gating a shard measures the
  shard, not the change.

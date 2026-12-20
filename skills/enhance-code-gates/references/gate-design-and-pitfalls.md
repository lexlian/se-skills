# Gate design and the pitfalls

## The two manifest schemas

**Literal manifest** — `config/gates/<name>.json` → `{ "entries": [LiteralEntry] }`:

| Field | Meaning |
|---|---|
| `id` | unique key used in error messages |
| `pattern` | literal text or regex source |
| `mode` | `literal` (default) or `regex` |
| `scope[]` | repo-relative globs to scan |
| `allow[]` | files where the fingerprint is legitimate |
| `owner` | canonical home; must appear in `allow`, or `null` for a pure ban |
| `reason` | citation of the issue/principle — mandatory |
| `enabled` | `false` parks an entry without deleting it |
| `strict` | `false` demotes hits to warnings |

**Owner manifest** — `{ "entries": [OwnerEntry] }`:

| Field | Meaning |
|---|---|
| `symbol` | unique canonical identifier |
| `owner` | the single declaring file |
| `declarationKind` | `function \| const \| class \| type \| interface \| enum` |
| `adapters[]` | `{ path, reason }` for every sanctioned importer or re-exporter |

Both are hand-maintained. The manifest is the policy; the gate is the mechanism.

## The pure-helper contract

```ts
export interface SourceFile { readonly path: string; readonly content: string }
export function checkLiterals(manifest, files): { problems: string[]; warnings: string[] }
export function checkOwners(manifest, files): string[]
```

- The check takes **the manifest plus an array of sources** and derives everything from its arguments. No filesystem reads inside the checker — that is what makes injected-drift tests possible.
- Before writing a new checker, look for an existing pure checker that can take a second manifest. One rule with two manifests beats two near-identical scripts; a thin driver that re-exports the shared checker plus an identity assertion in its spec makes a future fork fail loudly.
- `sourceFiles()` is the only impure part. It walks the repo, skips `node_modules|lib|vendor|.git|dist|coverage|data|tests` as appropriate, and explicitly excludes the gate's own `.ts` and `.spec.ts`.
- `main()` reads the manifest, calls the pure function, prints `✓`/`✗`, sets `process.exitCode = 1` on problems, and is guarded:

```ts
if (process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1]) main()
```

- Reuse an existing comment stripper before writing one. Prefer importing a shared `stripComments()` helper; it removes `/*…*/` and `//…` but preserves `//` inside URLs with `/(^|[^:])\/\//`. In a repo with no shared helper, the gate owning a small stripper is fine — keep it dependency-free and prove the `https://` case in the spec.

## The eight pitfalls

1. **Globstar ordering.** Replace `**/` with a placeholder *before* collapsing `*` into `[^/]*`, then restore the placeholder to `(?:.*/)?`. If you replace `*` first, `**` becomes `[^/]*[^/]*`, which cannot span directories. Add a spec asserting `src/**/*.ts` matches both `src/a.ts` and `src/deep/a.ts`, and does not match `lib/a.ts`.

2. **Digit-bounded literals.** Bare `9080` also matches `19080` and `90801`. Use `(?<!\d)9080(?!\d)` when a numeric fingerprint could be a substring of a larger number.

3. **Comment stripping is mandatory.** Otherwise prose and JSDoc trigger the gate. Include a proof case where the literal/declaration appears only in a comment and must be ignored. Preserve `https://`.

4. **Declaration detection needs a distinct regex per kind.** A raw symbol-name search counts calls and imports. Anchor on declaration keywords with modifiers (`export`, `default`, `async`, `abstract`, `declare`, `const enum`) and a generator `function*`, with `\b` guards. Prove `const` and `type` in the spec.

5. **Allowlist completeness and staleness are failures.** Reject duplicate ids/symbols/adapters; require `owner ∈ allow`; require every allow/owner/adapter path to exist in the scanned set; require a non-empty reason per adapter. A stale allowlist entry is a bug in the policy.

6. **Self-exclusion.** Proof specs and the gate script itself contain the fingerprints many times. Exclude them by path, not by clever regex.

7. **A symbol index is a seed/audit aid, never a runtime input.** CI must be deterministic in a fresh checkout, and "is this adapter legitimate" is a design decision. Enumerate declarations and callers with Codegraph/ts-morph/LanguageService once, then hand-record the result in JSON with rationales.

8. **Green today.** Seed only entries that pass on HEAD. A noisy entry is parked in JSON (`enabled: false`) or omitted with a documented reason — never fixed by weakening the checker. Symbols with sanctioned same-name declarations (e.g. a subclass sharing a name) and facts with too many importers should be excluded from a first manifest.

9. **Scope holes are silent bypasses.** A literal gate scoped to `packages/*/src/**` stays green while a new `scripts/foo.ts` reintroduces the fingerprint. Narrow scopes make a first gate cheap, but record the unscanned roots in the report and re-run the detector repo-wide periodically (or as a non-blocking audit). When new code lands outside the scope, decide explicitly: widen the scope, or add an `allow` entry with a rationale if the consumer is sanctioned. Do not assume green means absent.

## Gate-proof spec checklist

Use in-memory `entry()` / `file()` factories. Assert on substrings of the error message, not just boolean pass/fail. Cover:

- happy path (owner + one adapter, or literal only in `allow`);
- injected second declaration / misplaced declaration / missing declaration;
- const/type declaration kinds;
- unlisted importer, `import type`, re-export;
- literal in a non-allowed file, comment-only occurrence;
- regex mode, disabled entry, warn-only entry;
- duplicate id/symbol/adapter, stale path, missing reason/scope, bad regex, unknown kind.

A gate nobody has seen fail may be a no-op. Prove it fails.

Go one step further when practical: give the gate a `--prove` mode that injects drift into **each enabled manifest entry** against the real source set and asserts a non-zero result. The in-memory spec proves the checker; `--prove` proves the *shipped policy* is live. This mode can expose false-negative bugs in a proof helper that the unit spec alone missed.

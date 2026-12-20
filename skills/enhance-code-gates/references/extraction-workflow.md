# Extraction workflow — from issue store to shipped gate

This is the end-to-end sequence distilled from reviews that shipped a small number of static gates from a large closed-issue corpus. Adapt commands to the target repo; keep the *order* and the decision points.

## Phase A — define the corpus and extract

State the scope explicitly in the report: number of closed issues, date window, docs read, commits inspected. Then:

```bash
# Beads, GitHub CLI, or a JSON export; writes all.json / bugs.json /
# decisions.json / refactors.json / counts.txt into a scratch dir.
scripts/extract_issues.sh "$TMPDIR/project-review" bd
scripts/extract_issues.sh "$TMPDIR/project-review" gh
scripts/extract_issues.sh "$TMPDIR/project-review" /path/to/issues.json

git log --oneline -80
git show --stat <representative-fix-sha>
```

Use the **resolution/close text** as the primary signal. It usually names the root cause and the fix far more reliably than titles.

If you reuse a pre-filtered scratch JSON instead of a fresh extract, keep the `issue_type` field on every item; otherwise the normalizer will infer types from titles and the buckets silently degrade.

Bucket by type: bugs, decisions (ADRs), consolidation-shaped findings. A title regex such as `one |refactor|consolidat|canonical|delete|shared|single` finds refactor findings; decisions often start with `D-`.

## Phase B — inventory existing enforcement, before proposing

Read, in this order:

1. the linter config (`.oxlintrc.json`, `eslint.config.*`, `biome.json`, …);
2. the aggregate check chain in `package.json` / `Makefile` / `justfile` / CI workflow;
3. all existing `verify-*` scripts and `*-spec` files that scan source or compare generated artifacts;
4. the project's testing/gate philosophy doc if one exists.

Record a table: `gate → invariant → mechanism → covers which bug classes`. The opening line of the report's inventory section should be: *"Do not build a new rule for something in this table — extend it instead."*

A common outcome of this phase is a linter config with **no domain rules** alongside a pile of one-off taxonomy/source-scan specs and a small aggregate gate chain. That shapes the recommendation: generalize the pattern rather than add another spec.

## Phase C — fan out, then synthesize

For a large corpus, run parallel analyses with one deliverable each:

- **Bug root causes** — assign one primary category per bug; give a count, 2–4 representative issue IDs, and a generalizable lesson per category.
- **Decisions / durable invariants** — extract `must / never / always` rules with IDs and principle IDs.
- **Existing gates** — the inventory from Phase B, plus structural gaps.

Require real file paths and symbols. Verify a sample against the code with a symbol index (Codegraph, ts-morph, LanguageService, or `rg` + read). Remember: the index shows the *post-fix* state, which is useful — the canonical helpers the fixes introduced are exactly the "correct pattern" a gate should point at.

Write the report under the repo's docs folder with five parts: lessons, existing enforcement, ranked candidates, not-lintable boundary, shipped state.

## Phase D — score, pick, and split

Score with F × E × S (see `scoring-and-tiering.md`). Pick a small number — a review often produces a dozen or so candidates and ships only a handful. Selection bias:

- deterministic on a fresh checkout, no runtime dependency on an index;
- near-zero false positives on HEAD today;
- generalizes an existing pattern rather than inventing a new mechanism;
- small enough to land and validate quickly.

Track each selected gate as its own task/issue. If agents work in parallel, give **one owner** the shared aggregate config (package.json / CI) so there is no merge fight; land a single commit after all lanes are green.

## Phase E — seed the manifest

Use a symbol index to enumerate declarations and callers, then **hand-record** results in JSON with a rationale per entry.

Green-today rule: seed only entries that pass on HEAD. Noisy ones are parked with `enabled: false` or omitted with a note — never fixed by weakening the gate. Exclude symbols with sanctioned same-name declarations, and facts with too many importers for a first manifest, noting each omission in the report.

## Phase F — implement, prove, wire

Five artifacts per gate: manifest JSON, pure gate script, injected-source proof spec, aggregate-check wiring, docs update. See `gate-design-and-pitfalls.md`.

## Phase G — validate the whole project

Run build, full test suite, linter, aggregate check. Confirm the new gate is green on HEAD and that its proof spec fails on injected drift. If a gate is red for an unrelated pre-existing reason, report it and do not commit over it.

## Phase H — commit per repo policy

Conventional type(scope) message, explicit staging, issue IDs in the body, one logical change, no push. Gates that share the aggregate config often land as one commit.

## Phase I — adoption trial on a closed-issue batch

A gate review is only operational after it has been exercised on a real,
bounded corpus. Run the trial before claiming the workflow is adopted:

1. Pick a dated batch (e.g. the last 20–50 closed bugs/findings), write the
   scope line (count, window, docs/commits inspected), and extract to a
   scratch directory outside the repo:

   ```bash
   scripts/extract_issues.sh "$TMPDIR/<project>-trial" bd
   # or: gh, /path/to/issues.json
   ```

2. Run Phases B–D: inventory existing gates first, group root causes with
   issue IDs, score candidates F × E × S and tier them. Keep the trial
   read-only unless the prompt/owner asks for implementation.
3. Write the dated trial record: corpus/window, issue-ID evidence,
   existing-gate inventory, ranked candidates, shipped-vs-candidate outcome,
   and reasons no gate was shipped where that is the honest outcome.
4. Confirm the skill is advertised and invoke it explicitly (skill tool) for
   the trial; record the invocation if available. If it is missing from the
   active list or hidden, fix discovery/allowlist before running a larger
   pilot. A trial that never loads the skill is a discoverability defect, not
   evidence against the method.
5. Update the skill's own `evals/evals.json`, `evals/rubric.md` and
   `evals/fixtures/` when the workflow or templates change, refresh
   `evals/fixture-baseline.sha256`, and re-run the harness check
   (`python3 tools/se_harness.py check`).

### Generalization notes

| Project-specific thing | Portable equivalent |
|---|---|
| `bd` issue CLI | `gh issue list --state closed --json …`, Jira/Linear export, CSV/JSONL |
| `verify:all` chain | `just all`, `make check`, `npm run verify`, the CI workflow — wire the gate there |
| `bun run` launcher / Node type stripping | the project's runner; don't assume a runtime migration is needed |
| Codegraph at seed time | any symbol index; never a runtime dependency |
| Repo principles / AGENTS.md | CONTRIBUTING.md, architecture docs; cite a principle or ticket in every `reason` |
| Monorepo globs and skip lists | derive from `tsconfig.json` / workspace layout; exclude the gate's own files |

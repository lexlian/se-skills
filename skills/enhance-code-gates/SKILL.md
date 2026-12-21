---
name: enhance-code-gates
description: Mine a development project's closed issues, decisions, docs and git history for recurring root causes, then enhance its code gates — lint rules, data-driven static checks, and other semantic verification mechanisms — so the same class of bug cannot recur. Use whenever someone asks to "enhance our code gates", "learn from our closed issues", "what do our bugs keep teaching us", "find recurring root causes", "turn this lesson into a lint rule", "add a static gate for an invariant", "stop this class of bug from recurring", "what can we gate from our closed bugs", "run a gate-mining adoption trial", or wants a TypeScript/JavaScript codebase to enforce a convention mechanically. Targets TypeScript projects first but generalizes to any repo with an issue tracker and an aggregate check command.
license: MIT
metadata:
  version: "1.2.1"
---

English | [简体中文](SKILL.zh-CN.md)

# Enhance code gates from closed issues

A closed issue is a claim, not a fact. This skill turns the *evidence* in closed issues — root-cause write-ups, fix commits, design decisions, refactor findings — into a short list of generalizable lessons, then into a small number of **code gates**: lint rules, data-driven static checks, and — where static checking cannot prove the property — the right semantic verification mechanism instead.

The governing maxim: **one rule with a manifest, not N bespoke specs.** Most teams already have a pile of one-off "source-scan" tests that each guard one invariant. Consolidate the pattern instead of adding to the pile.

## When to use

- A review/retro of closed bugs, incidents, refactor findings or ADRs is requested.
- Someone asks which recurring problems could be caught earlier by tooling.
- An invariant keeps being broken and the team wants it enforced, not just documented.
- A lint/gate proposal needs to be concrete, low-noise and tunable.

Do **not** use this to design a runtime behaviour change, debug one failing test, or write an ordinary unit test. Those have different workflows.

## The workflow

Before starting, check whether a review like this already exists in the repo's docs. If it does, treat it as prior art: verify its claims against the current tree and focus on the delta (what was deferred, what drifted since, what should be extended) rather than re-deriving the whole report.

Work in seven steps. Keep a task record in the project's issue tracker if it has one; otherwise track progress explicitly in the conversation.

**Fast path:** if the user has already named the invariant ("make a gate for X"), steps 1, 3 and 4 are optional. Still do step 2 (check what the repo already enforces), then go straight to step 5. Say explicitly in your report which steps you skipped and why.

### 1. Scope and extract

Define the corpus before reading anything: how many closed issues, which window, which docs, which commits. Then extract machine-readable buckets.

```bash
# Beads, GitHub CLI, or a JSON export — see scripts/extract_issues.sh
<skill>/scripts/extract_issues.sh <tmp-dir> bd      # or: gh, /path/to/issues.json
# Empty scratch dirs live outside the repo, e.g. $TMPDIR/<project>-review/.
```

Produce at least three buckets: `bugs`, `decisions`, `refactor/finding` items. The **close reason / resolution text is the highest-signal field** — it usually names the root cause and the fix. Add `git log --oneline -80` and a few `git show --stat <sha>` calls for blast radius.

Read `references/extraction-workflow.md` for the full command set and the fan-out pattern.

### 2. Inventory what the repo already enforces — before proposing anything

Read the linter config, the aggregate check chain (`npm run check`, `verify:all`, `just all`, `make check`, CI workflow), and the existing source-scan/contract specs. Write down **what invariant each existing gate enforces and by what mechanism**.

This is the step that prevents duplicate gates. If a check already exists, extend it; do not build a parallel mechanism. A typical inventory finds a linter with few or no domain rules plus a layer of ad-hoc source-scan specs — which is why the eventual gates should generalize those patterns instead of adding another one.

### 3. Synthesize lessons with evidence

Fan out parallel analyses when the corpus is large (one agent per bucket: bug root causes; decisions/durable invariants; existing-gate inventory). Require every claim to cite an issue ID and a real file path or symbol. Write a Markdown report under the repo's docs folder (or the requested output dir) with:

1. recurring root causes, grouped, with evidence and a generalizable lesson each;
2. the existing-gate inventory ("do not duplicate" table);
3. ranked gate candidates;
4. an explicit **not lint-able** list;
5. a "shipped / not shipped" state section (update it after implementation).

Use `references/root-cause-taxonomy.md` as a checklist, not a straitjacket.

### 4. Score and tier candidates

Score each candidate `F × E × S`:

- **F** — how many closed bugs/findings this rule would have caught;
- **E** — ease of deterministic static detection (5 = trivial text/AST check, 1 = needs whole-program reasoning);
- **S** — severity of the bug class (auth/data loss = 5, polish = 1).

Then tier them:

- **Tier 1** — deterministic, near-zero false positives, a canonical target already exists. Ship first.
- **Tier 2** — needs a hand-maintained manifest or light dataflow.
- **Tier 3** — deeper dataflow; better as a periodic Codegraph/LanguageService audit than a blocking gate.

Use `<skill>/scripts/score_candidates.py` to rank a TSV of candidates. See `references/scoring-and-tiering.md`.

### 5. Implement the gate shape

For each selected candidate, produce five artifacts:

1. **`config/gates/<name>.json`** — policy as data (fingerprints or canonical owners with rationales). A `reason` should cite an issue ID when one exists; if there is no issue store, cite the canonical file/constant and the principle the rule protects.
2. **`scripts/verify-<name>.ts`** — an exported *pure* `check...()` that takes the manifest plus `SourceFile[]`, exported helpers, an impure `sourceFiles()` walker, and a `main()` guarded so importing the module never runs it.
3. **`scripts/verify-<name>.spec.ts`** — gate-proof tests using in-memory sources: happy path, injected drift, manifest validation, comment immunity, disabled/warn modes.
4. **Aggregate-CI wiring** — one script entry plus one entry in the aggregate chain. A gate not in CI is a no-op.
5. **Docs** — update the analysis report's "shipped" section and the project's testing/gates doc.

Adapt the files in `templates/`. Read `references/gate-design-and-pitfalls.md` before writing code — it contains the hard-won details (globstar ordering, comment stripping, declaration kinds, allowlist completeness, self-exclusion, and why a symbol index must never be a runtime dependency).

### 6. Validate the whole project, not just the touched package

Run the project's build, full test suite, linter, and aggregate gate. The gate's own proof spec must pass, and the new gate must be **green on the current tree** — a gate that starts red gets parked in the manifest (`enabled: false`), not weakened in code.

Checklist:

- [ ] New gate green on HEAD; `--break`-style proof spec fails on injected drift.
- [ ] Manifest paths all exist; every owner/adapter carries a rationale.
- [ ] Aggregate check chain includes the new script (and CI runs that chain).
- [ ] Build + full test + full gate all green.
- [ ] Docs report updated with shipped state and explicit exclusions.

If the target repo cannot be modified or has no installed dependencies, validate what you can (pure checker with in-memory and read-only real sources, exit codes in a scratch repo) and state precisely what was **not** run rather than implying full validation.

### 7. Commit according to the repo's policy

Follow the target repository's instructions. Defaults when absent: one logical change per commit, stage explicitly, conventional `type(scope): summary`, reference the issue IDs the work closes, **never push**. If the tree has unrelated in-progress work or a pre-existing red gate, report it and leave the commit to the user. If several agents worked in parallel, give exactly one owner the shared config/CI files and land a single commit after all lanes are green.

## Choosing a gate type

| Situation | Use |
|---|---|
| A literal/fingerprint reappears outside its one home, or a module class must never contain a pattern | **Literal manifest** — `pattern`, `scope[]`, `allow[]`, `owner` (or `null` for a pure ban), `reason`, `enabled`/`strict` knobs |
| One fact has several hand-rolled copies; adapters are deliberate and must be named | **Owner manifest** — `symbol`, `owner`, `declarationKind`, `adapters[{path, reason}]` |
| A hand-maintained list mirrors a canonical export (phases, metric names, screens, CLI help) | Extend an existing generate-and-compare gate; make the list generated |
| Concurrency, atomicity, data provenance, timing/ordering, browser behaviour, product-scope decisions | **Not a lint rule** — choose a semantic verification mechanism below |

When the property is not statically provable, do not stop at "write a test". Pick the **cheapest mechanism that can actually fail**:

| Property | Mechanism |
|---|---|
| A new type/field can be omitted at a call site | Type-level enforcement — widen the type so omission fails compilation |
| Two implementations must agree byte-for-byte or set-for-set | Conformance/parity spec with a shared corpus |
| Ordering or backpressure | Handshake test that deadlocks if the wrong implementation is used, never a timing tolerance |
| "This state transition is atomic / survives a restart" | Integration or crash-consistency test; startup probe for fail-closed config |
| "This number came from the provider, not our estimate" | Integration test seeded with a real upstream record |
| Browser erasure, focus, visibility, lazy-chunk failure | Headless browser test |
| A hand-maintained mirror of an export | Generate-and-compare gate, not a handwritten checklist |

Read `references/semantic-verification.md` before choosing one; it explains the failure modes each mechanism actually detects and the trap of asserting a property the test cannot disprove.

Never make a rule flag *multiple references* to a canonical symbol. Flag **multiple declarations** and **undeclared adapters** — otherwise sanctioned thin mirrors get flagged and the gate gets disabled within a week.

## Resources

- `references/extraction-workflow.md` — the full extract → inventory → synthesize → implement → validate → commit sequence, with commands and fan-out rules.
- `references/root-cause-taxonomy.md` — ten recurring root-cause categories with static-gate fit.
- `references/scoring-and-tiering.md` — F/E/S rubric, tiering, promotion and deferral rules.
- `references/gate-design-and-pitfalls.md` — manifest schemas, pure-helper contract, and the implementation pitfalls.
- `references/not-lintable-boundary.md` — what stays behavioural, and the gate-philosophy checklist.
- `references/semantic-verification.md` — choosing a non-lint mechanism that can actually fail: types, conformance, handshakes, integration, headless, generated artifacts.
- `templates/` — copy-and-adapt manifest, gate, proof-spec skeletons, and a semantic-gate plan for non-lint mechanisms.
- `scripts/` — `extract_issues.sh` (issue-store → analysis buckets) and `score_candidates.py` (rank candidates).
- `evals/` — skill-local fixture-backed evals: `evals/evals.json`, `evals/rubric.md`, `evals/fixtures/` (a closed-issue export, a small sample project exhibiting recurring defects, and an existing gate), and `evals/fixture-baseline.sha256`. Validate with `python3 tools/se_harness.py check`.

## Adoption trial and discoverability

Before claiming the workflow is operational — or when asked to run a trial —
work one small, dated batch of closed issues end to end and record it:

1. **Pick the batch** (for example the most recent 20–50 closed bugs/findings
   in an explicit date window; from a tracker such as Beads or GitHub, or a
   JSON export). Extract into `$TMPDIR/<project>-trial`, never inside the
   repo; keep `issue_type` on reused scratch JSON.
2. **Run steps 1–4** (extract buckets, inventory existing gates, synthesize
   lessons, score/tier candidates). Only implement a gate if the owner asked
   or the trial's acceptance includes a Tier-1 ship; otherwise stop at ranked
   candidates.
3. **Record the trial** in a dated note (repo docs or the requested output
   dir): corpus size/window, issue-ID evidence, existing-gate inventory,
   ranked candidates, what was shipped vs left as candidate, and why. If no
   new gate is justified because existing gates already cover it or the
   property is not static, say that — do not ship a low-value gate to make
   the trial look productive.
4. **Confirm discoverability and explicit use.** Check that the skill is
   advertised in the active harness (not hidden/allowlisted out), load it
   explicitly with the skill tool for the trial, and record the invocation if
   the harness tracks it. If it was found but not used, fix the description
   triggers or repo pointer first; do not blame adoption before checking the
   advertised list and trying a smoke invocation.
5. **Keep evals/templates durable.** Prompts, rubric and copyable templates
   live with the skill under `evals/` (`evals/evals.json`, `evals/rubric.md`,
   `evals/fixtures/`). Update `evals/evals.json`, the rubric and
   `evals/fixture-baseline.sha256` when the workflow or fixtures change, and
   re-run `python3 tools/se_harness.py check`.

## Tone and restraint

Report evidence, not vibes: cite issue IDs and file paths. Prefer extending an existing gate over introducing a new mechanism. Prefer a small green manifest that grows deliberately over a large red one. When the repo's conventions or policies are unclear, ask rather than assume.

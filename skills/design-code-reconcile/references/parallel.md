# Phases 5–6 — Parallel delivery and verification

## Why contracts go first

Parallel agents cannot negotiate a shared type. If two of them extend the
same canonical interface, one diff wins and the other silently loses a field.
So the first sitting is yours and yours alone:

- canonical types and discriminated unions;
- the shared format and its version;
- exported interfaces the packages implement;
- the shared constant/scope key every producer and consumer reads.

Commit or at least finish those before fanning out. Agents then implement
against a fixed shape.

## The ownership map

Write this before spawning anything. Every file has exactly one owner.

```markdown
| Area | Owner | Files it may edit | Must not touch |
|---|---|---|---|
| contracts | me | src/report/filters.mjs, src/types.mjs | — |
| storage | agent A | src/profile/{store,api}.mjs, tests/profile/* | src/server.mjs, src/report |
| rendering | agent B | src/report/{render,rows}.mjs, tests/report/* | src/server.mjs, src/profile |
| composition | me | src/server.mjs | — |
| docs | me | docs/design/* | code |
```

The composition root is one owner. It is where every half-wired feature is
either finished or exposed as a deliberate gap.

## Subagent brief template

```text
Repo: <repo root>
Task: <one work item id + outcome>
Read first: <3–6 files that define the contract>
You own: <exact file list>
Do NOT touch: <other packages, composition root, docs>
Deliverable: <exported API + behaviour>
Report: files changed, exported symbols, tests, unfinished items,
        and exactly what the composition root must pass.
Validate with: <the narrow test command>
Do not run the full build (concurrent edits), do not commit.
```

Launch independent packages in parallel, in the background. Keep the number
to what the machine and the reviewer can absorb — two to four is usually
right. More agents means more merge surface and more untraced edits, not
more throughput.

## While they run

- Keep working on non-overlapping work: the composition root, docs, or the
  integration test.
- Do not run a concurrent `build` or full `test`; agents rewrite files under
  it. Run the gates once after the last agent reports.
- Do not duplicate an agent's files "just in case". That guarantees a
  conflict.

## When an agent fails or stalls

A usage limit, timeout, or empty report is not a green result.

1. Inspect `git status` and the diff. Keep what is correct.
2. Check its declared deliverable against the files: did it implement the
   API, or only the type?
3. Finish the remaining pieces yourself, then run the narrow tests.
4. Never mark the work item closed because an agent said it was done.

## Integration checklist

The composition root must:

- construct the producer with the config it actually parsed;
- pass it to the consumer the request path uses;
- update on the same lifecycle (snapshot swap, reload, revocation);
- expose a deliberate `501`/diagnostic/startup failure for anything not yet
  wired — never a fake success.

Then walk the request once in your head: admit → validate → authorize →
compute → render → persist → respond. At each hop, ask whether the new field
is populated, read, and recorded.

## Verification order

```bash
pnpm run build          # or the repo's type/build gate
pnpm test               # full suite, not just touched packages
pnpm run verify:all     # boundary/licence/docs/catalog/headers/SBOM gates
```

Add integration coverage in the repo's slow/real suite when the path needs
a server, model, network service, or a real database. For a seam with no
server, compose the real shipped components and assert the behaviour end to
end — a mocked decision tests the mock.

A new regression test should be checked against the pre-fix behaviour. If you
cannot easily run the old code, at minimum assert the *specific* new
observable (reason code, recorded field, refusal path), not just `allowed`.

# Docs-change checklist: claims, surfaces, links and generated files

Use this for a docs-only change (profile `--mode docs`) or whenever a code
change moves a contract, CLI flag, config key, schema, event, screen or other
documented surface. The goal is the smallest set of **claim checks** that can
fail — not a prose style review.

## 1. Classify what the document claims

Read the diff and list each falsifiable claim:

| Claim kind | Example | Proof it has not drifted |
|---|---|---|
| Shipped state | "the checkpoint publisher landed; the route is live" | shipped-state/claim manifest or an anchor from the claimed doc sentence to the wired code symbol/call site (not just a library export) |
| Roadmap/open work | "still open: …" | the opposite stale-anchor check: the sentence must not list shipped work as open |
| Surface inventory | a command, flag, route, config key, env var, screen or field is listed | doc-surface check comparing shipped help/manifest/schema/OpenAPI against the docs |
| Counted baseline | "7,206 cases across 604 specs" | a dated measurement command run on this tree; undated or stale counts are a finding |
| Link/path | a relative markdown link or image, script path | link/path checker over changed files; no broken relative targets or anchors |
| Code sample | shell block, JSON/YAML snippet, import example | run/compile the snippet or point at the existing executable doc test |
| Generated surface | API reference, table of contents, CLI help, schema-derived page | regenerate with the owning generator and diff; never hand-edit a generated file |
| Taxonomy/ownership | a page is listed in the right index; owner link stays in one home | the repository's doc tree/navigation gate or owning index |

Name the claim kinds the change touches in the verification record; a change
that moves only a link may not need a shipped-state check, while a sentence
moving a feature from "planned" to "shipped" does.

## 2. Map each claim to the repository's real command

Read `AGENTS.md`/`CONTRIBUTING.md`, package scripts, `Makefile`/`just`, docs
tooling and the verification profile, then put the actual commands in
`.change-verification.json` (see [repo-profile.md](repo-profile.md)). Map a
missing surface to a reported gap, never to a fictional command.

For example, in a repository with scripted doc gates the profile and run look
like:

```json
{
  "schema_version": 1,
  "project": "example",
  "checks": [
    {"id": "docs", "command": "npm run verify:docs", "kind": "docs", "cost": "targeted",
     "when": {"paths": ["docs/**", "README.md", "AGENTS.md"]}},
    {"id": "doc-surfaces", "command": "npm run verify:doc-surfaces", "kind": "docs", "cost": "package",
     "when": {"paths": ["docs/**", "README.md"], "flags": ["contract", "surface"]}},
    {"id": "shipped-state", "command": "npm run verify:shipped-state", "kind": "docs", "cost": "package",
     "when": {"paths": ["docs/**", "README.md"], "flags": ["shipped-state", "contract"]}}
  ]
}
```

Use the repository's own doc gates where it defines them: a link/surface check
over the changed docs, a comparison of CLI help or generated surfaces against
their doc rows, or a shipped-state claim manifest. Run the smallest subset that
matches the claims moved; add the aggregate gate only when the change crosses a
shared seam, contract or repository rule. If a change moves a generated artefact
(catalog, SQL, SDK surface, mock-up contract), run its owning
`gen:* --check` or regenerate-then-check command.

## 3. Prove before claiming

1. State the claim and the command that would contradict it.
2. Run the selected doc check(s) before/after when feasible; at minimum run
   them on the changed tree and paste exit codes and key output.
3. For a moved claim, verify both directions: the new claim is anchored and
   the old claim/sentence no longer exists (stale anchors).
4. If a doc check fails because a claim is now false, fix the doc or ship the
   missing code; do not weaken the anchor or skip the gate.
5. If no check covers a claim (for example an external link or a manual UI
   screenshot), record it as a proof gap / `not verified`, not as verified.

## 4. Record the verdict

```markdown
Verification: verified
Change: Document shipped-state and CLI surface for the report export command
Proof: doc-check — added/updated anchor sentences; stale "still open" sentence removed
Checks:
- [docs] `npm run verify:docs` -> pass: exit 0
- [doc-surfaces] `npm run verify:doc-surfaces` -> pass: exit 0
- [shipped-state] `npm run verify:shipped-state` -> pass: 8 claims / 12 anchors / 4 stale anchors
Residual risk: none
```

If a doc gate cannot run (missing tool, generated artefact unavailable),
`Verification: not verified`, list the blocked check under `Not verified`, name
the residual risk (which claim stays unproven) and give the next command.

## 5. Do not

- Do not add a parallel doc test when a repository gate already owns the claim.
- Do not hand-edit generated pages or manifests; update the source and run the
  generator.
- Do not treat a green `verify:docs` as proving shipped-state or surface claims;
  each gate covers only the claims it names.
- Do not use this checklist to launch a repo-wide documentation campaign;
  campaign-level doc work is planned separately.

# Report template

Use this shape exactly. It came out of reports that stayed useful months later:
the verdict table lets a reader decide in ten seconds, and the "what held up"
section is what stops a later fix round from regressing verified behaviour.

```markdown
# <Product> black-box <surface> findings — <YYYY-MM-DD>

<One paragraph: what was driven, through which surfaces, against which
documents, under which isolation. State plainly what you were allowed to read.>

## 1. Method

- **Isolation.** Workspace path, own config/data dir, ephemeral ports, upstream
  substitute. Say what was never touched (the project's real data directory,
  live keys, production).
- **Documents.** Every document used, as a list. These are the definition of
  correct behaviour for this report.
- **Surfaces.** API endpoints / CLI verbs / web UI screens in scope.
- **Not in scope.** Everything deliberately excluded, and why.
- **Read discipline.** "Product source was not read" or the honest alternative,
  plus the one-line summary of `qa/read-log.md` (doc rows, config rows, code
  rows, and whether any code row precedes the freeze).

## 2. Verdict at a glance

| Area | Result | Notes |
|---|---|---|
| Admission / auth | ✅ matches the contract | 401/403 matrix clean |
| Entitlements | ⚠️ partial | cross-tenant case returns 200 |
| Lifecycle | ❌ broken | SIGHUP terminates the process |

Use ✅ / ⚠️ / ❌ and keep the note to one clause. A reader should be able to stop
here and still know whether to ship.

## 3. Functional results

### 3.x <area>
What was exercised, what the docs promise, what happened. Tables for matrices;
prose for journeys.

## 4. Findings

Each finding:

### F<n> — <one-line symptom> (<High|Medium|Low>)

- **Documented:** quote or paraphrase with a section reference.
- **Observed:** the actual behaviour, with the exact response/exit code.
- **Repro:** one command. `python3 scripts/qa_matrix.py qa/cases.json --only <id>`
- **Evidence:** `qa/results/<id>.jsonl`, screenshot path, log line.
- **Class:** doc-mismatch | destructive-default | lifecycle | validation |
  accounting | ui-truthfulness
- **Work item:** `<tracker work-item/ticket id>` — or `Ticket: <id>` for a
  report-local ID when the repository has no tracker (must say it is unfiled);
  required either way
- **Status:** open | fixed in `<hash>` | wontfix (reason)

Order by severity, then by blast radius. A High must be something that destroys
state, credentials, money, or a documented safety property.

## 5. Performance and limits

Only if in scope. State the harness, the sample size, and the numbers with their
variance. Label harness-only measurements as such — a client-side RSS number is
not the server's.

## 6. What held up

Bullet list of behaviours verified as correct. This is required: it is the
regression baseline for the fix round, and it is the evidence that the pass was
not a hunt for defects.

## 7. Limitations

- What could not be exercised (real upstream, third-party latency, load shape).
- What was assumed.
- Any deviation from the read discipline.

## 8. Remediation status

| Finding | Work item / Ticket | Shipped in | What the fix does | Re-checked |
|---|---|---|---|---|
| F1 | `PROJ-123` | `abc1234` | reject the malformed value at write time | bare UUID exits 2, key set still serves |
| F2 | `Ticket: QA-002` (unfiled) | — | open — not yet fixed | — |

Every finding row must carry the same `Work item:` or `Ticket:` ID recorded
under §4 — a tracker work-item ID, or a report-local `Ticket:` ID when the
repository has no tracker. A placeholder, blanket "various" ID, or missing ID is
incomplete. Close the work item/ticket only after the black-box re-check passes.
The re-check column must be a black-box observation, not "tests pass".
```

## Writing notes

- Findings are immutable once written. If a later observation changes the story,
  add a note under the finding; do not rewrite it.
- A finding without a work-item/ticket ID is not frozen — assign it before
  calling the pass complete.
- The report skeleton (when planning before execution) must include the
  remediation table with its Work item/Ticket column so closure is built in.
- Never cite a line number in product source as evidence — that is white-box
  evidence and it breaks the report's premise.
- Keep the method section honest about what was read. A mislabelled pass is
  worse than a grey-box pass.

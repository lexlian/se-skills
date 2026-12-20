# Session retro adapter contract

The analyzer is harness-neutral. It consumes one normalized JSON shape and
ships two adapters:

| Adapter | Input | When to use |
|---|---|---|
| `opencode` | OpenCode v2 SQLite store (read-only) | First adapter; `--db`, `--project-id`, exclusions |
| `export` | `schema_version: 1` JSON | Any other agent harness, sanitized samples, fixtures, cross-harness comparison |

Run with `--adapter export --input export.json` (or just `--input`).

## Normalized export schema (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "source": {
    "adapter": "my-harness",
    "store": "/path/or/export-name",
    "project_id": "optional-project",
    "generated_at": "2026-12-19T00:00:00Z"
  },
  "scope": {
    "exclude_sessions": ["session-being-retrospected"],
    "exclude_titles": [],
    "excluded_sessions_count": 1
  },
  "sessions": [
    {
      "id": "sess_root",
      "parent_id": null,
      "title": "Human-readable root title",
      "created_ms": 1796115600000,
      "updated_ms": 1796119200000
    }
  ],
  "messages": [
    {
      "id": "msg_1",
      "session_id": "sess_root",
      "created_ms": 1796115610000,
      "completed_ms": 1796115630000,
      "tools": [
        {
          "name": "shell",
          "status": "completed",
          "ran_ms": 1796115611000,
          "completed_ms": 1796115614000,
          "command": "git status --short"
        }
      ]
    }
  ],
  "user_messages": [
    {"id": "msg_u1", "session_id": "sess_root", "created_ms": 1796115605000}
  ],
  "compactions": [
    {"id": "cmp_1", "session_id": "sess_root", "created_ms": 1796115700000}
  ],
  "adapter_notes": {"optional": "source-specific caveat"}
}
```

Rules and intent:

- **`sessions`** are already scoped to the project and window. Include
  descendants (subagents) with `parent_id` pointing at their parent. A row
  whose parent is absent is treated as a root.
- **`messages`** contain **completed assistant turns only**. Model time is
  `completed_ms - created_ms` over these rows. Omit incomplete/active assistant
  turns; do not substitute session span, idle time or busy time.
- **`tools`** is the deduplicated list of tool calls issued in that assistant
  turn. If the harness stores a call in two places, the adapter must union
  them per message before emitting (for example `max(inline, part)` in
  OpenCode). Do not emit one entry per storage location.
- Tool fields the analyzer reads:
  - `name` (required; lower-case comparisons handle shell-like tools);
  - `status`, `error` — an error is truthy `error` or `status` in
    `error|failed|failure|aborted`;
  - `ran_ms` and `completed_ms` — both required to count tool duration;
  - `command` — used only for shell repetition; truncate very long commands
    (the analyzer groups normalized commands at 200 characters);
  - `skill` — for `name: "skill"`, the invoked skill id/name (`input.id`,
    `input.name` or `input.skill`). If omitted the analyzer falls back to
    `unknown`, so populate it explicitly.
  - `input` is also accepted: the normalizer extracts
    `input.command`, `input.id|name|skill`, and `input.questions` length.
- **`user_messages`** (alias `turns`) are optional; count only. **`compactions`**
  are optional events with `session_id` (and usually `created_ms`).
- **`scope`** records exclusions for the report. Exclusions themselves must
  be applied before or during export: excluding a root should also remove its
  descendants.
- Keep timestamps as epoch milliseconds. Keep raw prompts, secrets and full
  tool outputs out of the export unless needed: the analyzer only needs the
  fields above.

Malformed rows fail clearly. Incomplete messages in an export are ignored and
reported under `adapter_notes.incomplete_messages_ignored` rather than counted.

## OpenCode adapter semantics

The built-in `opencode` adapter reads `~/.local/share/opencode/opencode.db`
read-only and handles the store traps so callers never re-derive SQL:

- **Tables:** only `session_v2`, `session_message`, `session_part`. The v1
  `session` / `message` / `part` trio is retired.
- **Filter:** `session_v2.project_id = <id>`. Never filter by `directory`:
  worktree sessions have directories outside the repository.
- **Skill selection:**
  `python3 scripts/session_retro.py --list-projects --db ...` prints project ids
  with root/session counts. Require `--project-id`; the adapter refuses to
  guess. Use `--project-id` from the project config or a known snapshot.
- **Exclude the live session:**
  `--exclude-session "${OPENCODE_SESSION_ID:-}"`. Excluding a session also
  excludes its descendants. Check the report's `scope.excluded_sessions_count`
  and `adapter_notes.incomplete_messages_ignored`.
- **Completed steps:** assistant rows in `session_message` with both
  `data.time.created` and `data.time.completed`. Model time is their difference.
- **Dual tool storage:** a tool call normally appears as a `session_part` row
  and inline in `session_message.data.content[]`. The adapter takes the larger
  list per message, never the sum. Inline-only calls still count (for example
  skill calls), which is why counting parts alone undercounts.
- **Tool timing:** from `session_part.data.time.ran -> completed`; inline copies
  carry no timing. Missing timing is not zero execution time.
- **Compactions:** `session_message` rows with `type = 'compaction'`; user
  messages with `type = 'user'`.
- **Ignored fields:** `session_v2.time_busy`, `time_idle`, `time_suspended`
  overflow columns and session span are not agent effort.
- **Quoting:** SQLite uses single-quoted literals; avoid double-quoted strings.

## Adding another harness adapter

Either write an emitter (script/export job) that produces the normalized JSON
above, or add a reader function to `scripts/session_retro.py` that returns the
same shape. Keep the adapter responsible for:

1. **Scope:** project/worktree filter, date window, active-session exclusion
   (including descendants). Emit excluded counts for the report.
2. **Completeness:** completed assistant messages only; record how many
   incomplete messages were skipped.
3. **Unioning tool stores:** one entry per actual call per assistant message.
4. **Stable tool names:** preserve the harness's canonical names; map aliases
   only when needed for shell repetition.
5. **Signal fields:** timing for blocking tools (questions), command text for
   shell tools, skill id/name for skill calls, error flags, compaction events.

Add at least one fixture that exercises: project vs directory filtering,
active-session exclusion with a child, dual storage (`max` not sum), missing
`completed`, and a timed blocking tool. `scripts/selftest.py` is the model; run
it after any adapter change.

## Stage map

A stage map is optional context, not part of the adapter contract. Persist it
next to the snapshot so later comparisons use the same labels:

```json
{
  "by_id": {},
  "by_title": {"A known root title": "Refactoring"},
  "rules": [
    {"title_prefix": "Comp ", "stage": "Design-code reconciliation"},
    {"title_prefix": "PR - ", "title_contains": "UI", "stage": "Product/UI"}
  ],
  "default": "Uncategorized"
}
```

Matching priority is `by_id`, then exact `by_title`, then rules in order
(`title_equals`, `title_prefix`, `title_contains` are ANDed when combined),
then `default`. Unmapped root titles are listed in the snapshot/report so you
can update the map deliberately. Titles are coarse labels for triage, not
precise accounting; keep the map unchanged when comparing snapshots.

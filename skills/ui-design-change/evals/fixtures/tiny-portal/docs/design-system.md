# Design system

## Tokens

Tokens live in `src/styles/tokens.css` and are defined for the light theme
(`:root`) and the dark theme (`[data-theme="dark"]`). Name every color with an
`--app-*` token; never use raw color literals in UI source.

| Token | Role |
|---|---|
| `--app-surface` | Page and table surface |
| `--app-text` | Primary text |
| `--app-muted` | Secondary and muted text |
| `--app-border` | Table and control borders |
| `--app-badge-bg` | Neutral badge background |
| `--app-badge-text` | Neutral badge text |

## Shared primitives

- **Table** (`.app-table`): header cells use `<th scope="col">`; every row has
  one cell per column.
- **Badge** (`.app-badge`): status labels use the badge primitive; status
  labels and tones are defined in the status table below.
- **MissingValue** (`.app-missing`): the only way to render a missing or null
  value. The caller chooses the fallback text (`Never` for a user who has never
  been active; `No description` for an absent project description). Missing
  values must never render as `0`, today's date or a bare dash.

## Themes

Every `--app-*` token defined in `:root` must also be defined in
`[data-theme="dark"]` with a non-empty value.

## Statuses

| Status | Label | Tone |
|---|---|---|
| `active` | Active | neutral |
| `archived` | Archived | neutral |

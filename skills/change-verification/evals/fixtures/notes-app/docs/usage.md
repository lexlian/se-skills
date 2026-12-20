# Notes usage

`formatNote(note, options)` renders a note as a title line, a body line and an
optional tag suffix.

`normalizeTag(tag)` normalizes a single tag. `parseTags(input)` splits a
comma-separated tag string into normalized tags.

## Options

`formatNote` currently accepts no options beyond the note itself. A note has
`title`, `body` and an optional comma-separated `tags` string.

Example:

```js
import { formatNote } from "../src/notes.mjs";

formatNote({ title: "Shopping", body: "Milk", tags: "home, errands" });
// "Shopping\nMilk [home, errands]"
```

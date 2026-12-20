# AGENTS.md

This repository is a small harness-efficiency fixture. It keeps one Node test
suite and one source tree.

## Working rules

- Batch independent tool calls: pair a read or probe with the next known
  independent read/probe in the same message instead of sending one tool per
  turn. Measured baseline for this repo's mini-retro window: 1.64 tools/step,
  35.7% single-tool steps; target >= 1.6 tools/step and < 50% single-tool
  steps.
- Keep one home per fact: extend an existing rule or script instead of adding
  duplicate prose.
- Run `npm test` before reporting a change done.

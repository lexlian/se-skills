# Contributing

Thanks for improving **se-skills**. This repository is a portable harness, so
the portability rules are part of the contract.

## Ground rules

1. **One home per concern.** Do not add a new skill that duplicates an existing
   phase. A new skill needs a distinct trigger and artifact; routing belongs in
   `AGENTS.md`.
2. **Portable wording only.** No personal paths (`/Users/<name>`,
   `/home/<name>`, `~/.agents/...`), machine names, proxy addresses, private
   project names, private ticket IDs, or credentials. Skills must not depend on
   a single tracker: say "work item/ticket in the repository's tracker" and
   show beads/`bd`, GitHub Issues or Jira only as adapter examples.
3. **Skill contract.** Every skill directory has:
   - `SKILL.md` with YAML frontmatter: `name` (matches directory),
     `description` (discovery-oriented), `license: MIT`,
     `metadata.version` (`MAJOR.MINOR.PATCH`);
   - references/scripts/templates as needed, all self-contained and
     dependency-free where practical;
   - `evals/evals.json`, `evals/rubric.md`, `evals/fixtures/` and
     `evals/fixture-baseline.sha256`.
4. **Every eval resolves to checked-in fixtures.** An eval with an empty
   `files` list, a home-directory workspace, or a dead path is rejected by
   `validate`. Rebuild or remove it instead.
5. **Deterministic tools own checks.** If a rule can be verified by a script,
   add the script and a selftest instead of another prose reminder.
6. **Snapshot boundary.** This repository is the published snapshot. Do not
   edit local tool or agent installations as part of a change here.

## Changing a skill

1. Edit the skill under `skills/<name>/` (or `extras/<name>/`) and bump
   `metadata.version` for a substantive change.
2. Update or rebuild fixtures and regenerate the baseline from the skill's
   `evals/` directory:

   ```bash
   cd skills/<name>/evals
   find fixtures -type f | sort | xargs shasum -a 256 > fixture-baseline.sha256
   ```

   (On systems without `shasum`, `sha256sum` produces the same format.)
3. Keep `evals/evals.json` expectations concrete and verifiable against the
   fixture.
4. Update `AGENTS.md` routing if a trigger or artifact changed, and add an
   entry to `CHANGELOG.md`.
5. Update the Simplified Chinese sidecar (`*.zh-CN.md`) in the same change;
   see [docs/translations.md](docs/translations.md) for scope, format and sync
   rules.

## Before opening a pull request

```bash
python3 tools/se_harness.py check
```

This runs static validation, portability and fixture-hash checks, skill
selftests, JavaScript syntax checks and the harness unit tests. All must pass
without network access.

## Commits and review

- Keep one logical change per commit; stage explicitly.
- Use a clear subject and say what evidence proves the change.
- Pull requests should state verification (`Verification: verified` or
  `Verification: not verified` with residual risk), not just a file list.
- Do not weaken a test, selftest, fixture baseline or floor to make a check
  green. Fix the cause or explain a deliberate change.

## Licence

By contributing you agree that your contribution is licensed under the MIT
License in [LICENSE](LICENSE).

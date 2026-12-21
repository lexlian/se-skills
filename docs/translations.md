# Translations

Visible reader documentation and skill instructions ship with **Simplified
Chinese (`zh-CN`)** sidecars. English files remain authoritative; translations
never create a second source of truth for behaviour, commands or metadata.

## Translated pairs

| English source | Chinese sidecar |
|---|---|
| `README.md` | `README.zh-CN.md` |
| `AGENTS.md` | `AGENTS.zh-CN.md` |
| `docs/lifecycle.md` | `docs/lifecycle.zh-CN.md` |
| `docs/adoption.md` | `docs/adoption.zh-CN.md` |
| `docs/playbooks/release.md` | `docs/playbooks/release.zh-CN.md` |
| `skills/<name>/SKILL.md` (8 core skills) | `skills/<name>/SKILL.zh-CN.md` |
| `extras/conda-to-uv/SKILL.md` | `extras/conda-to-uv/SKILL.zh-CN.md` |

Not translated here: `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`,
`docs/authoring.md`, `docs/provenance.md`, `references/*.md`, eval rubrics,
fixtures and tool code.

## Placement and navigation

- Sidecars live beside their English source so relative links to `references/`,
  `scripts/` and templates keep working.
- `SKILL.zh-CN.md` is installed by `se_harness.py init` together with
  `SKILL.md`; it is not a second skill and has **no YAML frontmatter**.
  Canonical metadata (`name`, `description`, `license`, `metadata.version`)
  lives only in `SKILL.md`.
- Every pair carries a language switcher near the top:
  - English file: `English | [简体中文](<source>.zh-CN.md)`
  - Chinese file: `[English](<source>.md) | 简体中文`
- The root `AGENTS.md` switcher is stripped when `init` generates a consumer
  repository's `AGENTS.md`; consumer installs do not ship `AGENTS.zh-CN.md`.
- All other relative links in a Chinese file must resolve from its own
  directory. Where a Chinese counterpart exists, link to it; leave untranslated
  docs at their English paths and mark them `（英文）` where useful.

## Translation rules

1. **Prose is Chinese; machine facts stay exact.** Translate headings, prose,
   tables, checklists and explanatory text naturally. Keep unchanged:
   commands, paths, filenames, URLs, JSON/schema keys, profile flags, skill and
   tool names, tracker names, and all verdict literals (`Verification:
   verified`, `Verification: not verified`, `Release: ready`, `Release: not
   ready`, `Status: ok`, …).
2. **Code fences are byte-identical.** Fence language tags and bodies must
   match the English source exactly, including comments inside code. Put
   explanations outside code fences.
3. **No duplicated metadata.** Do not copy YAML frontmatter into
   `SKILL.zh-CN.md`; the English `SKILL.md` owns it.
4. **One-way source of truth.** When English changes, update the Chinese
   sidecar in the same pull request. Never edit only the Chinese file for a
   behaviour or contract change.
5. **No private context.** Do not add host paths, machine configuration,
   proxy values, credentials or private project names in any translation.

### Glossary

Keep these renderings consistent unless context requires otherwise:

| English | Chinese |
|---|---|
| harness | harness（或“工程约束框架”，首次出现可括注） |
| skill | 技能（skill） |
| phase | 阶段 |
| profile | 配置档案（profile） |
| evidence | 证据 |
| verdict | 结论 |
| work item / ticket | 工作项 / 工单 |
| gate | 门禁 |
| eval | 评测（eval） |
| fixture | 测试夹具（fixture） |
| snapshot | 快照 |

## Deterministic checks

`python3 tools/se_harness.py validate` (and therefore `check`) enforces:

- every pair in `TRANSLATION_PAIRS` exists;
- both files link to each other with a resolvable relative link;
- all relative Markdown links in paired files resolve;
- fenced code blocks are balanced and have identical ordered `(info, body)`
  content between English and Chinese files;
- translated skill files remain under the portability scan and are installed
  and tracked by `init` / `doctor`.

When adding a translated pair, add it to `TRANSLATION_PAIRS` in
`tools/se_harness.py` and add mutation tests in `tests/test_harness.py`.

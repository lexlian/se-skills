# se-skills

[![CI](https://github.com/lexlian/se-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/lexlian/se-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

[English](README.md) | 简体中文

**se-skills** 是面向 AI 编码代理（coding agents）的便携式**软件工程执行框架（software-engineering harness）**：一套 `AGENTS.md` 路由规则、八个阶段技能、确定性检查、仓库本地配置档案、基于固定测试素材的评测，以及发布就绪规划器。

目标是以最少的人工干预，快速交付正确、可维护的软件。代理负责干活；证据决定何时算完成。

```text
AGENTS.md  →  routes a task to one phase skill  →  skill judgement + sequencing
profiles   →  the repository's real commands     →  deterministic tools + checks
evals      →  frozen prompts, fixtures, rubric    →  keeps skills honest in CI
```

## 为什么选择 se-skills？

- **按契约保持可移植。** Markdown 技能与零依赖脚本不绑定跟踪器，不携带个人路径或机器设置，并会自动校验自身的可移植性。
- **确定性的门禁。** 静态校验、测试素材哈希、可执行自测与单元测试均可离线运行；CI 从不调用模型。
- **以证据代替断言。** 变更以 `Verification: verified` 或 `Verification: not verified` 结束；发布以 `Release: ready` 或 `Release: not ready` 结束，并且仍需人工审批。
- **双语且便于代理阅读。** 英文源文件配有简体中文 sidecar，其语言链接与围栏代码块会校验一致性。

## 框架内容

| 领域 | 技能 / 资产 | 负责内容 |
|---|---|---|
| 设计 | [`design-code-reconcile`](skills/design-code-reconcile/SKILL.zh-CN.md) | 一页纸的编码前设计简报、设计 ⇄ 代码审计、记录在案的决策、跟踪器移交 |
| UI 设计 | [`ui-design-change`](skills/ui-design-change/SKILL.zh-CN.md) | 界面 → 实体/能力/端点映射、设计源与样式契约、结论记录 |
| 编码与修复 | [`change-verification`](skills/change-verification/SKILL.zh-CN.md) | 按变更选择证明方式、缺陷复现、检查、`Verification: verified / not verified` |
| 重构 | [`refactor-programme`](skills/refactor-programme/SKILL.zh-CN.md) | 落地现状审计、`file:line` 发现、负责人决策、以等价性为门的分批实施 |
| 独立 QA | [`blackbox-qa`](skills/blackbox-qa/SKILL.zh-CN.md) | 针对运行中的 API/CLI/UI 的文档驱动测试、冻结发现、单命令复现 |
| 覆盖率 | [`coverage-programme`](skills/coverage-programme/SKILL.zh-CN.md) | 如实基线、基于风险的目标与强制底线、棘轮机制、行为级补缺测试 |
| 代码门禁 | [`enhance-code-gates`](skills/enhance-code-gates/SKILL.zh-CN.md) | 挖掘已关闭问题中的反复根因，并落地经证明的静态或语义门禁 |
| 框架复盘 | [`session-efficiency-retro`](skills/session-efficiency-retro/SKILL.zh-CN.md) | 基于证据的会话成本复盘、排序后的框架改进、证伪指标 |
| 发布 | [发布手册（release playbook）](docs/playbooks/release.zh-CN.md) + [`tools/release_plan.py`](tools/release_plan.py) | 配置档案驱动的发布检查计划与 `Release: ready / not ready` 记录校验 |
| 额外（可选） | [`extras/conda-to-uv`](extras/conda-to-uv/SKILL.zh-CN.md) | 在删除旧环境前证成 conda → uv 迁移 |

这里刻意**没有通用的“写代码”技能**：编码循环由 `AGENTS.md` 负责，`design-code-reconcile` / `change-verification` 提供设计简报与证明纪律。测试按关注点拆分，不重复：按变更证明 → `change-verification`；独立 QA → `blackbox-qa`；项目级覆盖率 → `coverage-programme`；防止问题复发 → `enhance-code-gates`。

## 快速开始

要求：Python 3.10+；运行 JavaScript 自测/评测需要 Node 20+。

```bash
git clone https://github.com/lexlian/se-skills.git
cd se-skills

python3 tools/se_harness.py list       # list skills and extras
python3 tools/se_harness.py validate   # static contract, portability, eval & fixture checks
python3 tools/se_harness.py check      # validate + deterministic selftests + unit tests
```

## 在仓库中采用

```bash
python3 /path/to/se-skills/tools/se_harness.py init /path/to/your-project
# optional
python3 /path/to/se-skills/tools/se_harness.py init /path/to/your-project --with-extras
python3 /path/to/se-skills/tools/se_harness.py doctor /path/to/your-project
```

`init` 是安全且幂等的：

- 在 `AGENTS.md` 中创建或合并受管的 `<!-- se-harness:project:start -->` 块——块之外的内容绝不会被改动，标记不完整或损坏时会报告出来而不是猜测处理；
- 将核心技能安装到 `.agents/skills/<name>/`（测试素材/评测不会复制到使用方仓库）；
- 从 `tools/profiles/` 为缺失的 `.change-verification.json`、`.ui-design-change.json` 和 `.se-harness/release.json` 生成配置档案骨架；
- 在 `.se-harness.json` 中记录已安装文件的哈希；
- 绝不覆盖本地已修改的技能文件或非受管技能目录。重新运行 `init` 只更新已安装哈希未变化的文件，并报告所有被跳过的项。

布局、配置档案设置、更新与卸载说明见 [docs/adoption.zh-CN.md](docs/adoption.zh-CN.md)。

## 生命周期

[`docs/lifecycle.zh-CN.md`](docs/lifecycle.zh-CN.md) 将每个阶段——设计、编码、修复、测试、QA、重构、覆盖率、门禁、发布、框架复盘——映射到其路由、所需证据和退出结论。每个完成的变更都以明确的 `Verification: verified` 或 `Verification: not verified` 结束；发布就绪以 `Release: ready` 或 `Release: not ready` 结束，并且在打标签、推送、发布或部署之前仍需经过人工审批门。

## 发布规划

[`tools/release_plan.py`](tools/release_plan.py) 由配置档案驱动，且从不执行命令。它为八个必需类别（`version`、`scope`、`build`、`verify`、`security`、`docs`、`smoke`、`rollback`）选择检查项，并校验 `.release-check.json` 记录。任何缺口、失败、跳过或缺失证据都会阻止 `Release: ready`。

```bash
python3 tools/release_plan.py plan --root . --profile .se-harness/release.json
python3 tools/release_plan.py validate .release-check.json \
  --root . --profile .se-harness/release.json
```

完整操作手册见 [docs/playbooks/release.zh-CN.md](docs/playbooks/release.zh-CN.md)。

## 仓库布局

```text
AGENTS.md                  portable router + coding loop + project/local blocks
skills/<name>/             SKILL.md, references/, scripts/, templates/, evals/
extras/<name>/             optional, not installed by default
tools/se_harness.py        list | validate | check | init | doctor
tools/release_plan.py      plan | validate (never runs commands)
tools/profiles/            starter profiles copied by `init`
docs/                      lifecycle, adoption, authoring, provenance, release playbook
tests/                     deterministic harness and release-planner tests
.github/workflows/ci.yml   runs `python3 tools/se_harness.py check`
```

## 评测

每个已发布的技能都带有 `evals/evals.json`、`evals/rubric.md`、`evals/fixtures/` 和 `evals/fixture-baseline.sha256`。`validate` 强制执行：

- schema 与唯一 ID；
- 每个评测列出的已提交测试素材文件都存在（不允许主目录工作区，不允许失效提示词）；
- 每个测试素材文件都与其 SHA-256 基线匹配，且没有任何未列出的文件；
- 不包含私有项目名、主机路径或失效的工作区引用。

CI 从不调用模型。测试素材与确定性脚本离线运行；由评分标准（rubric）支撑的模型运行仅在团队选择执行时才使用冻结的提示词。评测契约见 [docs/authoring.md](docs/authoring.md)（英文）。

## 可移植性与许可

- 技能不绑定特定工作项跟踪器：“仓库所用跟踪器中的工作项/工单”，beads/`bd`、GitHub Issues、Jira 或 JSON 导出仅作示例。
- 技能中不出现个人路径、代理设置或机器细节。
- 除非文件另有说明，一切均以 MIT 许可。
- 快照来源与漂移边界记录在 [docs/provenance.md](docs/provenance.md)（英文）。

## 常见问题

### se-skills 是什么？

`se-skills` 是面向 AI 编码代理的便携式软件工程执行框架。它以 MIT 许可整合了 `AGENTS.md` 路由器、八个 Markdown 阶段技能（`SKILL.md`）、确定性 Python/Node 工具、仓库本地配置档案、基于固定测试素材的评测、翻译文档，以及发布就绪规划器。

### 它能与哪些编码代理配合使用？

任何会读取 `AGENTS.md` 或仓库指令文件、并能加载 Markdown 技能的代理都可以使用。`init` 默认将技能安装到 `.agents/skills/<name>/`；可通过 `--skills-dir` 适配 `.claude/skills` 或 `.opencode/skills` 等布局。不需要专有运行时，也不要求 API 密钥。

### 它与提示词库或 awesome 清单有什么不同？

它是一套可执行的契约，而不只是提示词。`tools/se_harness.py` 会校验路由、frontmatter、链接、可移植性、评测 schema 与测试素材哈希；`check` 运行确定性自测和单元测试；阶段技能定义产物与明确结论；`tools/release_plan.py` 强制执行发布证据类别。

### 它会调用 LLM 或需要 API 密钥吗？

不会。CI 与 `python3 tools/se_harness.py check` 只运行离线的确定性检查。评测附带冻结的提示词、评分标准与测试素材，团队可在需要时自行运行基于评分标准的模型评测。

### 它是否绑定某个任务跟踪器或技术栈？

不绑定。技能对跟踪器保持中立，可接受任意工作项或工单来源；beads/`bd`、GitHub Issues、Jira 与 JSON 导出仅作适配器示例。命令、路径与技能名称在不同仓库之间保持可移植。

### 有中文文档吗？

有。可从 [README.zh-CN.md](README.zh-CN.md) 或 [AGENTS.zh-CN.md](AGENTS.zh-CN.md) 开始；翻译文档与 `SKILL.zh-CN.md` sidecar 与英文原文并排放置。覆盖范围与同步规则见 [docs/translations.md](docs/translations.md)（英文）。

### 环境要求与许可协议是什么？

运行框架 CLI 需要 Python 3.10+；JavaScript 自测与评测需要 Node 20+。除文件另有说明外，一切均以 MIT 许可。

## 贡献

请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)（英文）和 [docs/authoring.md](docs/authoring.md)（英文）。发起 PR 前运行：

```bash
python3 tools/se_harness.py check
```

翻译规范与同步规则见 [docs/translations.md](docs/translations.md)（英文）。

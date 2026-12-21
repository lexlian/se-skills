# 采用

[English](adoption.md) | 简体中文

`se_harness.py init` 可将便携式框架安装到现有仓库中，无需仓库用特定语言编写。该命令幂等，且绝不覆盖用户内容或本地修改过的安装。

## 要求

- 运行框架工具需要 Python 3.10+。
- 仅当你希望运行框架检出目录中的 JavaScript 自测/测试素材时才需要 Node 20+；已安装的技能是指令加上可选的 Python/Node 脚本。

## 安装到项目

```bash
# from the se-skills checkout
python3 tools/se_harness.py init /path/to/your-project

# include the optional extras (for example conda-to-uv)
python3 tools/se_harness.py init /path/to/your-project --with-extras

# choose the project skills directory your agent reads
# (for example .agents/skills, .claude/skills or .opencode/skills)
python3 tools/se_harness.py init /path/to/your-project --skills-dir .claude/skills

# inspect what is installed and whether anything drifted
python3 tools/se_harness.py doctor /path/to/your-project
```

`init` 会打印它新增、更新、保留或跳过的内容。

## `init` 写入什么

| 目标仓库中的路径 | 行为 |
|---|---|
| `AGENTS.md` | 由便携式框架规则创建，或仅使用受管的 `se-harness:project` 块追加/合并。已有用户内容会被保留。源仓库中可选的 `se-harness:local` 块会被剥离。损坏/不完整的标记会被报告，且文件保持不动。 |
| `.agents/skills/<name>/` | 复制核心技能但不包含其 `evals/` 目录树。使用 `--with-extras` 时也会安装扩展。已存在但未记录在清单中的非空目录被视为非受管并保持不动。 |
| `.change-verification.json` | 来自 `tools/profiles/change-verification.json` 的起始配置档案，仅在缺失时创建。 |
| `.ui-design-change.json` | 来自 `tools/profiles/ui-design-change.json` 的起始配置档案，仅在缺失时创建。 |
| `.se-harness/release.json` | 来自 `tools/profiles/release.json` 的起始发布配置档案，仅在缺失时创建。 |
| `.se-harness.json` | 安装清单：schema 版本、技能目录、技能版本以及每个已安装文件的 SHA-256。 |

起始配置档案只是骨架：在依赖它们之前，请将其中的命令改为仓库的真实脚本。技能会明确指示代理报告缺失的检查，而不是凭空编造。

## 更新行为

拉取较新的 `se-skills` 后重新运行 `init`：

- 当前哈希仍与清单一致的已安装文件会从源技能更新；
- 本地被修改过的文件（哈希与清单不同）会被**保留**并报告为已修改；框架不会覆盖它；
- 未记录在 `.se-harness.json` 中的非受管文件或目录会被保留并报告为冲突；
- 由框架安装且仍未修改的过时文件会被删除；已修改的过时文件会被保留并报告；
- `AGENTS.md` 中受管的项目块会被替换；其他所有内容保持不动；
- 已有配置档案绝不会被覆盖。

若要采用上游对某个本地已修改技能文件的更改，请手动合并（或从技能目录删除该已修改文件后重新运行 `init`）。若要重置整个技能，请删除其已安装目录，移除 `.se-harness.json` 中 `skills` 下对应条目，然后重新运行 `init`。

## Doctor

`doctor` 会检查：

- `.se-harness.json` 存在、可解析，且与已安装布局匹配；
- 清单列出的每个文件都存在且哈希与记录一致（被修改或缺失的文件均视为错误）；
- 已安装 `SKILL.md` 的 frontmatter 与清单中的名称/版本一致；
- `AGENTS.md` 包含格式良好的受管项目块；
- 三个起始配置档案都存在且可解析为 JSON；
- 已安装技能目录中的意外文件会被报告为警告。

健康时退出码为 `0`，发现任何错误时退出码为 `1`。

## 配置配置档案

- **按变更验证：** `.change-verification.json`（参见 `skills/change-verification/references/repo-profile.md`）。用 `python3 .agents/skills/change-verification/scripts/verify_plan.py plan --repo . --changed <path>` 规划。
- **UI 设计变更：** `.ui-design-change.json`（参见 `skills/ui-design-change/references/repo-profile.md`）。用 `python3 .agents/skills/ui-design-change/scripts/design_plan.py profile --repo .` 检查。
- **发布就绪：** `.se-harness/release.json`（参见 [playbooks/release.zh-CN.md](playbooks/release.zh-CN.md)）。用 `python3 tools/release_plan.py plan --root .` 规划。

将配置档案与仓库一同提交，使每个代理和 CI 作业读取相同的命令。不要往配置档案里写编造的命令；缺失的检查是应当报告的缺口。

## 可选的本地环境块

已发布的 `AGENTS.md` 不包含本地环境块。如果你的仓库有机器专属说明（仅本地的路径、CPU 架构、本地代理），请将它们放在单独的、不提交的 `<!-- se-harness:local:start --> ... <!-- se-harness:local:end -->` 块中：`init` 在复制规则时会剥离该块，且从不要求它存在。不要把便携式规则放进去，也不要发布它。

## 卸载

1. 删除已安装的技能目录（如果技能目录中别无他物，则删除整个技能目录）以及 `.se-harness.json`。
2. 从 `AGENTS.md` 中移除 `<!-- se-harness:project:start --> ... <!-- se-harness:project:end -->` 块（以及如果此时已变空的追加标题 `## Project profile`）。
3. 删除任何不再需要的配置档案（`.change-verification.json`、`.ui-design-change.json`、`.se-harness/release.json`）。
4. 如果 `.release-check.json` 记录属于你的发布历史，请原地保留。

## 保持框架检出目录健康

```bash
python3 tools/se_harness.py validate
python3 tools/se_harness.py check
```

`validate` 是静态且快速的；`check` 额外加入技能自测、脚本语法检查和框架单元测试。两者都在 CI 中离线运行。

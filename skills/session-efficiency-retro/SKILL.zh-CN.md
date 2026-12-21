[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# 会话效率回顾

会话成本主要由**回合数和模型等待**主导，而不是工具执行。因此，回顾应当度量 harness 让代理做了什么——单工具步骤、重复探测、阻塞式提问、上下文压缩、用错工具、发现不了的技能——然后在证据指向的地方**改进 harness**。先度量，实现被采纳的改动，证明它，并为下一次回顾保留基线。

本技能直接适用于 OpenCode，也通过规范化导出适用于其他代理 harness。分析器是一份只读报告；它从不编辑仓库，也绝不会变身为实时遥测。

## 快速开始

```bash
# Set SKILL_DIR to the directory containing this SKILL.md (e.g. skills/session-efficiency-retro).
SKILL_DIR="<installed-skill-dir>/skills/session-efficiency-retro"

# 1. See which OpenCode projects exist (filter by project_id, never directory).
python3 "$SKILL_DIR/scripts/session_retro.py" --list-projects \
  --db ~/.local/share/opencode/opencode.db

# 2. Run the current retro, excluding the live root and its descendants.
python3 "$SKILL_DIR/scripts/session_retro.py" --adapter opencode \
  --db ~/.local/share/opencode/opencode.db \
  --project-id <project_id> \
  --exclude-session "${OPENCODE_SESSION_ID:-}" \
  --stage-map retro/stage-map.json \
  --compare retro/previous.json \
  --out retro/snapshot-YYYY-MM-DD.json \
  --report retro/report-YYYY-MM-DD.md \
  --suggestions 5

# 3. Other harness: emit the normalized export, then use the same analyzer.
python3 "$SKILL_DIR/scripts/session_retro.py" --adapter export \
  --input export.json --stage-map stage-map.json \
  --compare previous.json --out snapshot.json --report report.md

# 4. Verify the bundled scripts after any change.
python3 "$SKILL_DIR/scripts/selftest.py"
```

如果这是第一次回顾，可能没有 `--compare` 输入。根据根会话标题创建一份阶段映射（见 [adapter-contract.md](references/adapter-contract.md#stage-map)），并把第一份快照保存为基线。一切仅依赖 Python 3 标准库；OpenCode 存储以只读方式打开。

## 工作流程

### 1. 先修正度量，再解读

- **范围：** 对 OpenCode，按 `project_id` 选择（worktree 会话的目录在仓库之外），排除当前活动会话及其后代（`--exclude-session`），并且只在有明确窗口时才使用 `--since`/`--until`。要问清为什么报告自身存储中的某个会话被排除：正在运行的回顾会话不是一个已完结的历史数据点。
- **语义：** 只统计已完成的助手步骤；模型时间是 `completed - created`；每个消息的工具调用在重复存储之间取并集，绝不相加；`time_busy`/`time_idle` 和会话跨度不是代理的工作量。这些陷阱已编码在 `scripts/session_retro.py` 中；不要用临时 SQL 替换它们。对于其他 harness，遵循 [adapter-contract.md](references/adapter-contract.md)。
- **阶段：** 根标题阶段是粗粒度的分流标签。保持阶段映射显式且在各快照间稳定；子代理继承其根会话的阶段。审查 `unmapped_titles`，而不是悄悄把它们归入某个类别。
- **基线：** 如果已有之前的快照，传入 `--compare` 并说明窗口和样本量。不要比较不同的阶段映射或任务构成。

### 2. 读取信号，而不只是标题数字

阅读生成的报告和快照（字段定义和阈值见 [metrics-and-signals.md](references/metrics-and-signals.md)）：

- **阶段与根会话集中度：** 模型小时和工具调用堆积在哪里？跨根会话反复出现的工作流值得配备一条精简的阶段工作流；一个巨大的会话只是轶事。
- **批处理：** `tools_per_step` 和 `single_tool_share_pct` 对照目标 ≥ 1.6 / < 50% 单工具。低批处理加高步骤数是最直接的往返成本杠杆。
- **重复的 shell 命令：** 排名靠前的重复命令展示了用某个确定性辅助工具替代重复输入的探测的具体候选。
- **提问：** 总阻塞秒数和平均阻塞秒数；长等待是人的时钟成本，也是把决策批量处理并附上推荐默认值的改进目标。
- **上下文压缩：** 每 100 步的次数和受影响的会话数；只有在检查了聚类的根会话之后才把它当作上下文颠簸的证据。
- **技能：** 显式调用是**下限**，不是普查；低计数可能是可发现性问题、被隐藏的技能，或会话之后才创建的技能。在添加任何东西之前先检查活动的 harness 配置。
- **错误与子代理：** 失败最多的工具揭示错误的名称/参数；一堆非常短的子代理可能是聚焦委派，也可能是生成开销。
- **差异：** 使用比较结果的指标/阶段增量和新增根会话列表。在把任何变化归因于 harness 之前，必须先说明新增根会话或窗口构成变化。

分析器的 `harness_edits` 是按简单证据规则排序的**候选**。它们不知道已经存在哪些规则/脚本/技能。在接受一个候选之前先检查工作区；已有规则但遵守率低，通常需要一个辅助工具、示例或门禁，而不是多一段重复的文字。

### 3. 排序并决定改动

选出 3–5 个候选展示，然后在用户要求改进/实现/修复 harness 时，实现被采纳的价值最高的 1–3 个。如果真正的优先级或归属不明确，带着推荐默认值问一次；不要串行地逐个提问。遵循 [harness-edit-playbook.md](references/harness-edit-playbook.md)：

- 当修复可重复时，优先使用确定性脚本、测试或门禁而不是文字；当仍需要判断时，优先一行规则或技能指针。
- 在 `AGENTS.md`、现有技能、脚本、门禁和 harness 配置中查找现有的归属处。一个事实一个归属处；不要重复技能或段落。
- 给每个被采纳的改动指定**证明指标**、基线、目标和验证命令。当项目有追踪器（例如 beads、GitHub Issues 或 Jira）时，在那里创建/关联该发现，而不是留下一条孤立的建议。
- 把改动控制在该请求的影响范围内。不要顺手扫入无关的脏文件；遵循仓库的 git/提交策略。

### 4. 在正确的层面上实现

- **AGENTS.md / 指令规则：** 在成本/工作规则附近添加一条简明规则，附上基线和目标；如果存在辅助工具就链接它。解释原因，而不是堆叠全大写的祈使句。
- **工具或脚本：** 在仓库的 scripts 下（或通用的技能 `scripts/` 下）添加确定性辅助工具，并为其回归提供自测/规范。只有在它是真正门禁时才接入聚合检查；否则从 AGENTS.md 或所属技能指向它。运行能证明它的最廉价门禁，当共享接缝或生成界面发生变动时升级到完整聚合/验证链。
- **技能/参考资料：** 更新现有的所有者（触发词、命令映射、任务开始检查清单），而不是创建竞争性技能；验证活动的 harness 会宣传它并快速测试调用。
- **Harness 配置：** 只有在确认当前生效的配置之后才修改权限/hook/宣传设置；记录检查方式。

### 5. 闭环

1. 运行脚本的自测/规范以及相关的仓库门禁；记录确切结果。
2. 如果出现新的会话数据，在改动后重新运行 `session_retro.py`；或者保存基线快照并说明需要在未来的可比窗口（例如接下来的 10 个匹配根会话）之后检查目标。
3. 在报告中追加**已应用的改动与验证**（文件、命令、结果、证明指标、下次审查点）。不要改写基线。
4. 如果更改了技能/适配器，重新运行 `scripts/selftest.py` 并为任何新边界情况添加夹具。

## 护栏

- **优先关注回合/模型等待。** 工具执行不是主要成本；批处理、每回合延迟、提问阻塞和上下文重载才是主导。
- **不要虚假精确。** 绝不用会话跨度、`time_busy`/`time_idle` 或累加的重复工具存储来替代已定义的指标；绝不在没有可比窗口和注意事项的情况下引用改进幅度。
- **一个事实一个归属处。** 扩展现有的技能/AGENTS 规则/门禁，而不是复制它们；保持描述和规则成本低廉。
- **只批量处理独立调用。** 把有依赖或会改变状态的隐藏在一个包装器后面，以此提高工具/步数，不是效率提升。
- **从证据到行动。** 每个被采纳的改动都指明一个证明指标和验证步骤；每条发现都有可复现的命令或快照。
- **不做实时遥测。** 这是对既有存储或导出的定期、只读回顾。

## 参考资料

- [adapter-contract.md](references/adapter-contract.md) —— 规范化导出模式、OpenCode 存储语义/陷阱，以及如何接入另一个 harness。
- [metrics-and-signals.md](references/metrics-and-signals.md) —— 指标定义、规则阈值、阶段解读和快照差异。
- [harness-edit-playbook.md](references/harness-edit-playbook.md) —— 排序、AGENTS.md/脚本/技能模式、验证和收尾。
- [report-template.md](references/report-template.md) —— 报告章节和快照 JSON 字段。

脚本：`scripts/session_retro.py`（分析器/CLI）；`scripts/selftest.py`（断言 + `--write-demo DIR` 夹具包）。

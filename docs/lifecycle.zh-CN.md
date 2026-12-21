# 生命周期

[English](lifecycle.md) | 简体中文

本页是框架的地图。任务通过 `AGENTS.md` 进入，被路由到**一个**阶段技能（及其参考资料），最后带着下文列出的产物和结论离开。配置档案保存仓库的真实命令；确定性工具负责可重复的检查。

## 流程

```text
                 ┌──────────────────────────────┐
                 │ design-code-reconcile        │  brief / mismatch matrix /
                 │ (pre-code or post-build)     │  decisions / tracker handoff
                 └──────────────┬───────────────┘
                                │ accepted contract
                                ▼
   feature / small change ──► AGENTS.md coding loop ──► change-verification
   bug / regression ────────► repro first ────────────► change-verification
   UI change ───────────────► ui-design-change (owns its own verdict)
   structural cleanup ──────► refactor-programme
   running-service QA ──────► blackbox-qa
   coverage campaign ───────► coverage-programme
   recurring defect class ──► enhance-code-gates
   release readiness ───────► docs/playbooks/release.md + release_plan.py
   harness efficiency ──────► session-efficiency-retro
```

## 路由、产物与退出

| 触发条件 | 技能 | 必需产物 | 退出结论 / 门禁 |
|---|---|---|---|
| 新组件、能力或重要接缝；设计文档与实际交付代码 | `design-code-reconcile` | 一页纸设计简报**或**带 `file:line` 的不一致矩阵；决策记录；带可观察验收标准的跟踪器工作项 | 简报/决策被接受；已端到端检查实际调用点 |
| 面向用户的界面、字段、操作、导航、令牌、原型稿或文案变更 | `ui-design-change` | 信息模型映射、更新后的设计源、样式证据、检查结果、记录 | `Verification: verified` 或 `Verification: not verified` |
| 功能或小型代码变更 | `AGENTS.md` 编码循环 + `change-verification`（变更模式） | 行为变化处先失败后通过的证明、最小差异、归属文档已更新、选定检查及日志 | `Verification: verified` 或 `Verification: not verified` |
| 缺陷或回归 | `change-verification`（缺陷修复模式） | 单命令复现、修复前失败修复后通过的回归测试、问题 ID、针对性检查、记录 | `Verification: verified` 或 `Verification: not verified` |
| 按变更选择测试、“做完了吗？”、合并前检查 | `change-verification` | 带结果的选定检查、证明、残余风险 | 必须给出精确结论行 |
| 结构化清理、重复代码、死代码 | `refactor-programme` | 基线捕获、带 `file:line` 证据的发现文档、负责人决策、分批计划、前后等价性证据 | 每个发现要么有证据关闭，要么带触发条件延后 |
| 针对运行中的 API、CLI 或界面的独立文档驱动 QA | `blackbox-qa` | 隔离的测试装置、带单命令复现和工作项 ID 的冻结发现、用例矩阵、报告、复查记录 | 按严重程度排序并带关闭句柄的报告 |
| 项目级覆盖率基线、底线、棘轮或缺口闭合 | `coverage-programme` | 实测基线、基于风险的目标、强制底线、棘轮配置、行为级补缺测试 | 门禁接入 CI 并通过 |
| 需以机制预防的反复缺陷类别 | `enhance-code-gates` | 已关闭问题语料提取、现有门禁清单、排序后的候选、每个新门禁的证明规格 | 门禁落地并附带可失败证明，或说明理由延后 |
| 版本切分、发布就绪、交付检查 | `docs/playbooks/release.md` + `tools/release_plan.py` | 发布配置档案、每个类别的检查证据、`.release-check.json` 记录 | `Release: ready` 或 `Release: not ready`；仍需人工审批 |
| 代理会话成本、重复轮次、框架或技能变更 | `session-efficiency-retro` | 可复现的快照差异、缓存证据、排序后的框架改进、证明指标、已应用编辑记录 | 可量化的前后证明指标 |

## 编码循环（由 `AGENTS.md` 负责）

1. 阅读最近的说明文件、包/模块依赖图以及归属契约。
2. 按变更规模调整仪式感：单行修复不需要设计简报；新接缝或公共契约需要由 `design-code-reconcile` 产出一页纸简报。
3. 指出如果变更出错就会失败的最便宜证明。对于缺陷修复，先用一条命令复现缺陷。
4. 在归属层实现最小且自洽的变更，并把组合根端到端接好。绝不为未接线的路径伪造成功。
5. 在同一次变更中更新归属契约和文档。
6. 运行最便宜且足够的检查；只有当共享接缝、公共契约、配置/schema、发布面或仓库规则发生变化时，才升级到聚合门禁。绝不为让检查变绿而弱化门禁。
7. 用精确证据和残余风险报告结论；用证据关闭跟踪器工作项，或记录延后触发条件。

## 测试归属

| 需求 | 负责方 | 不是此技能 |
|---|---|---|
| 本次变更最便宜的证明；先失败证明 | `change-verification` | 不是覆盖率活动 |
| 从代码之外独立检查已交付行为是否符合文档 | `blackbox-qa` | 不是编写单元测试 |
| 覆盖率基线、底线、棘轮、缺口闭合 | `coverage-programme` | 不是按变更选择证明 |
| 阻止反复出现的缺陷类别回归 | `enhance-code-gates` | 不是一次性回归测试 |
| 在不改变行为的前提下移动结构时的等价性证明 | `refactor-programme` | 不是行为性缺陷修复 |

## 完成定义

变更只有在以下条件全部满足时才算完成：

- 它在可观察接缝处完成了所要求的事，并且组合根确实调用了它；
- 每个事实只有一个归属，契约/文档与实际交付状态一致，或明确标注为未来工作；
- 所需的证明和检查已运行，且有可重复执行的证据；
- 报告以 `Verification: verified` 或 `Verification: not verified` 结尾，列出 `Not verified` 项，并说明残余风险以及在受阻时的下一步；
- 缺陷修复带有问题 ID；发现和延后工作带有跟踪器 ID 或明确的“不修复”理由；
- 反复出现的缺陷类别有规则、门禁或证明，而不仅仅是一条备注。

## 人工门

可逆的本地工作（阅读、编写代码/测试/文档、本地检查，以及在仓库政策允许时创建一个聚焦的本地提交）直接做、无需请示。在做出任何不可逆或外部可见的操作之前，停下来等待人工决策：推送、发布、部署、打发布标签、删除数据、花钱、轮换或暴露凭据、更改依赖许可或改动访问控制。当两个权威来源冲突且没有明显更新的一方时，或者当某个必需检查无法运行而变更否则会被报告为已验证时，也要停下来。

发布就绪是规划器给出的结论，不是获准交付的许可。`Release: ready` 在打标签、推送、发布或部署之前仍需人工审批。

[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# 黑盒 QA

黑盒测试回答一个问题：**当只通过产品的公开界面驱动时，已交付的产品是否按照其文档所述的方式运行？**

价值恰恰来自这种约束。如果你读了源码，你就不再是在测试契约，而是在确认实现——报告也不再能被信任为独立证据。因此，这套方法围绕保护这一约束并使其可审计而构建。

## 契约

开始之前，明确并记录：

- **范围内的界面** —— API 端点、CLI 动词、Web 控制台界面。
- **定义行为的文档** —— 你将要引用的那些文档。
- **隔离边界** —— 应用在哪里运行，其状态存放在哪里。
- **发现数量上限** —— 在停止并冻结之前允许记录多少条发现。
- **关闭凭据** —— 仓库追踪系统（例如 beads、GitHub Issues、Jira）中的工作项/工单，或在仓库没有追踪系统时使用报告内稳定的局部 `Ticket:` ID。没有工作项/工单 ID 的发现不算完整。

黑盒测试的成色取决于证据链：每条发现都必须能追溯到文档中的一句话，以及任何人都能重新运行的命令。只有当流程闭合时它才有用：证据 → 发现 ID → 工作项/工单 → 修复/决策 → 黑盒复检。

**显式调用本技能**（用 skill 工具加载它），而不是手工临时拼凑一次 QA。技能本地的评估资产位于 `evals/` 下（`evals.json`、`rubric.md`、`fixtures/`、`fixture-baseline.sha256`、`check_eval.js`）；在修改本技能时或声称流程有所改进之前运行它们。

## 记录你读过的内容

在第一次探测之前打开 `qa/read-log.md`，每打开一个文件就追加一行：

```
| file | class | phase | why |
|---|---|---|---|
| docs/cli-reference.md | doc | inventory | CLI command surface |
| src/server.ts | code | finding | ❌ freeze violation |
```

类别为 `doc`、`config`、`log`、`code` 或 `test`。这不只是为了记录而记录：它是防止一次已经读过实现的测试仍自称黑盒的唯一防线。如果冻结前出现了 `code` 行，报告就应写明这是灰盒测试——这很诚实，而且仍然有用。

## 阶段 0 —— 契约采集

在探测任何东西之前，**仅依据文档**枚举界面范围。

| 界面 | 清单来源 | 输出 |
|---|---|---|
| HTTP API | OpenAPI 文档、API 参考、架构文档 | 每个路径 × 方法、认证要求、文档化状态码 |
| CLI | `--help` 输出、命令参考、使用指南 | 每个动词、标志、退出码、`--json` 结构 |
| Web UI | 界面清单或路由列表、设计文档、截图 | 每个界面、控件、状态、空/错误情形 |

将清单写入 `qa/surface-inventory.md`，每行附带一处引用（`docs/cli-reference.md §3.1`）。没有任何文档化行为的界面本身就是一条发现——将其记为 `documentation gap`，而不是缺陷。

如果文档与帮助文本不一致，那就是发现素材。两者都要记录。

枚举清单见 `references/surface-inventory.md`。

## 阶段 1 —— 隔离测试装置

绝不要针对项目自身的状态目录、数据库或真实密钥运行。

- 使用临时工作区，拥有自己的配置、数据目录和凭据。
- 使用临时端口，并记录在同一个 `qa.manifest.json` 中。
- 为提供商/API 依赖提供一个确定性的模拟上游。
- 准备两个故意损坏的目标以测试故障转移和 SSRF 类场景：一个不可达地址和一个链路本地地址。
- 每个场景组只启动一次服务器，而不是每次探测都启动。应等待健康检查端点，而不是 `sleep`。

`scripts/qa_harness.py` 根据清单实现 init/start/wait/stop/run：

```bash
python3 scripts/qa_harness.py init qa.manifest.json      # create workdir, ports, data dirs
python3 scripts/qa_harness.py start qa.manifest.json
python3 scripts/qa_harness.py wait  qa.manifest.json
python3 scripts/qa_harness.py stop  qa.manifest.json
python3 scripts/qa_harness.py run   qa.manifest.json --cases qa/cases.json --out qa/results
```

`run` 会启动、等待健康检查、执行测试矩阵、写出结果并停止。

如果项目已经提供了探测客户端（例如 `scripts/test-client.mjs --probes`），**扩展它**，而不是另加第二个客户端。一个能持续使用的探测界面比一文件夹的一次性脚本更有价值。

见 `references/harness-patterns.md`。

## 阶段 2 —— 测试矩阵

用例是数据，不是命令。矩阵让覆盖范围清晰可读，让重跑成本低廉，并避免“每个探测写一个一次性程序”的失败模式。

编写 `qa/cases.json`：

```json
{
  "base_url": "http://127.0.0.1:18080",
  "default_headers": {"Authorization": "Bearer ${QA_KEY}"},
  "cases": [
    {
      "id": "auth-01",
      "name": "no credential is refused",
      "area": "auth",
      "request": {"method": "GET", "path": "/v1/models"},
      "expect": {"status": 401, "json": {"error.code": "unauthenticated"},
                 "header": {"x-request-id": "*"}}
    }
  ]
}
```

至少需要覆盖以下维度：

- **认证（auth）** —— 缺失、格式错误、错误租户、已吊销、已过期。
- **方法（method）** —— 每个路径下每个有文档的动词，加上一个未文档化的动词。
- **请求体（body）** —— 有效、空、多余字段、错误类型、边界值、超大。
- **流式（stream）** —— 在 API 同时支持时测试 `stream: true` 和 `false`。
- **错误（error）** —— 每个文档化的状态码至少触达一次。
- **权限（entitlement）** —— 允许、拒绝、跨租户、已禁用。
- **生命周期（lifecycle）** —— 启动、重载、重启、关闭、恢复。
- **Web UI** —— 每个界面的正常路径、空状态和一次拒绝。

运行它：

```bash
python3 scripts/qa_matrix.py qa/cases.json --out qa/results --only auth-*
```

输出 `results.jsonl` 和 `results.md`（通过/失败表），失败时以非零状态退出。`--list` 只打印矩阵而不发送任何请求，这是你在消耗请求配额之前审查覆盖范围的方式。

对于典型服务，目标大约是 150–300 个命名用例。如果你正在写第一千条 shell 命令，说明矩阵缺了一个维度。

## 阶段 3 —— 执行并冻结

执行矩阵，然后只在矩阵无法表达的场景（时序、并发、视觉状态、多步旅程）下手工探测。

在触碰源码之前，把每条发现记录到 `qa/findings.md`：

```
### F3 — config rollback silently revokes credentials (High)
Documented: `config rollback --to N` "republishes the previous bundle".
Observed:   the rollback drops every key added after N; callers get 401 with no warning.
Repro:      python3 scripts/qa_matrix.py qa/cases.json --only rollback-revoke
Evidence:   qa/results/rollback-revoke.jsonl, qa/evidence/F3-ui.png
Docs:       docs/cli-reference.md §3.6
Work item:  PROJ-123 (or Ticket: QA-003 when no tracker is configured)
Status:     open
```

**在这里冻结发现集合。** 在发现仍在被挖掘期间，不阅读任何产品源码。如果你已经读过源码，请在报告的局限性中说明——一份被贴错标签的黑盒报告比诚实的灰盒报告更糟。

冻结之后，在项目的追踪系统中为每条发现**创建或关联一个工作项/工单**，并把其 ID 填入发现的 `Work item:` 或 `Ticket:` 行。如果项目没有可用的追踪系统，分配一个稳定的报告局部 `Ticket:` ID 并说明其未入档；绝不要让一条发现缺少关闭凭据。工作项应包含文档引文、观察到的行为、一条命令的复现方式和证据路径，这样后续修复无需依赖聊天记录。

然后进行分诊。严重程度关乎影响范围，而不是 bug 有多难被发现：

- **高（High）** —— 静默销毁状态、凭据或金钱；文档化的安全属性不成立；一条命令就能杀死服务。
- **中（Medium）** —— 错误的状态码/结构、缺少强制校验、记账错误、需要第二次尝试才能恢复。
- **低（Low）** —— 措辞、外观、只是略显笨拙的文档化命令。

收益最高的类别不是校验缺口，而是**静默的破坏性默认行为、生命周期/信号处理，以及把拒绝记录为成功的记账**。`references/finding-checklist.md` 是从真实测试中提炼的清单——在分诊前阅读它，因为它会告诉你剩余探测该花在哪里。

## 阶段 4 —— 报告

使用 `references/report-template.md` 中的模板编写 `qa/report.md`。八个章节，按此顺序：

1. 方法与隔离（包括你被允许阅读的内容）。
2. **一目了然的结论** —— 表格：领域 → 成立 / 失效 / 部分成立。
3. 功能结果，按界面划分。
4. 发现，按严重程度排序，每条都附一条命令即可复现的复现方式。
5. 性能与限制（如果在范围内）。
6. **经受住考验的部分** —— 你验证为正确的行为。
7. 局限性 —— 你无法执行的测试及原因。
8. 修复状态 —— 每条发现一行，包含其工作项/工单 ID、提交或修复，以及黑盒复检结果。

第 6 节不是客套。没有它，后续的修复轮次就无法分辨哪些行为是承重的，回归就会通过评审。

为每条发现标注其类别（`doc-mismatch`、`destructive-default`、`lifecycle`、`validation`、`accounting`、`ui-truthfulness`）。在真实的测试中，大约四分之一的发现是文档缺陷——这些修复成本低，而且正是用户最先撞上的问题。

## 阶段 5 —— 修复计划，在全新的上下文中

发现已经冻结，因此修复是一项独立的工作：

- `qa/fix-plan.md` —— 每条发现一节，包含原因假设、修复、测试及其工作项/工单 ID。
- 每条发现一个提交，提交信息引用发现 id 和工作项/工单 ID。
- 每次修复后进行**黑盒**复检：矩阵中的用例必须翻转，邻近用例不得改变。
- 在报告的 §8 中记录提交/修复、工作项/工单 ID 以及黑盒复检结果；只有复检通过后才关闭工作项/工单。

不要在同一会话中既修复又测试。一旦你开始编辑，你之后观察到的每一件事都会透过你刚改过的代码来解读。

## 危险信号

如果出现以下任何情况，停下来并纠正方向：

- Shell 命令几乎都是唯一的——你正在手写测试装置。
- 每次探测都重启服务器，或者用 `sleep` 等待就绪。
- 整条门禁链运行超过两次，用来替代某个针对性用例。
- 一个回合超过约 100 步。拆分工作；模型不是瓶颈。
- 一条发现没有能用单条命令复现的方式。
- 一条发现没有工作项/工单 ID，或者其修复状态行缺少同一个 ID。
- 在发现集合冻结之前读过源文件。
- 报告没有“经受住考验的部分”一节。

## 交付物 —— 完成前检查

以下六项全部存在才算完成：

1. `qa/surface-inventory.md` —— 每个界面及一处引用。
2. `qa/cases.json`（以及运行器输出）—— 可用一条命令重跑的矩阵。
3. `qa/findings.md` —— 已冻结、按严重程度排序，每条包含文档所述与实际观察、一条命令的复现方式和工作项/工单 ID。
4. `qa/report.md` —— 八个章节，包括**经受住考验的部分**以及按发现和工作项/工单 ID 索引的修复状态表。
5. `qa/read-log.md` —— 打开过的每个文件及其分类。
6. `qa/fix-plan.md` —— 仅当修复在范围内时编写，且在全新上下文中完成。

技能本地的评估资产位于 `evals/` 下：`evals.json`、`rubric.md`、`fixtures/parceld/`、`fixture-baseline.sha256` 和 `check_eval.js`。评估运行后执行 `node skills/blackbox-qa/evals/check_eval.js <run-dir>`，修改这些资产时执行 `python3 tools/se_harness.py check`。

如果请求没有提到文档、隔离或可复现性，仍然要贯彻它们：它们是方法本身，而不是提问者的偏好。先读源码的测试就不是黑盒测试，无论报告怎么称呼自己。

## 范围说明

- **API** —— 从 OpenAPI 文档开始；断言状态码、响应体结构、错误码、响应头和流式分帧。
- **CLI** —— 从 `--help` 和命令参考开始；断言退出码、stdout/stderr 分离、`--json` 纯度以及拒绝消息。黑盒测试发现的大多数契约破坏都在退出码上。
- **Web UI** —— 从界面清单或路由列表开始；断言每个控件对 API 做了什么、空状态/错误状态，以及显示的值是否与 API 一致。使用无头浏览器并保留截图作为证据。

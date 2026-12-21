# 发布手册

[English](release.md) | 简体中文

当每个必需的证据类别都被**实际观察且通过**时，发布才算就绪，而不是版本号被改动时。本手册使用 [`tools/release_plan.py`](../../tools/release_plan.py)，一个由配置档案驱动、**从不执行命令**的规划器与记录校验器。

最终记录以精确结论 `Release: ready` 或 `Release: not ready` 结尾。即便结论为就绪，也不代表获准交付：在打标签、推送、发布或部署之前必须由人工审批。

## 必需类别

| 类别 | 需要规划并记录的证据 |
|---|---|
| `version` | 归属清单文件中的版本字符串、变更日志条目与标签三者一致。 |
| `scope` | 列出包含的变更和明确延后的变更；没有范围之外的内容混入。 |
| `build` | 可交付产物能使用仓库命令从干净检出构建。 |
| `verify` | 仓库的聚合检查通过（测试、类型检查、lint、契约/文档门禁）。 |
| `security` | 适用于仓库的依赖/密钥/许可检查通过；没有新增凭据或私有数据。 |
| `docs` | 面向用户的文档和已交付状态声明与本次发布内容一致；存在发布说明。 |
| `smoke` | 构建出的产物（或代表性运行）能够启动并执行其核心正常路径操作。 |
| `rollback` | 存在经过测试或具体且有文档记录的方式，可回到上一个已发布状态。 |

计划中的缺口（缺少或为空的必需类别）、失败的检查、被跳过/未运行的检查或缺失的证据都会阻止 `Release: ready`。

## 1. 配置配置档案

`se_harness.py init` 会生成 `.se-harness/release.json` 骨架；编辑它以包含仓库的真实命令和证据要求。密钥和凭据绝不能嵌入命令或证据中——请改为按名称引用密钥库或 CI 作业。

```json
{
  "schema_version": 1,
  "name": "example-service",
  "categories": {
    "version": {
      "checks": [
        {"id": "version-consistency", "command": "python scripts/check_version.py", "description": "manifest, changelog and tag agree"}
      ]
    },
    "scope": {
      "evidence": ["release scope list reviewed by owner"]
    },
    "build": {
      "checks": [
        {"id": "clean-build", "command": "make build", "description": "build from clean checkout"}
      ]
    },
    "verify": {
      "checks": [
        {"id": "aggregate", "command": "make check", "description": "tests, typecheck, lint, contract gates"}
      ]
    },
    "security": {
      "checks": [
        {"id": "deps", "command": "make audit-deps", "description": "dependency vulnerability scan"}
      ]
    },
    "docs": {
      "checks": [
        {"id": "docs-links", "command": "make check-docs", "description": "docs links and shipped-state claims"}
      ],
      "evidence": ["release notes reviewed"]
    },
    "smoke": {
      "checks": [
        {"id": "smoke", "command": "make smoke", "description": "start artifact and run core happy path"}
      ]
    },
    "rollback": {
      "evidence": ["previous release/tag identified; rollback steps documented and owner-approved"]
    }
  }
}
```

规则：

- 每个类别拥有 `checks`（对象列表，含唯一 `id` 和 `command`，可选 `description`）、`evidence`（非空字符串列表），或两者兼有。
- 命令必须是非交互式的，并照搬仓库的真实命令。绝不列出不存在的脚本。
- `release_plan.py` 校验配置档案的结构，但从不运行这些命令。

## 2. 打印计划

```bash
python3 tools/release_plan.py plan --root . --profile .se-harness/release.json
python3 tools/release_plan.py plan --root . --format json   # machine-readable
```

计划列出每个类别、其检查项和证据要求，以及任何 `gaps`（缺失/为空的必需类别）。退出码 `0` 表示配置档案已被读取且计划已打印（即使存在缺口——缺口会被列出并将阻止就绪结论）。退出码 `2` 表示用法/配置档案错误。

在仓库的正常环境中（本地或发布 CI 作业中）运行选中的检查。记录精确结果；规划器给出的计划并不等于执行。

## 3. 编写 `.release-check.json`

```json
{
  "schema_version": 1,
  "version": "1.2.0",
  "verdict": "ready",
  "categories": {
    "version": {
      "status": "pass",
      "evidence": "package.json 1.2.0, CHANGELOG 1.2.0 and tag v1.2.0 agree",
      "checks": [
        {"id": "version-consistency", "status": "pass", "evidence": "check_version.py exit 0"}
      ]
    },
    "scope": {
      "status": "pass",
      "evidence": "5 changes listed in release notes; 2 deferred items recorded with triggers"
    },
    "build": {
      "status": "pass",
      "evidence": "make build exit 0 from clean worktree",
      "checks": [
        {"id": "clean-build", "status": "pass", "evidence": "make build exit 0"}
      ]
    },
    "verify": {
      "status": "pass",
      "evidence": "make check exit 0: 412 tests, typecheck, lint, contracts",
      "checks": [
        {"id": "aggregate", "status": "pass", "evidence": "make check exit 0"}
      ]
    },
    "security": {
      "status": "pass",
      "evidence": "no new advisories; secret scan clean",
      "checks": [
        {"id": "deps", "status": "pass", "evidence": "make audit-deps exit 0"}
      ]
    },
    "docs": {
      "status": "pass",
      "evidence": "release notes and README updated; docs links check passed",
      "checks": [
        {"id": "docs-links", "status": "pass", "evidence": "make check-docs exit 0"}
      ]
    },
    "smoke": {
      "status": "pass",
      "evidence": "artifact starts; POST /items -> 201, GET /items -> 200",
      "checks": [
        {"id": "smoke", "status": "pass", "evidence": "make smoke exit 0"}
      ]
    },
    "rollback": {
      "status": "pass",
      "evidence": "previous release v1.1.0 identified; image rollback and DB migration down-step documented"
    }
  },
  "residual_risk": "none known",
  "next_step": "obtain human approval, then tag v1.2.0, push and publish"
}
```

记录规则：

- 必需键：`schema_version`（`1`）、`version`、`verdict`（`ready` 或 `not ready`）、`categories`，以及非空字符串 `residual_risk`（干净时使用 `"none known"`）和 `next_step`。
- 每个必需类别都必须存在，具有 `status`（`pass`、`fail`、`skip`、`not_run` 之一）和非空 `evidence`。
- 配置档案中为该类别列出的每个检查 id 都必须出现在记录的 `checks` 中，且 `status: "pass"` 并带有非空 `evidence`。
- 一个 `ready` 记录如果存在任何类别不是 `pass`、任何检查缺失/失败/跳过/未运行、任何必需的配置档案类别缺失或为空，或证据缺失，都会得出 `Release: not ready` 且退出码为 `1`。
- 声明 `not ready` 的记录会得出 `Release: not ready` 且退出码为 `1`（记录有效，但未达到可交付状态）。使用 `residual_risk` 和 `next_step` 说明缺少什么以及下一步动作。
- 格式错误的 JSON/schema/配置档案会以退出码 `2` 退出。
- 不要把失败的检查改成 `pass`。修复根因，或记录 `not ready` 并附上阻塞项与下一步。

## 4. 校验记录

```bash
python3 tools/release_plan.py validate .release-check.json \
  --root . --profile .se-harness/release.json
```

输出以下二者之一：

- `Release: ready` —— 记录一致且完整；工具还会提醒你在打标签、推送、发布或部署前需要人工审批；
- `Release: not ready` —— 后面跟着具体的阻塞项。

## 5. 人工审批门

发布代理在此停下。在打标签、推送标签、发布软件包、部署或宣布之前：

1. 将已校验的 `Release: ready` 记录提交给人工负责人；
2. 获得明确批准（在变更跟踪器/PR 中记录批准；记录可包含可选的 `approval: {required, approved_by, approved_at}`，但校验绝不能替代批准）；
3. 只执行获批的发布动作，使用仓库正常的发布机制和凭据。

如果未获批准，或批准后有检查失败，请回到记录并将其标记为 `not ready`（或修复后重新校验）。

## 6. 发布与发布后

1. 只为获批版本打标签/发布/部署。
2. 针对已发布的产物/环境运行冒烟检查。
3. 核实已发布产物的元数据和文档链接。
4. 在跟踪器中记录发布 URL/标签和最终结果。
5. 如果发布后出现问题，遵循已文档化的回滚流程，并带着证据创建后续工作项。

## 在 CI 中使用规划器

CI 可以运行 `plan` 并配合 `--format json` 来确认配置档案仍覆盖所有必需类别，并对已提交的发布记录运行 `validate` 来把关发布作业。由于 `validate` 在未就绪/受阻时以 `1` 退出，仅在记录为有效就绪状态时以 `0` 退出，作业可以在从不自行运行配置档案命令的前提下实现故障关闭。

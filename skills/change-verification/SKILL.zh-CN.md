[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# 变更验证

**运行能失败的最小证明，然后诚实地说明它是否通过。**

两种相反的错误比任何缺失的门禁都更浪费工作：为单文件改动运行完整的聚合测试套件，以及在一次从未真正触及变更行为的快乐路径检查之后宣称已完成。本技能为单次变更选择最省事的充分证明，在可行时让行为证明在变更前先失败，仅在影响范围跨越共享接缝时升级，并以明确的判定而不是含糊的信心收尾。

它刻意保持仓库中立。它不假设任何语言、测试运行器或 `verify:all` 命令；阅读仓库自身的脚本与测试文档，在 `.change-verification.json` 中一次性描述它们，然后让规划器确定性地完成选择。

## 何时使用

在以下场景中，用于**单次变更**：

- 有人问“这次变更该测什么？”、“这验证过了吗？”、“我可以称它完成了吗？”，或者询问如何以最小方式测试某个功能/修复，以及在提 PR、合并或交回工作前要运行哪些检查。
- 一个缺陷需要可复现的失败、回归测试、最小修复，以及把修复与 issue 关联起来的证据。
- 契约、配置键、CLI 标志、schema、事件、共享模块或文档面发生移动，问题在于验证要升级到何种程度。
- 你即将汇报完成，需要说明哪些已验证、哪些没有，以及剩余风险。

以下事项请交给别处处理，不要在此重复：

- 战役级覆盖率目标、棘轮与缺口报告 → `coverage-programme`。对于需要分支/diff 覆盖率的单次变更，使用本技能规划器的覆盖率路由：当画像选中时运行仓库现有的覆盖率/diff 门禁；如果变更需要新的覆盖率策略、阈值、缺口报告或一项战役，则转交 `coverage-programme`。
- 对运行中服务开展的、由文档驱动的独立 QA → `blackbox-qa`。
- 结构性重构规划与行为等价性波次 → `refactor-programme`。
- 设计/规格与已交付代码的对账 → `design-code-reconcile`。

本技能组合它们的检查来服务单次变更，而不替代它们。

## 工作循环

1. **用一句话陈述声明。** 哪个可观测行为、契约或文档应当有所不同？说出检查可以观察到它的那个接缝。
2. **选择证明。** 选择如果声明错误就确实会失败的最便宜一层（见下表）。优先一条聚焦的检查，而不是宽泛的测试套件。
3. **先证明它红。**
   - 行为变更：编写或确认那项在当前代码上会失败的测试。
   - 缺陷修复：先针对未修复的代码运行**一条命令的复现**，然后把同一情形编码为回归测试。
   - 重构：在修改前后运行刻画测试/门禁；它必须两次都因正确的原因通过。
   - 仅文档：运行文档/链接/示例检查；只有当代码示例或契约发生变化时才新增行为测试。
4. **让改动最小。** 不要为了让红变绿而修改检查或测试，除非该检查编码了错误的预期；任何此类改动都要记录下来。
5. **运行最省事的充分集合。** 使用仓库命令画像或 `scripts/verify_plan.py plan`。除非触发下面的升级条件，否则停在定向/包级检查。如果有必需检查失败或无法运行，就停止把变更当作已验证，并记录原因。
6. **记录判定。** 包含确切的一行 `Verification: verified` 或 `Verification: not verified`、证明、检查及其结果、残余风险，以及在有任何失败或未运行时写明 `Not verified:` 原因和具体的下一步。

## 选择最小证明

| 变更面 | 需新增/运行的最小证明 | 不要条件反射地做 |
|---|---|---|
| 任何行为变更 | 在可观测接缝处的一条聚焦测试；变更前失败、变更后通过 | 在聚焦测试和静态检查已足够时运行完整测试套件 |
| 触及可执行源码 | 针对被改动代码的类型检查/语法检查和 lint | 对纯内部编辑运行 E2E 或打包 |
| 公共导出、类型、构建入口或资源 | 构建/编译，外加一个微小的导入/冒烟检查 | 部署或无关的集成套件 |
| 缺陷修复 | 一条命令的复现 + 在旧代码上失败的回归测试 + 最小修复 + 定向门禁 + issue ID | 凭一次“看起来修好了”的手动检查就关闭 |
| 重构（行为不变） | 修改前后均通过的刻画/门禁；类型检查/lint | 为未变的行为编写新功能测试 |
| 配置键、API、CLI 标志、schema、事件或清单 | 聚焦的契约/单元测试，更新所属契约/文档，运行文档/契约检查；仅当画像表明共享接缝移动时才升级到聚合门禁 | 只改代码，让文档/生成面过期 |
| 共享接缝、横切契约或跨包边界 | 定向证明 + 契约/文档检查 + 仓库的聚合/完整门禁（或明确报告其未运行） | 为省时间跳过升级 |
| 仅文档 | 文档面/链接/示例检查 **加上** [references/docs-change-checklist.md](references/docs-change-checklist.md) 中的声明清单（已交付状态、各面、链接、生成文件、计数基线） | 在代码示例/契约未动时接入新的单元测试 |
| 受覆盖率管理的代码类别中的分支变更 | 若仓库已运行现有覆盖率/diff 门禁则使用它（画像检查或 `--flag coverage`）；分支覆盖率策略/战役工作交由 `coverage-programme` | 启动一项全仓库覆盖率战役 |
| 用户可见流程或集成 | **在可用时**运行仓库的 e2e/集成检查；如果环境缺少所需服务/token，报告 `not verified` 并说明残余风险 | 悄悄跳过集成后仍说“全绿” |

**升级规则：** 只有当共享接缝、契约/配置/schema、公共面、发布边界或仓库规则发生移动时，才运行聚合/完整检查链。当你跳过某个仍可能掩盖缺陷的昂贵门禁时，要在残余风险中列出它，而不是假装它不存在。

## 模式

### 变更模式（功能、配置、文档）

先构造失败证明 → 最小实现 → 选中的定向/包级检查 → 判定。对于仅文档的变更，使用 `--mode docs`，附上 `doc-check` 证明，并按照 [references/docs-change-checklist.md](references/docs-change-checklist.md) 开展工作：对每条可证伪的声明分类（已交付状态、面清单、计数基线、链接/路径、代码示例、生成面），运行仓库自身的文档检查（在存在时运行 `verify:docs`、`verify:doc-surfaces`、`verify:shipped-state`），并同时检查过期声明的方向。链接/文档检查绿灯并不证明已交付状态的声明；要说明每项检查覆盖了哪些声明。如果所需行为没有可执行的证明（例如依赖一个不可用的外部实时服务），不要标记为已验证；附上最强的静态/手动证据作为证明，并把未验证的行为列入 `Not verified` 和 `Residual risk`。

### 缺陷修复模式

1. 针对未修复的代码树，用**一条命令**复现缺陷；使其具有确定性，且在缺陷存在时以非零状态退出。
2. 把同一情形编码为回归测试，并确认它在修复前失败。在含缺陷代码上就能通过的测试是刻画测试，不是缺陷证明。
3. 以最小方式修复，重跑复现与回归测试，然后运行定向门禁。
4. 记录仓库跟踪器中的 issue/工作项 ID、修复前失败与修复后通过的证据，并且只在 `Verification: verified` 时才关闭该项。

### 重构与文档模式

重构：说出那个证明行为保持不变的门禁并在修改前后运行它。文档：证明文档面确实发生了变化、链接/示例仍然可解析，并且每个被移动的声明都锚定到代码或过期声明清单——参见上面的清单。当文档描述的是生成输出时，重新生成并对比，而不是直接编辑生成页面。

## 使用内置的规划器与记录检查器

该辅助工具是无依赖的 Python 3。它从不执行项目命令，也从不编辑文件。画像 schema 见 [repo-profile.md](references/repo-profile.md)，JSON 记录 schema 见 [record-and-verdict.md](references/record-and-verdict.md)。

```bash
SKILL_DIR="<path-to-change-verification>"

# Select checks from the repository profile and changed paths/risk flags.
python3 "$SKILL_DIR/scripts/verify_plan.py" plan --repo . \
  --changed src/notes.ts --changed tests/notes.test.ts --changed docs/usage.md \
  --mode change

# Validate a structured verification record; exit 0 only when coherent.
python3 "$SKILL_DIR/scripts/verify_plan.py" check verification.json
```

`plan` 按最便宜优先的顺序打印选中的检查，并附上匹配的路径/标志理由，然后列出它有意未选择的昂贵检查。如果仓库没有 `.change-verification.json`，检查其包脚本、Makefile/justfile、CI 配置、测试文档以及 AGENTS/CONTRIBUTING 文件，然后依据参考文档写一份小画像。绝不猜测命令：画像把真实的仓库命令映射到改动路径和风险标志。当语义风险从路径上看不出来时，传入风险标志（例如 `--flag config` 或 `--flag shared-seam`）；由画像决定该标志触发哪些检查。

如果规划器没有选中任何东西，不要宣称已验证。要么画像存在缺口，要么变更没有匹配任何已知检查；明确记录下来。

## 判定记录

将以下内容写入最终回复、PR/变更说明或 issue 评论（或由 `check` 校验的 `verification.json`）。保持简洁并以证据为基础：

```markdown
Verification: verified
Change: Add titleMax truncation to formatNote
Proof: added test in tests/notes.test.js (failed before, passes after); command: npm test -- tests/notes.test.js
Checks:
- [unit] `npm test` -> pass: 12 tests passed
- [typecheck] `npm run typecheck` -> pass: exit 0
- [lint] `npm run lint` -> pass: exit 0
Residual risk: none
```

```markdown
Verification: not verified
Change: Add archiveAfterDays default to config
Issue: BUG-142
Proof: unit proof for default 30 is red before/green after; integration not available
Checks:
- [unit] `npm test` -> pass: 11 tests passed
- [contract] `npm run verify:contracts` -> pass: exit 0
- [integration] `npm run test:integration` -> fail: ACME_API_TOKEN is not set
Not verified:
- integration check did not run; live config loading is unproven
Residual risk: environment-specific config loading could fail
Next step: set ACME_API_TOKEN and rerun `npm run test:integration`
```

判定规则：

- `verified` 要求每项必需检查和证明都通过；任何必需检查都不得失败、跳过或不可用。低风险的残余风险仍可明确列出。
- `not verified` 必须在 `Not verified` 中列明每个失败/未运行的要求，并给出具体的下一步。绝不用“大概能用”、“除了 CI 都完成了”或“应该没问题”之类更软的说法代替判定。
- 缺陷修复要包含仓库跟踪器中的 `Issue: <id>`（没有使用跟踪器时可用 PR/变更 ID）；无论使用哪种跟踪器，都要把证据附加到对应 issue/工作项上，并在验证通过前保持其打开。
- 使用检查器期望的确切状态字符串（`verified` / `not verified`）；JSON 字段与校验规则见 [record-and-verdict.md](references/record-and-verdict.md)。

## 护栏

- **证明必须能够失败。** 修改前后都通过的测试不能证明缺陷被修复。在可行时要针对未修复代码运行复现/证明。
- **最小充分 ≠ 隐藏风险。** 不要跳过能够观察到变更行为的检查；如果它不可用，就说 `not verified`。
- **绝不为了让检查变绿而削弱检查或测试。** 要修复代码，或纠正确实错误的预期，并记录该改动。
- **一个事实，一个归宿。** 阅读仓库现有的测试文档和门禁；不要凭空发明平行命令、重复覆盖率战役，或复述其他技能的方法。
- **按影响范围升级，而不是按焦虑升级。** 共享接缝、契约、配置、schema、跨包搬运和发布才值得聚合门禁；局部内部编辑不值得。
- **用证据闭环。** 每条声明都指向一个命令/结果或具体的观察；受阻的验证要附带下一步。

## 参考文档

- [verification-design.md](references/verification-design.md) —— 按变更类型划分的证明模式、缺陷修复/复现配方、升级与边界情况失败模式。
- [docs-change-checklist.md](references/docs-change-checklist.md) —— 仅文档与文档面变更清单：已交付状态声明、文档面、链接、生成文件、计数基线与判定模板。
- [repo-profile.md](references/repo-profile.md) —— `.change-verification.json` schema、风险标志、任意仓库/语言的映射、辅助 CLI 参考。
- [record-and-verdict.md](references/record-and-verdict.md) —— 记录 JSON schema、校验规则、示例与 Markdown 判定模板。

脚本：`scripts/verify_plan.py`（规划器 + 记录检查器）；`scripts/selftest.py`（确定性自测——在改动任何脚本/schema 之后运行）。

评估：`evals/evals.json` 描述了针对 `evals/fixtures/notes-app/` 中那个小型 Node ESM 仓库的、基于固定夹具的任务；运行任务前先复制夹具，永不编辑已入库的夹具。在仓库根目录运行 `python3 tools/se_harness.py check` 进行仓库校验。

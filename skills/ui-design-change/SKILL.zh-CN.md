[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# UI 设计变更

**一次 UI 设计变更是横跨三层的同一份契约：信息模型、设计源和视觉语言。让三者保持一致，然后给出证明。**

大多数 UI 返工源于以下三类缺口之一：

- 界面凭空造出一个架构和 API 并不拥有的实体、字段、状态或操作；
- 原型图或设计文档说一套，而应用和界面清单说另一套；
- 一种局部风格方言（原始色值、内联宽度、一次性徽章）在设计系统之外自行漂移，即便 token 同步检查仍然通过。

本技能组合现有的设计、浏览器与验证工具。它不替代美学探索技能、构建后对账审计，也不替代仓库自身的检查。它保持仓库中立：在 `.ui-design-change.json` 中一次性描述项目真实的来源、负责人和命令，然后让工作流和内置规划器来为变更路由。

## 何时使用

在以下场景中，用于**单个面向用户的设计变更**：

- 新增或修改界面、面板、表格、表单、字段、操作、对话框、导航项或信息架构规则。
- 原型图、组件样本、设计文档、token、主题、组件或视觉状态发生变化。
- 有人询问 UI 是否与架构/领域模型或设计系统一致，或原型图与应用是否一致。
- 你即将宣告一次 UI 变更完成或可提交评审。

以下情况请改走其他路由，不要重复实现：

- 没有现有契约的新视觉方向或美学探索 → 使用 `frontend-design`，然后在实现之前把选定的方向记录到设计系统、原型图和 token 中。
- 构建后的设计⇄代码偏差审计或决策对账 → `design-code-reconcile`。
- 浏览器交互、渲染后的无障碍、响应式或视觉 QA → `webapp-testing` 以及仓库的浏览器测试命令。
- 保持行为不变的组件/结构性清理波次 → `refactor-programme`。
- 单次变更的最终证明选择与判定 → `change-verification`；本技能提供其设计专属门禁，然后记录判定。

## 三道门禁

| 门禁 | 它回答的问题 | 它留下的证据 |
|---|---|---|
| **1. 信息模型** | 每个界面、字段、操作和状态是否都映射到架构拥有的实体、归属、能力和 API 操作？ | 界面→实体/能力/端点映射、已阅读的架构来源、合规决策、模型/契约检查结果 |
| **2. 原型图与设计源** | 参考设计源、界面清单/IA 及所属文档是否随变更一起移动，且使用了正确的负责人和同步方向？ | 更新后的原型图/样本/设计文档 + 清单/IA、手改与同步的说明、原型图漂移检查 |
| **3. 风格一致性** | 变更是否在每一个受影响的主题和状态中复用了已记录的视觉语言，而不是新增局部方言？ | token/原语/主题证据、更新后的设计系统文档/token/原型图、风格/无障碍/预算检查结果 |

除非三道门禁全部通过，否则设计变更不算已验证。原型图同步检查通过只能证明机械共享的事实一致；它并不能证明设计变更完整、一致或有架构支撑。

## 工作循环

1. **界定变更并阅读画像。** 用一句话说出用户可见的变更。阅读 `.ui-design-change.json`，获取架构来源、API/契约来源、IA/界面清单、原型图/设计源、设计系统、共享事实负责人和真实命令。如果仓库没有画像，检查其设计文档、清单、原型图工具、样式文件和脚本，并依据 [repo-profile.md](references/repo-profile.md) 创建一份（或用 `scripts/design_plan.py profile init --repo .` 脚手架生成一份入门配置，再用 `scripts/design_plan.py profile --repo .` 做体检）。绝不猜测命令。
2. **在动像素之前运行信息模型门禁。** 将每个受影响的界面、区域、字段、操作和状态映射到领域实体与归属、能力以及读/写 API 操作。以架构/组件设计、领域模型、API 契约/OpenAPI 和 IA/清单作为来源。检查标签是否符合通用语言、派生值是否注明其来源/新鲜度、缺失值是否未被画成零，以及禁用/隐藏操作是否与能力模型一致。如果 UI 需要某个架构并不拥有的实体、字段、关系、状态、能力或端点，**停下来**：记录该缺口以及需要先行完成的架构/设计/API 变更。不要实现仅存在于 UI 的平行模型。
3. **更新原型图及所属设计源。** 为每个共享事实（token、界面标识、端点/归属/状态、文案/i18n、对话框/状态、IA 表）确定唯一负责人。仅在文档规定的方向使用同步工具，然后手工编辑同步不到的内容、全局状态、对话框、主题、标记和组件样本，设计源与应用两边都要改。当界面、导航分组、实体映射或设计规则发生变化时，更新所属设计/IA 文档。同步工具是契约检查器，而不是生成器。
4. **使用设计系统实现。** 复用现有的 token、字体角色、表面/层级、共享原语、主题和状态规则。不要新增局部颜色、原始尺寸、圆角、内联样式或重复的配方。如果契约确实缺少某个 token 或原语，要有意识地将其加入每个主题块和原型图，在设计系统中加以记录，并说明原因。如果确实需要新的美学方向，先用 `frontend-design` 探索，然后在交付前把选定的方向记录在案。
5. **选择并运行最省事的充分检查。** 使用 `scripts/design_plan.py plan`，传入改动路径和语义风险标志。按最便宜优先的顺序运行选中的模型/契约、单元、类型检查、风格、原型图、无障碍、浏览器/e2e 与文档检查。只有当画像表明共享接缝、架构/API 契约、主题契约或发布面发生移动时，才升级到聚合门禁。如果有必需检查失败或无法运行，该变更不算已验证。
6. **记录判定。** 在最终回复或 `outputs/design-change.md` 中写入 Markdown 记录（也可选写入由 `check` 校验的 JSON 记录）。包含确切的一行 `Verification: verified` 或 `Verification: not verified`、信息模型映射、原型图更新、风格证据、带结果的检查、残余风险，以及在受阻时写明 `Not verified:` 原因和具体的下一步。

## 选择最小证明

| 变更面 | 需新增/运行的最小设计证明 | 不要条件反射地做 |
|---|---|---|
| 新界面或导航/IA 变更 | 界面→实体/能力/端点映射、清单/IA 文档 + 原型图更新、模型/契约检查、定向 UI 测试、风格/原型图/无障碍检查 | 上线一个其实体或端点未被架构/API 定义的路由 |
| 现有界面上新增字段、列、操作或状态 | 确认该字段/操作存在于架构/API 中；更新界面 + 测试 + 原型图；运行风格/无障碍检查 | 凭空创造客户端派生值或仅存在于 UI 的状态 |
| 仅原型图/设计源变更 | 更新所属设计文档/原型图/样本；运行原型图/文档/链接检查；确认没有实现漂移 | 运行无关的应用 e2e，或声称已交付的 UI 发生了变化 |
| token、主题或共享组件变更 | 更新每个受影响的主题块 + 原型图/样本 + 设计系统文档；运行风格、无障碍、预算/一致性以及对受影响界面的检查 | 因为缺少 token 而新增原始颜色或一次性类名 |
| 仅文案、标签或状态变更 | 更新所属文案/i18n 源和原型图；确认状态仍与 API/能力事实一致 | 只改一个面，而原型图和文档仍保留旧措辞 |
| 无障碍或响应式变更 | 定向组件测试、无障碍 lint/检查，在流程需要时进行浏览器走查；若规则变化则更新设计契约 | 把静态 lint 当作全部证明 |
| UI 要求的架构/API 变更 | 停止 UI 实现；记录缺失的模型/端点/能力及下一步；先更新架构/设计/API | 只在前后端或原型图中加入该概念 |

**升级规则：** 只有当共享的架构或 API 契约、主题/token 系统、界面清单契约或公共设计面发生移动时，才运行聚合/完整检查链。当跳过了某个昂贵的门禁时，要说明它是否可能掩盖本次变更中的缺陷；如果可能，判定就是 `not verified`。

## 使用内置的规划器与记录检查器

该辅助工具是无依赖的 Python 3。它从不运行项目命令，也从不编辑文件。画像 schema 见 [repo-profile.md](references/repo-profile.md)，记录 schema 见 [record-and-verdict.md](references/record-and-verdict.md)。

```bash
SKILL_DIR="<path-to-ui-design-change>"

# Scaffold a starter profile from detected docs/commands, then doctor it.
python3 "$SKILL_DIR/scripts/design_plan.py" profile init --repo .
python3 "$SKILL_DIR/scripts/design_plan.py" profile --repo .

# Select design checks from the repository profile and changed paths/flags.
python3 "$SKILL_DIR/scripts/design_plan.py" plan --repo . \
  --changed src/ui/screens.mjs --changed src/ui/render.mjs \
  --changed tests/unit/render.test.mjs --changed docs/mockups/portal.html \
  --mode design

# Validate a Markdown or JSON design-change record; exit 0 only when coherent.
python3 "$SKILL_DIR/scripts/design_plan.py" check design-change.md --plan plan.json
python3 "$SKILL_DIR/scripts/design_plan.py" check design-change.json --plan plan.json
```

`plan` 会打印三道设计门禁及其所属源文件、按最便宜优先排序并附理由的选中检查、共享事实负责人，以及被有意排除的昂贵检查。如果某道门禁没有来源或检查，应把它视为需要补齐的画像缺口，而不是跳过该门禁的许可。

`profile` 是画像体检：它检查 schema、门禁/负责人源文件是否存在、层级引用、不可达的 `when` 条件、各门禁的检查覆盖，以及可静态验证的命令目标（包脚本、本地脚本路径、Makefile/just 目标），全程不执行任何东西。`profile init` 依据检测到的文档、负责人和仓库命令写出入门用的 `.ui-design-change.json`；编辑其中的占位符并重新运行体检，确认无误后再依赖它。

`check` 按内容/后缀自动识别 Markdown 与 JSON（可用 `--format md|json` 覆盖）。它用同一套规则校验两种格式，拒绝含糊其辞的判定措辞，并在提供 `--plan plan.json`（由 `plan --json` 保存的输出）时，确保每个选中的检查都以相同命令出现，且没有任何被计划明确否决的检查被声称为通过或失败。

## 判定记录

将下面的内容写入最终回复、PR/变更说明或跟踪器评论（也可保存为 `design-change.md` 或 `design-change.json` 以便用 `check` 校验）：

```markdown
Verification: verified
Change: Add Last active column to Users screen and mock-up
Information model: Users -> User (user:read) via GET /api/users; lastActiveAt is defined in docs/domain-model.json and docs/openapi.json; compliant.
Mock-up: docs/mockups/portal.html Users table updated by hand; tokens/screen identity unchanged; verify:mockup passed.
Style: reused Table and MissingValue primitives and existing tokens in light/dark themes; verify:style and lint:a11y passed.
Checks:
- [model] `npm run verify:model` -> pass: Users maps to User, user:read, GET /api/users
- [unit] `npm run test:unit` -> pass: 9 tests passed
- [style] `npm run verify:style` -> pass: exit 0
- [mockup] `npm run verify:mockup` -> pass: tokens and screen identity match
Residual risk: none
```

```markdown
Verification: not verified
Change: Add Team workspaces screen
Information model: blocked — docs/architecture.md and docs/openapi.json define no Workspace entity, capability or endpoints; a UI-only workspace model would create a parallel truth.
Mock-up: not updated; waits on the architecture/API contract.
Style: not assessed; no visual contract until the model is approved.
Checks: none
Not verified:
- Workspace entity, ownership, capabilities and archive endpoint are absent from the architecture and API.
Residual risk: none beyond the missing model; no UI code was changed.
Next step: add Workspace to the architecture/domain model and OpenAPI (list/archive operations and capability), approve the design decision, then update the IA/manifest, mock-up and UI and run the selected checks.
```

判定规则：

- `verified` 要求信息模型合规、原型图/设计源已更新或明确不适用、风格一致性已确认，且每项必需检查均通过。任何必需检查都不得失败、跳过或不可用。
- `not verified` 必须在 `Not verified` 中列明每个失败、未运行或因架构受阻的条目，并给出具体的下一步。绝不用更软的说法替代判定。
- 当仓库使用 issue/工作项跟踪器时，把记录附加到对应的 issue/工作项上，并在变更验证通过之前保持该项打开。
- 使用检查器期望的确切状态字符串（`verified` / `not verified`）；Markdown/JSON 字段规则、校验行为和 `--plan` 交叉检查见 [record-and-verdict.md](references/record-and-verdict.md)。

## 护栏

- **架构拥有模型。** UI 和原型图消费领域模型与 API 契约；它们不创造平行实体、状态或派生事实。如果模型缺少某些东西，把它记录为一次架构变更，而不是前端的发明。
- **同步检查不是设计评审。** token/界面标识同步可以通过，而标记、状态、文案和局部样式仍在漂移。要显式地更新并检查未同步的面。
- **风格一致性是契约，而不是偏好。** 优先复用现有 token 和原语；当契约必须变更时，在所有地方一并变更（所有主题、原型图、样本、文档）并记录该决策。
- **一个事实，一个负责人。** 不要把同一事实复制到多个无人管理的地方；使用画像中的负责人映射，并仅沿文档规定的方向同步。
- **组合，而非重复。** 美学探索属于 `frontend-design`，浏览器 QA 属于 `webapp-testing`，构建后对账属于 `design-code-reconcile`，结构收敛属于 `refactor-programme`，最终证明/判定属于 `change-verification`。
- **用证据闭环。** 每条声明都指向一个文件、命令结果或具体观察；受阻的工作要附带下一步以及仓库跟踪器中的 issue/工作项引用。

## 参考文档

- [design-change-loop.md](references/design-change-loop.md) —— 三道门禁的深度检查清单、按变更类型的操作手册、同步/归属规则与失败模式。
- [repo-profile.md](references/repo-profile.md) —— `.ui-design-change.json` schema、任意技术栈的来源/负责人映射，以及辅助 CLI 参考。
- [record-and-verdict.md](references/record-and-verdict.md) —— Markdown 与 JSON 记录 schema、校验规则、示例和计划交叉检查。

脚本：`scripts/design_plan.py`（规划器、画像体检/初始化、Markdown+JSON 记录检查器）；`scripts/selftest.py`（确定性自测——在改动任何脚本/schema 之后运行）。

评估：`evals/evals.json` 描述了针对 `evals/fixtures/tiny-portal/` 中那个小型 Node ESM 仓库的、基于固定夹具的任务；运行任务前先复制夹具，永不编辑已入库的夹具。在仓库根目录运行 `python3 tools/se_harness.py check` 进行仓库校验。

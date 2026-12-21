[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# 覆盖率计划

**覆盖率告诉你哪些行为没有人执行过，但它不告诉你哪些行为没有人检查过。** 一行代码可以被一个只调用不断言的测试“覆盖”；一个分支可以被一个从未走到关键条件的夹具“覆盖”。把百分比当作探照灯，而不是分数。

本技能是一套计划，而不是一段配置片段：诚实地度量，设定**两个**数字（一个目标和一个下限），接入一个不能被悄悄降低的门禁，然后在行为可观察的接缝处编写测试来填补缺口。

## 何时使用，何时不使用

在以下情况使用：

- 没有覆盖率数字，或者数字不可信（“它说 80%，但 bug 还是不断上线”）。
- 有人下达了目标（“把我们弄到 90%”），需要在不把测试套件变成表演的前提下让它落地。
- 重构后覆盖率回退，或者门禁变红而没人知道那是真实的漏洞还是代码移动导致的。
- 团队正在 Vitest/V8、Istanbul、c8、Jest、Bun、Codecov 或变异测试器之间做选择，想要的是权衡取舍而不是厂商宣传页。
- 新代码不断在无测试的情况下合入，而全局百分比纹丝不动。

**不要**用它来：

- 编写一个恰好能提高数字的单个测试。那是[缺口分析](references/gap-analysis.md)步骤，而且需要先有目标。
- 做没有仓库可度量的纯工具基准测试。从 [typescript.md](references/typescript.md) §1 中选工具然后停下即可。
- 证明断言是有意义的。覆盖率表示“执行过”；变异测试表示“断言过”。它们互补，不能互相替代。

## 计划的形态

| 阶段 | 产出 | 阅读 |
|---|---|---|
| 0. 范围 | 对“什么算源码，什么因为生成、内置或仅类型而被排除”的书面回答 | [process.md](references/process.md) §1 |
| 1. 基线 | 在干净工作树上测得的单一数字，附带工具、版本和日期 | [process.md](references/process.md) §2 |
| 2. 目标 | 每个代码类别的基于风险的**目标**，以及当前工作树实际能达到的**下限** | [process.md](references/process.md) §3 |
| 3. 门禁 | 棘轮 + 分母检查 + 补丁覆盖率，接入 CI | [process.md](references/process.md) §4 |
| 4. 行动 | 缺口报告 → 行为测试 → 提交缺陷 → 提高下限 | [gap-analysis.md](references/gap-analysis.md) |
| 5. 报告 | 改进了什么、仍排除了什么，以及这个数字看不到什么 | [process.md](references/process.md) §6 |

可运行的工具位于 [`scripts/`](scripts/)。它零依赖，读取大多数覆盖率工具已经能输出的便携格式对：一个 `coverage-summary.json`（逐文件的行/分支/函数/语句计数）和一个 `lcov.info`（行命中与分支结果）。这对文件就是接缝——任何能产出它们的工具都可以被同样地门禁。

## 不可妥协的事项

1. **度量交付的源码，而不是仓库。** 测试文件、夹具、生成代码、内置依赖、构建产物和仅类型模块要么扭曲分母，要么让数字随无关改动而波动。把包含/排除规则写下来；后来的读者必须能判断为什么某个文件不在其中。
2. **一个不会失败的门禁只是仪表盘。** 它必须以非零状态退出，在 CI 中运行，并且既检查总数也检查差异。没有人会因它阻塞的百分比终将衰减。
3. **下限自动上升；只有经过显式审核的操作才能下降。** 配置文件中的阈值可以随拉低覆盖率的改动在同一个提交里被调低。一个提交进仓库的棘轮，加上 `--update`（提高）/ `--force`（降低，需附理由），能让下降变得可见。
4. **补丁覆盖率是止血的门禁。** 一个 47k 行的仓库会一直停在“83%”，而一个新写的 200 行适配器未经测试就上线了。要问的是*新增的可执行行*，不是文件，也不是总数。
5. **绝不用购买的方式换取覆盖率。** 不要无断言的调用，不要为了到达某一行而测试私有辅助函数，不要没有理由的 `ignore` 注释，不要为了图表好看而排除难测的模块。这些做法每一样都在提高数字、降低信息量。
6. **没有让数字翻转的测试，就没有测到那个东西。** 添加测试后，重新度量具体的行或分支。如果它没有变化，要么测试走了另一条路径，要么该行不可达——两者都是发现，而不是需要掩盖的失败。
7. **补覆盖时发现的缺陷也是交付物。** 提交它、修复它，并保留回归测试。覆盖率行动之所以能发现真实 bug，恰恰是因为它逼着人阅读未测试的分支。
8. **代码移动后重新建立基线，并加以说明。** 拆分文件会改变分母。代码移动时降低下限是合理的；行为失去测试时则不合法。提交信息必须说明属于哪一种。

## 两个数字

大多数覆盖率计划失败是因为只有一个数字。**目标**是代码应该达到的地方；**下限**是今天绝不能回退的地方。把两者混为一谈意味着第一个提交就是红的，有人会禁用门禁，目标便成了摆设。

| | 目标 | 下限（棘轮） |
|---|---|---|
| 它是什么 | 某个代码类别的目标值 | 已度量的基线，强制执行 |
| 谁负责 | 工程负责人 / 所有者 | 门禁 |
| 可以低于另一个吗？ | 可以，起初可以 | 不可以——只能上升 |
| 使用者 | `coverage-gaps`、规划 | `verify-coverage`、CI |
| 典型值 | 行 90 / 分支 85 | 当前工作树测得的任意值 |

一个基于风险的默认值，不是普适定律：

| 代码类别 | 行 | 分支 | 原因 |
|---|---|---|---|
| 资金、认证、授权、数据丢失 | 95 | 90 | 缺陷是不对称的；分支就是缺陷 |
| 请求路径、适配器、解析器 | 90 | 85 | 常见目标；行为可达 |
| CLI、UI、格式化 | 80 | 75 | 界面宽广，断言成本高 |
| 胶水 / 组合根 | 实测值 | 不按文件设门禁 | 由集成测试覆盖，而非单元测试 |
| 生成、内置、仅类型 | 排除 | 排除 | 不是我们该测的；计入就是撒谎 |

**当基线远低于目标时分阶段采用。** 不要在第一天就把下限设成目标。

1. 度量，修正范围，把下限提交在真实基线处。
2. 在目标值（90/85）处添加**补丁**门禁。新代码不再让情况恶化。
3. 对风险最高的包开展行动，每当某个包跨过阈值就提高它的下限。
4. 只有当每个包都达到目标时，*包*的下限才等于目标。

## 快速开始：TypeScript + Vitest

完整手册——V8 与 Istanbul 对比、monorepo、路径别名、装饰器、Bun、Jest、c8——见 [typescript.md](references/typescript.md)。简版：

```bash
# 1. Install the provider pinned to the installed test runner, not a floating major.
pnpm add -D @vitest/coverage-v8@$(node -p "require('vitest/package.json').version")

# 2. Copy the scripts into the project (they are dependency-free ESM).
mkdir -p scripts/coverage
cp <skill>/scripts/*.mjs <skill>/scripts/*.json scripts/coverage/

# 3. Describe the scope once.
cp <skill>/scripts/coverage.config.example.json coverage.config.json

# 4. Measure. The first run is the baseline; do not judge it yet.
pnpm vitest run --coverage
node scripts/coverage/verify-coverage.mjs --update

# 5. Gate it.
node scripts/coverage/verify-coverage.mjs          # ratchet
node scripts/coverage/verify-coverage-diff.mjs --base origin/main
node scripts/coverage/coverage-gaps.mjs            # what to test next
```

```jsonc
// package.json
{
  "scripts": {
    "coverage": "vitest run --coverage",
    "verify:coverage": "vitest run --coverage && node scripts/coverage/verify-coverage.mjs",
    "verify:coverage-diff": "node scripts/coverage/verify-coverage-diff.mjs",
    "coverage:gaps": "node scripts/coverage/coverage-gaps.mjs"
  }
}
```

CI 需要为补丁门禁提供基础引用（`fetch-depth: 0`，或平台等价配置）。模板——配置、阈值文件、GitHub Actions 任务、PR 检查清单——见 [templates.md](references/templates.md)。

## “完成”是什么样子

- 提交了 `coverage.config.json`，其包含/排除规则经得起评审者的推敲；以及一个 `coverage-thresholds.json`，其中的 `$comment` 说明何时测得的。
- `verify:coverage` 在 `main` 上为绿；只要任何下限未达标、某个被度量的文件没有下限，或某个源文件不在报告中，运行就变红。
- `verify:coverage-diff` 在 PR 上为绿，只度量**新增可执行**行（90/85；PR 新建的文件为 80）。
- 缺口报告给出的是行号而不只是百分比，且行动按风险而非按最大文件排序。
- 每个下限都达到或高于目标，或者有书面理由说明为何没有。
- 行动中发现的缺陷都带着回归测试关闭，而不只是一个提交信息。

## 参考资料

- [process.md](references/process.md) —— 范围、基线、目标、棘轮规则、CI 顺序、行动循环、报告、其他语言。
- [typescript.md](references/typescript.md) —— Vitest/V8 与 Istanbul 对比、c8、Jest、Bun、monorepo、source map、别名、装饰器，以及让 TS 数字失真的陷阱。
- [gap-analysis.md](references/gap-analysis.md) —— 把未覆盖的行和部分分支转化为行为测试；分类；完整示例；反模式。
- [templates.md](references/templates.md) —— 配置、阈值、CI、PR 检查清单、基线报告。

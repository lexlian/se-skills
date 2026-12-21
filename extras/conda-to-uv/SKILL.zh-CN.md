[English](SKILL.md) | 简体中文

> 本文件是 `SKILL.md` 的简体中文译文；规范的技能元数据（名称、触发描述、许可证、版本）以英文原文的 YAML frontmatter 为准。

# conda → uv 迁移

迁移不是“运行 `uv init` 再重新装一遍东西”。它是一次可逆替换：旧环境一直工作，直到你能证明新环境与它等价，然后才删除旧环境。

难点在于**环境迁移会静默失败**。缺失的依赖通常表现为没人执行过的代码路径里的 `ImportError`，而不是安装错误。`uv sync` 无论你声明的依赖是否描述了代码实际导入的内容，都会打印一份干净的摘要。因此下面的工作流围绕三件事构建：趁旧环境还能工作时采集基线，声明代码真正需要什么，然后比较行为。

在进入阶段 2 之前先阅读 [references/gotchas.md](references/gotchas.md)——其中的每一条都是曾产生过看似合理、实则悄悄损坏的迁移环境的失败模式。

## 阶段 0 —— 在动任何东西之前先清点

弄清存在什么。运行以下命令并保留输出；稍后你会与它做差异比较。

```bash
conda env list                       # find the env; note the exact name
conda run -n <env> python -V         # the interpreter version you must preserve
conda run -n <env> pip freeze > /tmp/conda-freeze.txt
conda list -n <env>                  # conda-channel packages too, not just pip
du -sh "$(conda info --base)/envs/<env>"
```

`scripts/conda_inventory.sh <env>` 会完成以上所有内容，外加两项常被遗忘的检查：

- **外部引用。** 一个“只被这个项目使用”的环境往往并非如此。在计划删除它之前，用 grep 检查 shell 启动文件、CI 配置、launchd/systemd 单元、IDE 运行配置以及兄弟仓库中对该环境名的引用。
- **可编辑安装。** `conda run -n <env> pip show <pkg>` 可能揭示项目自身以 `-e git+…` 方式安装；这告诉你该环境实际服务于哪个克隆。

还要回答：**这个环境能否从项目声明的依赖复现？** 把 `pip freeze` 与 `pyproject.toml` 对比。两个方向的差异都重要——见阶段 2。

## 阶段 1 —— 采集行为基线

趁 conda 环境仍然工作的时候做这件事。没有它，“验证一切正常”就会退化为“导入没有崩溃”。

采集三类信号：

1. **测试结果。** 运行完整测试套件并原样保存摘要行。
   ```bash
   conda run -n <env> python -m pytest -q > /tmp/baseline-pytest.txt 2>&1; tail -5 /tmp/baseline-pytest.txt
   ```
   如实记录失败和跳过。保留一个预先存在的失败是成功的迁移；因为疏忽而“修好”一个预先存在的失败，意味着比较不再是同口径的。

2. **一个确定性产物。** 项目产出的任何东西：生成的文件、CLI 报告、渲染文档、模型输出。固定每个输入和随机种子，在 conda 环境中运行它，并保留字节内容。
   ```bash
   conda run -n <env> python scripts/generate.py --seed 0 --out /tmp/baseline.wav
   shasum -a 256 /tmp/baseline.wav
   ```
   如果输出是数值型的但不是位稳定的（不同的 BLAS、GPU 非确定性），就用容差进行比较：最大绝对差、Pearson r，或对数组按合理精度取整后的哈希。现在就以书面形式确定容差，而不是在你看到差异之后。

3. **包集合。** 阶段 0 得到的 `/tmp/conda-freeze.txt`。

如果某个测试套件**无法**运行（缺少外部数据、磁盘未挂载、模型受许可证限制），在最终报告中明确说明。不要让无法运行的套件被读成通过——见 [references/verification.md](references/verification.md#when-a-suite-cannot-run)。

## 阶段 2 —— 诚实地声明依赖

pyproject 是迁移的契约。在写锁文件之前先把它弄对。

**用声明来核对导入。** 这是捕获真实 bug 的步骤。从项目自身的包和脚本中提取所有顶层导入，减去标准库和第一方模块，然后检查剩下的每个名称是否都由某个已声明的依赖提供。任何缺失的名称之前都是被 conda 环境碰巧满足的，在干净安装时会出问题。

```bash
# top-level imports across first-party code
grep -rhoE '^\s*(from|import)\s+[A-Za-z0-9_.]+' --include='*.py' <pkg_dir> scripts/ \
  | awk '{print $2}' | cut -d. -f1 | sort -u
```

包名与导入名并不总是一致（`scikit-learn`→`sklearn`、`huggingface-hub`→`huggingface_hub`、`mlx-lm`→`mlx_lm`），所以要用已安装的发行版来核实可疑条目，而不是靠猜。

**区分 extras 与依赖分组。** 它们是不同的东西，消费者也不同：

| 所在位置 | 谁需要它 | 由谁安装 |
|---|---|---|
| `[project.dependencies]` | 该包的每一位用户 | 总是安装 |
| `[project.optional-dependencies].<extra>` | 选择启用某项功能的用户 | `pip install pkg[extra]` / `uv sync --extra` |
| `[dependency-groups].<group>` | 参与*开发*这个项目的人 | `uv sync`（针对 `dev`）或 `--group` |

运行时依赖属于 `dependencies`；测试/lint/一致性工具属于依赖分组。如果现有的 extra 是你日常开发循环的一部分，就让某个分组指向它，这样 `uv sync` 会安装它而不重复列表：

```toml
[dependency-groups]
dev = ["my-package[parity]"]
```

这种自引用会解析到该包自己的 extra；你得到单一事实来源，并且 `pip install -e ".[parity]"` 对 pip 用户继续有效。

**把直接依赖固定到你验证过的版本。** 不这样做，第一次 `uv lock` 会悄悄升级所有东西，你采集的每个基线都变得无关紧要。

```toml
[tool.uv]
constraint-dependencies = ["torch==2.15.0", "transformers==5.22.2", "numpy==2.4.6"]
```

约束会固定直接依赖，同时允许传递依赖自行解析。以后想升级时，一次删除一个约束，并且是有意为之。

**让 `requires-python` 诚实。** 如果已安装的某个版本已经需要更新的解释器（numpy 2.4 和 transformers 5.x 都要求 ≥3.11），那么 `>=3.10` 的下限会让 `uv lock` 失败或被迫走第二个更旧的解析分支。把下限设为你验证过的集合实际支持的版本，并在提交信息中说明这一变化——它会改变已发布的元数据。

**当项目受平台限制时限制平台。** 对于 MLX、Metal 或其他仅限 darwin 的技术栈，`environments = ["sys_platform == 'darwin'"]` 可以让锁文件保持小巧，并防止解析项目永远无法加载的 wheel。

## 阶段 3 —— 锁定并同步

```bash
uv python pin 3.11          # writes .python-version; use the conda env's version
uv lock                     # resolve; commit the resulting uv.lock
uv sync                     # create .venv exactly as the lock describes
```

`uv sync` 会移除不在所选 extras/分组中的包，所以如果用户在运行过 `uv sync --extra parity` 之后执行裸的 `uv sync`，会丢掉 torch。要在源头用默认分组（阶段 2）来防止这种情况，而不是指望每个人都记得加标志。

## 阶段 4 —— 证明等价

三类信号，全部三类，无一例外：

```bash
# 1. package parity — normalizes PEP 503 names, ignores the project itself
uv pip list --format=freeze > /tmp/uv-freeze.txt
python <skill>/scripts/compare_envs.py /tmp/conda-freeze.txt /tmp/uv-freeze.txt

# 2. test parity — compare against the saved baseline, not against "green"
uv run pytest -q | tail -5

# 3. artifact parity — byte-identical, or inside the tolerance you decided on
uv run python scripts/generate.py --seed 0 --out /tmp/uv.wav
shasum -a 256 /tmp/baseline.wav /tmp/uv.wav
```

然后做两项结构性检查，以捕获正常路径掩盖的问题：

- **从锁文件重建。** `rm -rf .venv && uv sync --frozen` 必须只使用 `uv.lock` 和缓存就能成功——如果需要交互式解析，说明锁文件不完整。重建后重新运行一次产物检查，确认重建的 venv 仍然等价。
- **构建发行包。** `uv build` 并检查 wheel：所有子包都在，`Requires-Dist` 显示了你刚添加的依赖。声明了但没打进包（或反之）的依赖只会在这一步暴露。

在最终摘要中以表格形式报告结果，包括任何你无法验证的内容及原因。

## 阶段 5 —— 退役旧环境

只有在阶段 4 通过，并且阶段 0 的外部引用检查干净之后：

```bash
conda env remove -n <env> -y
conda env list | grep -c <env>       # expect 0
```

度量你实际节省了什么。当包管理器与缓存共享磁盘块时，`du -sh .venv` 会高估成本；诚实的数字来自文件系统：

```bash
df -k . | tail -1                    # free blocks on the venv's volume
rm -rf .venv
df -k . | tail -1                    # delta = real cost of the venv
uv sync --frozen                          # restore; this also re-proves the lock
```

在 APFS 上，`uv` 会从缓存克隆文件，所以一个 1.4 GB 的 venv 可能只占用约 50 MB 的真实磁盘，而逻辑大小相近的 conda 环境会占用其全部大小。这个差异才是“能否节省空间”的实际答案，值得用这些数字来陈述。

**不要**把 `uv cache prune` 或 `uv cache clean` 作为迁移流程的一部分运行。Prune 会在任何其他 uv 进程运行时阻塞在缓存锁上（另一个仓库正在同步、某个 `uv run` 服务器、编辑器的语言服务器），看起来就像卡死。把它作为单独的后续步骤提出。

## 阶段 6 —— 文档与提交

更新那些告诉人和代理如何搭建项目的文件：`README.md` 安装章节、`AGENTS.md` / `CLAUDE.md`、CI 配置，以及任何启用 conda 的 `.devcontainer` 或 Dockerfile。在示例中把 `.venv/bin/python foo.py` 替换为 `uv run python foo.py`。

只提交迁移本身。如果工作树中还包含无关的进行中工作，暂存你的改动片段而不是整个文件：

```bash
cp README.md /tmp/README.wip            # save the WIP version
git show HEAD:README.md > README.md     # start from the committed version
# re-apply only the migration edits, then:
git add README.md
cp /tmp/README.wip README.md            # restore WIP; it stays unstaged
```

属于迁移提交的文件：`pyproject.toml`、`uv.lock`、`.python-version`，加上文档更新。`uv.lock` 不是可选项——没有它，迁移不可复现，下一次 `uv sync` 会自由地重新解析。

## 报告

结尾说明：改了什么、等价性证据（包差异、测试比较、产物哈希）、带度量方式的磁盘前后对比、任何未验证的内容及原因，以及用户必须自行运行的后续事项（缓存清理、CI 矩阵改动、在具备缺失数据的机器上重新运行测试套件）。

评估：`evals/evals.json` 描述了一个基于夹具的迁移任务，作用于 `evals/fixtures/sample-project/` 中的小型 Python 项目；运行任务前先复制夹具，绝不编辑已提交的夹具。在仓库根目录运行 `python3 tools/se_harness.py check` 进行仓库验证。

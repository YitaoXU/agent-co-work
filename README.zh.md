[English](README.md) | 中文 | [概览网页](https://yitaoxu.github.io/agent-co-work/)

# agent-co-work

## 目录

- [开始之前](#开始之前)
- [启动第一个协调员](#启动第一个协调员)
- [接下来做什么](#接下来做什么)
- [常用说法](#常用说法)
- [席位](#席位)
- [模式](#模式)
- [目录布局](#目录布局)
- [工作原理](#工作原理)
- [Agent 参考](#agent-参考)
- [致谢](#致谢)

一套可移植的 human-in-the-loop 多智能体协作套件：每个关键决策由你把关，其余工作交给同一项目上的多个 agent CLI（`claude`、`codex`、`agy`）协同完成；运行于 macOS 或 Linux，依赖 [Herdr](https://herdr.dev/download/)（`hc`）、Python 3.9+ 和 `git`。

每个 agent 作为命名席位运行在持久的 Herdr 标签页中，状态存为纯文本文件（`cowork/` 记录、`output/` 证据），由单个纯标准库 Python CLI（`cowork/cw`）按 kit 技能把关（worker 用 [cowork-worker](skills/cowork-worker/SKILL.md)，协调员另加 [cowork](skills/cowork/SKILL.md#task-loop)）。任意席位都可用任意受支持的 CLI，单 CLI 配置同样可用。

**你的角色：** 确定 Direction，批准 Plan 与每个 Brief，裁决重大问题和 Wrap-up，并对高风险操作（删除、移动数据、破坏性 Git、未授权发布或关闭协调员终端）给出同意。Agent 负责起草、派工、执行、审查、记录与交接 - 执行者和审计员从不暂存或提交。

**你会得到：**
- **批准与风险关卡：** 未批准 Brief 时 `cw start` 拒绝启动；审查按风险从协调员检查、执行者测试扩展到全新会话审计与 GPU 早期关卡。
- **结论优先的证据摘要：** 工作席位附文件路径汇报；协调员读完证据后给出简短的结论优先 Wrap-up。
- **长程协作连续性：** 每项目一位协调员（其上只有你；研究型项目可加一个研究席位），配合带摘要交接、`cw lock` 独占资源队列、离开模式，以及记录与经验归纳。

<p align="center"><img src="guide/workflow.zh.svg" alt="agent-co-work 运行流程图：Direction、Plan、Brief、执行、Wrap-up 五阶段卡片，上半为你的决策，下半为 Agent 步骤，含 Wrap-up 回到 Brief 的下一任务回环与底部高风险操作同意提示条" width="100%"></p>

## 开始之前

使用 macOS 或 Linux。**你无需自己运行 `cw` 或 Python**：与协调员讨论工作、审阅计划并确认修改即可。

1. **安装 [Herdr](https://herdr.dev/download/)。** Apple silicon macOS 可下载 [DMG](https://releases.herdr.dev/app/Herdr.dmg)，将 Herdr 拖入 Applications。macOS 或 Linux 也可运行安装器：

   ```sh
   curl -fsSL https://releases.herdr.dev/app/install.sh | sh
   ```

   打开 Herdr 终端，检查 `hc --version`，确保 `~/.local/bin` 在 `PATH` 中（或使用自定义的 `HC_INSTALL_DIR`）。macOS 的终端隐私权限应授予 **Herdr Core**；已有 Herdr.app 权限不会自动转移。
2. **安装并登录至少一个 agent CLI：** `claude`、`codex` 或 `agy`。它就是你的协调员；只装一个也可以，协调员会检测已安装 CLI，再从可用项中推荐席位。
3. **安装 `python3` 3.9+ 和 `git`**（macOS 可通过 `xcode-select --install` 获取）。
4. **GitHub 访问：** 无需额外凭据；公开 kit 通过 HTTPS `git clone` 安装，不需要 GitHub 密钥。

## 启动第一个协调员

打开 Herdr，点击标签栏的 **`+`**，选择项目文件夹。在新标签页中启动协调员 CLI：

```sh
claude
```

要用其他 CLI，把 `claude` 换成 `codex` 或 `agy` 即可。会话命名可选（Claude Code：`claude -n yyyymmdd-coordinator`）。然后粘贴下方协调员提示词，填写 `<project description>`。

### 协调员提示词

```text
在这个项目中安装或升级 agent-co-work。若 ~/.agent-co-work 不存在，运行：
git clone https://github.com/YitaoXU/agent-co-work.git ~/.agent-co-work
然后阅读 ~/.agent-co-work/skills/cowork-init/SKILL.md 并按步骤执行；安装或升级后，
加载已安装的 cowork 技能（有 skill 工具则用工具，否则阅读 .agents/skills/cowork/SKILL.md），
并使用以下描述准备本项目的 Direction 和 Plan。

<project description>
目标：
当前状态：
关键文件夹与文档：
首先要做的事：
```

## 接下来做什么

- **初始化新项目：** 协调员依次确认：席位（保留根据已安装 CLI 推荐的默认值，或逐个调整为 `agent model effort [life]`）；安装计划（应用前确认席位表、文件计划和 kit SHA，应用后核对安装后的 SHA）；可选的服务器指南（`docs/server.md`）；顾问审阅 Plan 和 Brief 的方式（`always` / `ask` / `auto` / `off`：每次审阅、每次询问、按条件审阅、仅应要求审阅）；Direction 和 Plan，随后是每个 Brief。
- **升级已有项目：** 告诉现有项目的协调员**升级（upgrade）**，审阅它展示的升级计划与 kit SHA，确认后再应用，并核对安装后的 SHA 与已确认计划一致。
- **请求讨论或研究席位：** 请协调员打开一个（可指定 agent），切换到它告知的 Herdr 标签页直接交流。讨论席位只在你要求时编辑项目文件；结束时告知它，由它汇报（研究席位见[模式](#模式)）。
- **批准 Brief 与决策：** 在每个任务启动前批准 Brief，裁决上报的重大问题，并审阅简短的结论优先 Wrap-up。需要你决定的内容统一放在消息末尾加粗的 **▶ 需要你决定** 块中；已完成且无待你决定事项的任务会自动关闭，并告知你已关闭。
- **离开期间继续工作：** 离开前一次性批准队列计划，回来后阅读结构化摘要 - 详见[模式](#模式)。

## 常用说法

直接用自然语言对协调员发送即可（你无需自己运行 `cw`）：

- **查看当前待办：** `现在有哪些事需要我处理或拍板？当前有哪些任务在运行？`
- **新建项目：** `新建项目 <name>，目标是 <goal>，请先起草 Direction 和 Plan。`
- **打开讨论席位：** `就 <topic> 打开一个讨论席位（可选：指定用 <agent>），启动后告诉我标签页名称。`
- **研究模式：** `为 <project> 开启研究模式：创建并启动研究席位，告诉我标签页名称，你留在后台。`
- **离开模式：** `我将离开 <time>，请准备离开队列、完整 Brief，以及出发前需要我一次性回答的问题。`
- **协调员交接：** `现在做一次协调员交接（保持原席位，或切到备用协调员），让继任者复述当前状态摘要。`
- **冷接管（在新协调员标签页中）：** `从旧标签页 <name> 冷接管，不要唤醒旧会话；先总结状态与待决事项；未经我确认不要关闭旧标签页。`
- **关闭已结束终端：** `关闭已结束的席位终端 <name>（若是旧协调员标签页，我同意关闭）。`
- **切换模型：** `列出使用 <旧模型> 的席位（本项目或所有项目），等我确认后切换到 <新模型>。`
- **升级套件：** `升级本项目的 agent-co-work：先展示升级计划和 kit SHA，等我确认后再应用。`

## 席位

任意席位都可运行任意受支持的 CLI（`claude`、`codex` 或 `agy`）；Claude、Codex 或 agy 均可单独使用，协调员会只用你已安装的 CLI 提出推荐席位表。每格依次列出 `agent model effort life`。

| seat | 职责 | 纯 Codex | agy + Codex | Claude + agy + Codex（默认配置） |
|---|---|---|---|---|
| `coordinator` | 与你沟通、制定计划、派工并验收 | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` | `claude claude-opus-5-5 high long` |
| `coordinator-alt` | 主协调员 token 不足时接手 | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` |
| `advisor` | 审阅并提方案，引证事实 | `codex gpt-6.2-astra xhigh short` | `agy gemini-4-neon-xhigh xhigh short` | `agy gemini-4-neon-xhigh xhigh short` |
| `worker-heavy` | 跨模块、不明确或关键路径工作 | `codex gpt-6-astra high long` | `codex gpt-6-astra high long` | `codex gpt-6-astra high long` |
| `worker-light` | 明确的（含按已冻结设计实现）单模块、机械或批量工作 | `codex gpt-6.1-sol max long` | `codex gpt-6.1-sol max long` | `codex gpt-6.1-sol max long` |
| `worker-text` | 文档、翻译等非代码文本工作 | `codex gpt-6.1-sol max long` | `agy gemini-4-neon-xhigh xhigh long` | `agy gemini-4-neon-xhigh xhigh long` |
| `auditor` | 全新会话检查高风险改动 | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` |
| `discussion` | 在独立标签页中直接与你讨论 | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` | `claude claude-opus-5-5 high long` |
| `research` | 研究模式：与你讨论科学问题，拥有 ideas 与计划文档 | 同 `discussion` | 同 `discussion` | `claude claude-opus-5-5 high long` |

<p align="center"><img src="guide/seats.zh.svg" alt="agent-co-work 详细席位协作图：展示你、协调员（含交接）、顾问、执行者（重型、轻量、文本）、审计员与按需 discussion 讨论席的协作与风险分档审查" width="100%"></p>

> **提示：** `codex` 或 `agy` 协调员需要在沙盒外运行 `hc` 和 `git`，弹出相应权限提示时请批准。

## 模式

三种工作方式；告诉协调员即可切换。

- **普通模式：** 与协调员对话，由它规划、派工并汇报（见上方流程）。
- **研究模式：** 面向研究型项目。让协调员“开启研究模式”：它创建研究席位、告知标签页名称，然后留在后台。你在该标签页与研究席位讨论科学问题；它拥有 `ideas` 和计划文档，直接阅读证据，并仅在三个事件用 `cw report` 通知协调员（计划新增 Decisions 条目、计划达到 `ready-for-brief`、最终 readout）。计划的 Decisions 只记科学与设计；你把 Plan/Brief 批准交给研究席位，由协调员记录（协调员需要你做的每项决定，包括失败与预算，都经研究席位用你的语言如实转达并逐字带回你的回答，仅在没有在线研究席位时才直接联系你）。两个席位都可交接：新协调员会告知在线的研究席位，后者重发未送达的报告；研究席位接近上下文上限时交给接任的研究席位，后者在新标签页向你问好。研究模式下协调员席位在下次交接时换用较轻的配置（由你选择 Neon，仅在装有 agy 时提供，或 Sonnet），结束该模式时恢复。普通项目只需协调员。详见 [cowork-research 技能](skills/cowork-research/SKILL.md)。
- **离开模式：** 离开期间按你预先批准的队列推进（[cowork-away 技能](skills/cowork-away/SKILL.md)）。两种模式都可发起；在研究模式下，由研究席位把你的请求和你的 **go** 原话转给协调员。
  - **离开前：** 告诉协调员大致离开时间并一次性回答全部问题。协调员准备带完整 Brief 的任务队列、预设答案、按名称预先授权的操作与资源上限；你说一个 **go** 即可批准整个计划及其中的全部 Brief。
  - **离开期间：** 走同一套普通任务流程（派工、审查、审计、收尾），只是批准来自你事先批准的计划，而非实时提示。不再向你提问：预设答案自动执行并记入日志；遇到未预见的重大问题或未预先授权的高风险操作，只挂起受影响的单个任务，其余独立任务继续推进。定时检查照常运行，到预计返回时间时只收尾当前步骤，不再启动新任务。
  - **回来后：** 一份结构化摘要（**已完成（Done）**、**已代为决定（Decided for you）**、**当前阶段（Current phase）**、**待处理（Still pending）**），再列出仍需你裁决的事项。

<p align="center"><img src="guide/away.zh.svg" alt="离开模式流程图：离开前、离开期间与回来后三张双半卡片，上半为你的角色，下半为 Agent 步骤，底部提示未预见重大问题或未授权高风险操作仅挂起该任务、其余任务继续" width="100%"></p>

## 目录布局

安装 agent-co-work 会在你的代码旁加入协作记录、输出目录与可选的计划文档。默认情况下 Git 跟踪代码、数据与长期维护的 `docs/`，首次 `cw init` 会将 `/cowork/`、`/output/`、`/.scratch/`、`/.tmp/` 与 `/.worktrees/` 加入 `.gitignore`。

```text
<project>/
├── AGENTS.md                            # 项目规则 + 带标记的 cowork 指令块
├── docs/                                # Git 跟踪：日常指南、设计、已接受结论
│   ├── plans/<project>/                 # 编号计划与长 Brief（含 README 索引）
│   └── archive/                         # 过时文字稿的带日期汇编
├── cowork/                              # Git 忽略：本地协作状态
│   ├── cw, cwlib/, kit-version          # CLI、模块与模板、已安装 kit 提交
│   ├── seats.tsv, coordinator.addr      # 席位表；<project|*> <t-id> <name> 地址表
│   ├── README.md                        # 自动生成的活跃/近期记录总览
│   ├── projects/<project>/              # 按项目分组（无项目时为 _misc）
│   │   ├── README.md                    # Direction、Plan、Resources、Decisions
│   │   ├── history.md, INDEX.md         # 归档的历史决策；自动生成的索引
│   │   └── <yyyymmdd>/<task>.md           # 任务与步骤记录
│   ├── locks/                           # 串行化的独占资源锁文件
│   └── lessons/                         # 每日 Wrap-up 经验与提炼总览
├── output/<project>/<yyyymmdd>/<task>/  # Git 忽略：结果、审计发现、log.md
├── .scratch/                            # Git 忽略：主机本地操作回执
├── .tmp/                                # Git 忽略：可丢弃临时文件（不可引用）
└── .worktrees/                          # Git 忽略：隔离任务检出（合并时移除）
```

记录位于 `cowork/projects/<project>/<yyyymmdd>/<task>.md`（目录依次取任务的 project、父任务的 project，否则 `_misc`），创建后不再移动；`cw index` 生成每个项目的 `INDEX.md`。在 `AGENTS.md` 中写一行 `cowork-outputs: <template>` 可覆盖默认输出路径；Brief 明确指定的路径始终优先。忽略的证据留在本地，需要你自己的备份策略；`.tmp/` 和 `.worktrees/` 不是持久的（先导出必要证据，合并时移除 worktree）。规则与完整路径表见[记录布局](guide/reference.zh.md#记录布局与-git-工作流)。

各类文件的生命周期、建议长度和历史位置见 [归纳技能](skills/cowork-consolidate/SKILL.md)。

## 工作原理

<details>
<summary>核心概念、批准关卡与 Git 协作</summary>

### 核心概念

- **项目（Project）**：记录在 `cowork/projects/<name>/README.md` 中的长期工作（Direction、Plan、Resources、Decisions），由协调员维护；独立任务可不关联项目。**任务**（`kind: task`）：以用户决策收尾的工作单元，启动前须由你批准，多个已批准任务可并行。**步骤**（`kind: step`）：任务内部的工作（评审、实现、审计、修复）；协调员会话使用 `kind: seat`。完整定义见 [cowork 技能](skills/cowork/SKILL.md)。
- **席位（Seats）**：`cowork/seats.tsv` 中定义的命名角色（`coordinator`、`coordinator-alt`、`advisor`、`worker-heavy`、`worker-light`、`worker-text`、`auditor`、`discussion`、`research`），将各角色映射到 agent CLI、模型、推理强度（effort）、生命周期（`short` 子终端或 `long` 无父终端），以及可选的带引号额外 CLI `args`。

Git 规则：保留一条主干，验收通过的步骤由协调员提交，发布只走 Decisions 授权的路径；详见 [Git 工作流](guide/reference.zh.md#记录布局与-git-工作流)。

</details>

在 Herdr 中成功启动席位后，每个项目根目录会启动一个无需模型的监听器（用 `cowork/cw status` 查看其终端）。席位持续等待输入、报错或意外退出时，它会通知当前协调员。依次运行 `cowork/cw watch stop` 和 `cowork/cw watch start --notify-only` 可切换到只通知、由人处理提示的模式。

## Agent 参考

协调员命令、安装与升级细节、席位参数、讨论席位机制、资源与锁、记录与交接、无 Herdr 模式、故障排查、命令参考、已知限制与仓库布局见 [guide/reference.zh.md](guide/reference.zh.md)。

## 致谢

agent-co-work 构建于 [Herdr](https://herdr.dev/)（`hc`）之上，每个席位依赖的持久终端、agent 启动与消息传递均由它提供。agent-co-work 是独立项目，与 Herdr 无隶属关系，亦未获其背书，且不捆绑 Herdr：请从 Herdr 官网并按其条款安装。它所驱动的 agent CLI（`claude`、`codex`、`agy`）均为各自所属方的产品。本项目采用 [Apache-2.0](https://github.com/YitaoXU/agent-co-work/blob/main/LICENSE) 许可证。

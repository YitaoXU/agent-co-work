[English](reference.md) | 中文 | [README](../README.zh.md)

# Agent 参考

## 协调员执行的命令

这些是协调员的命令参考：在项目根目录，以沙盒外的正常权限运行。你只需审阅并确认产生的计划。

```sh
# 首次安装：仅克隆一次；已有固定发布 clone 时更新。
git clone https://github.com/YitaoXU/agent-co-work.git ~/.agent-co-work
git -C ~/.agent-co-work pull --ff-only
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6.3-astra:high:long
# 确认席位表与计划后，原样重复选定的 --seat 参数：
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6.3-astra:high:long --apply
cowork/cw lint

# 已有安装：先生成计划，确认后再应用。
cowork/cw upgrade
cowork/cw upgrade --apply

# 仅在旧 cw 没有 upgrade 命令时使用旧版引导：
git -C ~/.agent-co-work pull --ff-only
python3 ~/.agent-co-work/bin/cw init --upgrade
# 确认后：
python3 ~/.agent-co-work/bin/cw init --upgrade --apply
cowork/cw lint
```

- `upgrade --kit <dir>` 可指定其他发布 clone（默认 `~/.agent-co-work`）；计划与应用需使用同一选项。
- `--seat` 的 `=` 后恰好接四个字段。
- 可选 `args` 在安装后用 `cw seat set --args='...'` 配置；不得在整个席位上设置 `-a never`。

## 安装细节

- 固定在 `~/.agent-co-work` 的发布 clone 供所有目标项目共用。
- 新项目中，协调员会克隆或更新 `~/.agent-co-work`、阅读 `cowork-init` 技能、检测可用 CLI 和模型、用 `python3 ~/.agent-co-work/bin/cw` 安装、用 `cowork/cw lint` 核对版本，并加载已安装的 `cowork` 技能（有 skill 工具则用工具，否则阅读 `.agents/skills/cowork/SKILL.md`）。
- 升级使用 `cowork/cw upgrade`（调用发布 clone 当前 CLI 与资源），完成后同样加载已安装的 `cowork` 技能。
- **席位**：根据已安装 CLI 查看[选择席位](#选择席位)与[席位](../README.zh.md#席位)（含单 CLI 示例）。首次安装前可向 `init` 传入 `--seat <seat>=<agent>:<model>:<effort>:<life>`（可重复）覆盖默认席位，确认计划后原样追加 `--apply`。用 `cowork/cw seats` 查看席位表。
- **Kit 版本**：首次安装的计划显示 `kit: to <sha>`，版本变化的升级显示 `kit: from <old|unknown> to <sha>`（未变时不显示）。首次安装或升级写入单行 `cowork/kit-version`，含完整 HEAD 提交与去除 HTTPS 凭据的 origin URL。
- **Lint 版本与状态行**：`cowork/cw lint` 输出已安装版本供核对；无告警错误时输出 `Caps OK.`，长度或重复行提示显示 `Validation OK; <n> over guideline.`，Git 提示单独以 `git advisory (trunk=...)` 输出且不计入 `<n>`。
- 普通 `init` 保留旧项目版本状态（含缺失的版本文件），使用 `--upgrade` 才记录发布版本；`init` 对 kit 检查仅告警，`upgrade` 拒绝脏或开发仓库。
- **首次 `init` 创建的文件**：`cowork/cw`、`cowork/cwlib/`、`cowork/.gitignore`、`cowork/kit-version`、`cowork/seats.tsv`、`cowork/coordinator.addr`、`cowork/projects/_misc/<today>/coordinator.md`、`cowork/projects/_misc/INDEX.md`、`cowork/README.md`、`cowork/lessons/README.md`，以及缺失时的 `docs/README.md`（含 `--upgrade`，沿用磁盘大小写）。
- **技能与指令块**：将六个技能（`cowork`、`cowork-worker`、`cowork-init`、`cowork-seat`、`cowork-consolidate`、`cowork-away`）复制到 `.claude/skills/` 和 `.agents/skills/`，向 `AGENTS.md` 追加带标记的常驻核心区块，并在缺失时向 `CLAUDE.md` 添加 `@AGENTS.md`。
- **根目录 `.gitignore`**：首次安装追加缺失的 `/cowork/`、`/output/`、`/.scratch/`、`/.tmp/`、`/.worktrees/`（去除行尾空白后，带或不带根锚点均算存在）。安装后的普通 `init` 和 `--upgrade` 逐字节保留根 `.gitignore` 并在缺默认项时提示。旧安装中不带锚点的 `cowork/` 会连带忽略 `.agents/skills/cowork/` 和 `.claude/skills/cowork/`，手动改为 `/cowork/` 即可跟踪技能。
- **幂等与 `--upgrade` 范围**：普通 `init` 保留标记块外项目文字，全部就绪时输出 `nothing to do`。`python3 ~/.agent-co-work/bin/cw init --upgrade`（随后 `--upgrade --apply`）仅刷新 `cowork/cw`、`cowork/cwlib/`、`cowork/kit-version`、`cowork/.gitignore`、复制的技能和 `AGENTS.md` 标记块。
- **嵌套 `cowork/.gitignore`**：来自 `templates/cowork-gitignore`，固定五项——`/.watch.lock`、`/.watch-start-*`、`/.coordinator.flock`、`/.monitors/`、`/.inbox/`。升级计划按缺失列 `create`、字节不同（含非 UTF-8）列 `replace`、一致列 `unchanged`；符号链接在写入前拒绝。
- **首次安装的计划目录脚手架**：从随附模板创建 `docs/plans/README.md` 与 `docs/plans/brief-template.md`。先不区分大小写查找顶层 `docs`：无则用 `docs/plans/`；唯一非符号链接目录则列出一次，若无 `plans` 子条目（不区分大小写）则沿用其磁盘大小写（如 `Docs/plans/`）。已有 `plans` 条目静默跳过；多匹配、文件/符号链接或列目录出错时提示一次并跳过。安装后的普通 `init` 和 `--upgrade` 不触及这些文件，缺失或跳过时提示一次。
- **`cw project new <name>` 的计划目录 README**：仅当存在唯一可读非符号链接 `docs`、其下存在唯一可读非符号链接 `plans` 且无同名项目条目时（均不区分大小写）创建 `<name>/README.md`，沿用两级磁盘名称，与 `cowork-outputs:` 无关；否则仍创建项目记录、不改 plans 并打印提示。
- **使用服务器的项目**：`cowork-init` 的可选步骤询问 [templates/server.md](../templates/server.md) 占位符，经用户确认后保存至 `docs/server.md`（或项目声明的文档路径），不覆盖已有文件，并在 `AGENTS.md` 标记块外添加指针；硬件信息在沙箱外探测前保持未验证。

### 环境要求

- **宿主系统（macOS / Linux / POSIX）**：`bin/cw` 无条件导入 `fcntl` 并使用 `fcntl.flock` 串行化资源锁；不支持原生 Windows Python。
- **Python 3.9+**：仅使用标准库；`bin/cw` 无第三方依赖。
- **Herdr（`hc`，已测试 0.1.22）**：用于实时启动、审批、状态查看、汇报与交接；离线记录管理与命令预览时不强制要求。
- **Agent CLI（`claude`、`codex`、`agy`）**：只需安装 `cowork/seats.tsv` 或单任务覆盖配置中实际用到的 CLI，不要求全部安装——纯 Claude 配置只需 `PATH` 中有 `claude`（纯 Codex 配置只需 `codex`）。
- **`git`**：用于克隆和更新 GitHub 发布仓库、识别发布版本，以及通过 `cw new --worktree` 创建隔离工作树。安装后的记录管理命令无需 Git。

### 升级细节

- `cowork/cw upgrade` 校验发布 clone，执行 `git pull --ff-only`（失败重试一次，沿用 Git 上游语义），并展示升级计划与 SHA。
- 用户确认后，`cowork/cw upgrade --apply` **不再次拉取**，直接应用当前 clone 并运行新安装的 `cw lint`。每次计划或应用都对 clone 的 Git 目录加排他锁直至资源读取完成（并发调用打印一行等待提示并阻塞，不创建锁文件）。审阅至应用期间保持共享 clone 不变；旧版 CLI 与直接 Git 更新不使用此锁，须错开运行。
- 对照确认的计划核对安装 SHA。升级刷新 CLI、内嵌模板、复制的技能（移除已退役的 `research` 技能文件并保留旧 `research` 记录可读）、版本记录、`cowork/.gitignore` 与 `AGENTS.md` 标记块，同时保留席位、任务记录、协调员地址、根 `.gitignore` 及标记块外项目文字。
- **升级后重启监听器**：当 `cw status` 提示重启监听器时再手动重启（`cw watch start` 与 `cw monitor add` 复用旧版监听器时也会打印同一单行告警；升级绝不自动重启监听器）。托管监听器先运行 `cowork/cw watch stop` 再运行 `cowork/cw watch start`（保留原 `--notify-only`）；非托管／前台监听器无法用 `cw watch stop` 停止，须手动中断并按原模式重启。
- **调高 `draft_wait` 之前**：每个项目都必须先升级并重启其监听器（旧版监听器使用较短发送超时，且 `cw compact` 要求本版本重启后的监听器）。
- **升级拒绝与回退**：kit 文件缺失、非 Git 根目录、开发仓库、脏或未跟踪文件、项目安装不完整或两次拉取失败都会停止升级。两次拉取失败后提示等待重试（若有他项目在升级）或在沙盒外重试（若阻止网络或 `.git` 写入），并打印精确的 `init --upgrade` 回退命令。旧 CLI 缺少 `upgrade` 时先用上方旧版命令一次。
- 2026 年 11 月至 12 月迁移的路径，可在相应项目的 `cowork/projects/MOVED.tsv` 中按旧引用查找。

### 使用 Herdr 应用

- 打开 Herdr，用标签栏 `+` 在项目目录打开终端，启动协调员 CLI 并粘贴[协调员提示词](../README.zh.md#协调员提示词)。
- Herdr 技能说明（`hc --skill` 约 `22.2 KB`、`herdr-app --skill` 约 `14.7 KB`）严格按需加载：常规操作只用 `cw` 与基础 `hc ls/get/read/send/keys`，仅在 `cw` 外排查 Herdr 时用 `hc --skill`，仅在明确 UI 布局请求时用 `herdr-app --skill`。
- `cowork/cw start` 将调用方的 `herdr.space=<id>` 传给 `hc run` 而不设 `herdr.tab`，在同一空间开新标签页。长席位用 `--no-parent`；短席位用 `--parent <caller t-id>`，仅在 `COWORK_NO_WATCH != 1` 且活跃监听器持有 `cowork/.watch.lock` 时追加 `--no-notify`（其余情况保留 Herdr 父终端回退通知）。
- 首次 `init --apply`、已送达启动（含交接）、`handover --accept` 与 `cw rebind` 通过 `herdr-app` 按终端 ID 与 space/tab 标签命名匹配的前端 tab（已同名不变；新后台 tab 最多查 3 次、间隔 0.1 秒；单次 5 秒超时；失败非致命）。空调用方名先取 hc title，再回退 `<today>-coordinator`（init）或 `<yyyymmdd>-<task>`（接管）。
- `agy` 走 run -> wait -> 发送任务，无开场轮次或 `/rename` 按键；Codex 保留 `/rename` 按键流程。
- `agy` 调用方会话名在首次 init/接管（hc 识别为 agy）或查询自身任务且记录终端匹配 `HC_TERMINAL_ID` 时（含 `cw report`，每次最多一次），通过本地 `UpdateConversation` 同步。需同时有 `ANTIGRAVITY_LS_ADDRESS`（仅回环 host:port：localhost、127.0.0.1、::1 或 [::1]，端口 1–65535）、`ANTIGRAVITY_CSRF_TOKEN` 与 `ANTIGRAVITY_CONVERSATION_ID`；禁代理与重定向，限时 2 秒，错误非致命。启动或交接子席位不重命名调用方自身会话。

## 选择席位

- `templates/seats.tsv` 的默认三 agent 表仅作示例（单／多 CLI 预设见[席位](../README.zh.md#席位)）。任何席位可用任意受支持适配器（`claude`、`codex`、`agy`）及对应模型与 effort。
- 可选第六列带引号 `args`（`-` 或省略表示无）提供额外适配器参数，按 shell 风格引号拆分（内层引号保留空格，不执行 shell 展开）原样追加到 argv。
- **探测与确认**：协调员先在沙盒外检测已安装 CLI 与模型（`command -v claude codex agy`、`agy models`、`codex debug models`、Claude 别名），只用已安装项提出推荐表（含 `worker-text` 与 `discussion`），提示缺失 CLI 并提供单 CLI 配置。用户选择保留默认／调整席位（`agent model effort [life]`）；Claude 协调员用问题工具（每次 ≤4 问），其余在聊天中询问，确认后应用。
- **effort 指南**：Claude 为 `low`、`medium`、`high`、`xhigh`、`max`；agy 级别相同且嵌入模型名（如 `gemini-4-neon-high`），需保持一致；Codex 视模型而定（查本机列表）。不选 `ultra`（自动委派子 agent）；未列出值保持未验证。以上为探测指南而非硬编码校验。
- **旧席位兼容**：既有项目保留 `coder-heavy` / `coder-light` 行与记录，升级不迁移。缺少模板默认席位时回退内嵌默认行，可用 `cw seat set` 追加自定义。
- **机器默认席位**：存于 `${COWORK_CONFIG_DIR:-~/.config/agent-co-work}/seats.tsv`（五列）。在沙盒外按[机器席位预设](../skills/cowork-init/SKILL.md#machine-seat-presets)七种组合保存确认后的表格；首次 `init` 复制可读默认值（否则用模板），`init --seat` 覆盖项目配置；应用 `init`/`upgrade` 将绝对路径去重登记到同目录 `projects` 文件（不可写或 `COWORK_NO_REGISTER=1` 时跳过）。升级提示与默认值差异，日常命令在项目内解析席位。
- **按名称更新席位**：`cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` 全部名称非空且不重复才写入；省略 `life` 保留各席位原生命周期。
- **按模型切换**：`cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...']` 仅预览显式使用旧模型的行，加 `--apply` 写入。两命令均保留注释、同适配器沿用参数、切换适配器打印并清除旧参数（`--args=-` 清空）、在调用方记录追加一行 `State`，并列出需重启生效的运行中／阻塞记录（排除任务级 `agent:` 覆盖）。
- **跨项目切换**：在沙盒外加 `--all` 预览机器默认、已登记项目、局部参数、受影响记录及 `*` 协调员；`--apply` 更新当前项目与五列机器默认，向在线同伴 `*` 协调员发送本地应用命令、为离线项目打印命令，缺失目录标 `missing (skipped)`。
- **单任务 agent 覆盖**：向 `cowork/cw new` 传 `--agent <agent>:<model>:<effort>[:<life>]` 或运行 `cowork/cw set <taskfile> agent=<agent>:<model>:<effort>[:<life>]`（`agent=-` 恢复默认；省略 `life` 继承席位）。同适配器保留席位 `args`，切换适配器省略席位 `args` 而任务 `args:` 仍生效。
- **单任务额外参数**：`cw new ... --args='-a never'` 或 `cw set <taskfile> 'args=-a never'` 将任务参数追加于席位参数后（`args=-` 仅清任务参数；缺字段视为空；shell 风格引号无展开；`args: --label "run # 1" # comment` 保留引号内 `#`）。无人值守参数仅放在需要的任务上。
- **按任务主要工作选席**：`worker-light`（装 Codex 时默认 `codex gpt-6.1-sol xhigh long`）为单模块、机械性、批处理、例行运行及早期验收后监控的默认席位；`worker-heavy` 仅用于跨模块、核心算法或关键路径。
- **热缓存复用与合批**：每条工作线保持一名粗粒度主责执行者，在热缓存窗口内串联跟进与窄幅修复（`claude` 约 `60m`/`1h`；`codex` 约 `30m`，约 `25-30m` 内串联；`agy` 波动，实测约 `20-30m` 存活、约 `38m` 失效且大上下文偶发短间隔淘汰，勿假定严格 `5m` TTL）。将本地准备与评审合批为一个阶段（GPU/主机阻塞时不做逐叶微派发），完成空闲后及时 `cw set <taskfile> status=closed --ack` 关闭。
- **下游与验收后交接**：下游短缓存／`agy` 席位（如 `worker-text`）待上游输入就绪再启动，在单热窗口内连续完成并 `closed --ack`。长任务通过早期验收后，例行监控与数据回传交由 `worker-light` step（不用 `agent:` 覆盖）接管监控。
- **Brief 明确度**：`worker-text` 可用轻量 shell 命令做格式转换或渲染图表，其 Brief 写明来源、交付物与读者（必要时附示例）；`worker-light` 的 Brief 列出每个要改的文件。新项目 Plan 表用 `Seat` 列（合并行填 `-`），仅偏离默认时在 Summary 说明。
- **轻量工作四级路由**：按成本从低到高选用符合条件的路由，绝不借无父任务 step 或 advisor step 绕过审批（保留既有 advisor 模式、具名文件与工作席位义务，不新增 `ephemeral` 类型）：

| 层级 | 边界 |
|---|---|
| **直接查询（Direct）** | 单次有界、已授权的查找、计数或定位（附来源作答）。协调员直接编辑上限仍为 1–3 个小型文档/记录，不改代码/测试。 |
| **热执行者（Warm owner）** | 同一获批问题与风险级别；在已有热执行者上串联探测并汇总单份结果。有实测延迟收益时可按下方规则使用获批有界只读辅助子代理。 |
| **轻量 `cw`（Lightweight `cw`）** | 已批准父任务下的有界绿档工作需独立可恢复负责人：`cw new <id> --kind step --parent <name> --seat worker-light`，记录内写输入、预算与验收，走正常启动/Wrap-up/汇报/关闭。 |
| **完整 `cw`（Full `cw`）** | 新范围、代码归属、较大黄档改动、红档关卡、共享资源、长作业或独立/面向用户角色（保留完整审批与角色检查）。 |

### 有界只读辅助子代理边界（Claude、Codex、AGY）

外层 `cw` 掌握**全部**权威；内层 CLI 辅助子代理严格按需启用（默认 `0`），仅可通过 Brief 中 `Budget limits` 行的显式条款授权（见 [templates/brief-template.md](../templates/brief-template.md)，例如 `local readers <=2 total, <=2 concurrent, 90 s, 12k combined tokens, read <paths> only; stop & join before handover/close`）。

- **外层 `cw` 权威**：独立非作者红档 `auditor` 与人工关卡、独占锁/GPU 持有者、长作业与 `cw monitor`、持久化写入者、权限升级审批、`coordinator` 与面向用户的 `discussion`。工作席位的辅助子代理**绝不可**独立验证其父任务。
- **内层辅助子代理（按需，默认 `0`）**：仅限严格有界的只读本地代码检索、文档/日志提取或无副作用微检查；父席位核验引用、汇总并单次汇报。**严禁**：文件编辑、二次派生、worktree、网络访问、锁操作、后台作业、审批、联系用户或 `cw` 写操作。
- **配额与计账**：协调员在派发前分配空闲 **Agent** 槽位，确保 `active seats + outstanding helper reservations <= global Agent cap`（含并发竞争父席位），不额外授予任务线、worktree 或资源额度。子代理引导、缓存、输出、重试、审批、汇总、耗时与费用按最严约束一次性计入父任务。
- **生命周期与证据**：交接或关闭前停止并回收全部辅助子代理，未确认终止前不确定槽位继续占额。在父任务现有证据中按 `parent task / child ID / source@revision:lines or command+exit / finding / usage` 记录并保留分歧。

| CLI / 运行时 | 原生辅助能力（当界面暴露且获准时） | 契约与优雅回退 |
|---|---|---|
| **Claude** | `Agent` | 相同只读契约；绝不按品牌推断能力 |
| **Codex** | 原生子代理（native subagents） | 相同只读契约；绝不按品牌推断能力 |
| **AGY** | `invoke_subagent` | 相同只读契约；绝不按品牌推断能力 |
| **无原生辅助能力的 CLI** | 无 | 同一工作席位顺序执行相同的有界检查 |

- **回退与部分失败**：工具缺失、委派禁用、范围不清、权限/边界无法强制、余量不足或不支持取消时，同一工作席位顺序执行，绝不静默启动替代席位。部分失败时保留已核验结果，仅在剩余预算内补做缺失部分。
- **三档审计与红档专属审计员边界**：领域与 GPU 代码严格留在项目本地（`cw` 无 GPU 调度器），绝不重跑已通过审计或运行。**反模式禁令**：禁止按次打包、封存、托管、回执或 GO 放行单；新输入/配置/预算不算新基建。作业直接运行已提交项目入口+配置并设软性任务预算：

| 审计档位 | 变更边界 | 校验规则 |
|---|---|---|
| **绿档（Green）** | 通过已提交项目入口+配置的运行（含新输入、新参数或新预算） | 执行者自检；仅在数据丢失、外部进程/文件冲突或对外发布时升级 |
| **黄档（Yellow）** | 默认关闭开关、用户已批准的行为改动、普通代码、文档与计划 | 执行者定向测试 + 协调员审阅 diff 与测试（不启全新审计员） |
| **红档（Red）** | 正式主结论/主表或未经批准的默认行为核心合并 | 强制**非作者** `auditor`（至多 `1` 轮审查 + `1` 轮复核；发现转为测试而非新关卡）+ 人工关卡 |

- **审计员最小资料包**：`auditor` 仅限红档且必须非作者（至多 `1` 轮审查 + `1` 轮复核；发现转化为测试而非新增关卡）。只提供最小资料包（`git diff`/提交区间 + SHA/依赖 + 证据路径，严禁全仓/历史扫描）。
- **任务 / Agent / 资源三维并发与离席模式**：在 `cowork-away` `Limits:` 与项目协议中区分三轴——**任务并发（Task concurrency）**（独立主线）、**Agent 并发（Agent concurrency）**（活跃席位/worktree 与 token 消耗）、**资源并发（Resource concurrency）**（项目自管硬件/GPU 分配与 `cw lock`）。离席模式下已批准绿档运行自动推进，绝不临时发明新关卡、新审计或新签核（硬问题标 `BLOCKED` 挂起并继续独立任务）。
- **三 CLI 角色适配与成本指南**（按 flat-`1M` 定价结构）：
  - `Claude Opus` 适合 `coordinator`（1 小时缓存复用率高、fresh 输入少；交互期约 `250–300k` 请用户 `/compact`，无人值守 `away` 约 `350–450k` 交接，防 `cache_read` 主导成本）、`advisor` 与 `discussion`。
  - `Codex` 将 `gpt-6.3-astra high` 用于 `worker-heavy`（跨模块/核心算法/关键路径）与红档 `auditor`，将 `gpt-6.1-sol xhigh` 作为默认 `worker-light`（单模块、机械性、批处理、例行运行与早期验收后监控；自动压缩廉价稳定，按阶段断点或 `1–2` 次压缩后交接）。
  - `AGY`（`gemini-4-carbon-high` / `neon`）适合 `coordinator-alt`、`worker-text` 及轻量 CPU/脚本席位（长间隔前运行 `cw compact`，其余时候由自动压缩（`~500k -> ~24k`）处理，不在 `60%–80%` 时冷交接；禁每次唤醒轮询 `hc read --lines 0`）。
  - `Claude Sonnet` 仅用于本地编码/分析类 `worker-light`，或严格避免短间隔 `Bash` `sleep`/`ssh` 轮询循环。
- **顾问模式**：首次 Plan 将 `advisor:` 记入项目头部与 Decisions（缺省为 `ask`）。`ask` 每次批准提供“先请顾问审阅”，`always` 每次先审，`off` 仅按要求审，`auto` 按核心循环判定（跳过时写 `advisor: skipped (<reason>)`）。见[核心任务循环](../skills/cowork/SKILL.md#task-loop)。

## 讨论席位

- 当用户希望由专席负责主题／方向（可指定 agent），或重度算法／实验深潜会撑爆协调员上下文时，交给 `discussion` 席位：协调员创建含 Goal 和上下文文件的独立 step、启动并告知用户标签页名。
- 讨论席位向用户打招呼后，在沙盒外运行一次 `cowork/cw report --fyi "started; <taskfile>"`（不唤醒任何人，同时采集 `session:` 以便终端移除后恢复），再与用户直接讨论。
- `discussion` 席位与用户规划、阅读指派的工作席位结果、仅产出假设／对照／解读（不写验收代码、不设签核关卡），仅在用户明确要求时编辑项目文件（允许在 outputs 目录写推导和笔记），绝不暂存或提交。
- **谁收到哪类消息**（完整表格见 [cowork-seat](../skills/cowork-seat/SKILL.md) 第 8 步）：所有工作席位由协调员启动。Brief 指定接收结果的讨论席位时，工作席位用 `cw report --to <task>` 发结果或科学问题，只给协调员留静默记录而不唤醒它。带 `next` 的锁释放、`--urgent` 与对端投递失败仍唤醒协调员；审计结论、停止、阻塞、关卡失败及 GPU/锁/权限/环境/预算仍须普通 `cw report`。
- 讨论席位每次用户批准运行向协调员发一条消息（批准原话、计划路径、资源），每次读完结果发一条消息（是否验收、关席位、下一轮）；不给工作席位发消息；无动作分析不发给任何人；影响他方向的事实用 `cw report --to <task>` 发给对应讨论席位。
- 用户结束讨论后，讨论席位把最终结论与未决问题写入 Wrap-up 并汇报；协调员将已定结论与排除方向提炼回 ≤25 行 `Plan Head` 并关闭记录。
- 聊天公式只保留简短单层表达式；多行、分式、矩阵或多字符下标推导只在一个 `.md` 文件写一次，聊天仅给 2-3 行纯文本结论和 `file://` 链接，不为聊天展示逐轮编译 LaTeX。
- 旧 `research` 记录保持可读，升级移除旧技能文件，新会话用 `discussion`。

## 资源与锁

- **参考预计时间**：`cowork/cw lock expect <resource> <time>` 通知活跃后继，无活跃后继时只通知协调员，且不写入 `State` 行。
- **释放与过期恢复**：持锁方运行 `cowork/cw lock release <resource> [--evidence <path>] [--note <text>]`，先释锁再通知、保留 `next` 并写一条 `State` 行。带 `--evidence` 的释放即为阶段汇报，无需另发 `cw report`。`cowork/cw status` 对已关闭、缺失或已退出持锁方标 `! stale holder`（绝不自动释放）；仅默认（`*`）协调员可用 `--force --holder <yyyymmdd/task>` 恢复（在锁内校验比较；缺失、格式错或不匹配退出 1 且锁不变）。
- **多卡主机**：单卡作业每卡一锁（`gpu0`、`gpu1` ...），整组占用每组一锁（`gpus-a`）；多卡作业按固定顺序加锁。`cowork/cw lock next <resource> <task>` 指定唯一队首。
- **存储方式**：无扩展名 TSV 文件 `cowork/locks/<resource>` 存 `yyyymmdd/<task>` 标识，以 `cowork/locks/.flock` 上 `fcntl.flock` 串行化，经 `COWORK_ROOT` 跨 worktree 共享。
- **退出码**：变更前失败返回 1，变更后通知或回执写入失败返回 3（含 `expect`）。遇 3 或结果不明先查 `cw status` 与 holder/since 再决定重试（`--holder` 防他任务抢占，不能区分同任务再次获取）。见[资源规则](../skills/cowork/SKILL.md#resources)与[席位锁规则](../skills/cowork-worker/SKILL.md#locks-and-jobs)。
- **逻辑依赖与锁唤醒闭环**：逻辑依赖用常规 `cw report`（无内置 DAG 引擎）。`cw lock next` 预留后继、`cw lock release` 通知后继与协调员、`cw lock expect` 仅作参考、`cw watch` 在持锁方空闲或空闲锁 `next` 停滞满 10 分钟时告警。GPU 忙碌时可先准备 CPU 输入；唤醒后复核前置条件、预算、真实主机与锁状态再按固定顺序 `cw lock take`（绝不凭 ETA 或过期释放抢跑，新增机制前先实测释放到接管空档耗时）。

## 记录、Wrap-up 与经验教训

- **规则与格式**：[记录规则](../skills/cowork-worker/SKILL.md#outputs)定义归属与不可变证据；[cowork-consolidate](../skills/cowork-consolidate/SKILL.md)覆盖 State、Decisions/Plan、教训、概览/交接、归档、输出/临时文件与记忆。
- **面向用户排版**：需用户决策的消息以单个 `**▶ 需要你决定**` 块收尾（聊天语言，关键名称/路径/数字用行内代码）。任务/步骤完成汇报、Wrap-up 摘要、失败关卡及上报阻塞/风险（不含 `cw report`）开头用至多一个 2-3 行围栏 `` ```diff `` 块（`+` 绿：已完成/推荐，`-` 红：问题/风险）；日常回复、问答或草稿省略 `diff`，不依赖加粗，绝不用 ANSI、HTML 或 LaTeX 颜色。
- **L1/L2/L3 精简文档架构**：
  - L1 枢纽：`cowork/projects/<project>/README.md`（`| # | Task | Seat | Status |`，仅未关闭行，每行简短一句，外加单行运营 `Decisions`、席位与锁）。可选跟踪的 `docs/STATUS.md` ≤45 行，提供指向活跃计划与长期结论的 1–2 跳链接。
  - 缩短前逐字保全：缩短任何页面前先将旧文字逐字移入 `history.md` 或记录的 `log.md` 并核对每一行都在；绝不改写旧记录或证据。
  - L3 Brief：短 Brief 留任务记录；超约 20 行、跨任务或留作项目文档的 Brief 放 `docs/plans/<project>/`（无项目用 `_misc`），仅留一行 Plan/子目标指针与预算上限（不复制规范），每行一条指令，权限历史、预算历史与证据清单放步骤之后。
  - 编号与 L2 计划：计划用 `NNN-<slug>.md`，Brief 用 `NNN-<slug>-brief.md`（三位编号永不复用，按目录独立除非父 README 声明共用）；目录 `README.md` 为纯静态索引（`| # | Plan | Brief | Scope |`，无实时状态列）。活跃 L2 计划以 ≤25 行（≤1 KiB）计划头开头（`Status:`、`## Key Conclusions` 的 Useful/Useless/Excluded、唯一 `## Subgoals` 表）；已签批子计划保持冻结快照。执行细节留任务 State 与 `output/<project>/<yyyymmdd>/<task>/log.md`。
- **只写一次（单一事实来源）**：
  - **Header** 管 `status`、`seat`、`title`、`result`、`closed_on`；**State** 管变化中的运行事实与分条带时间戳流转。
  - **Wrap-up** 管结论、下一步、待决事项与证据引用；**Report**（`cw report`）仅带简短单行结论与路径。非显式交付物不再额外写 `summary.md`；需写时开头 ≤8 行（问题、结论、能否使用、下一步），每个代号在首次出现处解释。
  - **每个数字只有一个归属页**：数字放唯一权威页，其他页只写结论与链接。
  - **协调员 State** 只记跨任务变更；项目 **`README.md`** 只留未关闭 Plan 行、单行运营 `Decisions` 与 `Resources`（不做可变 README 生成器）；生成 **`INDEX.md`** 即已完成工作清单（含未关闭任务与月度归档），不再手写输出索引。
  - **红档核验**：信任已验证红档结论而无需全量重推，但仍核对范围、SHA/依赖、结论判定、证据、未决发现与人工关卡（不匹配时重开受影响证据）。
- **静默协调员、单次答复与有界读取**：工作席位唤醒不等于向用户回复；无新结论或用户决策则静默验收、记录、派发或修复；向用户提问只干净答复一次，绝不于后续唤醒复述已答复项（压缩／交接时区分已答／未答）。读取 `output/` 与 `Docs/` 先看头部／摘要（`<=40–60` 行），`rg`/`git diff` 先用 `--stat`、路径与行数限制收窄。

| 事件／唤醒 | 协调员动作 | 是否回复用户 |
|---|---|---|
| 常规工作汇报（步骤完成、窄幅修复、后续派发、验收关闭） | 静默验收、记录、派发下一步或关闭 | 否，除非有新结论或需用户决策 |
| 对端汇报（`cw report --to <task>`，工作席位→讨论席位或工作席位↔审计员 `<=2` 轮） | 记为 `REPORT (fyi)` 不唤醒协调员；同回合不补发普通报告；审计员直接报最终结论/PASS 给协调员 | 否（仅终审、讨论后续、`--urgent`、锁 `next` 或投递失败时唤醒） |
| 新结论、关卡失败或用户决策 | 结论先行摘要 + 证据路径 + `**▶ 需要你决定**` | 是，干净答复一次 |
| 问题答复后的后续唤醒 | 仅处理增量新项；绝不复述已答复项 | 仅增量新项（在 `Handover` 区分已答／未答） |

- **单趟汇总审计与反乒乓指标**：审计员单趟汇总全部发现并批量复审窄幅修复（共享层审一次、各链只看增量 diff）；无动作项的 `PASS` 绝不唤醒工作席位。高频多跳工作流以每批实际唤醒次数、重复回执数、审计-修复轮次及零丢弃紧急通知验证反乒乓效果。
- **已读回执 vs 处理动作 vs 用户回复证据分离**：`cw ack` / `- REPORT (read): <=N` 仅表示回执已读清，绝不证明已处理、用户批准或已回复用户；须保留实际用户回复引用，并在 `Open decisions` 与 `cw ack` 水位分开追踪待回复项（如 `task#N accepted, user reply pending`）。
- **投递边界**：投递不提供零窗口恰好一次保证（`hc send` 与落盘间进程退出可能重放，`.inbox/` 可能出现孤儿/损坏/不可达）；状态不明先检查再决定是否重复副作用操作，绝不自动 ack 或盲目重放。
- **汇报（`cw report`）**：
  - 路由到发送方项目行（回退 `*`；未设 `COWORK_TASK` 且不持协调员行时匹配 `HC_TERMINAL_ID` 上唯一未关闭 `discussion` 或旧 `research` 步骤；`own_task` 从主会话采集 `session:`）。请在沙盒外运行 `cowork/cw report` 与 `cowork/cw lock release`/`expect`。
  - **空闲安全投递**：`cw report [--urgent] "<conclusion>; <path>"` 先查 `hc get <dest> --json`，目标 `working`/`blocked` 且有活跃监听器时入队 `cowork/.inbox/`（`## Receipts` 写 `REPORT (queued)`；否则忙等），`idle` 时用原子 `hc send --if idle`，仅立刻停机紧急情况用 `--urgent` 绕过排队（与 `--fyi` 互斥；绝不入队，超时以送达未确认退出 1）。每阶段／完工只发一条普通 `cw report`（不可在 `--to` 或 `cw lock release --evidence` 后同回合补发重复普通报告；新的真正紧急停止除外）。
  - **对端汇报（`cw report --to`）**：`--to <task>` 投递前核验对端仍打开且仍绑定该终端（含忙等后与队列冲刷时）——已关闭或改绑的对端绝不收到报告，改发协调员。优先同日否则最新解析 `<task>`，空闲安全发给活跃对端，且无论运行哪版监听器**一律**将协调员副本记为本地 `REPORT (fyi): [to <task>] <text>` 而不唤醒协调员（发送方或目标为协调员时跳过自发 FYI；`--to` 不捎带 FYI）。
  - **对端汇报的唤醒情形**：带 `next` 的锁释放、`--urgent`、已关闭或改绑的对端及任何对端投递失败（目标不活跃、发送失败或入队对端投递失败）仍唤醒协调员；协调员指向离线目标时干净退出 1。
  - **本地 FYI（`--fyi`）**：`cw report --fyi "<conclusion>; <path>"` 不发送，只追加 `REPORT (fyi)`（与 `--to`/`--urgent` 互斥；静默 `discussion` 席位打招呼后也用它采集一次 `session:`），待发 FYI 由下次送达普通报告或监听器空闲通知捎带（`cw status` 显于 `FYI pending`）。
  - **例行进展 vs 须行动事项**：例行非阻塞进展（预检、启动、监控、中间检查点、子批次计数、未超限预计时间）一律仅写 `State`；协调员首次收到此类普通汇报即要求停止。审计结论、停止、阻塞、关卡失败、决策、同步、GPU/锁/权限/环境/预算或转入空闲等待必须用普通 `cw report`。
  - **超时与重试**：最多三次 `210 s` 尝试、共用 10 分钟预算（含 `--to` 两端）；运行当前版本监听器时，非 `--urgent` 发送等待 `45 s`，回合未变即入队（`--urgent` 绝不入队，超时退出 1）。重试或入队前查 `hc read <dest> --lines 100` 与 `turn`（完整正文可见且回合前进或工作中视为送达；`turn` 已变按未确认中止）。
  - **本地 `EPERM` 与输出**：发送前确认的本地 `EPERM`（`Errno 1`，含 `--to` 查找）立即快速失败、不重试且不写回执，提示沙盒外重跑；`--to` 对端送达而仅协调员副本失败时保留已送达回执并只补救未送达副本。进度写 stderr，stdout 输出一行最终结果（送达/入队退出 0，失败退出 1）。锁通知共用空闲安全闸门。
- **回执、确认与关闭**：
  - 未送达报告留 `State`；送达、`queued`、已读与交接确认写入 `Receipts`（不计长度；`status`/`ack` 同读两节含旧 State 回执）。待冲刷 `queued` 在 `cw status` 显为 `queued report`（监听器停标 `! watcher stopped`，`.inbox/` 异常标 `! ` 且不创建 `.inbox/`），抑制误报空闲／退出告警、阻止 `status=closed`/`--ack`，监听器死后可用独立 `cw ack` 手动清除。
  - 先用 `cw check <taskfile> --compact` 核查完工，再用 `cw set <taskfile> status=closed --ack` 一步确认已送达报告并关闭（拒绝 `undelivered`/`queued`），或独立 `cw ack <taskfile>` 保持开启／清已复核项。
  - 确认已读追加一行紧凑水位 `- REPORT (read): <=N [receipt: M]`（兼容旧 `REPORT (read): <payload>`、逐条输出与关闭竞态检查）。序号跨节有序，新失败重新标出；已关闭记录只显终端活跃或未送达标记。`State` 中 `BLOCKED:`（`UNBLOCKED:` 清）或头部 `blocked` 触发阻塞标记，引用提及不触发。
- **索引、教训与校验**：
  - `cw index` 重新生成 `cowork/README.md`（≤60 行：按项目/线路分组的活跃 task/seat 与近 7 天关闭记录，step 汇总到父任务计数；超出告警）及各项目 `INDEX.md` 和月度 `index/<yyyymm>.md`。
  - `cw lessons [yyyymmdd]` 从 Wrap-up/旧 Debrief 刷新每日 `From tasks`，保留 `Takeaways`。
  - `cw lint` 输出版本、校验头部与项目状态，检查非空节行数与条目长度：Goal <=3、State <=10、Handover <=20、Decisions <=20、Plan <=20 行，且每条 ≤300 字符（标最长条目；排除 Receipts）；软上限教训 README <=40、概览 <=60（排除历史归档与生成 `INDEX.md`/`index/*.md`）。
  - 对直接位于 `docs/plans/` 或 `Docs/plans/` 的 `*.md`（排除 `README.md`、`INDEX.md`、`brief-template.md`），前 30 行缺 `## Summary`、`Summary:` 或 `## Key Conclusions` 时告警，跳过首行 `Superseded by ...` 或前 10 行 `Status: superseded|frozen`（`≤25 行 / ≤1 KiB` 为文档指南）。长度超标与 >40 字符完全重复行输出 `over guideline: ...; consider cowork-consolidate`（退出 0；排除已关闭记录）。头部、名称、席位格式或路径／符号链接越界退出 1。
- **只读 Git 提示**：`cw status` 与 `cw lint` 不修改 Git，检查可清理注册项、根目录外或 `.worktrees/` 外 worktree、已合并仍保留 worktree、任务已关闭或缺失 worktree、无 worktree 的已合并分支，以及最后提交超七天的未合并分支（绝不标可删除）。活跃任务 worktree 与登记分支不计入已合并遗留项。
- **Git 提示输出与清理**：注明根目录当前分支为主干、按项合并标签、退出 0（缺 Git 或非 Git 静默）。`status` 仅在有发现时输出摘要；`lint` 用 `--untracked-files=normal`（未跟踪目录计 1 项）在 `git advisory (trunk=...)` 下补充 `uncommitted=`。提示不授权删除；`cw new --worktree` 记入头部，`cw set ... status=closed` 提醒未清理 worktree/分支，每周归纳向你报告。
- **审批关卡、创建与输出路径**：
  - `cw start` 检查任务（用户批准且 approved/running/blocked）及有父任务 worker 步骤（父任务同条件）；advisor 步骤、独立步骤与席位不受限。
  - 新产出默认 `output/<project>/<yyyymmdd>/<task>/`；`AGENTS.md` 标记块外可选一行 `cowork-outputs: <template>`（`{project}`、`{yyyymmdd}`、`{task}`）覆盖默认值，`cw start` 打印解析结果。声明布局优先且不移动旧文件，Brief 指定路径始终优先。
  - `cw new` 拒绝已退役 `seat: research` 与非协调员 `COWORK_SEAT`（未设允许）。创建时传 `cw new --title`（直白话，无提交号/路径/代号），关闭设 `result=`（产出了什么、能否使用；关闭自动写 `closed_on`，缺 `result` 在 stderr 印可复制 `cw set` 提示；`title`/`result` 拒 `#` 前含空白）。`templates/task.md` 含空白 `title:`、`result:` 及 `args: -`、`session: -`，省略行内注释与末尾分支占位括号；旧 `size:` 与 `## Debrief` 仍可读。用 `cw set` 改头部。
- **关闭记录与终端处理**：
  - `cw set <taskfile> status=closed` 以 `hc kill`、`hc rm` 结束活跃工作席位终端并在 State 记时间结果；`not_found` 无需操作或回执。
  - 终端工作中或有未送达／`queued`／未读报告时拒绝且不改头部；`--ack`（仅与 `status=closed` 同用，同 `cw ack` 协调员校验）在关终端后原子确认已送达报告并关闭（仍拒 `undelivered`/`queued`、活跃监控、持行协调员、工作中终端、缺 `--user-approved`；关闭中来新/重复报告则中止且不写已读），并打印新确认 `REPORT (read)` 与非占位 `Wrap-up:` 行。
  - `--keep-terminal` 跳过终端处理；`wrap-up` 不碰终端。协调员须交出所有行才能关闭，终端默认保留并提醒需同意，传 `--user-approved` 才结束。`cw status` 标 `! closed, live terminal`，席位生命周期不变。
- **生成的 `INDEX.md` 与月度归档**：
  - `cw index` 生成 `cowork/projects/<project>/INDEX.md`（`Open tasks`：`What | Status | Record`；`Recently closed`：按 `closed_on` 或目录日期取最近 30 条已关闭任务 `Date | What | Result | Record`；更早任务与已关闭无父步骤／席位的月度归档链接；活跃无父步骤；单行活跃席位）与 `cowork/projects/<project>/index/<yyyymm>.md`。
  - 生成页以生成标记注释开头；`cw index` 绝不覆盖符号链接或非其生成的已有月度页（不带注释的旧 `INDEX.md` 会被替换）。**若某月度页无法写入，其记录仍可从 `INDEX.md` 访问。**
  - 链接用 `<yyyymmdd>/<task>.md` 加已存在的反引号 `output/<project>/<yyyymmdd>/<task>/summary.md`，子步骤挂在父任务下。缺 `title`/`result` 回退 `Goal` 首句或 `Wrap-up` 首条 `Result`/`结果` 行（含省略号 ≤100 字符），否则 `—`。非法日期目录提示跳过（`cw lint` 仍检）。手写 README 保留并链接索引，总览亦然；`project new` 与首次 `init`（`_misc`）建初始 `INDEX.md`；生成索引不参与 lint 头部、长度与重复检查。

## 记录布局与 Git 工作流

- 记录位于 `cowork/projects/<project>/<yyyymmdd>/<task>.md`（依次取任务、父任务的 project，否则 `_misc`，含席位与独立讨论；步骤同父目录），创建后不移动。
- `cw new` 拒绝同日任意项目目录已用过的名；`project:` 固定（`cw set project` 拒）。父任务跨目录先同日再最新同名。锁与报告用 `yyyymmdd/<task>`。项目历史决策与已关闭 Plan 行逐字归入 README 旁 `history.md`；lessons 与 locks 布局不变。
- `cw index` 生成各项目 `INDEX.md`（未关闭任务 + 最近 30 条带标题和结果的已关闭任务）与月度 `index/<yyyymm>.md`（若月度页无法写入，其记录仍可从 `INDEX.md` 访问），保留手写 `README.md` 并取代手写输出索引；首次 init 与新建项目建初始索引。
- **输出路径解析**：Brief 指定路径始终优先；否则看 `AGENTS.md` 标记块外可选 `cowork-outputs: <template>`（`{project}`、`{yyyymmdd}`、`{task}`，如 `output/{yyyymmdd}/{task}/`；仅布局未给无项目目录时用 `_misc`）；否则默认 `output/<project>/<yyyymmdd>/<task>/`（`<project>` 依次取任务、父任务，否则 `_misc`；项目名不含 `_`）。启动提示通过 `COWORK_ROOT` 显示主检出默认路径；忽略证据留本地，需项目自带备份策略。

| 路径 | 内容 | 首次安装时 Git 跟踪 | 持久证据 |
|---|---|---|---|
| `docs/` | 日常指南、设计、已接受结论 | 跟踪 | 是 |
| `docs/plans/<project>/` | 编号计划（≤25 行计划头）、长 Brief；每个目录各有静态 README 索引 | 跟踪 | 是 |
| `docs/archive/` | 过时文字稿的带日期汇编 | 跟踪 | 是 |
| `cowork/` | 按项目分组的记录、席位、锁、教训 | 忽略 | 是，本地记录 |
| `output/<project>/<yyyymmdd>/<task>/` | 结果、审计发现、日志、汇总的 `log.md` | 忽略 | 是，保护引用路径 |
| `.scratch/` | 主机本地操作回执、调度文件 | 忽略 | 仅操作回执 |
| `.tmp/` | 可丢弃的克隆、沙箱、探测 | 忽略 | 否，先导出必要证据 |
| `.worktrees/` | 可选的隔离检出 | 忽略 | 否，在合并步骤内移除，早于结项 |

### Git 工作流

- `cw start` 检查任务及父任务批准关卡；`cw new --worktree` 创建 `.worktrees/<task>` 和任务分支，通过 `COWORK_ROOT` 将记录保留在主检出中。见[审查与 Git 规则](../skills/cowork/SKILL.md#escalation-and-review)及[席位 Git 规则](../skills/cowork-worker/SKILL.md#git-and-code)。
- 保留一条主干，其他分支只用于短期步骤。协调员派工前检查 Git 状态，验收通过的步骤按明确路径提交并核对暂存列表，提交信息默认 `<task>: ` 开头（`AGENTS.md` 可另定）。
- 发布只走项目 Decisions 或 `AGENTS.md` 授权的远端/分支或工具；其他路径、强制推送和历史改写需你批准。
- 本地检出中各席位只在项目根或分配的 `.worktrees/<task>` 工作，不用 agent 应用 worktree 或临时检出（可另定远程审阅树）。审阅与发布副本优先用 `git archive` 导出。
- 任务 worktree 分支在同一步骤内合并并移除 worktree 与分支，早于结项；Wrap-up 记录移除或保留理由，Handover 列出未提交路径及所属任务。

## 项目文档布局与重构

**摘要。** 文档承担十种角色（4 个核心：plans、results、implementation、archive；其余按需添加）。项目在 `docs/README.md` 声明“角色 -> 路径”表（[模板](../templates/docs-readme.md)），采用时不移动文件。较长或持续增长的普通文档以约 5 行 `Summary` 开头，活跃计划以 ≤25 行（≤1 KiB）计划头开头；简短笔记与已签批冻结子计划不变（见[目录规则与页面类型](#目录规则与页面类型)）。有三个及以上文档目录后可选用；沿用项目布局与磁盘大小写。

### 角色与路径

| 层级 | 角色 | 默认路径 | 规则 |
|---|---|---|---|
| 核心 | plans / tasks | `docs/plans/<project>/[<line>/]` | 活跃 L2 计划头（≤25 行 / ≤1 KiB：`Status:`、`## Key Conclusions`、唯一 `## Subgoals` 表）；目录 README 为静态索引；已签批子计划冻结。 |
| 核心 | results / readouts | `docs/results/<line>/` | 见下文 readout 与登记表；执行证据留在 `output/<project>/<yyyymmdd>/<task>/`。 |
| 核心 | implementation | `docs/implementation/` | 如何构建与运行；长期指南放 `docs/instructions/`；模块规范可留在代码旁。 |
| 核心 | archive | `docs/archive/` | 过时文字（已有的 `history/` 或各目录 `archive/` 同样适用）。 |
| 按需 | background | `docs/background/<topic>/` | 文献和问题背景；PDF 留在本地。 |
| 按需 | ideas | `docs/ideas/<line>/` | 负责人：协调员或讨论席位；用户自己写的笔记仍归用户。 |
| 按需 | products | `docs/manuscripts/`、`docs/talks/` | 对外产出；不要命名为 `outputs`（与 `output/` 冲突）。 |
| 按需 | personal notes | `docs/notes/<person>/` | 日常笔记和草稿，可仅本地；可向外链接，框架文档不向内链接。 |
| 非目录 | decisions | `cowork/projects/<name>/README.md`；长期结论在跟踪计划 / `docs/STATUS.md` | 授权与锁记入项目 README（协调员）；长期科学/设计结论写入跟踪文档。 |
| 非目录 | entry | `docs/README.md`（可选 `STATUS.md`、`AGENTS.md`） | 存放“角色 -> 路径”表。 |

小项目从 plans 和 results 起步；研究型项目把 ideas 提升为核心。一个角色可列多个路径或标为仅本地（不跟踪）；跟踪文档不链接到仅本地路径。`cw init` 只创建 `docs/plans/`，其他目录首次使用时创建。

### 目录规则与页面类型

1. 第二层按工作线或主题划分；每个目录有静态 `README.md` 索引（每文件一行，计划目录用 `| # | Plan | Brief | Scope |`，无实时状态列或计数）；超过约 15 个文件时拆分（建议性）。
2. 文件放主要用途对应的角色下；其他角色用链接引用，不复制。每个数字只有一个归属页，其他页只写结论与链接；每个代号在首次出现处解释。
3. **计划头／摘要优先**：普通文档以约 5 行 `Summary` 开头（是什么、结论/状态、细节在哪），活跃计划以 ≤25 行（≤1 KiB）计划头开头；已签批子计划保持冻结快照；超约 100 行加简短目录。兼容首行权威标记（`Sole Authority`、`Reference`、`Superseded by <path>`）、自定义分层（`directions/` 或综合稿）、磁盘大小写（`Docs/`）与按文件指定写入者。
4. **Readout**（`docs/results/<line>/<yyyymmdd>-<slug>.md`）：自包含，不打开 `output/` 可读懂（更完整分析综合稿的精炼公开版，非替代）。标题保持英文：`Summary`、`Question`、`Setup`（提交、配置、数据）、`Result`（表格）、`Conclusion`、`Evidence`（反引号路径）；内容可用项目语言。
5. **登记表／台账**（结论、已测方案、清单）：`Summary`（范围、要点）加 `ID | Status | 一行条目 | Evidence`。ID 永不复用；状态变化附日期说明。
6. **计划文档**（`NNN-<slug>.md`）：以 L2 计划头（≤25 行 / ≤1 KiB）开头，含 `Status: draft | ready-for-brief | briefed | done | superseded | frozen`、`## Key Conclusions`（`Useful` / `Useless (anti-retry)` / `Excluded`，注明协议边界与反引号证据路径）及唯一 `## Subgoals` 表（`| # | Subgoal | Status | Key Result / Evidence |`）——轻量或历史计划可用 `Summary`——后接正文（问题、实验臂、结果 -> 含义）。
   - 可加 `## Decisions`（仅科学与设计，带日期与证据；协调员只在项目 Decisions 为每份计划加一行链接不复制；运营授权留项目 Decisions）。已签批子计划保持冻结快照供后续 Brief 引用。

### 不迁移的采用方式

既有项目不必为符合默认值而移动文件：在 `docs/README.md` 列出自身路径即可。示例（某研究项目；移动来自其重构任务）：

| 角色 | 路径 |
|---|---|
| plans | `Docs/plans/` |
| results | `Docs/results/`（登记表；索引仅用中文，属项目自选） |
| implementation | `Docs/instructions/`；`Docs/deployment-notes/<line>/`（脚本移动） |
| archive | `Docs/arc/` 及 `PATHMAP.tsv`；`handoff/`、`history/`、personal-notes 的 git bundle |
| background | `Docs/background/`（跟踪）、`Docs/papers/`（仅本地） |
| ideas | `Docs/ideas/`（跟踪） |
| products | `Docs/deliverables/`（仅本地；避免与 `output/` 冲突） |
| personal notes | `Docs/private/`（仅本地日常笔记）；`personal-notes/`（约 275-280 个文件、26 MB、自带 git）解散 |
| decisions | 项目 Decisions 加 `Docs/decisions/`（README、`labels.md`、`discussions/`） |
| agent 分析 | `Docs/notes/` 按内容分流：讨论 -> `decisions/discussions/`；代码评审 -> implementation；聊天导出 -> archive；早期报告 -> `background/prior-findings/` |

新项目直接使用上面的默认值。

### 入口与归属

- kit 自身的 4 行 `AGENTS.md` 标记块（`<!-- agent-co-work:begin v2 -->` 至 `<!-- agent-co-work:end -->`）指向 `cowork/`（`seats.tsv`），简述启动名、写入归属与 `cowork/cw report`，引导席位在启动及压缩、恢复或交接后加载 `cowork` 或其启动技能。
- 在根 `AGENTS.md` 标记块之外保留简短“开始前必读”路由表，指向项目实际存在的指南而不重复内容：

| 开始前 | 必读 |
|---|---|
| 修改实现或测试 | 对应模块的规范及其下级 `AGENTS.md`（若有） |
| 撰写或重构文档 | `docs/AGENTS.md` 和 `docs/README.md` |
| 使用共享环境 | `docs/instructions/` 中相应的指南 |
| 恢复项目 | `docs/STATUS.md` 查看长期状态；`cowork/projects/<name>/README.md` 查看实时工作 |

- `CLAUDE.md` 仅保留 `@AGENTS.md` 和 Claude 专属说明；下级 `CLAUDE.md` 可导入同级 `AGENTS.md`，不重复共用规则。
- `docs/README.md`：简明目录与职责索引，不维护易失真的实时计数。
- `docs/AGENTS.md`：仅适用于文档的写作、归属及布局规则，由根文件引导。
- `docs/STATUS.md`：可选简短里程碑状态、指向活跃计划的 1–2 跳链接与长期结论（≤45 行，旧快照滚入历史）。运营枢纽 `cowork/projects/<name>/README.md` 管实时 Plan、席位、锁与授权；不在跟踪文档复制任务 State 或执行日志。
- `docs/instructions/`：有三份及以上长期指南时归组；单份可直接留 `docs/` 下。
- 协调员在里程碑或 Wrap-up 汇总工作席位变更维护共用索引；改长期规则需用户批准。过时文字归 `docs/archive/`（或已有 `history/`、各目录 `archive/`）；缩短前逐字迁入并核对每一行，绝不改写旧记录或证据。运营决策与已关闭 Plan 行滚入 `cowork/projects/<name>/history.md`。

### 跟踪的文档与仅本地文档

- 跟踪长期指南和结论，不跟踪私有材料或生成产物。纯本地子树（含嵌套仓库）整目录忽略；混合目录按文件或扩展名忽略，由项目自行决定。
- 跟踪文档不得用可点击链接指向 gitignored 的 `cowork/` 或 `output/`：将结论提炼进跟踪文档，仅用反引号引用本地路径。核对忽略与传输排除规则，不假定另一 clone 有被忽略文件。
- 编辑器会话状态（如 `.obsidian/workspace.json`）保持不跟踪，只共享稳定配置；忽略规则对已跟踪文件不追溯生效。

### 分两阶段重构既有布局

将文档重构作为独立获批的任务，不顺手清理。

**阶段 A — 只读方案和批准关卡**

1. 取 `git ls-files -z` 与任务范围内未跟踪／已忽略文件的并集作为清单（含本地二进制）。区分长期文档、冻结文字与不可变执行证据（证据路径不变）。
2. 检查 Unicode 规范化、忽略大小写的目标路径冲突（含保留路径），并用 `git check-ignore --no-index --stdin -z` 核对预期忽略状态。交付两列 `mapping.tsv`（旧路径、新路径）与入口文档草稿。
3. 写 `BLOCKED:` 停止，等用户批准映射表及冲突任务完成；阶段 A 不移动文件。

**阶段 B — 执行与验证**

1. 变更前重新清点，对照获批映射表处理新增或漂移；用 `lsof` 检查打开文件与编辑器锁，受影响文件关闭后重算哈希再移。
2. 保存移动前 SHA-256 清单与链接基线。同卷用 `mv`（绝不用 `git mv`，工作席位不暂存）；后续由协调员显式暂存旧新路径供 Git 识别重命名。
3. 仅在长期文档中改写相对 Markdown、wiki、HTML 与脚本引用（旧源 -> 映射目标 -> 新源，保留目录目标与锚点）。冻结原件和归档逐字节不变，证据留原路径。Obsidian 库中保持文件名唯一不变，只改带路径 wikilink。
4. 验证未改内容与冻结文件（含忽略文件）的 SHA-256 一致性；用区分大小写的只读链接检查器验收（长期文档零失效链接；冻结件与证据逐字节不变且失效旧链入表），并核对目标忽略状态。
5. 将长期保留的 `<yyyymmdd>-layout-map.tsv`（或 `PATHMAP.tsv`）与 `<yyyymmdd>-frozen-links.tsv` 提交到文字归档；临时哈希、差异与检查脚本放任务 `output/`。留意编辑器过期会话路径并从新位置重开。

## 协调员交接

- `coordinator.addr` 是地址表：`*` 接收 `_misc`、无项目及无专属行项目的报告，负责全仓升级、`seats.tsv`、`AGENTS.md` 标记块、经验提炼、`cw index` 与强制回收过期锁。项目行覆盖 `*`（`cw project new` 复制 `*`）；同一终端可持多行。`cw index` 列出所有行，`cw status` 标出无活跃未关闭协调员记录的行。
- **只读交接包（`cw handover pack`）**：随时运行 `cowork/cw handover pack [--from <记录或标识>]` 查看持有行、离任 State/Handover（过滤自动启动/原因行）、任务看板、活跃终端与锁、可选共享 `Status doc`（`docs/STATUS.md` 或 `Docs/STATUS.md`，≤25 行 / 1.5 KiB，每仓库一次）及过滤后 `Git:` 状态（略 `cowork/`、`output/`、`.scratch/`、`.tmp/`）。
  - 每个持有项目输出 `Direction` + `Must read:` 链接（缺失标 `(missing)`）、至多 8 条活跃 `Plan` 行（附省略数与 `README.md` 指针）及最后 3 行 `Decisions`（附省略数与指针）。离任 `## Handover` 已有实质摘要时 `--accept` 省略 `Screen:`；`pack`、`adopt` 或缺摘要时保留至多 40 行活跃屏幕。
- **离任摘要与继任启动**：`## Handover` 用紧凑四段式（`Now`、`Active`、`Open decisions`、`Next & guardrails`，≤12 行；lint 软上限 20 行，超长引用产出文件），在 `Open decisions` 区分已答／待回复证据与 `cw ack` 水位（如 `task#N accepted, user reply pending`），并在 `Next & guardrails` 引用活跃 `Plan Head`（≤25 行）。
  - 继任者直接用 `--accept` 交接包 + 活跃 `Plan Head` + `cw check --compact` 补缺口，不例行重复 `pack`、通读完整 `README`、重载安装技能或批量读已关闭记录。
- **压缩优先于冷交接**：严禁每次唤醒自检 `hc read --lines 0`；同 CLI 优先 `/compact`（长间隔前 `claude`/`agy` 运行 `cw compact`，Codex 请用户 `/compact`）而非冷交接（见 [cowork-seat](../skills/cowork-seat/SKILL.md) 第 6–7 步）。立即交接用 `cw handover context`（同席位）、`cw handover tokens`（换协调员席位）或 `cw handover project <name>`（拆单项目），不可变范围写入 `handover:` 头部。
- **接管交接（`cw handover --accept`）**：在地址表锁内接管匹配行、更新终端与状态、原子写入 `Receipts`，默认跳过通知前任（`[no-notify]`；`--notify` 显式启用，与 `--no-notify` 互斥）。对已接管继任者重跑 `--accept` 为严格只读重放。结论先行向用户复述摘要后继续。
- **恢复已退出工作／讨论席位（`cw start --resume <taskfile>`）**：
  - 以**冷缓存**在原会话重开已退出 `discussion` 席位或中途停止的工作席位，旧终端名空闲时沿用，发简短提示（`Check State and undelivered reports, then wait.`），在 `State` 追加 `TERMINAL resume <old> -> <new> (<session>)`，绝不回退新会话或早退重试。
  - 屏幕末尾有完整有效两行退出页脚（`claude`/`codex`/`agy`）时即采用（即使与 `session:` 不同，stderr 告警）；无页脚回退可选 `session: <agent>:<id>`；最后一条会话行不完整或孤立且未写明已保存 ID 时拒绝而不越过扫描更早页脚。
  - `session:` 在新启 `claude` 时经 `--session-id` 写入，并在 `cw report`、`cw lock`、`cw rebind`、`cw handover` 时从唯一非空 CLI 会话环境变量仅为主会话采集（`agy` 根匹配、`codex` rollout `source == "cli"`），遇歧义环境或冲突 `agent:` 覆盖跳过；静默讨论席位打招呼后跑一次 `cw report --fyi "started; <taskfile>"`。对终端已退且有 `session:` 的 `running`/`blocked` 记录跑普通 `cw start` 时 stderr 提示 `--resume`。
  - **拒绝条件**：已退役 `seat: research`、协调员席位（手动恢复 + `cw rebind`）、`draft`/`wrap-up`/`closed`、缺终端 ID、`session:` 适配器不匹配、终端仍 `live`、传输错或状态难验（仅明确 `not_found` 证移除）、不完整/孤立末行不匹配已保存 ID、页脚与头部均无 ID（空 Codex 孤立 `Session ID:` 无效）、额外 `args` 冲突、另一未关闭记录或活跃终端 argv（`hc ls` + `hc get`）重复占用、并发恢复租约及并发记录修改。
  - **已知边界**：缺有效页脚时 `not_found` 须有已保存 `session:`；argv 无会话 ID（且无对应未关闭记录）的手动交互选择器对重复检查不可见；会话重置后采集前移除旧终端可能仅留较旧 ID。
- **终端退出后重绑（`cw rebind [taskfile]`）**：协调员旧终端已退出（`finished` 或 `not_found`，绝不接受 `live`）时，在新标签页手动恢复同一会话并在恢复后 shell 运行 `cowork/cw rebind [taskfile]`（继承过期 `COWORK_TASK` 先 `unset COWORK_TASK`）。
  - 省略 `taskfile` 匹配唯一持行未关闭协调员；显式路径也支持不持行的未关闭 `discussion`（及旧 `research`）步骤。锁内更新 `terminal:`、采集 `session:`、追加 UTC `TERMINAL rebind <old> -> <new>`（状态不变）、转移持有行（带提交点回滚）、尽力同步标签页／会话名，有指向旧终端的活跃监控时提醒；恢复后查完整 `cw status` 并重发未送达项。
- **冷接管（`cw handover adopt`）**：把[冷接管提示词](../templates/adopt-prompt.txt)粘贴到新 Herdr 标签页，冷接管空闲／已退／缺失协调员而不唤醒它。`cw handover adopt [--from <记录>] [--project <项目>] [--seat coordinator|coordinator-alt]` 仅限协调员：建继任记录、锁内移选定行、写跳过通知回执、默认沿用原席位并打印交接包。
  - 前任仍在工作时须请用户先停，日后关闭旧终端也须用户同意。（活跃 `discussion` 席位继续用原标签页或走交接。）
- **继任目录与关闭**：接管范围仅一个具名项目时放该项目下，零个或多个放 `_misc`（单项目移交用该项目目录）。协调员不再持行后即可关闭记录。

## 无 Herdr 模式

- 未设 `HC_TERMINAL_ID` 时，`cw init --apply` 将 `cowork/coordinator.addr` 设为 `* - -`；记录命令（`project new`、`new`、`set`、`seat set`、`index`、`lessons`、`lint` 及锁状态操作）可离线运行。
- `cowork/cw start <taskfile>`（或随时 `--print`）打印准确 `hc` 启动命令而不启动或改记录。
- `cowork/cw check <taskfile>`（默认原始视图）输出 `hc get` 命令或状态（含 `-` 或 `not_found`）、最后 3 条 `State` 行及至多 10 条非占位 `Wrap-up` 行（超长显 `... (truncated)`；绝不输出 `Brief` 或 `Receipts`）；`--compact` 返回只读 `<= 1 KiB` 摘要（标识、记录/实测状态、阻塞/错误、最近工作行、待处理回执 ID 与目标、首条结果/证据行、溢出与源路径）。
- `cowork/cw status` 列出活跃已分配终端、未覆盖未关闭记录（已批准未启动步骤、离线记录）及未解决回执，报 `Herdr unavailable` 同时仍标 `State` 中 `BLOCKED:`、`.inbox/` 孤儿/无效/不可达异常（`! ` 且只读不建 `.inbox/`）、未送达对端目标与过期锁持有者。
- `cw status` 开头依次列 `Needs you`（待批草稿、待拍板 Wrap-up、BLOCKED；超 3 项提醒）、`Needs coordinator`（未读/未送达含对端、`! closed, live terminal`、过期锁持有者、带 `! watcher stopped` 与 `! ` `.inbox/` 异常的 `queued report`）、`Running`（最新非回执 State 行；≥2 日历日标 `running >1d; hand over at next natural break`）、未覆盖未关闭记录及 `Details:`。
- `Details` 含只读 `Observed:` 容量行（`roots`、`standalone`、`seats`、`unknown_terminals`、`worktrees`、`locks`、`native_helpers=unmeasured`；`Limits` 仍是唯一权威）。日常巡检用 `cowork/cw status --compact`（仅非空摘要及 `! `、`lock `、`Observed:` 行，全空输出 `Status: OK`，无 `>12h` 提示），完整诊断用普通 `cw status`。临时夹具放 `.tmp/<task>/`。
- `cowork/cw report` 追加 `REPORT (undelivered): ...` 到 `State`，打印 `Relay to coordinator:` 并退出 1。启动继任者或移交地址需 `HC_TERMINAL_ID`；只读 `pack` 可离线用。

## 运行时提示通知

- 成功实时启动席位后，监听器在调用方空间运行，跨空间观察本项目已分配终端。
- **空闲安全 `.inbox/` 与统一告警闸门**：入队 `cowork/.inbox/` 的 `cw report`、发往协调员的监听器告警（`blocked`、`error`/`finished`、`idle`、锁停滞）、`monitor` 目标不可用告警与 `cw lock release`/`expect` 通知共用按目标的空闲安全闸门，不打断 `working` 或 `blocked` 目标。
- **队列冲刷**：入队项在目标稳定进入 `idle`/`done`（`2.5–3.0 s` 稳定窗；`idle` 用 `hc send --if idle`）后冲刷，跨交接／重绑重新解析逻辑目标（暂存期间目标经交接、重绑或关闭而变则取消并改投新目标；约 15 秒宽限后转写 `REPORT (undelivered)`），同目标 `N >= 2` 条合并为 ` || ` 分隔单行（`[cw inbox] <N> updates: ...`），去重、冲刷时汇总待发 FYI，并原子写入 `REPORT (delivered)` 且删除 `.inbox/` 文件。
- **防抖与告警**：
  - 阻塞提示等 2.5 秒（含 `agy` 自动放行），按 `(tid, dest, fingerprint)` 去重（`idle`/`done`/`finished`/`error`/移除时清除），目标忙碌时暂存并在 3.0 秒内按目标合并（单席位 vs 批量 `N >= 2`）。退出／错误等 1.5 秒。
  - 运行中任务回合结束转空闲后等 12 秒，若本回合新增任何**已写入记录的**受支持回执或锁通知（`REPORT (<outcome>): ...`、`REPORT to <dest> (<outcome>): ...`、`LOCK <resource> (released|expected)...` 或带时间戳旧通知；直接 `cw lock expect` 不写 State 行）即完全抑制 `idle` 通知——排除 `fyi`、`carried`、`REPORT (read)` 与任意正文要点（如 `- REPORT coverage pending`），使对端交接（`cw report --to <peer>`）仅抑制发送回合而不掩盖后续告警。
  - 存在未读协调员或失败报告（`coordinator_pending`）、`queued` 报告、生效 `cw monitor`、启动窗口及协调员/讨论（及旧 `research`）席位同样跳过空闲告警。否则发一次待发 FYI（`REPORT (carried)`）或 `idle without a report`。
  - 用量上限停止走现有 `idle`/`error` 告警（不做屏幕抓取自动续跑）。
  - 锁停滞定时器在持锁方空闲满 10 分钟（有生效 `cw monitor` 除外）或空闲锁 `next` 停滞满 10 分钟时告警项目协调员一次。
- 活跃监听器运行时（且 `COWORK_NO_WATCH != 1`），`cw start` 对短席位传 `--no-notify` 防重复父通知。运行期仅对 `agy` 精确的普通 `cowork/cw` 菜单自动选本会话授权；Codex 运行时自动按键暂缓（见[故障排查](#故障排查)）。
- **模式与重启监听器**：`cw watch start --notify-only` 改由人工决策，换模式或升级前先停旧监听器。监听器在 `.watch.lock` 声明本版本的单个标记；当 `cw status` 提示重启监听器时再手动重启（`cw watch start` 与 `cw monitor add` 打印同一单行告警且绝不自动重启）：托管监听器先 `cowork/cw watch stop` 再 `cowork/cw watch start`（保留 `--notify-only`），非托管／前台监听器手动中断并按原模式重启。设 `COWORK_NO_WATCH=1` 跳过自动启动。
- **`cw compact`**：`claude` 或 `agy` 协调员回合内记一次请求；回合结束后重启后的监听器仅在空输入行且无待发消息时键入 `/compact`，其余情况或监听器重启后丢弃并输出一行（拒绝 Codex）。
- **消息投递与 `draft_wait`**：有人打字时 `hc` 在最后按键后暂存自动消息 `draft_wait` 秒（默认 `60`，建议 `~/.config/herdr-core/config.toml` 设为 `180`），超时后连同草稿提交。离开前发送或清空草稿。
- **发送超时**：`cw` 最多等 210 s；运行当前版本监听器时 `cw report` 等 45 s 后入队；`--urgent` 绝不入队（超时以未确认退出 1）。目标变更会取消暂存发送并改投新目标；详见[升级细节](#升级细节)。

## 定时任务检查

- 工作席位不得对超过 `3–5` 分钟的后台／远程作业用短间隔 `sleep`/`ssh`/`wait` 轮询：应后台启动、注册 `cw monitor add`——优先 `--on-file <flag>`，或按预计耗时选周期（`<30m` 用 `10-15m` 或单次阻塞等待；`30m-2h` 用 `30m`；`>2h` 用 `1h-2h` 或 `--on-file`；`10m` 仅限带 `--until` 的最后 `<=90m` 收尾）——并结束回合。唤醒时仅查状态／日志尾，无变化即结束回合。
- **已提交入口+配置与 `--on-file` 桥接**：计算作业运行已提交项目入口+配置并设软任务预算（无按次打包、封存、包装脚本或 GO 放行单），可原子发布单次运行专属本地触发标记。在标记出现前注册 `cw monitor add <taskfile> --on-file <fresh-path>`（省略 `--every` 保留 `1h` 活性兜底）。标记仅提示检查——务必核验真实退出状态与证据并在关闭前 `cw monitor rm <taskfile>`。
- **管理监控**：`cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` 至少需 `--every` 或 `--on-file`（`--on-file` 拒已存在文件、符号链接、非目录祖先或根外路径；周期为正整数 `s/m/h/d` 至多 3650d；`--until` 为带时区未来 ISO 8601 硬停止；`--target` 覆盖终端；重跑 `add` 替换并重置省略项）。
- **短周期护栏**：无上限或 `>90m` 窗口内 `--every < 20m` 在 stderr 告警，并在 `cw monitor ls`、`cw status`、`cw handover pack` 附加 ` ! short interval`。
- **仅工作席位与移除**：`cw monitor` 拒协调员/对话席位（含 `away.md`）、指向协调员/对话终端、`wrap-up`/`closed`/`blocked` 及 State `BLOCKED:`（`UNBLOCKED:` 解除）。`cw monitor ls` 查看，`cw monitor rm <taskfile>` 关闭前必须移除（含过期/暂停/停止计划与 `--keep-terminal`），经 `cowork/.monitors/` 每任务 `.lock` 与 close 串行化（close 先胜报 `close in progress`）。
- **计划存储与暂停规则**：计划存于 `cowork/.monitors/<yyyymmdd>-<task>.json`，写 State 并在需要时启 `cw watch`（启动失败留计划并给恢复提示；重启步骤见[运行时提示通知](#运行时提示通知)）。
  - 监听器独立于终端事件检查到期与 `--on-file`，合并停机空档并先查 `--until`。不再符合资格的任务（`blocked`、State `BLOCKED:`、`wrap-up`、`closed`）静默暂停/停止，零 `hc` 调用与 `monitor.log` 写入，保留文件以保护关闭并在恢复后自动接续。
- **唤醒投递与状态标签**：就绪 `idle`/`done` 目标收精简检查或一次性 `--on-file` 唤醒（`idle` 用 `--if idle`，送达后将 `next_due` 顺延一周期）；忙碌/出错跳过（`--on-file` 30 秒重试）；已退/缺失目标通过 `.inbox/` 通知协调员一次（`--on-file` 退避至 `next_due`）。
  - 已领取检查记入默认输出的 `monitor.log`。列表标注 `active`、`expired`、`paused (blocked)`、`stopped (wrap-up|closed)` 或 `inactive (<原因>)`，显 `; on-file <rel>`（已触发加 `(fired)`），监听器停标 `! watcher stopped`。watcher 发提醒，席位查作业。

## 离线遥测与基准协议

在默认启用有界只读辅助子代理或将遥测升级进入 `cw` 前，先用**仅源码仓库提供的**纯标准库试点 `tools/cw-stats`（`tools/cw-stats --events <redacted.jsonl> [--events <more.jsonl> ...] [--json]`；`--json` 输出紧凑 JSON；由 `tools/test_cw_stats.py` 测试；`tools/` 不导出到公开 kit）。无守护进程、无实时抓取、无运行时钩子、无外部依赖；仅在两个独立导出器于同组夹具达成一致后晋升为 `cw stats`。

- **规范化脱敏事件模式**：以 `tools/cw-stats --help` 与 `tools/test_cw_stats.py` 为准：
  - **必填**：全局唯一 `event_id`、`timestamp`、`cli`、`scenario`、`arm`（`cw_only|native_only|hybrid`）、`model`、`run`、`session_id`。
  - **可选**：`task_id`、`parent_id`、`revision`、`role`、`operation`、单一归属 `phase`（`work` | `context` | `communications` | `management` | `audit` | `monitor` | `handover` | `unknown`）、`elapsed_s`、`artifact_digest`、`evidence_ptr`、`user_intervention_reason`、`token_deltas` 或累计 `token_totals`、`resource_interval`、`recovery`、`outcome`（`accepted` | `failed` | `reworked` | `rejected`）。
  - **布尔标注**：`productive`、`verified`（协调员 `decision`/`synthesis`/`acceptance`/`dispatch` 调用）、`independent_check`、`operation=finding` 所需 `evidence_resolved`、`child_inclusive`、`sequential_fallback`、`ineligible_safety`。
  - **不变量**：按 `event_id` 去重（保留排除标记），按 `session_id` 对累计值差分（负增量报错），求和子事件时排除 `child_inclusive: true`（完全排除的实验臂保持缺失而非零），拒绝原始提示词与凭据样式，显式报告 `unknown` 计数与指标覆盖率（`coverage`，未测量为 `null`）。
- **三组冻结基准场景**（相同冻结输入、隔离副本与合成作业，不重跑已验收工作）：**短任务：定位/计数**（精确答案与引用，含直接顺序基线）、**中任务：双模块改动含植入回归**（相同真值、diff 边界、独立验收与返工次数）、**长任务：无人值守重放**（延迟完成、锁竞争、强制协调员重启：零重复启动、正确归属、待决项全恢复、零重复用户回复；绝不豁免真实红档关卡）。
- **三臂与配对对比**：对比 `cw_only`、`native_only`（安全夹具，不支持的安全职能标 `ineligible_safety`）与 `hybrid`（持久席位 + 获准辅助子代理），单列 `sequential_fallback` 与 `ineligible_safety`。每个 CLI（`Claude`、`Codex`、`AGY`）内固定模型/推理强度、权限、预算、初始缓存与夹具，冒烟后在三个配对种子上轮换顺序，按 CLI 单独报告配对中位数、最小..最大区间、失败与缺失数据。
- **指标**：统计总 token（`input_incl_cache + output`）、`fresh_input`、缓存命中率（`cache_read / eligible_input`）、按阶段 `<phase>_tokens`/`<phase>_calls`、引导 token/耗时、协调员有效占比（`verified`）及未变输入上的重复 `read`/`write`/`run` 占比（排除 `independent_check`）。
  - 同时统计用户介入原因、`accepted/attempted`、`reworked/attempted`、单份获验产出耗时与 token、可追溯率（`evidence_resolved`）、资源利用率（`useful busy / allocated available`）、唤醒延迟/空闲空档及恢复指标（`time_to_first_action_s`、`recovered / expected`）。
- **晋升门槛**：仅在安全性、可追溯性与验收率不下降、零遗漏指令与越界、且有可复现的延迟或 fresh-token 收益且无实质退化时晋升，否则保持默认 `0` 辅助子代理。

## 故障排查

- **跨项目 `COWORK_ROOT`**：变量指向他项目时执行本项目 `cowork/cw` 会拒绝继续。传入 `--root` 或取消该变量；同一项目的合法 worktree 不受影响。
- **恢复已退出席位或终端身份错误**：
  - 以冷缓存在原会话重开已退出 `discussion` 席位或中途停止的工作席位：运行 `cowork/cw start --resume <taskfile>`（拒绝条件与边界见[协调员交接](#协调员交接)）。
  - 协调员旧终端已退出（`finished` 或 `not_found`）：在新 Herdr 标签页手动恢复同一会话后运行 `cowork/cw rebind`（或 `cowork/cw rebind <taskfile>`，亦支持 `discussion` 及旧 `research` 步骤；若继承过期 `COWORK_TASK` 先 `unset COWORK_TASK`），随后复查 `cowork/cw status` 并重发未送达项。
  - 若活跃会话误用另一会话的 `HC_TERMINAL_ID`：用 `echo $HC_TERMINAL_ID` 对照 `cowork/coordinator.addr` 并固定正确值（如 `HC_TERMINAL_ID=t22 cowork/cw start <taskfile>`），或从新标签页用 `cowork/cw handover adopt` 接管活跃空闲协调员。未设 `COWORK_TASK` 的调用方在 `start`、`lock next`、协调员 `lock take`/`release --force`、`handover context|tokens`、`set --ack` 与 `seat set` 前做身份校验；席位调用方、`handover --accept`、`report` 及无 Herdr 不受影响。
- **信任与权限提示**：`cw start` 和 `cw handover` 仅在以下两种情况调用 `cw approve`：(a) 路径与项目根目录精确匹配的文件夹信任提示（`cw start` 含任务 worktree）；(b) `agy` 对普通 `cowork/cw ...` 的权限提示（选 "always allow in this conversation"）。独立 `cw approve` 仅认根目录（不认同级目录）；其余或重复不匹配提示输出屏尾并退出 2（可用 `hc read <t> --lines 0` 查看或跑 `cowork/cw approve <t>`）。
  - 启动例外：启动 Codex 席位出现精确 `Update available` 菜单（`Update now` / `Skip` / `Skip until next version`）时选一次 `Skip` 并记 `startup: skipped codex update prompt`；其余更新画面照常停下。
- **Brief 内命令的权限提示**：Herdr 启动的席位为其已批准 Brief 内命令（含写入你指定的项目外文件夹）弹权限提示时，你已预先同意（2026-12-02）读屏后选会话级或安全命令前缀选项（"Yes, and always allow in this conversation" 或 Codex 特定安全命令前缀）。
  - **绝不可批准 shell 包装前缀（`zsh -c`、`bash -c`、`sh -c` 或 `/bin/zsh -lc`）**，否则绕过人工关卡。Git 写、破坏性/删除、推送/发布、Brief 外命令及高风险/未识别提示仍交给你。
- **Codex 命令形态与审批噪声**：`cowork/cw` 独立运行（不用 `&&`、`;`、`|`）且优先简单单条命令，以免 Codex 用 `/bin/zsh -lc ...` 包装而破坏 `~/.codex/rules/default.rules` 与会话前缀匹配。`cw watch` 对 Codex 运行时自动按键暂缓；单条命令、安全前缀规则与监听器去重 + 3.0 秒合并在保安全下降噪。
- **Codex 启动因账号错误退出**：任务确认未送达时提前退出，`cw start` 打印屏尾、删失败终端记录并在原 120 秒时限内同名重启一次。二次早退或清理失败则印屏尾停下且不改头部；检查尾部（及 `hc read <name> --lines 0`）与 Codex 登录状态后重跑 `cowork/cw start <taskfile>`。已送达或状态不明任务及 `cw handover` 绝不自动重启。
- **嵌套项目询问外部 `CLAUDE.md` 导入**：`cw init` 向 `CLAUDE.md` 写 `@AGENTS.md`。嵌套项目中 Claude Code 询问是否允许外部导入时，`cw approve` 刻意退出 2 并印屏尾，请在 Herdr 手动处理。
- **agy 状态滞后**：Herdr 可能在生成结束前报 `agy` 为 `done`。请以 `cw report` 为准，用 `cowork/cw check <taskfile> --compact`（完整：`cowork/cw check <taskfile>`）查看进展。

## 命令参考

全部 `cw` 命令（全局参数：`--root <dir>`）：

| 命令 | 用途 |
|---|---|
| `python3 ~/.agent-co-work/bin/cw init [--seat seat=agent:model:effort:life] [--upgrade] [--apply]` | 从发布 clone 安装或升级，并写入 `cowork/kit-version`。 |
| `cw upgrade [--kit <dir>] [--apply]` | 锁定并拉取发布 clone 生成升级计划，确认后应用并运行 lint。 |
| `cw seats` | 打印 `cowork/seats.tsv`。 |
| `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` | 原子更新一个或多个席位并追加一行 State。 |
| `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...'] [--all] [--apply]` | 按模型预览或本地应用切换，并通知已登记同伴项目。 |
| `cw project new <name>` | 创建 `cowork/projects/<name>/README.md` 及可选计划目录索引。 |
| `cw new <task> --seat <seat> --kind task\|step [--title "..."] [--project <name>] [--line main\|side\|-] [--parent <task>] [--agent agent:model:effort[:life]] [--args='...'] [--worktree]` | 创建任务或步骤记录（及可选 `.worktrees/<task>`）。 |
| `cw set <taskfile> key=value ... [--ack] [--keep-terminal] [--user-approved]` | 编辑经校验的记录头部并执行关闭／终端结束策略。 |
| `cw start <taskfile> [--resume] [--print]` | 在 Herdr 启动经关卡检查的任务／步骤、恢复已退出会话或仅打印命令。 |
| `cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` / `cw monitor rm <taskfile>` / `cw monitor ls` | 安装、移除或查看仅限工作席位的定时／文件触发检查。 |
| `cw watch [start\|stop] [--notify-only]` | 在前台运行事件监听、启动可见监听器或停止监听器。 |
| `cw check <taskfile> [--compact]` | 显示终端状态、近期 State 与 Wrap-up（或 `<= 1 KiB` 紧凑摘要）。 |
| `cw approve <terminal>` | 响应可识别的根目录信任或 `agy` 的 `cowork/cw` 提示。 |
| `cw compact` | 为协调员排队一次回合结束后的 `/compact` 请求。 |
| `cw status [--compact]` | 显示实时看板、告警、锁、容量摘要与 Git 提示。 |
| `cw lock next <resource> <task\|->` | 协调员设置或清空资源锁的唯一队首。 |
| `cw lock take <resource>` | 为调用方任务获取空闲或排队就绪的资源锁。 |
| `cw lock expect <resource> <time>` | 以空闲安全方式向后继任务或协调员发送参考释放时间。 |
| `cw lock release <resource> [--evidence <path>] [--note <text>] [--force --holder <yyyymmdd/task>]` | 释放锁、通知后继／协调员并写入一条 State 行。 |
| `cw report [--to <task>] [--urgent] [--fyi] "<conclusion>; <path>"` | 空闲安全汇报给协调员或活跃对端，或记录本地 FYI。 |
| `cw ack <taskfile>` | 以紧凑的 `REPORT (read): <=N` 水位确认待处理报告。 |
| `cw rebind [taskfile]` | 旧终端退出后，将手动恢复的协调员（或显式讨论席位）标签页重新绑定。 |
| `cw handover [context\|tokens \| project <name> \| --accept [--notify\|--no-notify]]` | 启动继任协调员，或接管地址行并打印交接包。 |
| `cw handover pack [--from RECORD]` / `cw handover adopt [--from RECORD] [--project NAME] [--seat SEAT]` | 查看只读交接包，或在新 Herdr 终端冷接管协调员。 |
| `cw index` | 重新生成 `cowork/README.md`、各项目 `INDEX.md` 与月度归档页。 |
| `cw lessons [yyyymmdd]` | 汇总 Wrap-up/Debrief 中的 `- lesson:` 到 `cowork/lessons/<date>.md`。 |
| `cw lint` | 打印版本、校验结构并输出长度、重复行与 Git 提示。 |

### 命令细节

- **`cw init` / `cw upgrade`**：见[安装细节](#安装细节)与[升级细节](#升级细节)。`upgrade` 锁定共享 clone，计划时 `--ff-only` 拉取，应用时不拉取并跑新 `cw lint`。
- **`cw seat set` / `cw seat swap`**：见[选择席位](#选择席位)关于引号、切换适配器清参及 `--all` 通知同伴的规则。
- **`cw new`**：创建 `cowork/projects/<project>/<today>/<task>.md`；`--title` 用直白话（无提交号、路径或内部代号）；拒绝已退役 `seat: research` 与非协调员 `COWORK_SEAT`。stdout 印路径，stderr 印角色、生效配置及项目任务的 advisor 模式。
- **`cw set`**：校验头部（含 `title=`、`result=`）；`--ack` 须配 `status=closed`，原子确认已送达报告、关闭并回显非占位 `Wrap-up:`（拒 `undelivered` 与未冲刷 `queued`）。关闭任务自动写 `closed_on`，缺 `result` 印可复制 `cw set ... result=...` 提示，并提醒保留的 worktree/分支。
- **`cw start`**：拒已退役 `seat: research`；监听器活跃时对短席位加 `--no-notify`；新启 `claude` 分配 `--session-id`。完整 `--resume` 规则见[协调员交接](#协调员交接)。
  - `--resume` 以冷缓存在原会话重开已退出 `discussion` 或中途停止的工作席位（完整有效页脚优先于 `session:`，无页脚用 `session:`；拒不完整/孤立末行不匹配已保存 ID、活跃终端、协调员、`draft`/`wrap-up`/`closed`、适配器不匹配、冲突 `args`、重复活跃/未关闭会话、传输错及缺失 ID；绝不回退新会话）。
- **`cw monitor`**：仅限工作席位；至少提供 `--every` 或 `--on-file`（仅 `--on-file` 时 `--every` 默认 `1h`）；无上限或 `>90m` 窗口 `<20m` 告警；在 `blocked`/`wrap-up`/`closed` 自动暂停/停止不删除。见[定时任务检查](#定时任务检查)。
- **`cw watch`**：前台监听、启动可见监听器（空闲稳定后单行 ` || ` 合并冲刷 `cowork/.inbox/`；当 `cw status` 提示时重启监听器），或停止已登记监听器。见[运行时提示通知](#运行时提示通知)。
- **`cw check`**：默认显示 `hc get` 状态、最后 3 条 `State` 与至多 10 条非占位 `Wrap-up`；`--compact` 返回只读 `<= 1 KiB` 视图（标识、状态、阻塞/错误、最近工作行、待处理回执 ID/目标、首条结果/证据行、溢出与源路径）。
- **`cw approve`**：除可识别根目录信任或 `agy` 普通 `cowork/cw` 菜单外，不按键退出 2。见[故障排查](#故障排查)。
- **`cw compact`**：仅限持行 `claude`/`agy` 协调员（需重启后监听器；拒 Codex）。记一次请求，回合结束后监听器仅在空输入行且无待发消息时键入 `/compact`，其余情况或监听器重启后丢弃并记一行。
- **`cw status`**：列出终端、未覆盖未关闭记录（已批未启步骤、离线记录）、未送达（含对端）/未读/`queued` 报告、`.inbox/` 孤儿/无效/不可达异常（`! `，只读）、待发 FYI、锁与紧凑只读 `Observed:` 容量行（`roots`、`standalone`、去重活跃 `seats`、按已分配未关闭记录计数的 `unknown_terminals`、去重 `worktrees`、`locks`、`native_helpers=unmeasured`；`Limits` 仍是唯一权威）。
  - 标记已关闭活跃终端、过期锁持有者与运行超 1 天（≥2 日历日）的长期席位，汇总 Git 提示。`--compact` 显精简看板与 `! `/lock/`Observed:` 细节（干净空闲输出 `Status: OK`，无 `>12h` 提示）。
- **`cw lock`**：`next`（协调员设/清队首）、`take`（调用方取空闲或排队锁）、`expect`（空闲安全参考预计）、`release`（空闲安全通知后继/协调员 + 一条 `State` 行；`--force --holder` 仅默认协调员；变更后失败退 3）。见[资源与锁](#资源与锁)。
- **`cw report`**：空闲安全发协调员（忙碌入 `cowork/.inbox/`；`--urgent` 仅立刻停机紧急绕过且绝不入队，超时未确认退 1）。`--fyi` 仅记录不发送（静默讨论席位打招呼后也用它采集 `session:`）。本地发送前 `EPERM` 快速失败；`HCTimeout` 查 `--lines 100` + `turn`；运行当前版本监听器时等 `45 s` 后入队（否则 `210 s`）。
  - `--to <task>` 发给打开且活跃的对端（已关闭或改绑改发协调员），且无论运行哪版监听器**一律**记录静默协调员 FYI 副本而不唤醒协调员（发送方或目标为协调员时跳过自发 FYI）；`--urgent`、带 `next` 锁释放、已关闭/改绑对端及对端投递失败仍唤醒协调员（协调员指向离线对端干净退 1）。
- **`cw ack`**：协调员以紧凑 `REPORT (read): <=N` 水位确认 State 和 Receipts 中的未送达/`queued`/未读报告（仅证回执已读清，与处理/用户回复分离），保留历史并兼容旧格式。
- **`cw rebind`**：旧终端退出（`finished`/`not_found`）后，将手动恢复的 `coordinator`（或显式 `discussion` / 旧 `research`）标签页重绑原记录并采集 `session:`。
- **`cw handover`**：`context`/`tokens`/`project <name>` 启动继任者；`--accept` 接管地址行（默认 `[no-notify]` 不唤醒前任；`--notify` 启用）并打印交接包；`pack` 只读查看；`adopt` 新终端冷接管。
- **`cw index`**：重生成 `cowork/README.md`、各项目 `INDEX.md`（未关闭 + 最近 30 条带标题和结果的已关闭任务）及月度 `index/<yyyymm>.md`（带生成注释，绝不覆盖符号链接或非其生成的月度页；若月度页无法写入，其记录仍可从 `INDEX.md` 访问）。
- **`cw lint`**：输出 `cowork/kit-version`，校验项目/任务/席位结构，告警节行数、超 300 字符条目（`Plan`、`Decisions`、`Goal`、`State`、`Handover`）、重复行、Git 提示及平铺计划缺 `Summary`/`## Key Conclusions`（跳过 `Superseded by`、`Status: superseded|frozen`、已关闭记录与生成 `INDEX.md`/`index/*.md`）。

## 已知限制

- **固定适配器集合**：内置启动与审批适配器仅支持 `claude`、`codex` 和 `agy`；未知 agent 会报错。
- **严格限定的自动审批**：仅自动处理可识别的提示，详见 [故障排查](#故障排查)。
- **无加密级强约束**：`approved: user, yyyy-mm-dd` 与席位角色只做格式/日期校验，不构成防止手动篡改的安全边界。
- **有界启动重试与人工恢复**：启动恢复详见 [故障排查](#故障排查)；过期锁只会标记（`! stale holder`），永不自动释放。
- **命名与可见性上限**：名称限 1-20 字符（`[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?`），终端名为 `yyyymmdd-<task>`，冲突时加后缀 `-2`..`-99`（`8+1+20+3=32` 字符；耗尽报错 `All terminal names {base} through {base}-99 are taken.`），从不截断，调用方无 `herdr.space` 标签时会发出警告并以隐藏终端启动。
- **单元测试范围**：`tests/` 使用隔离的模拟 `hc`/`herdr-app`/`git` 二进制、回环 HTTP 测试服务、本地 Git clone 测试仓库、捕获的提示界面文本以及真实的并发锁竞争进程；实机多 agent 交接未纳入自动化测试套件。

## 仓库布局

- **目录结构**：`bin/cw`（CLI 入口）、`bin/cwlib/`（纯标准库 Python 3 模块）、`skills/`（`cowork`、`cowork-worker`、`cowork-init`、`cowork-seat`、`cowork-consolidate`、`cowork-away`）、`templates/`（包含用于目标项目 `docs/plans/` 的 `plans-index.md`、`plans-readme.md` 和 `brief-template.md`）、`guide/`（运行流程图与 agent 参考）、`tests/`、`index.html`（公开概览页）与 `.nojekyll`（GitHub Pages 原样提供文件）。
- **单一规则来源**：所有席位遵守的规则维护在 [skills/cowork-worker/SKILL.md](../skills/cowork-worker/SKILL.md)（建议不超过 4 KB），协调员规则在 [skills/cowork/SKILL.md](../skills/cowork/SKILL.md)（建议不超过 10 KB）；`AGENTS.md` 的标记区块仅保留常驻核心摘要与重载指针（启动和讨论提示词加载 `cowork-worker`，交接、冷接管及协调员提示词加载 `cowork`），其余四个技能仅链接至此，不重复陈述规则。
- **日常校验**：在 kit 仓库中运行 `python3 -m unittest discover tests`；在已初始化的项目中运行 `cowork/cw lint`，校验该项目的协作记录。

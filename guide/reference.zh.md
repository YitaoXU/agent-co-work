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

`upgrade --kit <dir>` 可指定其他发布 clone（默认 `~/.agent-co-work`）；计划与应用需使用同一选项。`--seat` 的 `=` 后恰好接四个字段。可选 `args` 在安装后用 `cw seat set --args='...'` 配置；不得在整个席位上设置 `-a never`。

## 安装细节

固定在 `~/.agent-co-work` 的发布 clone 供所有目标项目共用。新项目中，协调员会在 `~/.agent-co-work` 克隆或更新发布版、阅读 `cowork-init` 技能、检测可用 CLI 和模型、使用 `python3 ~/.agent-co-work/bin/cw` 安装、用 `cowork/cw lint` 检查安装版本，并加载已安装的 `cowork` 技能（有 skill 工具则用工具，否则阅读 `.agents/skills/cowork/SKILL.md`）。升级使用 `cowork/cw upgrade`（调用发布 clone 当前的 CLI 和资源），完成后同样加载已安装的 `cowork` 技能。

**席位**：根据已安装的 CLI 查看[选择席位](#选择席位)与[席位](../README.zh.md#席位)，其中包含单 CLI 示例。首次安装前，可向 `init` 传入 `--seat <seat>=<agent>:<model>:<effort>:<life>`（可重复指定）覆盖默认席位；检查新计划后，在完全相同的命令中追加 `--apply`。使用 `cowork/cw seats` 查看已安装的席位表。

**Kit 版本**：首次安装的计划显示 `kit: to <sha>`，版本有变化的升级显示 `kit: from <old|unknown> to <sha>`。首次安装或升级会写入 `cowork/kit-version`，内容为一行 clone 的完整 HEAD 提交和 origin URL（移除 HTTPS 凭据）。`cowork/cw lint` 会输出已安装版本，供你与计划核对。仅在无告警和错误时输出 `Caps OK.`；长度或重复行提示显示 `Validation OK; <n> over guideline.`；Git 提示单独使用 `git advisory (trunk=...)` 前缀，不计入该数量。版本未变时不输出版本变更行。普通 `init` 保留旧项目的版本状态，包括缺失的版本文件；使用 `--upgrade` 才会记录安装的发布版本。`init` 对 kit 未提交改动和开发仓库仍仅告警；`upgrade` 则拒绝这些 clone。

**`init` 会触及的内容**：创建 `cowork/cw`、`cowork/cwlib/`、`cowork/.gitignore`、`cowork/kit-version`（仅首次安装）、`cowork/seats.tsv`、`cowork/coordinator.addr`、`cowork/projects/_misc/<today>/coordinator.md`、`cowork/projects/_misc/INDEX.md`、`cowork/README.md` 和 `cowork/lessons/README.md`；将六个技能（`cowork`、`cowork-worker`、`cowork-init`、`cowork-seat`、`cowork-consolidate`、`cowork-away`）复制到 `.claude/skills/` 和 `.agents/skills/`；首次安装时向根目录的 `.gitignore` 追加缺失的 `/cowork/`、`/output/`、`/.scratch/`、`/.tmp/`、`/.worktrees/`（计划中列出；去除行尾空白后，带或不带根目录锚点的已有行均算存在），向 `AGENTS.md` 追加带标记的常驻核心区块，并向 `CLAUDE.md` 添加 `@AGENTS.md`。已有安装的普通 init 和 `--upgrade` 逐字节保留根目录的 `.gitignore`，缺少默认项时提示。在改用锚点默认项之前安装的项目可能写的是不带锚点的 `cowork/`，它也会忽略 `.agents/skills/cowork/` 和 `.claude/skills/cowork/`；如需跟踪已安装的技能，请手动改为 `/cowork/`。普通 init 保留其他已有内容（包括标记指令块以外的已有项目文字），对已更新的安装重复运行会打印 `nothing to do`。执行 `python3 ~/.agent-co-work/bin/cw init --upgrade`（随后 `--upgrade --apply`）仅刷新 `cowork/cw`、`cowork/cwlib/`、`cowork/kit-version`、由套件维护的 `cowork/.gitignore`、复制的技能和 `AGENTS.md` 的标记区块。`cowork/.gitignore` 来自 `templates/cowork-gitignore`，仅包含五项：`/.watch.lock`、`/.watch-start-*`、`/.coordinator.flock`、`/.monitors/` 与 `/.inbox/`；升级计划在文件缺失时列为 `create`，现有普通文件的字节内容不同时列为 `replace`（包括非 UTF-8 内容），完全相同时列为 `unchanged`。若该路径为符号链接，则在写入前拒绝操作；请将其替换为普通文件。

首次安装还会在计划中列出并用随附模板创建项目目录索引 `docs/plans/README.md` 和 `docs/plans/brief-template.md`。先查找顶层名为 `docs` 的条目（不区分大小写）：没有则用 `docs/plans/`；只有一个且为非符号链接目录时，只列出该目录一次，若没有名为 `plans` 的子条目（不区分大小写），则沿用磁盘实际目录名，例如 `Docs/plans/`。已有 plans 条目时静默跳过创建。若有多个匹配的 docs 条目、匹配项为文件或符号链接、或列目录出错，则提示并跳过创建；不进入有歧义的目录或符号链接目标。安装后的普通 init 和 `--upgrade` 不创建也不触及这两个文件；未找到 plans 条目或跳过检查时打印一条提示。

`cw project new <name>` 仅在存在唯一可读取的非符号链接 `docs` 目录、其中有唯一可读取的非符号链接 `plans` 子目录、且无同名项目条目时，从目录模板创建计划目录的 README（检查均不区分大小写）。沿用两级目录的磁盘实际名称，与 `cowork-outputs:` 声明无关；否则（包括列目录出错）仍创建项目记录，不改 plans，只打印一条提示。

**使用服务器的项目**：如果项目在服务器上运行作业，`cowork-init` 的可选步骤会询问 [templates/server.md](../templates/server.md) 中的每个占位符，填好规则供用户确认后，保存到 `docs/server.md`（或项目声明的文档路径）。已有服务器指南绝不覆盖，并在 `AGENTS.md` 的标记区块之外添加指针。硬件信息在沙箱外探测前保持未验证状态。

### 环境要求

- **宿主系统（macOS / Linux / POSIX）**：`bin/cw` 无条件导入 `fcntl` 并使用 `fcntl.flock` 串行化资源锁；不支持原生 Windows Python。
- **Python 3.9+**：仅使用标准库；`bin/cw` 无第三方依赖。
- **Herdr（`hc`，已测试 0.1.22）**：用于实时启动、审批、状态查看、汇报与交接；离线记录管理与命令预览时不强制要求。
- **Agent CLI（`claude`、`codex`、`agy`）**：只需安装 `cowork/seats.tsv` 或单任务覆盖配置中实际用到的 CLI，不要求全部安装 - 纯 Claude 配置只需 `PATH` 中有 `claude`（纯 Codex 配置只需 `codex`）。
- **`git`**：用于克隆和更新 GitHub 发布仓库、识别发布版本，以及通过 `cw new --worktree` 创建隔离工作树。安装后的记录管理命令无需 Git。

### 升级细节

- `cowork/cw upgrade` 检查发布 clone，执行 `git pull --ff-only`（失败后重试一次），并展示升级计划与 SHA。更新沿用 Git 配置的上游分支语义。
- 用户确认后，协调员运行 `cowork/cw upgrade --apply`，**不再次拉取**，直接应用当前 clone，然后运行新安装的 lint。每次计划或应用都对 clone 的 Git 目录加排他锁，直至发布版 CLI 读取完资源；并发调用会打印一行等待提示并阻塞，不创建锁文件。审阅至应用期间应保持共享 clone 不变；若其他项目更新了它，先重新审阅计划。旧版 CLI 和直接执行的 Git 更新不使用此锁，需错开运行。
- 对照确认的计划核对安装 SHA。升级刷新 CLI、内嵌模板、复制的技能、版本记录、由套件维护的 `cowork/.gitignore` 和 `AGENTS.md` 标记块。席位、任务记录、协调员地址、根目录的 `.gitignore` 及标记块以外的项目文字保持原样。
- 应用升级后（尤其跨过 Plan 70、Plan 76 或 Plan 77 时），检查 `cowork/cw status` 是否提示旧版监听器缺少 `compact_read_receipts`、`monitor_timers`、`monitor_on_file`（`on-file monitors`）或 `idle_inbox`（`idle-safe inbox`；`cw watch start` 和 `cw monitor add` 复用旧版监听器时也会打印同一告警）。托管监听器请手动运行 `cowork/cw watch stop` 后再运行 `cowork/cw watch start`（原监听器启用了 `--notify-only` 时予以保留）；非托管／前台监听器无法通过 `cw watch stop` 停止，须手动中断进程并按原模式重启。升级绝不自动重启监听器。
- kit 文件缺失、kit 不是 Git 仓库根目录、使用开发仓库、有任何未提交或未跟踪文件、项目安装不完整或两次拉取失败，都会停止升级。两次拉取失败后，CLI 提示若有其他项目正在从同一 clone 升级，则等待后重试；若沙盒阻止网络访问或对发布 clone 的 `.git` 的写入，则在沙盒外重试。随后打印基于现有 clone 的精确 `init --upgrade` 计划与应用命令。使用回退前先检查 clone。若旧 CLI 不支持 `upgrade`，协调员先执行上方旧版命令一次，此后使用短命令。

2026 年 11 月至 12 月迁移的路径，可在相应项目的 `cowork/projects/MOVED.tsv` 中按旧引用查找。

### 使用 Herdr 应用

打开 Herdr，用标签栏的 `+` 在项目文件夹打开终端。在其中启动协调员 CLI，粘贴[协调员提示词](../README.zh.md#协调员提示词)。Herdr 技能说明（`hc --skill` 约 `22.2 KB`、`herdr-app --skill` 约 `14.7 KB`）严格按需加载：常规操作只需 `cw` 及基础 `hc ls/get/read/send/keys`，仅在 `cw` 之外排查 Herdr 问题时运行 `hc --skill`，仅在明确涉及 UI 布局请求时运行 `herdr-app --skill`。

启动席位时，`cowork/cw start` 把调用方的 `herdr.space=<id>` 标签传给 `hc run`，不设置 `herdr.tab`，请求在同一空间创建新标签页。长席位使用 `--no-parent`；短席位使用 `--parent <caller t-id>`，且仅当 `COWORK_NO_WATCH != 1` 且启动时已有活跃监听器持有 `cowork/.watch.lock` 时追加 `--no-notify`（因此首次启动、`COWORK_NO_WATCH=1` 或监听器不可用时仍保留 Herdr 父终端回退通知）。

首次 `init --apply`、已送达任务的启动（含交接）、`handover --accept` 及 `cw rebind` 还会通过 `herdr-app` 设置前端 tab 名称。匹配终端 ID 及可用的 space/tab 标签，已同名时不操作；新后台 tab 最多查询三次，间隔 0.1 秒。每条 GUI 命令限时 5 秒，缺少程序或命名失败不影响主命令。调用方名称为空时先取 hc title，再回退到 init 的 `<today>-coordinator` 或接管记录的 `<yyyymmdd>-<task>` 标识。

`agy` 启动顺序为 run → wait → 发送任务，不再发送开场轮次或 `/rename` 按键。首次 init/接管且 hc 识别调用方为 agy 时，或查询自身任务且记录中的终端与 `HC_TERMINAL_ID` 相符时（含 `cw report`，每次命令最多一次），通过本地 `UpdateConversation` 接口同步会话名称。需要同时存在 `ANTIGRAVITY_LS_ADDRESS`、`ANTIGRAVITY_CSRF_TOKEN` 和 `ANTIGRAVITY_CONVERSATION_ID`；地址仅接受回环 host:port（localhost、127.0.0.1、::1 或 [::1]，端口 1–65535），禁用代理与重定向，限时 2 秒，错误不阻断主命令。启动子席位或发起交接不会重命名调用方自己的会话。Codex 保留原 `/rename` 按键流程。

## 选择席位

`templates/seats.tsv` 中的默认三 agent 配置仅作示例（单 CLI 与多 CLI 预设见[席位](../README.zh.md#席位)）。任何席位都可以使用任意受支持的适配器（`claude`、`codex`、`agy`）及该 CLI 接受的任意模型与推理强度。可选的第六列带引号 `args`（`-` 或留空表示无）用于提供额外适配器 CLI 参数，按 shell 风格引号规则拆分（内层引号可保留空格，不执行 shell 展开）并原样追加到适配器 argv 末尾。

协调员先在沙盒外检测已安装 CLI 和模型（`command -v claude codex agy`、`agy models`、`codex debug models`、Claude 别名），再只用已安装项提出推荐表（包含 `worker-text` 和 `discussion`），提示缺失的 CLI 并提供单 CLI 配置。选择保留默认值 / 调整席位；每个调整问题提供默认配置 / 自填 `agent model effort [life]`。Claude 协调员使用问题工具（每次最多四问），其他协调员在聊天中询问。应用前确认完整表格。Claude、Codex 或 agy 均可单独使用。

Claude 的 effort 为 `low`、`medium`、`high`、`xhigh`、`max`；agy 列出相同级别，并将 effort 放在模型名中（如 `gemini-4-neon-high`），因此应保持二者一致。Codex 的 effort 取决于模型，以本机模型列表为准。不要选择 `ultra`（自动委派子 agent）；未列出的值保持未验证。这些是探测指南，不是 CLI 内硬编码的校验规则。

已有项目保留旧 `coder-heavy` / `coder-light` 行及记录；升级不会迁移席位。项目缺少某个模板默认席位时，会回退到内嵌默认行，后续可用 `cw seat set` 将自定义行追加到旧项目。

机器默认席位保存在 `${COWORK_CONFIG_DIR:-~/.config/agent-co-work}/seats.tsv`。协调员在沙盒外探测已安装的 CLI 和模型，按七种组合之一提出五列表格，确认后保存。新项目的 init 读取这份表，读不到时使用套件模板。项目专属设置可用 `init --seat` 覆盖。CLI 安装情况有变化时，重新探测并确认才更新机器预设。应用 init 或 upgrade 时，当前项目的绝对路径会去重登记到同目录的 `projects` 文件。目录不可写或设置了 `COWORK_NO_REGISTER=1` 时跳过登记。升级会提示项目席位与默认值的差异。日常命令在项目内解析席位。[机器席位预设](../skills/cowork-init/SKILL.md#machine-seat-presets)

- **按名称更新席位。** 运行 `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]`。名称必须非空且不重复，全部校验通过后才写入。省略 life 时，各席位沿用自己的生命周期。
- **按模型切换。** 用 `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...']` 预览表中明确使用旧模型的行，加 `--apply` 才写入。两个命令都保留行注释。同一适配器沿用原有参数，切换适配器时显示并清除旧参数。可传入替换值，或用 `--args=-` 清空。应用改动后，在调用方记录中追加一行 State。输出列出需重新启动才采用新配置的运行中或阻塞的 task、step 和 seat，使用任务级 agent 覆盖的记录除外。
- **跨项目切换。** 在沙盒外给 swap 加 `--all`，查看机器默认值、已登记项目中匹配的席位、参数、运行记录和各项目的 `*` 协调员。加 `--apply` 会更新当前项目及机器五列表。其他在线的默认协调员各收到一条本地应用命令，离线项目显示对应命令，缺失目录显示 `missing (skipped)`。
- **为单个任务指定 agent**：向 `cowork/cw new` 传入 `--agent <agent>:<model>:<effort>[:<life>]`，或运行 `cowork/cw set <taskfile> agent=<agent>:<model>:<effort>[:<life>]`（`agent=-` 恢复席位默认值）。省略 `life` 时沿用席位设置。同一适配器的覆盖保留席位 `args`；切换适配器时省略席位 `args`，任务 `args:` 仍然生效。席位的角色和命名规则保持不变。
- **单任务额外参数**：`cw new ... --args='-a never'` 或 `cw set <taskfile> 'args=-a never'` 将任务参数追加在席位参数之后，三种适配器一致。`args=-` 仅清空任务参数；旧记录缺少该字段时视为空。使用 shell 风格引号但不执行 shell 展开；`args: --label "run # 1" # comment` 保留引号中的井号。无人值守选项只放在需要它的任务上。

每个任务按主要工作单独选席，每条工作线保持一名粗粒度主责执行者，并在对应 CLI 的热缓存窗口内复用热执行者处理后续跟进或窄幅修复（`claude` 约 `60m`／`1h`；`codex` 约 `30m`，在约 `25-30m` 内串联后续任务以避免冷启动；`agy` 更短且波动，实测约 `20-30m` 空闲存活、约 `38m` 内失效，大上下文时偶发短间隔淘汰，不要假定严格的 `5m` TTL），不微拆成短命席位或额外 worktree。将本地准备与评审合并为单个粗粒度阶段（在 GPU/主机被阻塞期间不做逐叶微派发或投机性本地折腾），并在工作席位完成且空闲后及时关闭终端（`cw set <taskfile> status=closed --ack`），避免已结束终端滞留。不要提前启动下游短缓存／`agy` 席位（例如撰写文档或笔记的 `worker-text`）在漫长的上游运行期间空等；待上游输入就绪后再启动，使其在单个热缓存窗口内连续完成并直接关闭（`closed --ack`）。长任务通过早期验收后，例行监控和数据回传可以交给一个 worker-light step（不用 `agent:` 覆盖），由它接管监控定时检查。worker-text 可以用简单的 shell 命令转换格式或渲染图表。worker-light 的 Brief 列出要改的每个文件，worker-text 的 Brief 指明来源、交付物和读者。格式不直观时给出示例。新项目 Plan 表用 Seat 列记录席位，合并行填 `-`。偏离默认选席时在 Summary 说明理由。

**轻量工作四级路由：**按成本从低到高选用符合条件的路由，绝不借无父任务 step 或 advisor step 绕过审批（保留既有 advisor 模式、具名文件与工作席位义务，不新增 `ephemeral` 类型）：

| 层级 | 边界 |
|---|---|
| **直接查询（Direct）** | 单次有界、已授权的查找、计数或定位（附来源作答）。协调员直接编辑上限仍为 1–3 个小型文档/记录，不改代码/测试。 |
| **热执行者（Warm owner）** | 同一获批问题与风险级别；在已有热执行者上串联相关探测并汇总返回单份结果（不为每次探测冷启动）。在存在实测延迟收益时，可按下方规则使用经显式授权的有界只读辅助子代理处理独立只读分片。 |
| **轻量 `cw`（Lightweight `cw`）** | 已批准父任务下的有界绿档工作且需要独立可恢复负责人：用 `cw new <id> --kind step --parent <name> --seat worker-light`，记录内写明精确输入、停止/预算与验收，走正常 `cw start`、一次 `Wrap-up` 与 `cw report` 及正常关闭。 |
| **完整 `cw`（Full `cw`）** | 新范围、代码归属、较大黄档改动、红档关卡、共享资源、长作业或独立/面向用户角色（保留完整审批与角色检查）。 |

### 有界只读辅助子代理边界（Claude、Codex、AGY）

外层 `cw` 掌握**全部**权威；内层 CLI 辅助子代理严格采用按需启用（默认 `0`），仅可通过 Brief 中 `Budget limits` 行的显式条款授权（见 [templates/brief-template.md](../templates/brief-template.md)，例如 `local readers <=2 total, <=2 concurrent, 90 s, 12k combined tokens, read <paths> only; stop & join before handover/close`）。

- **外层 `cw` 掌握全部权威**：独立非作者红档 `auditor` 与人工关卡、独占锁/GPU 持有者、长作业与 `cw monitor`、持久化写入者、权限升级审批、`coordinator`、`research` 以及面向用户的 `discussion`。工作席位的辅助子代理**绝不可**独立验证其父任务。
- **内层辅助子代理（按需启用，默认 `0`）**：仅限严格有界的只读本地代码检索、文档/日志提取或无副作用微检查；由父席位核验引用、汇总并单次汇报。**辅助子代理内严禁**：文件编辑、二次派生、worktree、网络访问、锁操作、后台作业、审批、联系用户或任何 `cw` 写操作。
- **配额、计账、生命周期与证据**：协调员在派发前将空闲 **Agent** 槽位分配给各负责人，保证 `active seats + outstanding helper reservations <= global Agent cap`（含同时运行的多个父席位），且不额外授予任务线、worktree 或资源额度。子代理的启动引导、缓存、输出、重试、审批、汇总、耗时与费用一次性计入父任务。同时适用用户、离席、项目与运行时中最严格的约束。交接或关闭前必须停止并回收全部辅助子代理，未确认终止前不确定槽位继续占额。在父任务现有证据中按 `parent task / child ID / source@revision:lines or command+exit / finding / usage` 记录，并保留分歧。

| CLI / 运行时 | 原生辅助能力（当界面暴露且获准时） | 契约与优雅回退 |
|---|---|---|
| **Claude** | `Agent` | 相同只读契约；绝不按品牌推断能力 |
| **Codex** | 原生子代理（native subagents） | 相同只读契约；绝不按品牌推断能力 |
| **AGY** | `invoke_subagent` | 相同只读契约；绝不按品牌推断能力 |
| **无原生辅助能力的 CLI** | 无 | 同一工作席位顺序执行相同的有界检查 |

**回退与部分失败**：若工具缺失、委派被禁用、范围不清、权限/边界无法强制执行、配额余量不足或不支持取消，则同一工作席位直接顺序执行，绝不静默启动替代席位。部分失败时保留已核验结果，仅在剩余预算内补做缺失部分。

**三层解耦、`Pilot / Exploration / Formal` 对齐与增量红档审查：**将领域代码与 GPU 调度代码严格留在项目本地（`cw` 不内置 GPU 调度器），并将实验流水线拆分为三层——**Layer 1（冻结基础设施）**（运行器、调度、资源/驱逐护栏、锁、监控挂钩与硬预算上限，按 `<入口>@<SHA>` 冻结引用并在现有证据旁维护项目自管的小型冻结基础设施清单，见[定时任务检查](#定时任务检查)；启动前校验干净/精确 SHA、禁止按任务重写监控/驱逐/硬预算护栏，基础设施变更即回到红档）、**Layer 2（协议层）**（数据集、划分、指标、对照与验收契约）与 **Layer 3（候选方案层）**（算法差异、超参数、提示词与扫描配置）。通过冻结的 Layer 1 基础设施保证安全、权限、数据与硬预算全档位一致，并与绿/黄/红三档对齐（绝不重跑已通过的审计或运行）：

| 实验档位 | 审计档位 | 变更边界 | 校验与资格继承规则 |
|---|---|---|---|
| **Pilot** | **绿档（Green）** | 例行/低风险运行；基于**冻结 Layer-1 SHA** 的参数、矩阵或样本扫描 | 继承 Layer-1 资质 + 执行者自检 + 自动/协调员抽查；出现新风险即升级 |
| **Exploration** | **黄档（Yellow）** | 普通代码/文档/计划；基于**冻结 Layer-1 SHA** 的 Layer-3 算法 diff | 执行者定向测试 + 协调员审阅 diff、链接、事实与测试输出（不启全新审计员） |
| **Formal / 基础设施变更** | **红档（Red）** | 正式核心运行/结论、新建 Layer-1 基础设施、资源/驱逐/锁/预算/共享核心代码修改、不可逆或高成本启动 | 强制**非作者** `auditor` + 人工关卡（计算任务含启动前配置核对、早期关卡与量化结论独立核读） |

**审计员复用与并行预审：**每次红档审查都强制要求非作者独立性（不得由实现者自审）。新红档范围使用**全新**非作者审计员；窄幅修复、同工作线增量 diff 与批量基础设施检查优先**复用**原热缓存非作者审计员。审计员 Brief 只提供最小资料包（`git diff`/提交区间 + SHA/依赖清单 + 证据路径，严禁全仓或历史扫描），并将下一批任务的增量预审与当前 GPU 运行并行流水化。

**任务 / Agent / 资源三维并发：**在 `cowork-away` 的 `Limits:` 与项目协议中区分三个独立维度——**任务并发（Task concurrency）**（独立研究主线数）、**Agent 并发（Agent concurrency）**（活跃席位/worktree 数与 token 消耗）及**资源并发（Resource concurrency）**（项目自管的硬件/GPU 分配，例如在任务上限内通过项目协议与 `cw lock` 让单个任务跨多卡分片）。

**三 CLI 角色适配与成本指南：**按各 CLI 优势与 flat-`1M` 定价结构匹配席位。`Claude Opus` 适合 `coordinator`（1 小时缓存复用率高、fresh 输入少；交互期约 `250–300k` 请用户 `/compact`，无人值守 `away` 约 `350–450k` 交接，避免 `cache_read` 主导成本）、`advisor` 与 `discussion`；`Codex` 适合 `worker-heavy`（复杂代码与长 GPU/计算运行；自动压缩廉价稳定，按阶段断点或 `1–2` 次压缩后交接）；`AGY`（`gemini-4-carbon-high` / `neon`）适合 `coordinator-alt`、`worker-text` 及轻量 CPU/脚本类 `worker-light`（优先让自然自动压缩 `~500k -> ~24k` 在 `away` 中执行 `1–2` 次，取代 `60%–80%` 冷交接；禁止每次唤醒轮询 `hc read --lines 0` 查看百分比）；`Claude Sonnet` 仅用于本地编码/分析类 `worker-light`，或在严格避免短间隔 `Bash` `sleep`/`ssh` 轮询循环的前提下使用。

首次拟定 Plan 时，将顾问模式记入项目头部和 Decisions。缺少 `advisor:` 按 `ask` 处理。`ask` 在每次批准时提供“先请顾问审阅”选项，`always` 每次先审阅，`off` 仅在用户要求时审阅。`auto` 依据核心任务循环中的条件决定，跳过时在批准消息中写 `advisor: skipped (<reason>)`。[核心任务循环](../skills/cowork/SKILL.md#task-loop)

## 讨论席位

当用户请求打开讨论席位（可指定希望使用的 agent），或进行重度算法／实验深潜以免撑爆协调员上下文时，将其分流到专注的 `discussion` 席位（喂给该主题完整文档与数据；研究模式下也可交由 `research` 席位）：协调员准备含 Goal 和上下文文件列表的独立 step，启动后告诉用户标签页名称。讨论席位会先打招呼并等待，用户直接在该标签页讨论。只有用户明确要求时才编辑项目文件，绝不暂存或提交；用户结束讨论时，它才汇报结论和未决问题。收敛后，协调员阅读总结、记录决策，并将已定结论与已排除方向提炼回 ≤25 行的 `Plan Head`（让后续协调员仅用约 500 tokens 即可掌握科学全景图），随后关闭记录。

聊天公式只保留简短、单层表达式；多行、分式、矩阵或多字符下标推导只在一个 `.md` 文件中写一次，聊天仅给 2-3 行纯文本结论和 `file://` 链接，不重复公式，也不为聊天展示逐轮编译 LaTeX。讨论席位可在分配的 outputs 目录写推导或笔记；其他项目文件仍需用户明确要求才编辑。

## 研究席位

仅面向大型、跨周、运维密集研究型项目的可选长期席位（`seat: research`，无父任务；默认为单协调员）：用户让协调员“开启研究模式”，协调员创建并启动它、告知标签页名称，然后留在后台。用户在该标签页与研究席位讨论科学问题；它拥有 `ideas` 与计划文档，直接阅读证据，不启动任何工作。普通项目只保留一个协调员，无需研究席位。单一入口下，用户只与研究席位交流（想法、结果、进展、Plan/Brief 批准、离席请求），它用 `cw report` 逐字转达用户的原话，由协调员记录；有研究席位在线时，协调员把紧急用户决定（失败与停止关卡、预算、删除、发布、推送）立即用 `hc send` 交给它（非紧急转达暂存于 `State` 批量发送，跳过 FYI，避免冷唤醒，并在交接时保留未送达项），由它用用户的语言如实转达问题（对照证据核对并附上自己的建议），并把用户的回答逐字带回；仅在没有在线研究席位时，协调员才直接联系用户。它仅在三个事件用单行普通 `cw report "<what>; <plan>"`（不写长段文字）通知协调员：计划文档新增 `## Decisions` 条目、`Status: ready-for-brief`、最终 readout。在 `Status: ready-for-brief` 时，若报告一并携带用户对该冻结计划版本的执行批准原话（且已满足适用的顾问模式），协调员即可将该授权、日期与计划路径记入 README `Decisions`，写一行编号 Brief 引用确切计划小节（命令、选择、范围、预算、验收、停止条件、输出），运行 `cowork/cw set <taskfile> status=approved "approved=user, YYYY-MM-DD"` 并直接派发，省去第二次审批往返；任何缺口、参数变更、新增费用、删除、数据迁移或发布仍走常规审批。计划文档的 Decisions 只记科学与设计；授权（发布、花费、Plan/Brief 批准）由协调员记录在项目 README 的 Decisions 中，并为每份计划只加一次链接。有研究席位时协调员不做科学判断：它检查运行关卡与证据完整性，并用 `hc send` 发送 `evidence ready: <path>`，不再重复全文阅读决定性科学产出（仍保留运行验收与必需的独立审计）；工作席位只汇报数字；研究席位完整阅读证据、选定结果行并撰写 readout。默认模型为 opus（`claude claude-opus-5-5 high long`）；研究模式下协调员席位在下次交接时换用较轻的配置（由协调员请用户从已安装 CLI 中选择 Neon `agy gemini-4-neon-high high`、Codex `codex gpt-6.3-astra high` 或 Sonnet `claude claude-sonnet-5-5 high`），结束研究模式时恢复原配置。它不在判断所依赖的证据上省 token（省在聊天和重复阅读上）：批量视觉或日志证据（大量图片、长日志）交给子 agent 汇总成一张表，大型表格或 JSON（>100 行或大体积扫描结果）用本地脚本压缩成一张小表（保留计数、排除项、失败项、单位、结果行及来源 ID），决定性证据仍由它亲自阅读；命名、布局、数量等约定在 `ready-for-brief` 前与用户一次敲定（后续变更记为新的 Decision 并注明返工成本）；一组用户决定定稿时，在同一条消息中提出下一步行动。共有两种交接：协调员交接时，新协调员告知在线的研究席位自己的名称（后者重发未送达的报告），并经它转达决定；研究席位在上下文偏重（约 50–60% 窗口，或在 1M 级 CLI 上约 250–300k token／连续多轮汇报）或用户要求时触发交接，并在自然断点（新增一批 Decisions、`ready-for-brief`、最终 readout、一天结束）刷新 ≤10 行的 `## Handover`。在预计出现较长静默／空闲间隔（超过所用 CLI 的热缓存档位，例如 `claude` 约 `60m`）且上下文偏重前，主动请用户热执行 `/compact`，或将 `research handover needed` 延后到回归后再发（因为该报告会立即触发启动；绝不为执行 `/compact` 唤醒已变冷的重上下文标签页）。正式交接时报告 `research handover needed`，由协调员启动接任的研究 step（Goal 注明旧记录以及其中缺失的未闭环计划路径）；接任者先用有界 shell 提取读取旧记录的 State/Handover 及所链计划的计划头（每份计划至多 8 行/1 KiB，总计 8 KiB），在补齐缺失或截断的待办项后再报告 `research handover accepted`，并在讨论、编辑、决策或阅读该主线证据时按需打开完整计划（含约定与 `## Decisions`）或综合文档、不预先加载无关计划，随后关闭旧记录（`cw handover` 只覆盖协调员地址行；旧终端退出后的同会话恢复使用 `cw rebind <taskfile>`）。`cw upgrade` 等仅协调员命令仍由协调员执行；研究席位把发布通知转交协调员。离席模式相互独立：用户可让研究席位发起，它把请求和用户“go”的原话转给协调员（见技能 `cowork-research`、`cowork-away`）；离席窗口仅在用户明确表示回来或结束离席时（直接说明或经研究席位原话转达）才结束，期间用户的回复只作预先答复（记为 `decided`、继续队列、不发归来汇总）。

## 资源与锁

- **参考预计时间**：`cowork/cw lock expect <resource> <time>` 通知活跃的后继任务；没有后继或后继不活跃时只通知协调员。不写入 `State` 行。
- **释放与过期恢复**：持锁方运行 `cowork/cw lock release <resource> [--evidence <path>] [--note <text>]`，先释放锁再发送通知，保留队首设置，并写入一条 `State` 行。带 `--evidence` 的释放即为该阶段汇报，无需另发 `cw report`。`cowork/cw status` 会为已关闭、缺失或已退出的持锁方标出 `! stale holder`（绝不自动释放）；仅默认（`*`）协调员可使用 `--force --holder <yyyymmdd/task>` 强制恢复。预期持有者在锁内校验和比较；缺失、格式错误或不匹配时退出码为 1，锁不改变。
- **多卡主机**：作业只用单卡时每张卡一把锁（`gpu0`、`gpu1` ...）；作业占用整组卡时每组一把锁（`gpus-a`）。需要多张卡的作业按固定顺序获取各卡的锁。`cowork/cw lock next <resource> <task>` 指定下一个可以获取锁的队首任务。
- **存储方式**：以无扩展名 TSV 文件存于 `cowork/locks/<resource>`，记录 `yyyymmdd/<task>` 标识，通过 `cowork/locks/.flock` 上的 `fcntl.flock` 串行化，并借助 `COWORK_ROOT` 在各 worktree 间共享。

锁命令在变更前失败时返回 1，变更后通知或回执写入失败时返回 3（包括 `expect`）。遇到 3 或结果不明确时，重试前先用 `cw status` 检查 holder/since。`--holder` 能保护其他任务的获取，但不能区分同一任务后来再次获取。详见 [资源规则](../skills/cowork/SKILL.md#resources) 和 [席位锁规则](../skills/cowork-worker/SKILL.md#locks-and-jobs)。

- **逻辑依赖与锁唤醒闭环**：逻辑依赖直接使用常规完成汇报（`cw report`，`cw` 不内置 DAG 引擎）。`cw lock next` 预留一名后继、`cw lock release` 通知后继与协调员、`cw lock expect` 仅作参考预计，且 `cw watch` 在持锁方空闲或空闲锁 `next` 停滞满 10 分钟后发出提醒。GPU 忙碌时可提前准备 CPU 输入；收到唤醒后先复核前置条件、预算、真实主机状态与锁状态，再按固定顺序显式执行 `cw lock take`——绝不凭 ETA（`expect`）或过期释放提前启动，并在新增任何唤醒机制前先实测释放到接管的空档耗时。

## 记录、Wrap-up 与经验教训

[记录规则](../skills/cowork-worker/SKILL.md#outputs) 定义写入归属与不可变证据；[cowork-consolidate](../skills/cowork-consolidate/SKILL.md) 覆盖 State、Decisions/Plan、教训、概览/交接、归档、输出/临时文件和记忆。需要用户决策的消息以单个 `**▶ 需要你决定**` 块收尾（使用聊天语言），关键名称、路径与数字用行内代码。面向用户的消息（不包括 `cw report`）在任务/步骤完成汇报、Wrap-up 摘要、失败关卡及上报的阻塞/风险开头，使用至多一个 2-3 行围栏 `` ```diff `` 块（`+` 绿：已完成/推荐，`-` 红：问题/风险）；日常回复、问答或普通草稿省略 `diff` 块，不依赖加粗，且绝不使用 ANSI、HTML 或 LaTeX 颜色。

L1/L2/L3 精简文档架构：`cowork/projects/<project>/README.md` 作为 L1 运营枢纽（每个 Plan/任务一行、席位、锁与授权；可选跟踪的 `docs/STATUS.md` ≤45 行，提供指向活跃计划与长期结论的 1–2 跳链接）。短 L3 Brief 留在任务记录中；超过约 20 行、跨多个任务或需作为项目文档保留的 Brief 放在 `docs/plans/<project>/`（无项目时为 `_misc`），仅保留一行 Plan/子目标指针与预算上限（不复制规范）。计划使用 `NNN-<slug>.md`，Brief 使用 `NNN-<slug>-brief.md`，三位编号永不复用。每个项目或工作线目录的 `README.md` 为纯静态文件索引（`| # | Plan | Brief | Scope |`，无实时状态列），可设下级子目录；编号按目录独立，除非父 README 声明共用编号。活跃 L2 计划文档以 ≤25 行（≤1 KiB）的计划头开头（`Status:`、`## Key Conclusions` 的 Useful/Useless/Excluded、唯一的 `## Subgoals` 表）；已签批子计划保持冻结设计快照。执行细节留在任务 State 和 `output/<project>/<yyyymmdd>/<task>/log.md`。

**只写一次（单一事实来源）：**每类文件只负责各自不重叠的状态切片，避免跨文件复写状态文字：
- **Header** 负责 `status` 与 `seat`；**State** 负责变化中的运行事实与分条带时间戳的状态流转。
- **Wrap-up** 负责结论、下一步、待决事项与证据引用；**Report**（`cw report`）仅携带简短单行结论与路径。除非显式作为交付物，否则不再额外生成 `summary.md`。
- **协调员 State** 只记录跨任务变更；项目 **`README.md`** 负责 Plan 里程碑、运营授权（`Decisions`）与 `Resources`（保留合并行，仅在 Plan 变化含结项时刷新；不做可变 README 生成器）；生成的 **`INDEX.md`** 保持按记录清单索引。
- **红档核验**：信任已验证的红档结论而无需全量重推，但仍须核对范围、SHA/依赖、结论判定、证据、未决发现与人工关卡（发现不匹配时重新打开受影响证据；保留独立量化核读与早期关卡）。

- **静默协调员与单次答复：**工作席位唤醒不等于向用户回复。除非出现新结论或需要用户拍板，协调员应静默完成验收、记录、派发或修复；面向用户的提问只干净答复一次，绝不在后续唤醒中复述已答复项（并在压缩／交接时明确标注已答复与未答复项）。所有席位遵循**有界读取纪律**：读取 `output/` 与 `Docs/` 时先看头部／摘要（`<=40–60` 行），执行 `rg`/`git diff` 前先用 `--stat`、路径与行数限制收窄范围，避免无界全量输出。

| 事件／唤醒 | 协调员动作 | 是否回复用户 |
|---|---|---|
| 常规工作汇报（步骤完成、窄幅修复、后续派发、验收并关闭） | 静默验收、记录、派发下一步或关闭 | 否，除非产生新结论或需用户决策 |
| 工作席位↔审计员窄幅修复循环（`--to <task> --fyi-cc`，`<=2` 轮） | 记为 `REPORT (fyi)` 且不唤醒协调员；同回合不再补发普通 `cw report`；审计员直接向协调员报最终 PASS | 否（仅最终结论或对端失活回退时唤醒；定向交接后监听器保持静默） |
| 新结论、关卡失败或用户决策 | 结论先行摘要 + 证据路径 + `**▶ 需要你决定**` | 是，干净答复一次 |
| 问题答复后的后续唤醒 | 仅处理增量新项；绝不复述已答复项 | 仅增量新结论／新决策（在 `Handover` 区分已答／未答） |

- **单趟汇总审计与批量复审：**审计员在单趟内汇总全部发现，并对批处理后的窄幅修复一并复审——共享层仅审计一次，各链仅审查增量 diff；无待办动作项的 `PASS` 绝不唤醒工作席位。
- **高频多跳场景验证指标：**在高频多跳工作流中以每批实际唤醒次数、重复回执数、审计-修复轮次以及零丢弃紧急通知作为反乒乓验证指标。

- **已读回执 vs 处理动作 vs 用户回复证据分离：**`cw ack`／`- REPORT (read): <=N` 仅表示记录中的回执已读清，绝不证明协调员已完成处理、用户已批准或已向用户发出回复。只有协调员的明确决策或行动才构成处理完成。将某项标为已答复时须保留实际面向用户回复的引用，并在 `Open decisions` 下与 `cw ack` 水位分开追踪待回复项（例如 `task#N accepted, user reply pending`）；绝不从已读水位反推批准或重发。投递不提供零窗口的恰好一次保证（`hc send` 与回执落盘之间进程退出可能引发重放，`.inbox/` 条目也可能出现孤儿/损坏/不可达）；投递状态不明时先检查再决定是否重复副作用操作，绝不自动 ack 或盲目重放。

- `cw report [--urgent] "<conclusion>; <path>"` 向协调员发送带任务前缀的简短单行消息（结论 + 路径指针，不写长段文字；未设置 `COWORK_TASK` 且调用方不持有协调员地址行时，`cw report` 也会匹配分配给 `HC_TERMINAL_ID` 的唯一未关闭 `research`/`discussion` 步骤），并采用**空闲安全投递（idle-safe）**：先执行 `hc get <dest> --json` 探测状态，目标处于 `working`/`blocked` 且未传 `--urgent` 时，若有支持 `idle_inbox` 的活跃监听器则原子写入 `## Receipts`（`- REPORT (queued): <text> [receipt: N]`）并入队 `cowork/.inbox/` 后退出 0（无 `idle_inbox` 监听器时执行有界忙等，不盲目打断工作中的目标）；目标处于 `idle` 时使用原子 `hc send --if idle`（遇到 `status_mismatch` 保证未送达并干净入队）；`--urgent` 仅限必须立刻停机的紧急情况，可绕过排队／等待（与 `--fyi` 互斥）。每个阶段或完工只发**一条**普通 `cw report`（禁止拆分 `PASS`+`Wrap-up` 双重唤醒，禁止在 `--to <task> --fyi-cc` 或 `cw lock release --evidence` 之后同回合补发重复的普通 `cw report`，也禁止发 `"registered"`/`"locked"` 普通唤醒）。请在沙盒外运行 `cowork/cw report` 和 `cowork/cw lock release/expect`。`--to <task>` 优先解析发送方同日记录，否则使用最新同名记录，以空闲安全方式发送给活跃目标并抄送协调员；发送者就是当前协调员时跳过自己的抄送。`--to <task> --fyi-cc`（须配合 `--to`、与 `--fyi` 互斥，仅限有界 `<=2` 轮的工作席位↔审计员窄幅修复循环；协调员绝不传 `--fyi-cc`；审计员将最终判定/PASS 直接报给协调员，不回弹给工作席位复述）向 `<task>` 空闲安全投递，并将协调员副本记为 `REPORT (fyi): [to <task>] <text>` 而不唤醒协调员；当发送者是当前协调员或 `<task>` 解析到协调员终端本身时跳过记录自发 FYI；**安全回退**：若 `<task>` 不活跃且发送者不是当前协调员，则自动忽略 `--fyi-cc` 并正常唤醒协调员（`[Target <task> skipped: ...; coordinator woken]`），防止报告在无活跃收件方时静默丢失，而当前协调员指向离线目标时则干净失败（退出码 1）且不带 `; coordinator woken`；`--to` 不附带 FYI。每个直接收件方都有送达回执。`cw report --fyi "<conclusion>; <path>"` 不发送，只记录一条 `REPORT (fyi)` 回执（不可与 `--to`、`--fyi-cc` 或 `--urgent` 同用）；该任务下一次送达的普通汇报附带待发 FYI：`(+N FYI: c1 | c2 | c3 ...; rest in Receipts)`（入队发往协调员的报告在冲刷时动态汇总），监听器的空闲通知（见下文）同样附带。凡是其他席位、协调员或用户必须据此行动的事项，都必须发送普通 `cw report`（会唤醒协调员，**绝不可**降级为 `--fyi`）：任务或步骤完工（含已完成待 wrap-up 或验收的阶段）、停止／阻塞（`BLOCKED`、意外失败、重大决策问题）、同步、显式协调员关卡（需拍板继续／停止的早期关卡、等待中的阶段或作业交接，以及 `cw lock release`/`next` 通知），以及转入空闲／等待协调员。自主持续推进期间的非阻塞预检通过（preflight-pass）、作业启动（job-launched）、监控安装（monitor-installed）、中间子阶段、例行中途批次计数或中间检查点（如部分批次进度、中间产物文件）**不要**唤醒协调员：仅写入 `State`（若值得留痕且无人需据此行动，可用 `--fyi`）。FYI 回执从不算作未送达或未读；`cw status` 在 `FYI pending` 下列出有待发 FYI 的任务（条数和最新结论）。
- 报告发送最多尝试三次，每次约 180 秒，整条命令共用 10 分钟预算（含 `--to` 的两个收件方）。发送前先通过 `hc get` 记录 `pre_turn = info.get('turn')`；遇到 `HCTimeout` 重试前读取 `hc read <dest> --lines 100`（覆盖滚屏内容）并复查 `hc get` 的 `turn`：正文已显示则视为送达不再重发；若 `post_turn > pre_turn`，则按送达不明中止重试（提示检查 `hc read <dest>`）而绝不重复投递。但若首次本地拉起 `hc` 在发送任何消息前就因确认的本地 `EPERM`（`Errno 1`，含 `--to` 查找目标）被拒绝，`cw report` 会立即快速失败（不重试、不写入 `REPORT (undelivered)` 或误判的 `skipped` 回执、保留待发 FYI），提示在沙盒外重跑 `cowork/cw report`；若 `--to` 已送达对端而仅协调员抄送遇到 `EPERM`（或之前尝试结果不明），则保留已送达回执并仅提示补救未送达副本，不重发整次扇出。进度写入 stderr，stdout 只输出一行最终送达结果（送达或入队退出 0，失败退出 1），仅最终结果产生回执。任务投递、按键、启动及交接保持原有行为；锁通知（`cw lock release`/`expect`）共用空闲安全闸门。
- 未送达报告留在 `State`；送达、入队（`queued`）、已读及已送达的交接确认写入 State 后按需创建的 `Receipts`，不计入长度。`cw status` 和 `cw ack` 读取两节，兼容旧 State 回执。入队回执（`- REPORT (queued): <text> [receipt: N]`）在 `cw status` 中单独显示为 `queued report`（监听器停止时提示 `! watcher stopped`，以只读方式对 `.inbox/` 孤儿/无效/不可达异常标 `! ` 且不创建 `.inbox/`，并清晰显示未送达对端目标），待冲刷期间抑制监听器的误报空闲/退出/错误告警，阻止 `status=closed` 与 `status=closed --ack`，若监听器意外退出可由独立 `cw ack` 手动清除。协调员先用 `cw check <taskfile> --compact` 查看完成情况再按需读完整 `cw check` 或完整记录，读完证据后可用 `cw set <taskfile> status=closed --ack` 一步确认已送达但未读的报告并关闭验收通过的工作席位（但会拒绝 `undelivered` 与未冲刷的 `queued` 项）；需保持记录开启或清除已复核的 `undelivered`/`queued` 报告时，运行独立的 `cw ack <taskfile>`。确认已读时不再逐条复制原文，而是在 `## Receipts` 追加一行紧凑水位标记 `- REPORT (read): <=N [receipt: M]`（`N` 为本次确认的最高回执序号，全部为旧版无序号 State 行时为 `0`；解析时以 `min(cut, number)` 截断，防止水位误清后续更高序号的报告），同时完整兼容旧版 `REPORT (read): <payload>` 解析、保持独立 `cw ack` 输出逐条 `REPORT (read): ...` 摘要（无待确认项时输出 `nothing pending`）而 `cw set ... status=closed --ack` 输出新确认的 `REPORT (read): ...` 摘要及非占位 Wrap-up 行（均无时可能为空），并保留关闭时的 `report_lines` 竞态检查。仅追加的序号保留跨节顺序，再次失败会重新标记。已关闭记录只显示终端仍活跃或报告未送达的标记，status 不提示未读报告及已移除终端错误；未读和入队中报告仍阻止关闭。BLOCKED 只由头部 `blocked`，或去掉 `- ` 与可选日期时间前缀后以 `BLOCKED:` 开头的 State 行触发；后续 `UNBLOCKED:` 消除标记，引用他人的 BLOCKED 不触发。
- `cw index` 生成以 60 行为建议长度的概览：按项目/线路分组的活跃 task/seat，以及近 7 天关闭的记录。step 汇总为父任务行上的计数（同日父任务优先，否则最新）；无父任务的 step 留在所属项目目录中。超出时仍写入概览并告警；应进行整理。
- `cw lessons [yyyymmdd]` 从 Wrap-up/旧 Debrief 刷新每日 From tasks，保留 Takeaways。
- `cw lint` 打印安装版本、校验头部和项目状态，并检查非空节行数：Goal <=3、State <=10、Handover <=20、项目 Decisions <=20。文件建议长度为教训 README <=40、概览 <=60；项目历史归档不受 Decisions 检查。对直接位于 `docs/plans/` 或 `Docs/plans/` 下的 `*.md`（排除 `README.md`、`INDEX.md`、`brief-template.md`），若前 30 行缺少 `## Summary`、`Summary:` 或 `## Key Conclusions`，`cw lint` 输出仅提示告警，并跳过首行为 `Superseded by ...` 或前 10 行含 `Status: superseded|frozen` 的文档（`≤25 行 / ≤1 KiB` 仅作文档指南，不作 lint 检查）。长度超出与超过 40 字符的完全重复行输出 `over guideline: ...; consider cowork-consolidate`，退出码为 0。已关闭的任务记录不参与长度和重复行建议检查。保持简洁，超出时整理。项目/任务头部、名称、席位格式与路径/符号链接越界仍以退出码 1 失败。

`cw status` 和 `cw lint` 只读检查本地 Git worktree 与分支：可清理的注册项、根目录外或 `.worktrees/` 外的 worktree、已合并仍保留的 worktree、任务已关闭或缺失的 worktree、无 worktree 的已合并分支，以及最后提交超过七天的未合并分支。活跃任务的 worktree 和登记分支不计入已合并遗留项。提示会注明作为主干的根目录当前分支，同一项合并列出全部标签，退出码为 0；过期未合并分支绝不标为可删除。Status 仅在有发现时输出摘要；lint 使用 `--untracked-files=normal` 为仍存在的 worktree 补充 `uncommitted=` 数量（未跟踪目录计为一项），以独立的 `git advisory (trunk=...)` 前缀输出。缺少 Git 或非 Git 根目录时静默跳过。这些检查不授权删除，仍须检查忽略文件、运行进程和证据引用。`cw new --worktree` 会把 worktree 记入任务头部。`cw set ... status=closed` 在登记的 worktree 或分支仍存在时提醒，关闭操作照常生效。每周归纳时会与你讨论 Git 提示。

`cw start` 执行审批检查：任务须有用户批准且状态为 approved/running/blocked（running 或 blocked 的任务可重新启动）；有父任务的 worker 步骤要求父任务满足同样条件；advisor 步骤可在批准前运行，用于准备 Plan 和 Brief；独立步骤和席位不受此限。新产出默认放在 `output/<project>/<yyyymmdd>/<task>/`；项目可在 `AGENTS.md` 标记块之外声明一行 `cowork-outputs: <template>`（`{project}`、`{yyyymmdd}`、`{task}`），`cw start` 会打印解析后的默认路径。`AGENTS.md` 可声明各类文件的位置而不移动已有文件；声明的布局优先，Brief 指定的路径始终优先。

`cw new` 拒绝非协调员的 `COWORK_SEAT`，未设置时允许。精简后的 `templates/task.md` 保留 `args: -`，省略了 frontmatter 行内注释与末尾的分支占位括号说明；仍可读取旧记录的 `size:` 字段和 `## Debrief` 经验条目。用 `cw set` 修改头部。

执行 `cw set <taskfile> status=closed` 会以 `hc kill`、`hc rm` 结束活跃工作席位终端，并在 State 记录时间和结果。终端已被移除（`not_found`）时无需操作或新增回执，记录照常关闭。终端工作中或存在未送达／入队中（`queued`）／未读报告时，拒绝且不修改头部；传入 `--ack`（仅与 `status=closed` 同用，遵循与 `cw ack` 相同的协调员身份校验）可在关闭终端后一次原子写入同时确认已读送达报告并关闭记录（仍拒绝 `undelivered` 与未冲刷的 `queued` 报告——等待 `.inbox/` 冲刷或用独立 `cw ack` 手动清除——以及生效中的监控、仍持行的协调员、工作中终端及缺少 `--user-approved`；关闭期间若有新报告或重复报告到达则中止、不写入已读并保持记录开启），成功时输出新确认的 `REPORT (read)` 行及非占位符 `Wrap-up:` 行。`--keep-terminal` 跳过终端处理，`wrap-up` 不触碰终端。协调员记录须先交出所有地址行才能关闭；其终端默认保留并提示需用户同意；传入 `--user-approved` 才结束并记录授权。`cw status` 标记 `! closed, live terminal`，席位生命周期仍沿用配置。

`cw index` 同时生成 `cowork/projects/<project>/INDEX.md`：Active 列出未关闭记录，By date 按日期倒序完整列出 task、seat、step（含 parent）、席位、状态与终端，链接为 `<yyyymmdd>/<task>.md`；不改写手写项目 README。项目 README 与总览链接至索引；`project new` 与首次 `init`（`_misc`）创建初始索引。生成的 INDEX 不参与 lint 头部、长度或重复行检查。

## 记录布局与 Git 工作流

记录位于 `cowork/projects/<project>/<yyyymmdd>/<task>.md`：目录依次取任务的 project、父任务的 project，否则用 `_misc`（包括席位和独立讨论）。步骤与父任务同目录。`cw new` 拒绝同一天在任意项目目录中已用过的任务名；项目在创建时固定，`cw set project` 会拒绝。父任务跨目录查找：先匹配同日，否则取最新同名记录。锁和报告目标继续使用从日期目录和文件名解析的 `yyyymmdd/<task>` 标识。记录创建后不再移动。项目历史存于项目 README 旁的 `history.md`，lessons 和 locks 布局不变。

`cw index` 生成每个项目的 `INDEX.md`：Active 列出未关闭记录，By date 按日期倒序列出所有 task、seat 和 step，并注明步骤的 parent；手写 `README.md` 保持不变。首次初始化及新建项目会创建初始索引。

项目可在 `AGENTS.md` 中声明存放规则。Brief 明确指定的输出路径始终优先。新输出的 `<project>` 依次取任务、父任务的 project，否则为 `_misc`；项目名不含 `_`。可在标记区块外写一行 `cowork-outputs: <template>`，用 `{project}`、`{yyyymmdd}`、`{task}` 覆盖默认布局（例如 `output/{yyyymmdd}/{task}/`）；只有布局没有另行指定无项目任务的目录时才使用 `_misc`。启动提示通过 `COWORK_ROOT` 显示主 checkout 中的默认路径。忽略的证据留在本地，需要项目自己的备份策略。

| 路径 | 内容 | 首次安装时 Git 跟踪 | 持久证据 |
|---|---|---|---|
| `docs/` | 日常指南、设计、已接受结论 | 跟踪 | 是 |
| `docs/plans/<project>/` | 编号计划（≤25 行计划头）、长 Brief；每个项目或工作线目录各有静态 README 索引 | 跟踪 | 是 |
| `docs/archive/` | 过时文字稿的带日期汇编 | 跟踪 | 是 |
| `cowork/` | 按项目分组的记录、席位、锁、教训 | 忽略 | 是，本地记录 |
| `output/<project>/<yyyymmdd>/<task>/` | 结果、审计发现、日志、汇总的 `log.md` | 忽略 | 是，保护引用路径 |
| `.scratch/` | 主机本地操作回执、调度文件 | 忽略 | 仅操作回执 |
| `.tmp/` | 可丢弃的克隆、沙箱、探测 | 忽略 | 否，先导出必要证据 |
| `.worktrees/` | 可选的隔离检出 | 忽略 | 否，在合并步骤内移除，早于结项 |


### Git 工作流

`cw start` 检查任务及父任务的批准关卡；`cw new --worktree` 创建 `.worktrees/<task>` 和任务分支，通过 `COWORK_ROOT` 将记录保留在主检出中；详见技能中的 [审查与 Git 规则](../skills/cowork/SKILL.md#escalation-and-review) 及 [席位 Git 规则](../skills/cowork-worker/SKILL.md#git-and-code)。

保留一条主干，其他分支只用于短期步骤。协调员派工前检查 Git 状态，每个验收通过的步骤按明确路径提交，核对暂存路径列表，提交信息默认以 `<task>: ` 开头，项目 AGENTS.md 可指定其他约定。发布只走项目 Decisions 或 AGENTS.md 授权的远端/分支或发布工具；其他路径、强制推送和历史改写需要你批准。本地检出中，各席位只在项目根目录或分配的 `.worktrees/<task>` 工作，不使用 agent 应用创建的 worktree 或临时检出；项目可以另行约定远程审阅树位置。审阅和发布副本优先用 `git archive` 导出。任务 worktree 分支在同一步骤内合并，并移除 worktree 和分支，完成后才能结项。Wrap-up 记录移除情况或每项保留理由；Handover 列出未提交路径及其所属任务。

## 项目文档布局与重构

**摘要。** 文档承担十种角色：4 个为核心（plans、results、implementation、archive），其余按需添加。项目在 `docs/README.md` 声明自己的“角色 -> 路径”表（[模板](../templates/docs-readme.md)），采用时不必移动任何文件。较长或持续增长的普通文档以约 5 行的 `Summary` 开头，活跃计划以 ≤25 行（≤1 KiB）的计划头开头；简短笔记与已签批冻结子计划无需补写摘要（见[目录规则与页面类型](#目录规则与页面类型)）。项目有三个或更多文档目录后可选用；下文以 `docs/` 为例，沿用项目已声明的布局和磁盘实际大小写。

### 角色与路径

| 层级 | 角色 | 默认路径 | 规则 |
|---|---|---|---|
| 核心 | plans / tasks | `docs/plans/<project>/[<line>/]` | 活跃 L2 计划头（≤25 行 / ≤1 KiB：`Status:`、`## Key Conclusions`、唯一 `## Subgoals` 表）；目录 README 为静态索引；已签批子计划冻结。 |
| 核心 | results / readouts | `docs/results/<line>/` | 见下文 readout 与登记表；执行证据留在 `output/<project>/<yyyymmdd>/<task>/`。 |
| 核心 | implementation | `docs/implementation/` | 如何构建与运行；长期指南放 `docs/instructions/`；模块规范可留在代码旁。 |
| 核心 | archive | `docs/archive/` | 过时文字（已有的 `history/` 或各目录 `archive/` 同样适用）。 |
| 按需 | background | `docs/background/<topic>/` | 文献和问题背景；PDF 留在本地。 |
| 按需 | ideas | `docs/ideas/<line>/` | 负责人：研究席位（可选），否则协调员；用户自己写的笔记仍归用户。 |
| 按需 | products | `docs/manuscripts/`、`docs/talks/` | 对外产出；不要命名为 `outputs`（与 `output/` 冲突）。 |
| 按需 | personal notes | `docs/notes/<person>/` | 日常笔记和草稿，可仅本地；可向外链接，框架文档不向内链接。 |
| 非目录 | decisions | `cowork/projects/<name>/README.md`；长期结论在跟踪计划 / `docs/STATUS.md` | 授权与锁记入项目 README（协调员）；长期科学/设计结论写入跟踪文档。 |
| 非目录 | entry | `docs/README.md`（可选 `STATUS.md`、`AGENTS.md`） | 存放“角色 -> 路径”表。 |

小项目从 plans 和 results 起步；研究型项目把 ideas 提升为核心。映射表中一个角色可列出多个路径，也可标为仅本地（不跟踪）；跟踪的文档不链接到仅本地路径。`cw init` 只创建 `docs/plans/`，其他目录在首次使用时创建。

### 目录规则与页面类型

1. 第二层按工作线或主题划分；每个目录有静态 `README.md` 索引（每个文件一行，计划目录使用 `| # | Plan | Brief | Scope |`，不放实时状态列或计数）；超过约 15 个文件时拆分（建议性）。
2. 文件放在其主要用途对应的角色下；其他角色用链接引用，不复制。
3. **计划头／摘要优先**：普通文档以约 5 行的 `Summary` 开头（是什么、结论或状态、细节在哪），活跃计划以 ≤25 行（≤1 KiB）的计划头开头；已签批子计划保持冻结快照。读者按需再展开章节；超过约 100 行的文档再加简短目录。与项目自有约定完全兼容：首行权威标记（如 `Sole Authority`、`Reference`、`Superseded by <path>`）、自定义分层（如 `directions/` 或综合文档）、磁盘大小写（如 `Docs/`）以及按文件指定写入者。
4. **Readout**（`docs/results/<line>/<yyyymmdd>-<slug>.md`）：自包含，不必打开 `output/` 即可读懂；它是更完整分析综合稿的精炼公开版，而非替代。标题：`Summary`、`Question`、`Setup`（提交、配置、数据）、`Result`（表格）、`Conclusion`、`Evidence`（反引号路径）。内容可用项目语言，标题保持英文。
5. **登记表／台账**（结论、已测方案、清单）：`Summary`（范围、当前要点）加表格 `ID | Status | 一行条目 | Evidence`。ID 永不复用；状态变化附带日期说明。
6. **计划文档**（`NNN-<slug>.md`）：L2 计划头（≤25 行 / ≤1 KiB）包含 `Status: draft | ready-for-brief | briefed | done | superseded | frozen`、`## Key Conclusions`（`Useful` / `Useless (anti-retry)` / `Excluded`，注明协议边界与反引号证据路径）及唯一 `## Subgoals` 表（`| # | Subgoal | Status | Key Result / Evidence |`），轻量或历史计划也可使用 `Summary`，其后为正文（问题、实验臂、结果 -> 含义）。启用可选研究席位的项目可加 `## Decisions` 块（仅科学与设计）：研究席位写带日期和证据的条目，协调员只在项目 Decisions 中为每份计划加一行链接，不复制条目；运营授权仍留在项目 Decisions。已签批子计划保持冻结，后续 Brief 引用其小节而不就地改写。

### 不迁移的采用方式

既有项目不必为了符合默认值而移动文件：在 `docs/README.md` 列出自己的路径即可。示例（某研究项目；移动来自其自身的重构任务）：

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

kit 自身的 4 行 `AGENTS.md` 标记块（`<!-- agent-co-work:begin v2 -->` 至 `<!-- agent-co-work:end -->`）指向 `cowork/`（`seats.tsv`），简述启动名、写入归属与 `cowork/cw report`，并引导各席位在启动及压缩、恢复或交接后加载 `cowork` 或其启动技能。在根 `AGENTS.md` 的 kit 标记块之外保留简短的“开始前必读”（Read before doing）路由表。让所有 agent 按工作类型找到对应指南，而不是重复写入指南内容。例如（仅引用项目实际存在的文件）：

| 开始前 | 必读 |
|---|---|
| 修改实现或测试 | 对应模块的规范及其下级 `AGENTS.md`（若有） |
| 撰写或重构文档 | `docs/AGENTS.md` 和 `docs/README.md` |
| 使用共享环境 | `docs/instructions/` 中相应的指南 |
| 恢复项目 | `docs/STATUS.md` 查看长期状态；`cowork/projects/<name>/README.md` 查看实时工作 |

`CLAUDE.md` 仅保留 `@AGENTS.md` 和 Claude 专属说明；共用指令和路由放在 `AGENTS.md`。必要时下级 `CLAUDE.md` 可导入同级 `AGENTS.md`，不要重复共用规则。

- `docs/README.md`：简明的目录与职责索引，不维护容易失真的实时计数。
- `docs/AGENTS.md`：只适用于文档的写作、归属及布局规则，由根文件引导阅读。
- `docs/STATUS.md`：可选的简短里程碑状态、指向活跃计划的 1–2 跳链接与长期结论（≤45 行，较早的快照滚入历史）。运营枢纽 `cowork/projects/<name>/README.md` 负责实时 Plan、席位、锁及授权；不在跟踪的文档中复制任务 State 或执行日志。
- `docs/instructions/`：把多份长期指南归组，例如已有三份或更多时；单份指南可以直接留在 `docs/` 下。

协调员在里程碑或 Wrap-up 汇总工作席位的变更，维护共用的长期索引；更改长期规则需用户批准。过时文字默认归入 `docs/archive/`，也可沿用已有 `history/` 或各目录的 `archive/`。集中归档适合跨主题汇总，就近归档便于保留主题上下文。项目的运行决策仍滚入 `cowork/projects/<name>/history.md`。

### 跟踪的文档与仅本地文档

- 跟踪长期使用的指南和结论，不跟踪私有材料或生成产物。纯本地子树（包括嵌套仓库）可整目录忽略；混合跟踪与忽略的目录可按具体文件或扩展名忽略。这些选择由项目自行决定。
- 跟踪的文档不得用可点击链接指向 gitignored 的 `cowork/` 或 `output/`：将结论提炼到跟踪的文档，仅用反引号引用本地路径。核对预期忽略规则及传输排除规则；不能假定另一个 clone 也有被忽略的文件。
- 编辑器会话状态（例如 `.obsidian/workspace.json`）保持不跟踪，以免过期的标签页路径与个人状态反复变更；仅共享特意选定的稳定配置。忽略规则对已跟踪文件不追溯生效。

### 分两阶段重构既有布局

将文档重构作为独立获批的任务，不顺手清理。

**阶段 A — 只读方案和批准关卡**

1. 取 `git ls-files -z` 与任务范围内磁盘上未跟踪／已忽略文件的并集作为清单，包括本地二进制文件。区分长期使用的文档、冻结文字和不可变的执行证据；执行证据路径保持不变。
2. 检查 Unicode 规范化、忽略大小写后的目标路径冲突（包括保留的旧路径），并用 `git check-ignore --no-index --stdin -z` 核对目标的预期忽略状态。提供两列的 `mapping.tsv`（旧路径、新路径）和入口文档草稿。
3. 写 `BLOCKED:` 停止，等待用户批准映射表及冲突任务完成。方案阶段不移动文件。

**阶段 B — 执行与验证**

1. 变更前重新清点，对照获批映射表处理新增文件或范围变化。用 `lsof` 检查打开的文件及编辑器锁；延后处理受影响文件，待关闭后重新计算哈希再移动。
2. 保存移动前的 SHA-256 清单及链接检查基线。在同一卷上用 `mv` 而非 `git mv` 移动，工作席位不暂存；之后由协调员显式暂存旧、新路径供 Git 识别重命名。
3. 仅在长期使用的文档中改写相对 Markdown、wiki、HTML 和脚本引用：从旧源位置解析目标，按映射表转到新源位置，保留目录目标及锚点。冻结原件和归档内容逐字节不变，执行证据保留原路径。在 Obsidian 库中，`mv` 不会更新链接：保持文件名（basename）不变且全库唯一，只改写带路径的 wikilink。
4. 验证移动后所有未改内容和冻结文件（含忽略文件）的 SHA-256 一致性。用严格区分大小写的只读链接检查器分层验收：长期使用的文档须零失效链接；冻结原件和执行产物逐字节不变，每条失效旧链接均须列入清单。同时核对目标的忽略状态。
5. 将长期保留的 `<yyyymmdd>-layout-map.tsv`（旧路径 -> 新路径；项目也可命名为 `PATHMAP.tsv`）和 `<yyyymmdd>-frozen-links.tsv` 台账提交到项目的文字归档；临时哈希、差异和检查脚本留在任务的 `output/` 路径。注意编辑器会话中的过期路径，并从新位置重新打开移动后的文档。

## 协调员交接

每个项目有一位协调员，其上只有用户。地址表的 `*` 行负责 `_misc`、无项目及无专属行项目的报告，以及全仓升级、席位表、AGENTS.md 标记块、经验提炼、`cw index` 和强制回收过期锁。`cw project new` 从 `*` 复制地址到项目行；同一地址可持有多行。报告与锁通知优先走发送任务的项目行，再回退到 `*`。总览列出所有行，status 标记没有活跃且未关闭协调员记录的行。

- 随时运行只读命令 `cowork/cw handover pack` 查看交接资料（检查归属或上下文时优先用它，不必重复 `--accept`）。默认选取当前终端持有的地址行；新终端可自动找到唯一持有地址的未关闭协调员记录。遇到多个候选，用 `--from <记录路径或 yyyymmdd/task>` 选择。输出包括地址行、离任方的 State 和 Handover、任务看板、活跃终端和锁、可选有界的仓库共享 `Status doc (<rel>):`（存在非空 `docs/STATUS.md` 或 `Docs/STATUS.md` 时每个仓库根只输出一次，最多 25 行 / 1.5 KiB，超出标 `... (truncated)`，不按项目重复，不存在或为空时省略），以及每个持有项目的 `Direction`（其后一行 `Must read:` 列出 Direction 引用的本地文档，不存在的标 `(missing)`）、`Active plans:`（取项目 README `## Plan` 中最多 8 条非 `Closed`／非 `Superseded` 行，判定前先剥离 Status 单元格外层的 `*`/`_` 强调符，超出 8 条时附明确省略条数与 `README.md` 章节指针，无时省略）和最后 3 行 `Decisions`（`decisions[-3:]`，超出 3 条时附明确省略条数与 `README.md` 章节指针），妥善路由通配符（`*`）归属工作并标出未验证摘要，以及 `Git:` 状态。交接资料省略 Handover 中继承的记录路径、启动提示词和自动生成的原因，手写原因原样显示。`Git:` 省略本地 `cowork/`、`output/`、`.scratch/`、`.tmp/` 噪声（含已跟踪改动与未跟踪条目），若无剩余改动则打印 `Clean.`；其余已跟踪改动全部先列出（重命名显示新旧两个路径），剩余未跟踪条目按顶层目录计数（单个条目显示完整路径），根目录文件最多逐项列出十个并给出超出数量。离任记录已有实质 `## Handover` 摘要（忽略类似 `- Now: -` 或 `- Active:` 的纯占位条目）时，`--accept` 省略 `Screen:`；冷接管 `adopt`、`pack` 或缺乏实质摘要时，原终端在线则保留最多 40 行屏幕内容。
- 滚动更新的 State 有一行工作进展即可交接，也可在 Handover 写摘要。推荐紧凑四段式 `## Handover` 结构（`Now`、`Active`、`Open decisions`、`Next & guardrails`，≤12 行；lint 软上限仍为 20 行，更长内容可引用文件），覆盖结果与证据、决策、用户待决项（在 `Open decisions` 中将**已答复 vs 待用户回复证据**与 `cw ack` 已读水位分开记录，例如 `task#N accepted, user reply pending`，防止继任者误把已读当已回复或重复答复已完成问题）、活跃席位、未提交路径的归属、待转达事项和下一步。**L1 地图 + L2 懒加载交接：**在 `Next & guardrails` 中引用活跃的 `Plan Head`（`Useful/Useless/Excluded`，≤25 行）；继任者启动时直接使用 `--accept` 已打印的交接包（含明确省略条数与 `README.md` 章节指针、通配符归属工作及未验证摘要标记）+ 活跃 `Plan Head` + 用 `cw check --compact` 补缺口，不再例行重复跑 `cw handover pack`、通读完整 `README` 或重载冷门初始化/整理技能（`cowork-init`/`cowork-consolidate` 仅在安装/升级或里程碑触发时加载），绝不在启动时批量读取已关闭记录或深层报告，而是按需懒加载工作线细节（重度算法／实验深潜分流给专注的 `discussion` 或 `research` 席位，收敛后将已定结论与排除方向提炼回 ≤25 行的 `Plan Head`）。**严禁**每次唤醒自检运行 `hc read --lines 0` 查看百分比（若需查额度，仅在阶段关卡或每隔 `1–2h` 查看底部数行）。留在同一 CLI 时优先请用户热执行 `/compact` 而非频繁冷交接；各 CLI 压缩／交接策略：`agy` 优先让自然自动压缩（`~500k -> ~24k`，离席期间 `1–2` 次）运行，不再在 `60%–80%` 做冷交接，仅在额度／CLI 切换（`weekly >= 95%`）、经历 `2–3` 次自动压缩或出现规则漂移、或缓存变冷且上下文偏重时交接；`claude` 交互期约 `250–300k` 请用户 `/compact`，无人值守 `away` 约 `350–450k` 交接；`codex` 在阶段断点或 `1–2` 次压缩后交接（热缓存档位：`claude` 约 `60m`／`1h`，`codex` 约 `30m`，`agy` 约 `20-30m` 空闲存活且约 `38m` 内失效，大上下文时偶发短间隔淘汰，并非严格 `5m` TTL）。在 `Go` 或预计出现较长静默／空闲间隔前（长时间等待、离席窗口或过夜；运行中的队列仍按原上限继续），在 `claude`/`codex` 上若上下文偏重（`1M` CLI 约 `250–300k+`／`256k` CLI 约 `50–60%`）且后续预计调用较多（`>=20-30` 次；不足 `20` 次的短尾跳过以免无谓重建），提醒用户执行 `/compact`（仅限用户命令；绝不为 `/compact` 唤醒已变冷的重上下文标签页），离席期间用户不在时保持精简读取，同时归档 `State`（≤3 行）并刷新 `Handover`，不提前启动空闲继任者，以免回归时拖带臃肿的冷上下文；回归后，轻上下文或仍处于热缓存时继续使用，若缓存已冷且上下文偏重则在新标签页冷接管 `adopt`。需要立即交接时，运行 `cw handover context` 保持原席位，`cw handover tokens` 切换协调员席位，或 `cw handover project <name>` 移交单个项目。启动提示词会打印并保存在继任记录中，不可变的移交范围持久化在继任记录的 `handover:` 前置头字段（`all` 或 `project <name>`）。
- 已启动的继任者运行 `cw handover --accept`，读取不可变的 `handover:` 头字段（旧记录缺少该字段时以 CRLF 兼容方式解析 `## Handover` 中的 `- Reason: ...`，首次移交若无有效范围则报错拒绝，绝不静默默认接管全部行），在地址表锁内接收选定的地址行，更新自身终端和状态，并在锁内原子写入接管回执；默认跳过通知前任（在 Receipts 记入 `HANDOVER acceptance to <previous> (skipped): ... [no-notify]`），以避免唤醒重上下文的离任协调员。对已接管继任者重复运行 `--accept` 为严格只读重放（不再转移额外地址行、不写重复回执、不二次发通知）。继续兼容 `--no-notify`，传入 `--notify` 可显式唤醒前任并记录送达回执（`--notify` 与 `--no-notify` 互斥，且均需配合 `--accept`）。两种方式都会打印交接资料，其中地址行显示新归属，摘要来自离任方（离任方已有实质 `## Handover` 摘要时省略 `Screen:`）。继任者按需查阅其他记录，向用户复述结论后继续协调。
- 旧终端已退出（`finished` 或 `not_found`，绝不接受仍 `live` 的终端，即使处于空闲）并在新标签页恢复同一会话时，在恢复后的 shell 中运行 `cowork/cw rebind [taskfile]`（若继承了过期的 `COWORK_TASK`，先执行 `unset COWORK_TASK`）。省略 `taskfile` 自动匹配唯一持行的未关闭协调员席位；显式传入路径也支持不持地址行的未关闭 `research` 与 `discussion` 步骤。命令在锁内更新 `terminal:`、追加 UTC `TERMINAL rebind <old> -> <new>` 行（保持状态不变）、转移旧 ID 仍持有的地址行（带提交点回滚），尽力同步标签页／会话名，并在存在显式指向旧终端的活跃监控时提醒；恢复后复查完整 `cw status` 并重发未送达项。
- 需要从新 Herdr 标签页冷接管协调员（或在不唤醒的情况下接替活跃但空闲的前任）时，将[冷接管提示词](../templates/adopt-prompt.txt)粘贴到新建的 Herdr 标签页。`cw handover adopt [--from <记录>] [--project <项目>] [--seat coordinator|coordinator-alt]` 仅限协调员：创建继任记录，在地址表锁内转移选定行，保存跳过通知的回执并打印交接资料。默认沿用前任的席位。若前任正在工作，须请用户先停止它。关闭旧终端也须征得用户同意。（活跃的 `research`/`discussion` 席位继续使用原标签页或走各自交接。）
- 接管范围内只有一个具名项目时，继任记录放在该项目下；有零个或多个具名项目时放在 `_misc`。单项目移交使用指定项目的目录。协调员不再持有地址行后即可关闭其记录。

## 无 Herdr 模式

- 未设置 `HC_TERMINAL_ID` 时，`cw init --apply` 会将 `cowork/coordinator.addr` 设为 `* - -`；记录类命令（`project new`、`new`、`set`、`seat set`、`index`、`lessons`、`lint` 以及锁状态操作）均可离线运行。
- `cowork/cw start <taskfile>`（或随时加上 `--print`）会打印准确的 `hc` 启动命令，不实际启动也不修改记录；`cowork/cw check <taskfile>`（默认原始视图）会打印 `hc get` 命令（或状态，即使终端为 `-` 或 `not_found`）、最后 3 条 `State` 行，以及至多 10 条非占位符的非空 `Wrap-up` 行（超出时显示 `... (truncated)`，绝不输出 `Brief` 或 `Receipts`），而 `cowork/cw check <taskfile> --compact` 返回只读的 `<= 1 KiB` 紧凑视图（标识、记录/实测状态、阻塞标记/错误、最近一条有效工作行、待处理回执 ID 与目标、首条结果/证据行，以及明确的溢出提示与源文件路径）。
- `cowork/cw status` 列出活跃且已分配终端的任务、未被覆盖的未关闭记录（含已批准未启动步骤与离线记录），以及任何有未解决报告回执的任务，显示 `Herdr unavailable`，同时仍会标出其 `State` 中的 `BLOCKED:`、`.inbox/` 孤儿/无效/不可达入队异常（标 `! ` 且只读不创建 `.inbox/`）、未送达对端目标以及已关闭或缺失的过期锁持有者。
- `cowork/cw status` 开头依次列出 `Needs you`（待你批准的任务草稿和待你拍板的 Wrap-up、BLOCKED 记录）、`Needs coordinator`（未读或清晰注明对端目标的未送达报告、已关闭但终端仍活跃的记录、过期锁持有者；有待冲刷 `.inbox/` 条目的未关闭记录单独显示 `queued report`，监听器停止时标记 `! watcher stopped`，并对 `.inbox/` 孤儿/无效/不可达异常标 `! ` 且不创建 `.inbox/`）和 `Running`（最新一条非回执 State 行，没有则为 `-`），同时列出未被覆盖的未关闭记录（含已批准未启动步骤与离线记录），其后在 `Details:` 下给出详细行——包含一行紧凑只读的实测容量摘要（`Observed: roots=<N> standalone=<N> seats=<N> unknown_terminals=<N> worktrees=<N> locks=<held>/<reserved> native_helpers=unmeasured`，只要任一计数非零即复用现有看板扫描输出，不增加 Herdr 探测也不创建目录：`seats` 统计去重后的活跃已分配终端 ID，`worktrees` 统计未关闭记录上去重后的非 `-` worktree 路径字符串，`unknown_terminals` 统计已分配终端但实时状态未验证／不可用／离线的未关闭记录条数——因此离线或探测失败时按已分配记录计数——`roots` 仅是研究主线的近似代理，`Limits` 仍是唯一权威，绝不据此推断容量或自动启动）。运行任务没有固定数量上限；`Needs you` 中同时保持约三项，后续 Brief 和 Wrap-up 排队，只在资源与上下文允许时启动新工作。`Needs you` 超过三项时，列表下方显示 `! N items wait for the user; queue further Briefs/Wrap-ups`。运行中的长期席位若记录日期目录已有两天或更久，会标记 `running >1d; hand over at next natural break`。例行巡检使用 `cowork/cw status --compact`：仅保留非空的 `Needs you`、`Needs coordinator`、`Running`、`Other open`、`FYI pending`、`Queued` 与 `Monitors` 区块，以及 `Details` 中带 `! `、以 `lock ` 或 `Observed:` 开头的行（完全空闲干净的工作区全为空时仍输出单行 `Status: OK`），不再输出机械的 `running >12h` 提示（≥2 个日历日的 `running >1d; hand over at next natural break` 保留）。需要完整监听器、Git 与终端诊断时运行普通 `cowork/cw status`。临时测试夹具放在 `.tmp/<task>/`。
- `cowork/cw report` 会向 `State` 追加 `REPORT (undelivered): ...`、打印供人工转发的 `Relay to coordinator:` 行并以退出码 1 退出。启动继任者或转移地址需要 `HC_TERMINAL_ID`，只读的交接资料也可离线查看。

## 运行时提示通知

在 Herdr 中成功启动席位后，监听器会出现在调用方的空间。它按项目根目录的任务记录识别终端，也能覆盖其他空间的席位。**空闲安全 `.inbox/` 与统一告警闸门：**入队在 `cowork/.inbox/` 中的 `cw report` 条目、发往协调员的监听器告警（`blocked`、`error`/`finished`、`idle`、锁停滞告警）、`monitor` 目标不可用告警以及 `cw lock release`/`expect` 通知共用按目标管理的空闲安全闸门，避免打断处于 `working` 或 `blocked` 状态的目标。入队条目在目标稳定进入 `idle`/`done`（`2.5–3.0 s` 稳定窗口；`idle` 时使用原子 `hc send --if idle`）后冲刷，跨交接/重绑重新解析逻辑目标（目标暂不可达时给予约 15 秒宽限期，否则转写 `REPORT (undelivered)` 到 `## State`），将发往同一目标的 `N >= 2` 条更新以 ` || ` 合并到**单行**（`[cw inbox] <N> updates: ...`；单条保持 `[<task>] <text>`）、去重重复项，并在锁内原子写入 `REPORT (delivered)` 且删除 `.inbox/` 文件（冲刷时动态汇总待发 FYI）。权限提示持续 2.5 秒（且完成任何 `agy` 自动放行检查）后，监听器根据 `status`（`app`、`kind`、`msg`）与规范化后的最后 25 行非空屏幕内容（剔除 ANSI 转义、旋转指示符、耗时计时器与水平分隔线）计算 `blocked_fingerprint`，对相同的 `(tid, dest, fingerprint)` 去重，仅在 `hc send` 成功后记录并在 `idle`、`done`、`finished`、`error` 或终端移除/`forget` 时清除（不在瞬时 `working`/`None` 重绘抖动时清除；交接给新的 `dest` 会通知新协调员）。目标忙碌时阻塞告警暂存于内存，通过去重检查的阻塞告警按目标 `dest` 合并 3.0 秒，发送前复核记录上下文、归属、实时 `blocked` 状态（丢弃期间已自行解除阻塞的席位）及父通知/去重条件：仅剩 1 个席位时保持原有单条格式 `[cw watch] <tid> (<identity>) is blocked on a prompt; hc read <tid> and answer per skill cowork.`；`N >= 2` 个席位（按终端 ID 排序）合并为一条 `[cw watch] <N> seats blocked on prompts: <tid1> (<id1>), <tid2> (<id2>), ...; hc read each and answer per skill cowork.`。遇到退出或错误时，它会等 1.5 秒，再检查任务状态和报告回执。运行中任务的席位结束一轮后转为空闲时，监听器等待 12 秒防抖（并在等待读屏后复核最新报告基线与归属）。只要本回合发出了任何普通汇报、锁通知（`LOCK ... released/expected`）或定向 `--to` 交接（`REPORT to ...`），监听器即完全抑制 `idle` 通知——因此 `--to <peer> --fyi-cc` 绝不会在 12 秒后触发 `idle (+N FYI)` 唤醒协调员，剩余 FYI 留待下一次发往协调员的普通汇报捎带。仅当本回合均未产生上述记录（且不存在未读或入队中（`queued`）报告、该任务无生效中的 `cw monitor`（其 FYI 留给下一条普通汇报携带）、未处于启动窗口且不适用父终端规则）时，每个空闲期才发送一次：有待发 FYI 时发送 `[cw watch] <tid> (<task>) idle (+N FYI: ...)`，并记录 `REPORT (carried) ... [fyi<=N]`，之后的汇报不再重复；否则发送 `[cw watch] <tid> (<task>) idle without a report; hc read <tid> and check its State.`。若屏幕显示带重置时间的用量上限提示（例如 `hit your 5-hour limit · resets 7pm`），监听器改为在重置约 2 分钟后直接向该席位发送一次 `continue` 续跑提示，每次重置只发一次，因为协调员通常共用同一额度；无法识别的提示仍按原方式通知。监听器的定时器还会在锁持有者的终端空闲满 10 分钟（持有者任务有生效中的 `cw monitor` 时除外）、或空闲锁的 `next` 已设置满 10 分钟时，每个时段通知一次该锁所属项目的协调员。协调员、讨论和研究席位不触发通知。若启动时已有活跃监听器（且未设 `COWORK_NO_WATCH=1`），`cw start` 会对短期席位附加 `--no-notify` 以避免 Herdr 重复发父终端通知，监听器也会检查实时 `notify` 元数据自行接管；否则仍由 Herdr 提供父终端回退通知。启动时的信任和更新提示由启动器处理。运行期间，监听器只会在 agy 的普通 `cowork/cw` 命令权限菜单中选择本会话授权；Codex 运行时命令审批的自动按键保持暂缓（见[故障排查](#故障排查)）。操作记录在监听终端。

用 `cw watch start --notify-only` 让提示都由人处理。切换模式或升级后重启时，先运行 `cw watch stop`。运行中的监听器会在 `.watch.lock` 中声明 `monitor_timers`、`compact_read_receipts`、`monitor_on_file` 与 `idle_inbox`；若旧版监听器缺少任一能力（`monitor timers`、`compact read receipts`、`on-file monitors` 或 `idle-safe inbox`，例如跨过 Plan 70、Plan 76 或 Plan 77），`cw status`（含 0 个监控时的 `--compact`）、`cw watch start` 与 `cw monitor add` 会打印一行手动重启提示且绝不自动重启：托管监听器运行 `cowork/cw watch stop` 后再 `cowork/cw watch start`（原监听器带 `--notify-only` 时保留），非托管／前台监听器无法用 `cw watch stop` 停止，须手动中断并按原模式重启。协调员写入的 `REPORT (read)` 确认行不计入热执行者的空闲基线（在热执行者下一轮期间确认前序汇报不会抑制 `idle without a report`，同时保留关闭竞态检查）。设置 `COWORK_NO_WATCH=1` 可跳过自动启动。离线和仅打印启动命令时也会跳过。用 `cw status` 可从项目锁文件查看监听器状态。

## 离线遥测与基准协议

在默认启用有界只读辅助子代理或将遥测能力升级进入 `cw` 之前，先在源码仓库中使用**仅源码仓库提供的**纯标准库离线试点脚本 `tools/cw-stats --events <redacted.jsonl> [--events <more.jsonl> ...] [--json]`（`--json` 为可选参数，两种模式均输出 JSON，传入 `--json` 时输出紧凑而非缩进 JSON；由 `tools/test_cw_stats.py` 测试；`tools/` 不会导出到 `~/.agent-co-work` 等公开 kit 检出目录）评估配对运行数据。不设常驻守护进程、不抓取实时会话、不加运行时钩子、无第三方依赖；仅当两个独立导出器在同一组测试夹具上结果一致后，才可将 `tools/cw-stats` 升级进入公开 CLI 成为 `cw stats`。

- **规范化脱敏事件与不变量**：权威输入模式以 `tools/cw-stats --help`（及 `tools/test_cw_stats.py` 示例）为准。项目侧适配器导出的脱敏 JSONL 分为：**必填字段**（在所有传入文件间全局唯一的 `event_id`、`timestamp`、`cli`、`scenario`、`arm` 取 `cw_only` | `native_only` | `hybrid`、`model`、`run` 配对种子、`session_id` 单次启动标识）、**可选字段**（`task_id`、`parent_id`、`revision`、`role`、`operation`、单一归属 `phase` 取 `work` | `context` | `communications` | `management` | `audit` | `monitor` | `handover` | `unknown`、`elapsed_s`、`artifact_digest`、`evidence_ptr`、`user_intervention_reason`、按会话二选一的 `token_deltas` 或从零累计的 `token_totals`、`resource_interval`、`recovery`、`outcome`）以及**布尔标注**（`productive` 默认取 `work` 阶段调用以界定引导阶段结束、`verified` 用于标注协调员有效调用以计算有效占比、`independent_check` 将必需独立核验排除出重复占比、`evidence_resolved` 需标在 `operation=finding` 记录上——仅有负责人、`revision` 与 `evidence_ptr` 而不带该标注时可追溯率返回 `null`——以及 `child_inclusive`、`sequential_fallback`、`ineligible_safety`）。`tools/cw-stats` 按全局唯一来源 `event_id` 去重且不允许重复事件掩盖安全/回退排除标记、按 `session_id` 时间顺序对累计计数器做差分（遇到负增量非零退出报错）、汇总子事件时排除 `child_inclusive: true` 汇总行（整次运行或实验臂被完全排除时保持缺失而非向对比提供合成零值）、拒绝原始提示词以及回显标识符与原因码中的疑似凭据值/赋值（导出器仍负责首要脱敏），并显式输出 `unknown` 计数与指标覆盖率（缺失字段与未定义比率保持 `null`／未测量，绝不静默归零）。
- **三组冻结基准场景**（各实验臂使用相同冻结输入、隔离副本与合成作业，绝不重跑已验收工作）：
  - **短任务：定位/计数**（已知标准答案）：核验精确答案与引用，并包含直接顺序基线。
  - **中任务：双模块改动含植入回归**：相同测试真值、允许 diff 边界、独立验收与返工次数。
  - **长任务：无人值守重放（延迟完成、锁竞争与强制协调员重启）**：零重复启动、正确后继归属、全部待决项恢复且无重复用户回复（模拟资源，绝不豁免真实红档关卡）。
- **三臂与配对对比协议**：对比 `cw_only`（77 后基线对照；Plan 78 版本单独记录）、`native_only`（单宿主加获准辅助子代理，仅用于安全夹具，不支持的安全职能记为 `ineligible_safety`）与 `hybrid`（同套持久席位加获准辅助子代理），并将 `sequential_fallback` 与 `ineligible_safety` 单独标注。在每个 CLI（`Claude`、`Codex`、`AGY`）内保持模型/推理强度、权限、预算、初始缓存状态与夹具一致；冒烟通过后在三个配对随机种子上轮换实验臂顺序。按 CLI 报告配对中位数与最小..最大区间、失败与缺失数据，跨 CLI 费用严格分开统计。
- **指标与严格晋升门槛**：统计总 token（`input_incl_cache + output`）、`fresh_input`、缓存命中率（`cache_read / eligible_input`）、单一归属的按阶段 token 与调用计数（`<phase>_tokens`、`<phase>_calls`，阶段占比由此派生；加权负载暴露单独列示）、单次启动平均引导 token 与耗时（首个 `productive` 调用前）、协调员有效调用占比（带 `verified` 标注的决策/汇总/验收/派发调用 ÷ 全部协调员调用，并抽检标注）、未变输入上的 `read`/`write`/`run` 重复占比（排除带 `independent_check` 的记录）、按原因分类的用户介入次数、`accepted / attempted`、`reworked / attempted`、单份获验产出的墙钟耗时与 token（含失败返工）、可追溯率（带 `evidence_resolved` 且具备可解析负责人/版本/证据的 `operation=finding` 记录 ÷ 全部发现）、资源利用率（有效忙碌 ÷ 已分配可用）、唤醒延迟与空闲空档，以及恢复指标（`time_to_first_action_s`、已恢复/预期义务数、重复回复、转向中止与孤儿回执）。仅当安全性、可追溯性与验收率不下降、零遗漏指令且零越界超额，并呈现可复现的延迟或 fresh-token 收益且无其他维度实质退化时才允许晋升；否则保持默认顺序执行（`0` 辅助子代理）。

## 故障排查

- **跨项目 `COWORK_ROOT`**：变量指向其他项目时，执行本项目的 `cowork/cw` 会拒绝继续。显式传入 `--root` 或取消该变量；指向同一项目的合法 worktree 不受影响。

- **恢复会话后终端身份错误**：若旧终端已退出（`finished` 或 `not_found`）并在新 Herdr 标签页恢复了同一个协调员、`research` 或 `discussion` 会话，请在恢复后的 shell 中运行 `cowork/cw rebind`（或 `cowork/cw rebind <taskfile>`；若继承了过期的 `COWORK_TASK`，先执行 `unset COWORK_TASK`），随后复查 `cowork/cw status` 并重发未送达项。若只是活跃会话误用另一会话的 `HC_TERMINAL_ID` 运行工具，用 `echo $HC_TERMINAL_ID` 与 `cowork/coordinator.addr` 核对并固定正确值（例如 `HC_TERMINAL_ID=t22 cowork/cw start <taskfile>`），或从新标签页用 `cowork/cw handover adopt` 接管活跃但空闲的协调员。未设置 `COWORK_TASK` 的调用方会在 `start`、`lock next`、协调员的 `lock take` / `release --force`、`handover context|tokens`、`set --ack` 和 `seat set` 前接受身份检查。席位调用方、`handover --accept`、`report` 及无 Herdr 的操作不受影响。
- **信任与权限提示**：`cw start` 和 `cw handover` 仅在以下两种情况调用 `cw approve`：(a) 路径与项目根目录精确匹配的文件夹信任提示（`cw start` 中也可为任务指定的 worktree）；(b) `agy` 对普通 `cowork/cw ...` 命令的权限提示（选择 "always allow in this conversation"）。独立 `cw approve` 仍只接受根目录，同级目录不获准。其他任何提示或重复出现的不匹配提示都会输出屏幕末尾内容并以退出码 2 中止，不会按键；可用 `hc read <t> --lines 0` 查看并手动处理，或对可识别提示运行 `cowork/cw approve <t>`。唯一的启动例外：`cw start` 或 `cw handover` 启动 Codex 席位时若出现 Codex 精确的 `Update available` 菜单（`Update now` / `Skip` / `Skip until next version`），会选择一次 `Skip` 并在 State 记一行 `startup: skipped codex update prompt`；其他任何更新画面同样停下。
- **Brief 内命令的权限提示**：经 Herdr 启动的席位，若为其已批准 Brief 内的命令（包括写入你指定的项目外文件夹）弹出权限提示，你已预先同意（2026-12-02）选择会话级或安全命令前缀选项（如“Yes, and always allow in this conversation”或 Codex 对特定安全命令的会话前缀选项），协调员读屏后可代为按下。**绝不可批准 shell 包装前缀（`zsh -c`、`bash -c`、`sh -c` 或 `/bin/zsh -lc`）**，否则会悄然绕过破坏性、Git 或 Brief 外命令的人工关卡。Git 写操作、破坏性或删除命令、推送／对外发布、Brief 外的命令以及高风险或无法识别的提示仍交给你；文件夹信任与 `cowork/cw` 提示规则不变。
- **Codex 命令形态与审批噪声**：`cowork/cw` 应独立运行（不使用 `&&`、`;` 或 `|` 串联），并优先使用简单的单条命令。复合 shell 命令会让 Codex 改用 `/bin/zsh -lc ...` 包装执行，破坏 `~/.codex/rules/default.rules` 与会话前缀批准的前缀匹配并触发反复弹窗。`cw watch` 对 Codex 运行时审批的自动按键保持暂缓（待采集真实屏幕与 Herdr 元数据后再议）；独立单条命令、安全命令前缀规则（绝非 `zsh -c`/`bash -c`/`sh -c`）以及 `cw watch` 的提示去重与 3.0 秒合并通知可在不削弱安全边界的前提下消除噪声。
- **Codex 启动因账号错误退出**：若 Codex（或其他 agent）在任务确认尚未送达时提前退出（例如启动时出现账号或路由错误），`cw start` 会读取并打印屏幕末尾内容、移除该失败终端记录，并在原 120 秒启动时限内以相同名称重新启动一次。若第二次仍提前退出（或清理失败），则会打印屏幕末尾并停止，不更新任务头部；请检查打印的尾部输出（若第二个终端仍在，也可运行 `hc read <name> --lines 0`）、排查 Codex 登录/账号状态，再重新执行 `cowork/cw start <taskfile>`。已送达或送达状态不明确的任务绝不会自动重启，且 `cw handover` 不会自动重启。
- **嵌套项目询问是否允许外部 `CLAUDE.md` 导入**：`cw init` 会向 `CLAUDE.md` 写入 `@AGENTS.md`。在嵌套项目中，Claude Code 可能会询问是否允许导入外部 `CLAUDE.md`；由于这不属于可识别的根目录文件夹信任提示，`cw approve` 会刻意拒绝按键（输出屏幕末尾并以退出码 2 退出），请在 Herdr 中手动确认或拒绝该对话框。
- **agy 状态滞后**：Herdr 可能在生成结束前就把 `agy` 报告为 `done`。请以席位发出的 `cw report` 消息为准，不要仅凭终端状态判断，并可通过 `cowork/cw check <taskfile> --compact`（完整视图：`cowork/cw check <taskfile>`）查看进展。

## 命令参考

全部 `cw` 命令（全局参数：`--root <dir>`）：

| 命令 | 用途 |
|---|---|
| `python3 ~/.agent-co-work/bin/cw init [--seat seat=agent:model:effort:life] [--upgrade] [--apply]` | 从固定 GitHub 发布 clone 安装或升级；规划版本，并在首次安装或升级时写入 `cowork/kit-version` |
| `cw upgrade [--kit <dir>] [--apply]` | 锁定共享发布 clone，执行 `--ff-only` 拉取并显示计划/SHA；应用时不拉取，随后运行新 lint |
| `cw seats` | 打印 `cowork/seats.tsv` |
| `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` | 一次更新所列席位并追加一行 State |
| `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...'] [--all] [--apply]` | 按模型预览；可应用到本地并请求已登记项目的协调员执行 |
| `cw project new <name>` | 创建 `cowork/projects/<name>/README.md`，符合条件时同时创建计划目录索引 |
| `cw new <task> --seat <seat> --kind task\|step [--project <name>] [--line main\|side\|-] [--parent <task>] [--agent agent:model:effort[:life]] [--args='...'] [--worktree]` | 创建 `cowork/projects/<project>/<today>/<task>.md`（及可选的 `.worktrees/<task>`）。stdout 输出记录路径，stderr 输出角色、生效配置，以及项目任务的 advisor 模式。 |
| `cw set <taskfile> key=value ... [--ack] [--keep-terminal] [--user-approved]` | 编辑经校验的任务字段并执行上述终端关闭策略（`--ack` 须配合 `status=closed`，原子确认已读报告、关闭并输出 `Wrap-up`，拒绝 `undelivered` 与未冲刷的 `queued` 报告） |
| `cw start <taskfile> [--print]` | 在 Herdr 中启动经关卡检查的任务/步骤（监听器活跃时对短期席位附带 `--no-notify`），或仅打印启动命令 |
| `cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` / `cw monitor rm <taskfile>` / `cw monitor ls` | 安装/替换、移除或查看仅限工作席位的定时／文件触发检查（`--every`/`--on-file` 至少提供其一，仅 `--on-file` 时 `--every` 默认 `1h`；无上限或 `>90m` 窗口内 `<20m` 周期输出告警；在 `blocked`/`wrap-up`/`closed` 时静默暂停/停止且不自动删除） |
| `cw watch [start\|stop] [--notify-only]` | 在前台监听事件、启动可见的监听终端（声明 `idle_inbox: true`，目标空闲稳定后将 `cowork/.inbox/` 单行 ` \|\| ` 合并投递），或停止已登记的监听器 |
| `cw check <taskfile> [--compact]` | 默认显示终端 `hc get` 状态、最后 3 条 `State` 行及至多 10 条非占位符 `Wrap-up` 行；`--compact` 返回只读 `<= 1 KiB` 视图（标识、状态、阻塞/错误、最近工作行、待处理回执 ID/目标、首条结果/证据行、溢出与源路径） |
| `cw approve <terminal>` | 自动响应可识别的根目录信任或 `agy` 的 `cowork/cw` 提示（否则退出码 2） |
| `cw status [--compact]` | 列出终端、未覆盖的未关闭记录（含已批准未启动步骤与离线记录）、未送达（含对端目标）／未读／`queued` 报告、`.inbox/` 孤儿/无效/不可达异常（`! `，只读）、待发 FYI、锁与紧凑只读 `Observed:` 容量行（`roots`、`standalone`、去重活跃 `seats`、按已分配未关闭记录计数的 `unknown_terminals`、去重 `worktrees`、`locks`、`native_helpers=unmeasured`；`Limits` 仍是唯一权威）；标记已关闭但仍活跃的终端、过期锁持有者及运行超过 1 天（≥2 个日历日）的长期席位（`--compact`：精简看板与 `! `/lock/`Observed:` 细节、干净空闲时输出 `Status: OK`，不再输出机械的 `>12h` 提示） |
| `cw lock next <resource> <task\|->` | 协调员设置或清空唯一队首 |
| `cw lock take <resource>` | 为调用方任务获取空闲或排队就绪的锁 |
| `cw lock expect <resource> <time>` | 以空闲安全方式向活跃的后继任务发送参考释放时间，否则只发给协调员 |
| `cw lock release <resource> [--evidence <path>] [--note <text>] [--force --holder <yyyymmdd/task>]` | 释放锁、以空闲安全方式通知后继任务与协调员并写入一条 `State` 行（`--force --holder` 仅限协调员；变更后失败返回 3） |
| `cw report [--to <task> [--fyi-cc]] [--urgent] [--fyi] "<conclusion>; <path>"` | 空闲安全汇报给协调员（及可选活跃任务终端；忙碌时入队 `cowork/.inbox/`，`--urgent` 仅限立刻停机紧急绕过，`--to --fyi-cc` 用于有界 `<=2` 轮窄幅修复循环并记非唤醒协调员 FYI 副本——发送方为当前协调员或目标解析为协调员终端时跳过自发 FYI，非协调员遇对端失活时回退唤醒协调员，当前协调员遇离线目标时干净失败且不带 `; coordinator woken`——`--fyi` 仅记录不发送）；本地发送前 `EPERM` 快速失败，并用 `--lines 100` + `turn` 防止超时重试重复 |
| `cw ack <taskfile>` | 协调员以紧凑的 `REPORT (read): <=N` 水位标记确认 State 和 Receipts 中的未送达／`queued`／未读报告（仅证明回执已读清，与处理/用户回复分离），保留历史并兼容旧格式 |
| `cw rebind [taskfile]` | 旧终端退出（`finished`/`not_found`）后，将恢复的 `coordinator`、`research` 或 `discussion` 标签页重新绑定到原记录 |
| `cw handover [context\|tokens \| project <name> \| --accept [--notify\|--no-notify]]` | 启动继任协调员或接管 `coordinator.addr`（默认 `[no-notify]` 不唤醒前任；`--notify` 显式启用）并打印交接资料 |
| `cw handover pack [--from RECORD]` / `cw handover adopt [--from RECORD] [--project NAME] [--seat SEAT]` | 查看交接资料，或在新 Herdr 终端冷接管协调员 |
| `cw index` | 重新生成 `cowork/README.md` 和各项目 `INDEX.md` |
| `cw lessons [yyyymmdd]` | 将 Wrap-up/Debrief 中的 `- lesson:` 汇总到 `cowork/lessons/<date>.md` |
| `cw lint` | 输出已安装的 `cowork/kit-version`；校验项目/任务/席位结构，提示长度、重复行及平铺计划文档缺少 `Summary`/`## Key Conclusions`（跳过 `Superseded by` 与 `Status: superseded\|frozen`） |

## 已知限制

- **固定适配器集合**：内置启动与审批适配器仅支持 `claude`、`codex` 和 `agy`；未知 agent 会报错。
- **严格限定的自动审批**：仅自动处理可识别的提示，详见 [故障排查](#故障排查)。
- **无加密级强约束**：`approved: user, yyyy-mm-dd` 与席位角色只做格式/日期校验，不构成防止手动篡改的安全边界。
- **有界启动重试与人工恢复**：启动恢复详见 [故障排查](#故障排查)；过期锁只会标记（`! stale holder`），永不自动释放。
- **命名与可见性上限**：名称限 1-20 字符（`[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?`），终端名为 `yyyymmdd-<task>`，冲突时加后缀 `-2`..`-99`（`8+1+20+3=32` 字符；耗尽报错 `All terminal names {base} through {base}-99 are taken.`），从不截断，调用方无 `herdr.space` 标签时会发出警告并以隐藏终端启动。
- **单元测试范围**：`tests/` 使用隔离的模拟 `hc`/`herdr-app`/`git` 二进制、回环 HTTP 测试服务、本地 Git clone 测试仓库、捕获的提示界面文本以及真实的并发锁竞争进程；实机多 agent 交接未纳入自动化测试套件。

## 仓库布局

- **目录结构**：`bin/cw`（CLI 入口）、`bin/cwlib/`（纯标准库 Python 3 模块）、`skills/`（`cowork`、`cowork-worker`、`cowork-init`、`cowork-seat`、`cowork-consolidate`、`cowork-away`、`cowork-research`）、`templates/`（包含用于目标项目 `docs/plans/` 的 `plans-index.md`、`plans-readme.md` 和 `brief-template.md`）、`guide/`（运行流程图与 agent 参考）、`tests/`、`index.html`（公开概览页）与 `.nojekyll`（GitHub Pages 原样提供文件）。
- **单一规则来源**：所有席位遵守的规则维护在 [skills/cowork-worker/SKILL.md](../skills/cowork-worker/SKILL.md)（建议不超过 4 KB），协调员规则在 [skills/cowork/SKILL.md](../skills/cowork/SKILL.md)（建议不超过 10 KB）；`AGENTS.md` 的标记区块仅保留常驻核心摘要与重载指针（启动和讨论提示词加载 `cowork-worker`，交接、冷接管及协调员提示词加载 `cowork`），其余五个技能仅链接至此，不重复陈述规则。
- **日常校验**：在 kit 仓库中运行 `python3 -m unittest discover tests`；在已初始化的项目中运行 `cowork/cw lint`，校验该项目的协作记录。

## 定时任务检查

工作席位不得对超过 `3–5` 分钟的后台或远程作业使用短间隔 `sleep`/`ssh`/`wait` 轮询循环：应后台启动作业、注册 `cw monitor add`——能写完成/出错标记文件时优先使用 `--on-file <flag>`，或按预计耗时选用周期（`<30m` 作业用 `10-15m` 或单条远程阻塞等待；`30m-2h` 用 `30m`；`>2h` 用 `1h-2h` 或 `--on-file`；`10m` 仅限带 `--until` 的最后 `<=90m` 收尾阶段，绝不在 Brief 中对多小时任务规定 `--every 10m`）——并结束回合。收到定时检查唤醒的工作席位只需查看作业状态或日志尾部，若无变化则直接结束回合，将完整审计与分析推迟到完工或出错之后。

**项目自管冻结基础设施清单与 `--on-file` 桥接：**计算作业由项目在现有证据旁维护一份小型冻结基础设施清单，记录入口点、精确提交 SHA、依赖摘要、护栏/预算版本、资质路径及单次运行专属的本地完成/出错标记文件路径。项目执行器校验干净输入并原子发布本地标记文件（将远程事件桥接到本地）；基础设施发生任何改动即回到红档。在标记文件可能出现前注册 `cw monitor add <taskfile> --on-file <fresh-path>`（省略 `--every` 时保留默认 `1h` 活性兜底）。触发标记仅代表“需要检查”——务必核验真实退出状态与证据，并在关闭前运行 `cw monitor rm <taskfile>`。

工作席位任务使用 `cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` 监听后台长作业：`--every` 与 `--on-file` 至少提供其一，仅给 `--on-file` 时 `--every` 默认 `1h`（`3600s`，保留活性兜底）。`--on-file PATH` 监听项目内的普通触发文件：在 `add` 时拒绝已存在路径、符号链接（任意祖先目录或叶节点）、非目录祖先或项目根目录外路径。短周期护栏（仅告警、不阻断）：在无上限或剩余窗口 `>90m`（`5400s`）内设置 `--every < 20m`（`1200s`）（含同时指定 `--on-file`）时，`cw monitor add` 在 stderr 打印告警，且 `cw monitor ls`、`cw status`、`cw status --compact` 与 `cw handover pack` 中的活跃行末尾附带 ` ! short interval`。`cw monitor` 仅允许工作席位：`add` 拒绝协调员与对话席位（`COORDINATOR_SEATS | CHAT_SEATS`，含 `seat: coordinator` 的 `away.md`）、指向协调员或未关闭对话席位终端的目标，以及处于 `wrap-up`、`closed`、`blocked` 状态或 `## State` 中存在未解除 `BLOCKED:` 的任务（`UNBLOCKED:` 可解除；仍允许未阻塞的 `draft`、`approved`、`running` 工作任务）。周期为正整数加 `s/m/h/d`（秒、分、时、天，最多 3650 天）。可加 `--until 2026-12-05T18:00:00+08:00`，到该时刻起停止发送；时间必须带时区且在未来。默认跟随任务当前 `terminal:`；`--target t8` 固定目标。再次 add 会替换原计划并重置未提供的选项，首次定时检查在一个周期后进行。`cw monitor ls` 查看，`cw monitor rm <taskfile>` 移除并在 State 记录验证结果。过期、已暂停或已停止的计划仍保留，关闭任务前必须移除，即使使用 `--keep-terminal`。

计划保存在 `cowork/.monitors/<yyyymmdd>-<task>.json`。add 在 State 记录路径，并在需要时启动 `cw watch`；启动失败仍保留计划并提示恢复方法。若运行中的旧 watcher 缺少 `monitor_timers`、`compact_read_receipts`、`monitor_on_file`（`on-file monitors`）或 `idle_inbox`（`idle-safe inbox`），`cw watch start`、`cw monitor add` 和 `cw status`（含 0 个监控时的 `--compact`）会打印手动重启提示：托管监听器运行 `cowork/cw watch stop` 再 `cowork/cw watch start`（原监听器带 `--notify-only` 时予以保留），非托管／前台监听器无法用 `cw watch stop` 停止，须手动中断并按原模式重启，不会自动重启。计时独立于终端事件，使用实际时间；休眠或停机漏过的周期合并为一次检查。每次 tick 先检查 `--until` 硬停止（已过期计划绝不因 `on_file` 触发），`--on-file` 通过 `lstat` 忽略符号链接与非普通文件。每次到期在调用 `hc get` 或写入 `monitor.log` 之前先检查资格（含 `## State` 中的 `BLOCKED:`）：若任务已变为 `blocked`、State `BLOCKED:`、`wrap-up` 或 `closed`（或磁盘上残留协调员/对话席位与目标的旧计划），会静默暂停或停止，零 `hc` 调用、零 `monitor.log` 写入，不领取也不标记 `on_file_fired` 且不自动删除计划文件（保留关闭前的 `refuse_close` 检查以及 `blocked -> running` 或 `## State` 追加 `UNBLOCKED:` 后的自动恢复，包括接续处理已在等待的触发文件）；在 `hc get` 之后也会复核资格，若期间失效则取消发送。目标默认跟随当前终端头（除非 `--target` 覆盖）。目标 idle/done 时发送精简的定时检查消息（仅检查状态/日志尾部，无变化即结束回合）或一次性的 `--on-file` 即时触发唤醒（`trigger file detected (<rel_path>)`；送达后将 `next_due` 顺延一个 `every` 周期并保留计划直至 `cw monitor rm`，目标报告 `idle` 时使用 `--if idle`）；working/blocked 或瞬时发送错误时跳过（定时检查等到下个周期再试，`--on-file` 冷却 30 秒后重试）。目标退出或不存在时通知当前项目协调员一次（经空闲安全 `.inbox/` 闸门，直到恢复或目标更换），且 `--on-file` 退避至 `next_due`，避免每 30 秒刷屏。每次已领取的检查在任务默认输出目录的 `monitor.log` 追加结果，不会积压补发，已经派发的发送无法撤回。`monitor.active()` 在计划过期或不再符合资格（含 State `BLOCKED:`）时返回 false（使 `blocked`/`wrap-up` 持锁方仍触发锁空闲告警）；`cw monitor ls`、`cw status`、`cw status --compact` 与交接包（`monitor.lines()`）在配置了触发文件时附带 `; on-file <rel>`（已触发时加 ` (fired)`），按状态标注 `active`、`expired`、`paused (blocked)`、`stopped (wrap-up|closed)` 或 `inactive (<原因>)`，并在活跃短周期行末附加 ` ! short interval`；`cw status` 在 watcher 停止时标记 `! watcher stopped`。watcher 只负责定时与触发消息，接收席位负责读取作业日志。

关闭任务从最后一次监控检查到 kill/rm、header 写回，持有该任务专用的 flock；add/rm 使用同一把锁。若 add 先完成，close 会在发送 kill/rm 前拒绝关闭；若 close 先获得锁，add/rm 最多等待两秒，然后提示 `close in progress`。终端 I/O 不持有根目录锁，因此其他任务仍能推进。写回时保留期间收到的报告回执。进程退出会自动释放 flock；`.monitors/` 中的空 `.lock` 文件保留以确保等待者使用同一 inode，它不算已安装的监控计划。

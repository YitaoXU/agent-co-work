English | [中文](README.zh.md) | [Overview page](https://yitaoxu.github.io/agent-co-work/)

# agent-co-work

## Contents

- [Before you start](#before-you-start)
- [Start your first coordinator](#start-your-first-coordinator)
- [What you do afterwards](#what-you-do-afterwards)
- [Common prompts](#common-prompts)
- [Seats](#seats)
- [Away mode](#away-mode)
- [Folder layout](#folder-layout)
- [How it works](#how-it-works)
- [Reference for agents](#reference-for-agents)
- [Acknowledgements](#acknowledgements)

A portable human-in-the-loop multi-agent collaboration kit: you make every key decision while agent CLIs (`claude`, `codex`, `agy`) share the work on one project, running on macOS or Linux with [Herdr](https://herdr.dev/download/) (`hc`), Python 3.9+, and `git`.

Each agent runs as a named seat in a persistent Herdr tab, keeps state in plain files (`cowork/` records, `output/` evidence), and follows the kit's skills (workers [cowork-worker](skills/cowork-worker/SKILL.md), coordinators also [cowork](skills/cowork/SKILL.md#task-loop)) through one standard-library Python CLI (`cowork/cw`). Any seat can run any supported CLI, including single-CLI setups.

**Your role:** set Direction, approve the Plan and every Brief, decide hard questions and Wrap-ups, and consent to risky actions (deletions, data moves, destructive Git, unauthorized publishing, or closing a coordinator terminal). Agents draft, dispatch, execute, review, record, and hand over - workers and auditors never stage or commit.

**What you get:**
- **Approval & risk gates:** `cw start` refuses unapproved Briefs; review scales by risk from coordinator checks and worker tests to fresh-session auditors and GPU early gates.
- **Evidence-first summaries:** workers report with file paths; the coordinator reads the evidence before sending short conclusion-first Wrap-ups.
- **Long-running continuity:** one coordinator per project (only you above it), summary-backed handovers, `cw lock` queues for exclusive phases, away mode, and record/lesson consolidation.

<p align="center"><img src="guide/workflow.en.svg" alt="Workflow diagram of agent-co-work: five stages (Direction, Plan, Brief, Run, Wrap-up) showing your decisions on top, agents' steps below, the next-task loop from Wrap-up to Brief, and the any-time consent band" width="100%"></p>

## Before you start

Use macOS or Linux. **You never run `cw` or Python yourself**: discuss the work with the coordinator, review its plans, and confirm changes.

1. **Install [Herdr](https://herdr.dev/download/).** On Apple silicon macOS, download the [DMG](https://releases.herdr.dev/app/Herdr.dmg) and drag Herdr to Applications. On macOS or Linux, the installer is:

   ```sh
   curl -fsSL https://releases.herdr.dev/app/install.sh | sh
   ```

   Open a Herdr terminal, check `hc --version`, and ensure `~/.local/bin` is on `PATH` (or your custom `HC_INSTALL_DIR`). On macOS, grant terminal privacy requests to **Herdr Core**; existing Herdr.app grants do not transfer.
2. **Install and log in to at least one agent CLI:** `claude`, `codex`, or `agy`. That CLI becomes your coordinator; one is enough, and the coordinator detects installed CLIs and recommends seats from those available.
3. **Have `python3` 3.9+ and `git` installed** (on macOS, from `xcode-select --install`).
4. **GitHub access:** none; the public kit installs over HTTPS `git clone` without a GitHub key.

## Start your first coordinator

Open Herdr, click **`+`** in the tab bar and choose your project folder. In the new tab, start your coordinator CLI:

```sh
claude
```

To use another CLI, type `codex` or `agy` instead of `claude`. Naming the session is optional (Claude Code: `claude -n yyyymmdd-coordinator`). Then paste the coordinator prompt below and fill in `<project description>`.

### Coordinator prompt

```text
Set up or upgrade agent-co-work in this project. If ~/.agent-co-work is
missing, run: git clone https://github.com/YitaoXU/agent-co-work.git ~/.agent-co-work
Then read ~/.agent-co-work/skills/cowork-init/SKILL.md and follow it; after
install or upgrade, load the installed cowork skill (skill tool if present,
else read .agents/skills/cowork/SKILL.md), and use the description below for
this project's Direction and Plan.

<project description>
Goal:
Current state:
Key folders and documents:
What to do first:
```

## What you do afterwards

- **Set up a new project:** The coordinator asks you these questions in order:
  1. **Seats:** keep all defaults (from your installed CLIs) or adjust each seat (`agent model effort [life]` from the listed values).
  2. **Install plan:** confirm the full seat table, file plan, and kit SHA before apply, then check the installed SHA against the plan.
  3. **Optional server guide:** fill in remote server details (`docs/server.md`), or skip.
  4. **Advisor reviews:** choose whether the advisor reviews Plans and Briefs (`always` / `ask` / `auto` / `off`, meaning every approval, ask each time, review by criteria, or only on request).
  5. **Direction and Plan, then each Brief:** agree on Direction and Plan, then approve each task's Brief.
- **Upgrade an existing project:** Tell the project's coordinator to **upgrade**, review the upgrade plan and kit SHA it shows, confirm before it applies, and check that the installed SHA matches the confirmed plan.
- **Ask for a discussion seat:** Ask the coordinator to open a discussion (name an agent if you prefer), switch to the Herdr tab it gives you, and discuss directly there. Ask explicitly if you want it to edit project files, and let it know when you end the discussion so it reports conclusions and open questions back to the coordinator.
- **Approve Briefs and decisions:** Give the coordinator your project description, discuss Direction and Plan, approve each task's Brief before launch, decide hard questions when escalated, and review the coordinator's short conclusion-first Wrap-up summaries to agree on next steps. Anything you must decide is collected at the end of a message under a bold **▶ Decision needed** block; finished tasks with nothing left for you close automatically and are reported as closed.
- **Work while you are away:** Approve a queued plan once and review a structured summary on return - see [Away mode](#away-mode).

## Common prompts

Say any of these in plain language to the coordinator (you never run `cw` yourself):

- **What needs you now:** `What needs me right now, and what is currently running?`
- **New project:** `Start a new project <name> with goal <goal>, and draft its Direction and Plan.`
- **Discussion seat:** `Open a discussion seat on <topic> (optional: using <agent>) and tell me the tab name.`
- **Away mode:** `I will be away for <time>. Prepare an away queue with full Briefs and all questions I need to answer before I leave.`
- **Coordinator handover:** `Hand over the coordinator now (same seat, or switch to the alternate coordinator) and have the successor summarize current state.`
- **Cold takeover (say in a new coordinator tab):** `Take over as coordinator for this project from old coordinator tab <name> without waking it, and summarize status and open decisions. Do not close the old tab without my confirmation.`
- **Close a finished terminal:** `Close the finished seat terminal <name> (if it is an old coordinator tab, I confirm closing it).`
- **Switch models:** `Show which seats use <old model> in this project (or across my registered projects), then switch them to <new model> after I confirm.`
- **Upgrade the kit:** `Upgrade agent-co-work in this project: show me the plan and kit SHA first, and apply only after I confirm.`

## Seats

Any seat can run any supported CLI (`claude`, `codex`, or `agy`); single-CLI setups work with Claude, Codex, or agy, and the coordinator proposes a table using only what you have installed. Each cell lists `agent model effort life`.

| seat | Role | Codex only | agy + Codex | Claude + agy + Codex (shipped default) |
|---|---|---|---|---|
| `coordinator` | Talks with you, plans, dispatches, accepts | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` | `claude claude-opus-5-5 high long` |
| `coordinator-alt` | Takes over when tokens run low | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` |
| `advisor` | Reviews and proposes, citing evidence | `codex gpt-6.2-astra xhigh short` | `agy gemini-4-neon-xhigh xhigh short` | `agy gemini-4-neon-xhigh xhigh short` |
| `worker-heavy` | Cross-module, unclear or critical work | `codex gpt-6-astra high long` | `codex gpt-6-astra high long` | `codex gpt-6-astra high long` |
| `worker-light` | Specified (including from a frozen design), mechanical or batch work | `codex gpt-6.1-sol max long` | `codex gpt-6.1-sol max long` | `codex gpt-6.1-sol max long` |
| `worker-text` | Docs, translation and other non-coding text | `codex gpt-6.1-sol max long` | `agy gemini-4-neon-xhigh xhigh long` | `agy gemini-4-neon-xhigh xhigh long` |
| `auditor` | Fresh-session checks of risky changes | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` | `codex gpt-6.2-astra xhigh long` |
| `discussion` | Talks with you in its own tab | `codex gpt-6.2-astra xhigh long` | `agy gemini-4-carbon-high high long` | `claude claude-opus-5-5 high long` |

<p align="center"><img src="guide/seats.en.svg" alt="Detailed seat diagram of agent-co-work: You, Coordinator (with handover), Advisor, Workers (heavy, light, text), Auditor, and the on-demand discussion side seat" width="100%"></p>

> **Note:** A `codex` or `agy` coordinator runs `hc` and `git` outside its sandbox, so approve those prompts when it asks.

## Away mode

Run an approved task queue while you are away - see [skill cowork-away](skills/cowork-away/SKILL.md) for the full procedure.

- **Before:** Give a rough time window and answer every question up front. The coordinator prepares the queue with full Briefs, pre-answers, actions authorized by name, and limits; your single **go** approves the plan and every Brief in it.
- **During:** The same task loop as normal mode runs, with dispatch, review, audits and Wrap-ups, except that your approvals come from the plan you approved, not from live prompts. No questions to you. Pre-answers are applied and logged; an unforeseen hard question or unauthorized risky action parks only that task while independent tasks continue. Scheduled checks keep running, and at the expected return time the current step finishes with nothing new started.
- **Return:** Receive one structured summary - **Done**, **Decided for you**, **Current phase**, and **Still pending** - plus any remaining decisions.

<p align="center"><img src="guide/away.en.svg" alt="Away mode workflow diagram: Before, During, and Return split into You and Agents halves, with a bottom band noting that unforeseen hard questions or unauthorized risky actions park only that task while others continue" width="100%"></p>

## Folder layout

Installing agent-co-work adds collaboration records, outputs, and optional plan docs alongside your code. By default, Git tracks your code, data, and living `docs/`, while fresh `cw init` adds `/cowork/`, `/output/`, `/.scratch/`, `/.tmp/`, and `/.worktrees/` to `.gitignore`.

```text
<project>/
├── AGENTS.md                            # project rules + marked cowork block
├── docs/                                # tracked guides, designs, accepted conclusions
│   ├── plans/<project>/                 # numbered plans and long Briefs (README index)
│   └── archive/                         # dated rollups of superseded prose
├── cowork/                              # ignored local coordination state
│   ├── cw                               # CLI entry point
│   ├── cwlib/                           # Python modules and bundled templates
│   ├── kit-version                      # installed kit commit and origin
│   ├── seats.tsv                        # seat-to-CLI/model/effort table
│   ├── coordinator.addr                 # <project|*> <t-id> <name> address table
│   ├── README.md                        # generated overview of active/recent records
│   ├── projects/<project>/              # per-project folder (_misc when project-less)
│   │   ├── README.md                    # Direction, Plan, Resources, Decisions
│   │   ├── history.md                   # archived project Decisions
│   │   ├── INDEX.md                     # generated active and date index
│   │   └── <yyyymmdd>/<task>.md           # task and step records
│   ├── locks/                           # serialized exclusive-resource lock files
│   └── lessons/                         # daily Wrap-up lessons and distilled README
├── output/<project>/<yyyymmdd>/<task>/  # ignored results, audit findings, log.md
├── .scratch/                            # ignored host-local operational receipts
├── .tmp/                                # ignored disposable scratch (never cite)
└── .worktrees/                          # ignored isolated task checkouts (remove at merge)
```

Records live at `cowork/projects/<project>/<yyyymmdd>/<task>.md`. The folder comes from the task's project, then its parent's, else `_misc` (including seats and standalone discussions). A step shares its parent's folder. `cw new` refuses a name already used that day anywhere in `projects/`; project is fixed at creation and `cw set project` refuses. Parents resolve across all folders: same day first, otherwise the latest matching name. Locks and report targets retain `yyyymmdd/<task>` identities parsed from date folders and filenames. Records never move after creation. Project decisions accumulate in `history.md` beside each project README; lessons and locks keep their existing layout.

`cw index` generates each project's `INDEX.md`: Active lists non-closed records; By date lists every task, seat and step in reverse date order, including step parents. Hand-written `README.md` files are preserved. Fresh init and project creation seed these indexes.

Projects can declare a "where things go" override in `AGENTS.md`. A Brief-named output path always wins. For new outputs, `cw start` resolves `<project>` from the task, then its parent, else `_misc`; project names never contain `_`. One optional line outside the marked block, `cowork-outputs: <template>`, overrides the default using `{project}`, `{yyyymmdd}`, `{task}` (for example `output/{yyyymmdd}/{task}/`); `_misc` applies only where the layout names no folder for project-less work. Launch prompts show this default in the main checkout through `COWORK_ROOT`. Ignored evidence is local and needs the project's own backup policy.

| Path | Contents | Fresh-install tracking | Durable evidence |
|---|---|---|---|
| `docs/` | Living guides, designs, accepted conclusions | Tracked | Yes |
| `docs/plans/<project>/` | Numbered plans and long Briefs with a README per project or line-of-work folder | Tracked | Yes |
| `docs/archive/` | Dated rollups of superseded prose | Tracked | Yes |
| `cowork/` | Project-grouped records, seats, locks, lessons | Ignored | Yes, local records |
| `output/<project>/<yyyymmdd>/<task>/` | Results, audit findings, logs, rolled-up `log.md` | Ignored | Yes; protect cited paths |
| `.scratch/` | Host-local operational receipts and scheduler files | Ignored | Operational receipts only |
| `.tmp/` | Disposable clones, sandboxes, probes | Ignored | No; export needed evidence first |
| `.worktrees/` | Optional isolated checkouts | Ignored | No; remove in the merge step before closure |

See [consolidation](skills/cowork-consolidate/SKILL.md) for each class's lifecycle, length guideline, and archive destination.

## How it works

<details>
<summary>Concepts, approval gates, and Git workflow</summary>

### Concepts

- **Project**: a long effort in `cowork/projects/<name>/README.md` (`status: active|closed`, with `Direction`, `Plan`, `Resources`, `Decisions`), owned by the coordinator. Standalone tasks work without a project.
- **Task (`kind: task`)**: a unit ending in a user decision, running on the `main` or `side` line (or `-`). Every task needs user approval before launch, and multiple approved tasks can run in parallel.
- **Step (`kind: step`)**: work inside a task (review, implementation, audit, fix, check), tracked in the task's `State` or in a separate step file with `parent: <task>`. Coordinator sessions use `kind: seat`.
- **Seats**: named roles in `cowork/seats.tsv` (`coordinator`, `coordinator-alt`, `advisor`, `worker-heavy`, `worker-light`, `worker-text`, `auditor`, `discussion`) mapping each role to a supported agent CLI, model, effort, lifetime (`short` child terminal vs `long` parentless terminal), and optional quoted extra CLI `args`.

### How it runs

`cw start` enforces the task/parent approval gate; `cw new --worktree` creates `.worktrees/<task>` and a task branch, with records kept in the main checkout through `COWORK_ROOT`; see the skill's [review and Git rules](skills/cowork/SKILL.md#escalation-and-review) and [seat Git rules](skills/cowork-worker/SKILL.md#git-and-code).

Keep one trunk and use other branches only for short-lived steps. The coordinator checks Git status before dispatch and commits each accepted step with explicit paths, verifies the staged path list, and defaults to a `<task>: ` message prefix unless the project AGENTS.md says otherwise. Publishing follows only the remote/branch or publishing tool authorized in the project Decisions or AGENTS.md; other paths, force pushes and history rewrites need your approval. In local checkouts, seats work in the project root or their assigned `.worktrees/<task>`, never agent-app worktrees or ad-hoc checkouts; projects may document remote review-tree locations. Prefer `git archive` exports for review or publication copies. Merge and remove a task worktree and its branch in the same step, before closing the task. Wrap-up records removal or why each branch/worktree remains; Handover names uncommitted paths and their owner tasks.

</details>

After a successful Herdr seat launch, a model-free watcher sends persistent prompt, error and exit notifications to the current project coordinator. Use `cowork/cw status` to find its tab. Run `cowork/cw watch stop` followed by `cowork/cw watch start --notify-only` to receive alerts for manual handling.

## Reference for agents

See [guide/reference.md](guide/reference.md) for coordinator commands, installation and upgrade details, seat flags, discussion mechanics, locks, records, handover, offline mode, troubleshooting, the CLI command reference, known limits, and repository layout.

## Acknowledgements

agent-co-work is built on [Herdr](https://herdr.dev/) (`hc`), which provides the persistent terminals, agent launches and messaging that every seat relies on. agent-co-work is an independent project, not affiliated with or endorsed by Herdr, and does not bundle it: install Herdr from its own site under its own terms. The agent CLIs it drives (`claude`, `codex`, `agy`) are products of their respective owners. Licensed under [Apache-2.0](https://github.com/YitaoXU/agent-co-work/blob/main/LICENSE).

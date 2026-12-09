English | [中文](README.zh.md) | [Overview page](https://yitaoxu.github.io/agent-co-work/)

# agent-co-work

## Contents

- [Before you start](#before-you-start)
- [Start your first coordinator](#start-your-first-coordinator)
- [What you do afterwards](#what-you-do-afterwards)
- [Common prompts](#common-prompts)
- [Seats](#seats)
- [Modes](#modes)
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
- **Long-running continuity:** one coordinator per project (only you above it; research projects may add a research seat), summary-backed handovers, `cw lock` queues for exclusive phases, away mode, and record/lesson consolidation.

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

- **Set up a new project:** The coordinator asks in order: seats (keep the defaults from your installed CLIs, or adjust each as `agent model effort [life]`); install plan (confirm the seat table, file plan and kit SHA before apply, then check the installed SHA); optional server guide (`docs/server.md`); advisor reviews of Plans and Briefs (`always` / `ask` / `auto` / `off`: every approval, ask each time, by criteria, or on request only); Direction and Plan, then each Brief.
- **Upgrade an existing project:** Tell the project's coordinator to **upgrade**, review the upgrade plan and kit SHA it shows, confirm before it applies, and check that the installed SHA matches the confirmed plan.
- **Ask for a discussion or research seat:** Ask the coordinator to open one (name an agent if you prefer), switch to the Herdr tab it gives you, and talk directly there. A discussion seat edits project files only when you ask; tell it when you end so it reports back (see [Modes](#modes) for research).
- **Approve Briefs and decisions:** Approve each task's Brief before launch, decide escalated hard questions, and review the short conclusion-first Wrap-ups. Anything you must decide ends a message under a bold **▶ Decision needed** block; finished tasks with nothing left for you close automatically and are reported as closed.
- **Work while you are away:** Approve a queued plan once and review a structured summary on return - see [Modes](#modes).

## Common prompts

Say any of these in plain language to the coordinator (you never run `cw` yourself):

- **What needs you now:** `What needs me right now, and what is currently running?`
- **New project:** `Start a new project <name> with goal <goal>, and draft its Direction and Plan.`
- **Discussion seat:** `Open a discussion seat on <topic> (optional: using <agent>) and tell me the tab name.`
- **Research mode:** `Start research mode for <project>: create and start the research seat, give me its tab name, and stay in the background.`
- **Away mode:** `I will be away for <time>. Prepare an away queue with full Briefs and all questions I need to answer before I leave.`
- **Coordinator handover:** `Hand over the coordinator now (same seat, or switch to the alternate coordinator) and have the successor summarize current state.`
- **Cold takeover (in a new coordinator tab):** `Take over as coordinator from old tab <name> without waking it; summarize status and open decisions; do not close the old tab without my confirmation.`
- **Close a finished terminal:** `Close the finished seat terminal <name> (if it is an old coordinator tab, I confirm closing it).`
- **Switch models:** `Show which seats use <old model> (here or across my projects), then switch them to <new model> after I confirm.`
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
| `research` | Research mode: talks science with you, owns ideas and plan docs | as `discussion` | as `discussion` | `claude claude-opus-5-5 high long` |

<p align="center"><img src="guide/seats.en.svg" alt="Detailed seat diagram of agent-co-work: You, Coordinator (with handover), Advisor, Workers (heavy, light, text), Auditor, and the on-demand discussion side seat" width="100%"></p>

> **Note:** A `codex` or `agy` coordinator runs `hc` and `git` outside its sandbox, so approve those prompts when it asks.

## Modes

Three ways to work; switch by telling the coordinator.

- **Normal:** talk to the coordinator, which plans, dispatches and reports (the workflow above).
- **Research:** for research projects. Ask the coordinator to start research mode: it creates the research seat, gives you its tab name and stays in the background. Talk science with the research seat there; it owns `ideas` and plan docs, reads evidence directly, and tells the coordinator with `cw report` at three events (a new plan Decisions line, a `ready-for-brief` plan, a final readout). Plan Decisions hold science and design only; you give Plan/Brief approvals to the research seat, and the coordinator records them (and sends every decision it needs from you, failures and budget included, through the research seat, which relays it faithfully in your language and returns your answer verbatim; the coordinator writes to you directly only when none is live). Both seats can hand over: a new coordinator tells the live research seat, which re-sends any undelivered reports, and a research seat nearing its context limit hands over to a successor research seat, which greets you in a new tab. In research mode the coordinator seat gets a lighter profile from its next handover (you choose Neon, offered only when agy is installed, or Sonnet), and ending the mode restores it. Ordinary projects need only the coordinator. See [skill cowork-research](skills/cowork-research/SKILL.md).
- **Away:** run an approved task queue while you are away ([skill cowork-away](skills/cowork-away/SKILL.md)). Start it from either mode; in Research mode the research seat passes your request and your quoted **go** to the coordinator.
  - **Before:** Give a rough time window and answer every question up front. The coordinator prepares the queue with full Briefs, pre-answers, actions authorized by name, and limits; your single **go** approves the plan and every Brief in it.
  - **During:** The normal task loop runs (dispatch, review, audits, Wrap-ups), with your approvals coming from the approved plan, not live prompts. No questions to you: pre-answers are applied and logged; an unforeseen hard question or unauthorized risky action parks only that task while independent tasks continue. Scheduled checks keep running; at the expected return time the current step finishes and nothing new starts.
  - **Return:** One structured summary (**Done**, **Decided for you**, **Current phase**, **Still pending**) plus any remaining decisions.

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
│   ├── cw, cwlib/, kit-version          # CLI, modules and templates, installed kit commit
│   ├── seats.tsv, coordinator.addr      # seat table; <project|*> <t-id> <name> addresses
│   ├── README.md                        # generated overview of active/recent records
│   ├── projects/<project>/              # per-project folder (_misc when project-less)
│   │   ├── README.md                    # Direction, Plan, Resources, Decisions
│   │   ├── history.md, INDEX.md         # archived Decisions; generated index
│   │   └── <yyyymmdd>/<task>.md           # task and step records
│   ├── locks/                           # serialized exclusive-resource lock files
│   └── lessons/                         # daily Wrap-up lessons and distilled README
├── output/<project>/<yyyymmdd>/<task>/  # ignored results, audit findings, log.md
├── .scratch/                            # ignored host-local operational receipts
├── .tmp/                                # ignored disposable scratch (never cite)
└── .worktrees/                          # ignored isolated task checkouts (remove at merge)
```

Records sit at `cowork/projects/<project>/<yyyymmdd>/<task>.md` (folder from the task's project, then its parent's, else `_misc`) and never move; `cw index` generates each project's `INDEX.md`. One optional `cowork-outputs: <template>` line in `AGENTS.md` overrides the default output path; a Brief-named path always wins. Ignored evidence is local and needs your own backup policy; `.tmp/` and `.worktrees/` are not durable (export needed evidence first, remove worktrees at merge). Rules and the full path table: [records layout](guide/reference.md#records-layout-and-git-workflow).

See [consolidation](skills/cowork-consolidate/SKILL.md) for each class's lifecycle, length guideline, and archive destination.

## How it works

<details>
<summary>Concepts, approval gates, and Git workflow</summary>

### Concepts

- **Project**: a long effort in `cowork/projects/<name>/README.md` (Direction, Plan, Resources, Decisions), owned by the coordinator; standalone tasks need none. **Task** (`kind: task`): a unit ending in a user decision, approved by you before launch; approved tasks can run in parallel. **Step** (`kind: step`): work inside a task (review, implementation, audit, fix); coordinator sessions are `kind: seat`. Full definitions: [skill cowork](skills/cowork/SKILL.md).
- **Seats**: named roles in `cowork/seats.tsv` (`coordinator`, `coordinator-alt`, `advisor`, `worker-heavy`, `worker-light`, `worker-text`, `auditor`, `discussion`, `research`) mapping each role to an agent CLI, model, effort, lifetime (`short` child terminal vs `long` parentless terminal), and optional quoted extra CLI `args`.

Git rules: one trunk, accepted steps committed by the coordinator, publishing only by the path authorized in Decisions; see [Git workflow](guide/reference.md#records-layout-and-git-workflow).

</details>

After a successful Herdr seat launch, a model-free watcher (find its tab with `cowork/cw status`) sends persistent prompt, error and exit notifications to the current project coordinator. Run `cowork/cw watch stop` then `cowork/cw watch start --notify-only` to receive alerts for manual handling.

## Reference for agents

See [guide/reference.md](guide/reference.md) for coordinator commands, installation and upgrade details, seat flags, discussion mechanics, locks, records, handover, offline mode, troubleshooting, the CLI command reference, known limits, and repository layout.

## Acknowledgements

agent-co-work is built on [Herdr](https://herdr.dev/) (`hc`), which provides the persistent terminals, agent launches and messaging that every seat relies on. agent-co-work is an independent project, not affiliated with or endorsed by Herdr, and does not bundle it: install Herdr from its own site under its own terms. The agent CLIs it drives (`claude`, `codex`, `agy`) are products of their respective owners. Licensed under [Apache-2.0](https://github.com/YitaoXU/agent-co-work/blob/main/LICENSE).

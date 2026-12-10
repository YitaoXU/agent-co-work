English | [中文](reference.zh.md) | [README](../README.md)

# Reference for agents

## What the coordinator runs

These are reference commands for the coordinator, run from your project root with normal permissions outside the sandbox. You only review and confirm the resulting plan.

```sh
# Fresh install: clone once; otherwise update the fixed release clone.
git clone https://github.com/YitaoXU/agent-co-work.git ~/.agent-co-work
git -C ~/.agent-co-work pull --ff-only
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6-astra:high:long
# After table and plan confirmation, repeat exactly the chosen --seat options:
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6-astra:high:long --apply
cowork/cw lint

# Existing install: plan first, then apply after confirmation.
cowork/cw upgrade
cowork/cw upgrade --apply

# Legacy bootstrap only when the installed cw has no upgrade command:
git -C ~/.agent-co-work pull --ff-only
python3 ~/.agent-co-work/bin/cw init --upgrade
# After confirmation:
python3 ~/.agent-co-work/bin/cw init --upgrade --apply
cowork/cw lint
```

`upgrade --kit <dir>` selects another release clone (default `~/.agent-co-work`); use the same option for plan and apply. `--seat` accepts exactly four fields after `=`. Configure optional `args` afterward with `cw seat set --args='...'`; never set `-a never` seat-wide.

## Installation details

The release clone at `~/.agent-co-work` is shared by all target projects. For a new project, the coordinator clones or updates the release at `~/.agent-co-work`, reads `cowork-init`, probes available CLIs and models, installs through `python3 ~/.agent-co-work/bin/cw`, checks the installed version with `cowork/cw lint`, and loads the installed `cowork` skill (skill tool if present, else reading `.agents/skills/cowork/SKILL.md`). Upgrades run through `cowork/cw upgrade`, which invokes the release clone's current CLI and assets, then loads the installed `cowork` skill the same way.

**Seats:** choose the CLI(s) you have installed from [Choosing seats](#choosing-seats) and [Seats](../README.md#seats), including single-CLI examples. Before a fresh install, pass `--seat <seat>=<agent>:<model>:<effort>:<life>` to `init` (repeatable) to override defaults, review the revised plan, then rerun that exact command with `--apply`. Run `cowork/cw seats` to inspect the installed table.

**Kit version:** the plan shows `kit: to <sha>` on a fresh install or `kit: from <old|unknown> to <sha>` for a changed upgrade. A fresh install or upgrade writes `cowork/kit-version` as one line containing the clone's full HEAD commit and origin URL (HTTPS credentials are removed). `cowork/cw lint` prints the installed version; compare it with the plan. It prints `Caps OK.` only with no warnings/errors, or `Validation OK; <n> over guideline.` for length or duplicate advisories. Git findings use `git advisory (trunk=...)` and do not count toward that total. An unchanged version prints no version-change line. Plain `init` preserves an older project's version, including a missing stamp; use `--upgrade` to record the installed release. `init` keeps these kit checks warn-only; `upgrade` refuses dirty or development clones.

**What `init` touches:** creates `cowork/cw`, `cowork/cwlib/`, `cowork/.gitignore`, `cowork/kit-version` (fresh install only), `cowork/seats.tsv`, `cowork/coordinator.addr`, `cowork/projects/_misc/<today>/coordinator.md`, `cowork/projects/_misc/INDEX.md`, `cowork/README.md`, and `cowork/lessons/README.md`; copies the six skills (`cowork`, `cowork-worker`, `cowork-init`, `cowork-seat`, `cowork-consolidate`, `cowork-away`) into `.claude/skills/` and `.agents/skills/`; on fresh installation appends missing `/cowork/`, `/output/`, `/.scratch/`, `/.tmp/`, and `/.worktrees/` entries to the root `.gitignore` (listed in the plan; anchored or unanchored lines count after trimming trailing whitespace), appends a marked always-loaded core block to `AGENTS.md`, and adds `@AGENTS.md` to `CLAUDE.md` if absent. After installation, plain init and `--upgrade` preserve the root `.gitignore` byte-for-byte and print a note if default entries are missing. Installations made before the anchored defaults may list unanchored `cowork/`, which also ignores `.agents/skills/cowork/` and `.claude/skills/cowork/`; replace it with `/cowork/` by hand to track the installed skills. Plain init preserves other existing content (including project text outside the marked instruction block), and rerunning an up-to-date installation prints `nothing to do`. `python3 ~/.agent-co-work/bin/cw init --upgrade` (then `--upgrade --apply`) refreshes only `cowork/cw`, `cowork/cwlib/`, `cowork/kit-version`, the kit-owned `cowork/.gitignore`, the copied skills, and the marked `AGENTS.md` block. The nested ignore file comes from `templates/cowork-gitignore` and contains exactly `/.watch.lock`, `/.watch-start-*`, and `/.coordinator.flock`; the upgrade plan lists it as `create` if absent, `replace` if an existing regular file differs byte-for-byte (including non-UTF-8 content), or `unchanged` if identical. A symlink at this destination is refused before writes; replace it with a regular file.

Fresh installation also lists and creates the project-folder index `docs/plans/README.md` and `docs/plans/brief-template.md` from the shipped templates. It first matches top-level entries named `docs`, ignoring case: with none, it uses `docs/plans/`; with exactly one non-symlink directory, it lists that directory once and uses its on-disk name, e.g. `Docs/plans/`, only if no child is named `plans` ignoring case. Any existing plans entry silently suppresses creation. Multiple matching docs entries, a file or symlink, or a directory-listing error print a note and skip scaffolding; ambiguous and linked directories are not entered. Plain init after installation and `--upgrade` never create or touch these files; when no plans entry is found or discovery is skipped, they print one note.

`cw project new <name>` creates the plans-folder README from the folder template only when there is a unique readable non-symlink `docs` directory with a unique readable non-symlink `plans` child, and no matching project entry, all checked case-insensitively. It preserves both on-disk directory names and works independently of `cowork-outputs:`; otherwise, including a directory-listing error, it still creates the project record, leaves plans untouched, and prints a note.

**Projects with a server:** if the project runs jobs on a server, the optional step in `cowork-init` asks for every placeholder in [templates/server.md](../templates/server.md), prepares the filled rules for user confirmation, and saves them to `docs/server.md` (or the project's declared documentation path). It never overwrites an existing server guide and adds a pointer in `AGENTS.md` outside the marked block. Hardware stays unverified until probed outside the sandbox.

### Runtime requirements

- **Host OS (macOS / Linux / POSIX)**: `bin/cw` unconditionally imports `fcntl` and serializes resource locks with `fcntl.flock`; native Windows Python is not supported.
- **Python 3.9+**: standard library only; `bin/cw` has no third-party dependencies.
- **Herdr (`hc`, tested with 0.1.22)**: required for live launches, approvals, status, reports, and handover; optional for offline record management and command previews.
- **Agent CLIs (`claude`, `codex`, `agy`)**: install only the CLI(s) assigned in your `cowork/seats.tsv` or per-task overrides. None is required individually - a Claude-only setup needs only `claude` on `PATH` (and a Codex-only setup needs only `codex`).
- **`git`**: required to clone and update the GitHub release, identify its version, and create isolated checkouts with `cw new --worktree`. Installed record commands work without it.

### Upgrade details

- `cowork/cw upgrade` checks the release clone, runs `git pull --ff-only` (retrying once on failure), and shows its upgrade plan and SHA. The update retains Git's configured upstream semantics.
- After user confirmation, the coordinator runs `cowork/cw upgrade --apply`, which applies the current clone **without another pull**, then runs the newly installed lint. Each plan or apply holds an exclusive lock on the clone's Git directory until the release CLI finishes reading its assets; concurrent calls print one waiting line and block, without creating a lock file. Keep the shared clone unchanged between review and apply; if another project changes it, review a new plan. Legacy clients and direct Git updates do not take this lock; run those separately.
- Compare the installed SHA against the confirmed plan. Upgrade refreshes the CLI, bundled templates, copied skills, version stamp, kit-owned `cowork/.gitignore`, and marked `AGENTS.md` block. It preserves seats, task records, the coordinator address, the root `.gitignore`, and project text outside that block.
- Missing kit files, a non-root/non-Git kit directory, a development checkout, any dirty or untracked kit file, an incomplete project installation, or two failed pulls stop the upgrade. After two failed pulls, the CLI suggests waiting and retrying if another project is upgrading from the same clone, or rerunning outside a sandbox if it blocks network access and writes under the release clone's `.git`. It then prints exact `init --upgrade` plan/apply commands for the existing clone; review that clone before using the fallback. If the old CLI lacks `upgrade`, the coordinator uses the legacy commands above once, then uses the short command thereafter.

For paths moved in November and December 2026, look up the original citation in the project's `cowork/projects/MOVED.tsv`.

### Using the Herdr app

Open Herdr and use `+` in the tab bar for a terminal in the project folder. Start your coordinator CLI there and paste the [coordinator prompt](../README.md#coordinator-prompt).

When launching seats, `cowork/cw start` passes the caller's `herdr.space=<id>` label to `hc run` without `herdr.tab`, requesting a new tab in the same space. Long seats use `--no-parent`; short seats use `--parent <caller t-id>`.

Fresh `init --apply`, delivered launches (including handover), and `handover --accept` also name the matching frontend tab through `herdr-app`. Matching uses the terminal ID and available space/tab labels; already named tabs stay unchanged. Newly launched background tabs get up to three lookups, 0.1 s apart. Each GUI command has a 5 s timeout; missing binaries and naming failures do not fail the main command. Empty caller names fall back to the hc title, then `<today>-coordinator` on init or the successor identity rendered as `<yyyymmdd>-<task>` on acceptance.

`agy` starts with run → wait → task send, without an opening turn or `/rename` keys. Caller conversation names synchronize through the local `UpdateConversation` endpoint on fresh init/acceptance when hc identifies agy, or once per owned-task lookup invocation (including `cw report`) when the record's terminal matches `HC_TERMINAL_ID`. This requires all three `ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`, and `ANTIGRAVITY_CONVERSATION_ID` variables. Only loopback host:port addresses are allowed (localhost, 127.0.0.1, ::1 or [::1], ports 1–65535); proxies and redirects are disabled, timeout is 2 s, and errors are nonfatal. Starting or handing over to a child never renames the caller's conversation. Codex retains its `/rename` key sequence.

## Choosing seats

The default three-agent table in `templates/seats.tsv` is only an example (see [Seats](../README.md#seats) for single- and multi-CLI presets). Any seat may use any supported adapter (`claude`, `codex`, `agy`) and any model/effort accepted by that CLI. An optional quoted sixth column `args` (`-` or absent means none) supplies extra adapter CLI options, split with shell-style quoting (inner quotes preserve spaces, no shell expansion) and appended verbatim to the adapter argv.

The coordinator first detects installed CLIs and models outside the sandbox (`command -v claude codex agy`, `agy models`, `codex debug models`, Claude aliases), then proposes a table using only those installed (including `worker-text` and `discussion`), warning about missing CLIs and offering single-CLI setups. Choose keep defaults / adjust seats; each adjustment offers its default / type your own `agent model effort [life]`. Claude coordinators use their question tool (up to four questions per call); others ask in chat. Confirm the final table before apply. Single-CLI setups work with Claude, Codex or agy.

Claude efforts are `low`, `medium`, `high`, `xhigh`, `max`; agy lists the same levels and embeds effort in model names (e.g. `gemini-4-neon-xhigh`), so keep the pair aligned. Codex efforts are model-dependent: use the local model listing. Do not select `ultra` (automatic sub-agent delegation); unlisted values remain unverified. These are discovery guidelines, not hard-coded CLI validation.

Existing projects keep legacy `coder-heavy` / `coder-light` rows and records; upgrade never migrates their seats. A missing template-default seat falls back to its bundled row, and `cw seat set` can append it when customizing an older project.

Machine defaults live in `${COWORK_CONFIG_DIR:-~/.config/agent-co-work}/seats.tsv`. Outside the sandbox, follow the seven installed-CLI presets in [cowork-init](../skills/cowork-init/SKILL.md#machine-seat-presets) and save the confirmed table with five columns. A fresh init copies readable defaults, falling back to the kit template. Configure project-only overrides with `init --seat`. Re-probe and confirm before updating the machine preset for a changed CLI installation. Applying init or upgrade registers the resolved project root once in the adjacent `projects` file unless unwritable or `COWORK_NO_REGISTER=1`. Upgrade reports differences from the defaults. Ordinary project commands resolve seats locally.

- **Update named seats.** Run `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]`. The names must be distinct and nonempty. The entire list is validated before the write. Omitting life keeps each seat's own lifetime.
- **Switch a model.** Preview `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...']`. Only explicit rows with the old model match. Add `--apply` to write. Both commands preserve comments and keep omitted args on the same adapter. Switching adapters prints and drops the old args. Supply replacement args or clear with `--args=-`. An applied change adds one State entry to the caller's record. The listing identifies running or blocked tasks, steps and seats that keep the old configuration until relaunch. Task agent overrides are excluded.
- **Switch across projects.** Run the swap with `--all` outside the sandbox. Review the machine and registered project tables, local options, affected records and `*` coordinators. With `--apply` it updates the current project and machine defaults (five columns). Each other live default coordinator receives the exact local apply command. The command is printed for offline projects and missing roots are marked `missing (skipped)`.
- **Name an agent for one task**: pass `--agent <agent>:<model>:<effort>[:<life>]` to `cowork/cw new`, or run `cowork/cw set <taskfile> agent=<agent>:<model>:<effort>[:<life>]` (`agent=-` restores the seat default). Omitted `life` inherits the seat. Same-adapter overrides retain the seat's `args`; switching adapters omits the seat's `args`, while task `args:` still apply. The seat keeps its role and naming rules.
- **Extra arguments for one task**: `cw new ... --args='-a never'` or `cw set <taskfile> 'args=-a never'` appends task options after seat options for every adapter. `args=-` clears only the task options; legacy headers without `args:` mean none. Values use shell-style quoting without shell expansion; `args: --label "run # 1" # comment` preserves the quoted hash. Keep unattended-run options on the task that needs them.

Choose the seat for each task individually by its dominant work. After a long run passes its early acceptance gate, routine monitoring and data return can move to a worker-light step (not an `agent:` override), which takes over the monitoring schedule. A worker-text can use light shell commands for format conversion or figure rendering. Worker-light Briefs name all files to touch. Worker-text Briefs name sources, deliverable and audience. Include an example when the format needs one. New project Plan tables carry a Seat column, with `-` for grouped rows. Explain a seat choice in Summary only for an exception.

At the first Plan, record the advisor mode in the project header and Decisions. Missing `advisor:` means `ask`. Offer “advisor review first” with each approval in `ask`, run a review before every approval in `always`, and review only on request in `off`. In `auto`, apply the criteria in the core task loop and include `advisor: skipped (<reason>)` when skipping. [Core task loop](../skills/cowork/SKILL.md#task-loop)

## Discussion seats

When the user asks for a discussion (optionally naming an agent), the coordinator prepares a standalone step with a Goal and context files, starts the seat, and gives the user the tab name. The seat greets the user and waits; the user discusses directly in that tab. It edits project files only when the user explicitly asks, never stages or commits, and reports conclusions/open questions when the user ends the discussion. The coordinator reads the summary, records decisions, and closes the record.

Keep chat formulas to short single-level expressions. Write multi-line, fractional, matrix or multi-character-subscript derivations once in a `.md` file; chat gives only a 2-3 line plain-text conclusion and a `file://` link, without duplicating equations or compiling LaTeX per turn for display. Discussion seats may write derivations/notes in their assigned outputs directory; other project edits still require an explicit request.

## Research seat

An optional long-lived seat for research projects (`seat: research`, no parent): the user asks the coordinator to "start research mode", which creates and starts it and gives the tab name, then stays in the background. The user talks science with the research seat; it owns `ideas` and the plan docs, reads evidence directly and never launches work. Ordinary projects keep one coordinator and need none. Under single entry the user talks only to the research seat (ideas, results, progress, Plan/Brief approvals, away requests), which relays the user's own words verbatim with `cw report` and the coordinator records them; with a live research seat the coordinator sends every user decision (failures and stop gates, budget, deletions, publication, push) to it with `hc send`, and it relays the question faithfully in the user's language (checked against evidence, with its recommendation) and the answer back verbatim; the coordinator writes to the user directly only when no research seat is live. It notifies the coordinator with plain `cw report` at three events only: a new plan `## Decisions` line, `Status: ready-for-brief`, a final readout. Plan-doc Decisions hold science and design only; authorizations (publish, spend, Plan/Brief approvals) are recorded in the project README Decisions by the coordinator, which links each plan's Decisions once. With a research seat the coordinator does no science: it checks evidence completeness and sends `evidence ready: <path>` with `hc send`; workers report numbers only; the research seat reads the evidence in full, picks the outcome row and writes the readout. The default model is opus (`claude claude-opus-5-5 high long`); in research mode the coordinator seat takes a lighter profile (the coordinator asks the user to choose Neon `agy gemini-4-neon-xhigh xhigh`, offered only when agy is installed, or Sonnet `claude claude-sonnet-5-5 high`) from its next handover, and ending research mode restores the previous row. It never saves tokens on evidence a judgment depends on (save on chat and re-reads): bulk visual or log evidence (many images, long logs) goes to a subagent that returns one table while the research seat reads single deciding items itself, conventions (names, layout, counts) are settled with the user in one pass before `ready-for-brief` (later changes become a new Decision stating rework cost), and when a set of user decisions closes it proposes the next action in the same message. Two handovers: on a coordinator handover the new coordinator tells the live research seat its name (which re-sends its undelivered reports) and routes decisions through it; during continuous exchange the research seat's context may grow to ~60%, and it hands over at ~60%, on user request, or once past ~40% at a natural break (new Decisions batch, `ready-for-brief`, final readout, day end) when the next exchange may be over an hour away (avoiding a cold start after the 1-hour cache expires): it writes a `## Handover` block (<=10 lines), reports `research handover needed`, and the coordinator starts a successor research step that reports `research handover accepted`, after which the old record is closed (`cw handover` covers coordinator rows only). `cw upgrade` and other coordinator-only commands stay with the coordinator; the research seat hands it release notices. Away mode is independent: the user may ask the research seat to start it, which relays the request and the user's quoted go to the coordinator (skills `cowork-research`, `cowork-away`); the away window ends only when the user explicitly says they are back or ends away (directly or quoted via the research seat), and answers given during the window are treated as pre-answers (logged `decided`, queue continues, no return summary).

## Resources and locks

- **Advisory estimate**: `cowork/cw lock expect <resource> <time>` notifies the live successor, or only the coordinator when there is no successor or it is not live, and writes no `State` line.
- **Release and stale recovery**: the holder calls `cowork/cw lock release <resource> [--evidence <path>] [--note <text>]`, freeing the lock before sending notifications, preserving the queue head, and adding one `State` line. A release with `--evidence` is the phase report; send no extra `cw report` for it. `cowork/cw status` flags closed, missing, or exited holders with `! stale holder` (never auto-released); only the default (`*`) coordinator may recover one with `--force --holder <yyyymmdd/task>`. The expected holder is validated and compared under the lock; missing, malformed, or mismatched holders exit 1 without changing the lock.
- **Multi-GPU hosts**: one lock per card (`gpu0`, `gpu1`, ...) when jobs use single cards; one lock per pool (`gpus-a`) when a job takes the whole pool. A job needing several cards takes their locks in fixed order. `cowork/cw lock next <resource> <task>` names the queue head that may take a lock next.
- **Storage**: extensionless TSV files at `cowork/locks/<resource>` storing `yyyymmdd/<task>` identities, serialized with `fcntl.flock` on `cowork/locks/.flock` and shared across worktrees through `COWORK_ROOT`.

Lock commands return 1 for a pre-mutation error and 3 for a mutation followed by a notification or receipt-write failure (including `expect`). After 3 or an ambiguous error, inspect `cw status` and the holder/since fields before retrying. `--holder` protects a different task's acquisition, but cannot distinguish a later acquisition by the same task. See the [resource rules](../skills/cowork/SKILL.md#resources) and the [seat lock rules](../skills/cowork-worker/SKILL.md#locks-and-jobs).

## Records, Wrap-up, and lessons

The [record rules](../skills/cowork-worker/SKILL.md#outputs) specify ownership and immutable evidence; [cowork-consolidate](../skills/cowork-consolidate/SKILL.md) covers rolling State, Decisions/Plan, lessons, overview/handover, archives, outputs/scratch, and memory. User-facing messages that need a decision end with one `**▶ Decision needed**` block (in the chat language), putting key names, paths and numbers in inline code. In user-facing messages (not `cw report`), open task/step completions, Wrap-up summaries, failed gates, and escalated blockers/risks with at most one 2-3 line fenced `` ```diff `` block (`+` green: done/recommended, `-` red: problem/risk), skipping `diff` on routine replies, Q&A, or plain drafts; do not rely on bold, and never use ANSI, HTML or LaTeX colour.

Short Briefs stay in the task record. A Brief over about 20 lines, spanning several tasks, or kept as project documentation goes in `docs/plans/<project>/` (`_misc` for project-less work), and the record cites it; the root README indexes these folders and keeps the Brief template alongside it. Plans use `NNN-<slug>.md`, Briefs use `NNN-<slug>-brief.md`, and each three-digit number is never reused. Project or line-of-work folders each have their own README index and may contain subfolders; numbering is per folder unless the parent README declares it shared. The coordinator keeps each plan's README State cell to one short sentence at named phase transitions and Wrap-up/close; execution detail stays in task State and `output/<project>/<yyyymmdd>/<task>/log.md`. A plan doc starts with `Status:` and a `Summary` (see Project docs layout).

- Reports and lock notifications use the sender's resolved project row, falling back to `*`. `cw report "<conclusion>; <path>"` sends a task-prefixed message to the coordinator. `--to <task>` resolves the sender's day first, otherwise the newest matching record, sends to its live terminal, and copies the coordinator unless the sender is the current coordinator; an absent target falls back to coordinator only (no recipient exits 1); `--to` does not carry FYIs. Each direct destination gets a delivery receipt. `cw report --fyi "<conclusion>; <path>"` sends nothing and records a `REPORT (fyi)` receipt (refused with `--to`); the task's next delivered plain report carries pending FYIs as `(+N FYI: c1 | c2 | c3 ...; rest in Receipts)`, and so does the watcher's idle note (below). Anything another seat, the coordinator or you must act on is a plain report: a submitted job someone waits for, a sync, a decision, a phase or gate done (including the `cw lock release` notice itself), going idle or waiting. `--fyi` is only for progress nobody acts on. FYI receipts never count as undelivered or unread; `cw status` lists tasks with pending FYIs under `FYI pending` (count and latest conclusion).
- Report sends allow up to three attempts of about 180 seconds each, within one shared 10-minute budget for the whole command (including both destinations with `--to`). Before a retry, the target screen is read; a visible payload counts as delivered without resending. Progress goes to stderr; stdout is one final delivery-outcome line (exit 0 on delivery, 1 on failure); only the final outcome creates a receipt. Task delivery, keys, launches, and other notifications retain their existing behavior.
- Undelivered reports stay in `State`; delivered/read reports and delivered handover acceptance go to `Receipts`, created after State and excluded from length counts. `cw status` and `cw ack` read both sections, including legacy State receipts. The coordinator reads the evidence and runs `cw ack <taskfile>` to acknowledge undelivered or delivered-but-unread reports; it prints each acknowledgement or `nothing pending`. Append-only sequence numbers preserve order across sections, so a later failure reopens the flag. Closed records show only live-terminal or undelivered-report flags; unread reports and removed-terminal errors are silent in status (unread still blocks closing). Status flags header `blocked` or a State line beginning `BLOCKED:` after `- ` and an optional date/time prefix, cleared by a later `UNBLOCKED:`; quoted mentions do not count.
- `cw index` regenerates the overview with a 60-line guideline with active tasks/seats grouped by project/line and those closed in the last 7 days. Steps are folded into counts on their parent task lines (same-day parent first, otherwise newest); standalone steps remain in their project folder. Overflow writes the overview and warns; consolidate when over.
- `cw lessons [yyyymmdd]` refreshes daily From tasks from Wrap-up/legacy Debrief lessons and preserves Takeaways.
- `cw lint` prints the installed kit version, validates headers/project status, and checks nonempty section lines: Goal <=3, State <=10, Handover <=20, project Decisions <=20. Soft file guidelines are lessons README <=40 and overview <=60; archived project histories are excluded from Decisions checks. Lengths and exact duplicate lines longer than 40 characters print `over guideline: ...; consider cowork-consolidate` and exit 0. Closed task records are excluded from length and duplicate advisories. Keep records concise and consolidate when over. Invalid project/task headers, names, seat schemas and path/symlink escapes still exit 1.

`cw status` and `cw lint` inspect local Git worktrees and branches without changing Git. They flag prunable entries, worktrees outside the root or outside `.worktrees/`, merged worktrees left behind, closed/missing task worktrees, merged branches without a worktree, and unmerged branches older than seven days. Active task worktrees and reserved branches are excluded from merged-item findings. Git advisories name the root checkout's current branch as trunk, group labels per item, and exit 0; stale unmerged branches are never called removable. Status prints only a summary when findings exist; lint adds `uncommitted=` counts using `--untracked-files=normal` (an untracked directory is one entry), under a separate `git advisory (trunk=...)` prefix. Missing Git or a non-Git root is silent. These checks do not authorize cleanup: ignored files, running processes and evidence references still need review. `cw new --worktree` records the worktree in the task header. Closing a task with `cw set ... status=closed` warns if its recorded worktree or branch remains, while applying the change. Weekly consolidation raises Git advisories with you.

`cw start` enforces approval: a task needs user approval and status approved/running/blocked (running or blocked tasks may relaunch); a worker step with a parent needs that parent to be such a task; advisor steps may run before approval to prepare the Plan and Brief; standalone steps and seats are not gated. New outputs default to `output/<project>/<yyyymmdd>/<task>/`; a project may declare one `cowork-outputs: <template>` line outside the marked block in `AGENTS.md` (`{project}`, `{yyyymmdd}`, `{task}`), and `cw start` prints the resolved default. `AGENTS.md` may declare where things go without moving existing files; declared layouts take precedence, and a Brief-named path always wins.

`cw new` refuses a non-coordinator `COWORK_SEAT` (an unset seat is allowed). Task templates include `args: -`; legacy `size:` headers and `## Debrief` lesson sections remain readable. Use `cw set` to update frontmatter.

Closing with `cw set <taskfile> status=closed` ends a live worker terminal using `hc kill` then `hc rm`, retaining a timestamped outcome in State. An already removed terminal (`not_found`) needs no action or receipt and the record closes. It refuses before changing the header while the terminal is working or reports remain undelivered/unread; acknowledge reports first. `--keep-terminal` skips terminal handling; `wrap-up` never touches terminals. Coordinator terminals stay open and print a consent reminder unless `--user-approved` records the user's consent and ends them. `cw status` flags `! closed, live terminal`. Seat lifetimes remain as configured.

`cw index` also generates `cowork/projects/<project>/INDEX.md`: Active lists non-closed records; By date lists every task, seat and step (including parent), seat, status and terminal in reverse date order, linked as `<yyyymmdd>/<task>.md`. Hand-written project READMEs are preserved and link to the index, as does the overview. Project creation and fresh init (`_misc`) seed indexes. Generated INDEX files are excluded from lint header, length and duplicate checks.

## Records layout and Git workflow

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


### Git workflow

`cw start` enforces the task/parent approval gate; `cw new --worktree` creates `.worktrees/<task>` and a task branch, with records kept in the main checkout through `COWORK_ROOT`; see the skill's [review and Git rules](../skills/cowork/SKILL.md#escalation-and-review) and [seat Git rules](../skills/cowork-worker/SKILL.md#git-and-code).

Keep one trunk and use other branches only for short-lived steps. The coordinator checks Git status before dispatch and commits each accepted step with explicit paths, verifies the staged path list, and defaults to a `<task>: ` message prefix unless the project AGENTS.md says otherwise. Publishing follows only the remote/branch or publishing tool authorized in the project Decisions or AGENTS.md; other paths, force pushes and history rewrites need your approval. In local checkouts, seats work in the project root or their assigned `.worktrees/<task>`, never agent-app worktrees or ad-hoc checkouts; projects may document remote review-tree locations. Prefer `git archive` exports for review or publication copies. Merge and remove a task worktree and its branch in the same step, before closing the task. Wrap-up records removal or why each branch/worktree remains; Handover names uncommitted paths and their owner tasks.

## Project docs layout and restructuring

**Summary.** Docs answer ten roles; four are core (plans, results, implementation, archive), the rest are added on demand. A project declares its role -> path map in `docs/README.md` ([template](../templates/docs-readme.md)) and moves nothing to adopt it. Every doc starts with a ~5-line Summary. This is optional once a project has three or more documentation folders; the examples use `docs/`, so keep the project's declared layout and on-disk casing.

### Roles and paths

| Tier | Role | Default path | Rule |
|---|---|---|---|
| core | plans / tasks | `docs/plans/<project>/[<line>/]` | Plan header and optional `Decisions` block below. |
| core | results / readouts | `docs/results/<line>/` | Readouts and registries below; executed evidence stays in `output/<project>/<yyyymmdd>/<task>/`. |
| core | implementation | `docs/implementation/` | How it is built and run; standing guides in `docs/instructions/`; module specs may stay next to code. |
| core | archive | `docs/archive/` | Superseded prose (an existing `history/` or per-folder `archive/` also counts). |
| on demand | background | `docs/background/<topic>/` | Literature and problem setting; PDFs stay local. |
| on demand | ideas | `docs/ideas/<line>/` | Owner: research seat (pilot), else coordinator; user-authored notes stay the user's. |
| on demand | products | `docs/manuscripts/`, `docs/talks/` | What leaves the project; never named `outputs` (clashes with `output/`). |
| on demand | personal notes | `docs/notes/<person>/` | Daily notes and drafts, may be local-only; they may link out, framework docs never link in. |
| not folders | decisions | `cowork/projects/<name>/README.md`; durable in `docs/STATUS.md` | One writer: the coordinator. |
| not folders | entry | `docs/README.md` (+ optional `STATUS.md`, `AGENTS.md`) | Holds the role -> path map. |

Small projects start from plans and results; research projects promote ideas to core. A role may list several paths or be marked local-only (untracked) in the map; tracked docs do not link into local-only paths. `cw init` creates only `docs/plans/`; create other folders on first use.

### Folder rules and page types

1. Second level by line or topic; each folder has a `README.md` index (one line per file, no live counters); split above about 15 files (advisory).
2. A file lives in the role of its main purpose; link to it from other roles instead of copying.
3. **Summary first**: every doc starts with a `Summary` of about 5 lines (what it is, conclusion or state, where the details are); readers open sections only on demand. Docs over about 100 lines add a short TOC.
4. **Readout** (`docs/results/<line>/<yyyymmdd>-<slug>.md`): self-contained, readable without `output/`. It is the distilled public form of a fuller analysis synthesis, not a replacement. Headings: `Summary`, `Question`, `Setup` (commit, config, data), `Result` (table), `Conclusion`, `Evidence` (paths in backticks). Content may use the project's language; headings stay English.
5. **Registry / ledger** (findings, tested options, inventories): `Summary` (scope, current headline) plus a table `ID | Status | one-line entry | Evidence`. IDs are never reused; a status change gets a dated note.
6. **Plan doc** (`NNN-<slug>.md`): header `Status: draft | ready-for-brief | briefed | done | superseded`, then `Summary`, question, arms, outcome -> implication. Projects with a long-lived research seat may add a `## Decisions` block (science and design only): the research seat writes dated lines with evidence, and the coordinator adds one link line per plan to the project Decisions instead of copying them; authorizations stay in project Decisions.

### Adopt without migration

An existing project does not move files to match the defaults: it lists its own paths in `docs/README.md`. Example (a research project; moves come from its own restructure task):

| Role | Path |
|---|---|
| plans | `Docs/plans/` |
| results | `Docs/results/` (registries; index in Chinese, a project choice) |
| implementation | `Docs/instructions/`; `Docs/deployment-notes/<line>/` (scripted moves) |
| archive | `Docs/arc/` with `PATHMAP.tsv`; `handoff/`, `history/`, the personal-notes git bundle |
| background | `Docs/background/` (tracked), `Docs/papers/` (local-only) |
| ideas | `Docs/ideas/` (tracked) |
| products | `Docs/deliverables/` (local-only; avoids the `output/` clash) |
| personal notes | `Docs/private/` (local-only daily notes); `personal-notes/` (about 275-280 files, 26 MB, own git) dissolved |
| decisions | project Decisions plus `Docs/decisions/` (README, `labels.md`, `discussions/`) |
| agent analyses | `Docs/notes/` sorted by content: discussions -> `decisions/discussions/`; code-review -> implementation; chat-exports -> archive; prior reports -> `background/prior-findings/` |

A fresh project uses the defaults above.

### Entry points and ownership

Keep a short "Read before doing" routing table in root `AGENTS.md`, outside the kit's marked block. Route all agents to the actual owning guides instead of duplicating their contents. For example, using only files that exist in the project:

| Before doing | Read |
|---|---|
| Change implementation or tests | The owning module's spec and any nested `AGENTS.md` |
| Write or restructure documentation | `docs/AGENTS.md` and `docs/README.md` |
| Use a shared environment | The relevant guide in `docs/instructions/` |
| Resume a project | `docs/STATUS.md` for durable state; `cowork/projects/<name>/README.md` for live work |

Limit `CLAUDE.md` to `@AGENTS.md` plus Claude-only notes; shared instructions and routing belong in `AGENTS.md`. A nested `CLAUDE.md` may import its adjacent `AGENTS.md` if needed; do not duplicate the shared rules.

- `docs/README.md`: a thin folder/scope index, without live counters that can drift.
- `docs/AGENTS.md`: documentation-only writing, ownership and layout rules, routed from the root.
- `docs/STATUS.md`: optional short milestone state and durable decisions (about 30–40 lines; roll older snapshots into history). The project record under `cowork/` owns the live Plan, seats, locks and working Decisions; do not duplicate task State or execution logs in tracked docs.
- `docs/instructions/`: group several standing guides, e.g. when there are three or more; a single guide can stay directly under `docs/`.

The coordinator integrates shared living indexes from worker deltas at milestones or Wrap-up; standing rule changes require user approval. Use `docs/archive/` for superseded prose, or retain an existing `history/` or per-folder `archive/`. A central archive suits cross-cutting rollups; nearby archives keep topic context. Operational project decisions still roll into `cowork/projects/<name>/history.md`.

### Tracked and local-only docs

- Track living guides and durable conclusions, not private materials or generated artifacts. Use whole-directory ignores for wholly local subtrees (including nested repositories), or leaf/extension ignores for mixed tracked and ignored trees; keep those choices project-specific.
- Tracked docs must not live-link into gitignored `cowork/` or `output/`: distill the conclusions into tracked docs and cite local-only paths in backticks. Match intended ignore rules and any transfer exclusions; do not assume an ignored file is available in another clone.
- Keep editor session state (e.g. `.obsidian/workspace.json`) untracked to avoid stale tab paths and per-user churn; share only deliberate, stable settings. Ignore rules are not retroactive for already tracked files.

### Restructure an existing layout in two phases

Treat a restructure as its own approved task, not incidental cleanup.

**Phase A — read-only proposal and approval gate**

1. Inventory the union of `git ls-files -z` and on-disk untracked/ignored files in scope, including local binaries. Classify living docs, frozen prose and immutable executed evidence; evidence paths must stay in place.
2. Check Unicode normalization, case-insensitive destination collisions (including retained paths), and intended ignore status with `git check-ignore --no-index --stdin -z` for destinations. Deliver a two-column `mapping.tsv` (old path, new path) and draft entry docs.
3. Stop with `BLOCKED:` for user approval of the mapping and completion of conflicting tasks. Do not move files during the proposal.

**Phase B — execution and verification**

1. Re-snapshot the inventory before changing it. Resolve any new files or scope drift against the approved mapping. Run `lsof` to check open files and editor locks; defer affected files until closed and re-hash before moving them.
2. Capture a pre-move SHA-256 manifest and link-check baseline. Move on the same volume with `mv`, not `git mv`, so workers do not stage changes; the coordinator later stages explicit old and new paths for Git rename detection.
3. Rewrite relative Markdown, wiki, HTML and script references only in living docs: resolve old-source to mapped target to new-source, preserving directory targets and anchors. Keep frozen originals and archives byte-identical, and executed evidence at its original path. In an Obsidian vault, `mv` does not update links: keep basenames unchanged and unique, and rewrite only path-qualified wikilinks.
4. Verify post-move SHA-256 parity for all unchanged and frozen files, including ignored files. Use a case-strict, read-only link checker: living docs must have zero broken links; frozen originals and executed outputs remain byte-identical, with every broken old link indexed. Check destination ignore status as well.
5. Commit the durable `<yyyymmdd>-layout-map.tsv` (old -> new paths; a project may keep it as `PATHMAP.tsv`) and `<yyyymmdd>-frozen-links.tsv` ledgers in the project's prose archive. Keep temporary hashes, diffs and check scripts under the task's `output/` path. Note stale editor session paths and reopen moved docs from their new locations.

## Coordinator handover

`coordinator.addr` is an address table. `*` receives `_misc`, project-less and unassigned-project reports, and owns repo-wide upgrades, `seats.tsv`, the AGENTS.md block, distilled lessons, `cw index` and forced stale-lock recovery. A project row overrides the fallback; `cw project new` copies `*` into its row. One terminal may hold several rows. `cw index` lists them all; `cw status` flags rows without a live, non-closed coordinator seat.

- Inspect the read-only `cowork/cw handover pack` at any time. It uses the caller's held rows or the sole non-closed coordinator seat holding rows. Use `--from <record-path-or-yyyymmdd/task>` to select among the candidates. The pack prints the rows, outgoing State and Handover, status board, live terminals, locks, each held project's Direction (followed by a `Must read:` line listing the local docs that Direction cites, missing ones marked `(missing)`) and last five Decisions, and Git status. Handover omits the inherited record pointer, launch prompt and generated reason from the display. Free-form reasons appear verbatim. Git lists all tracked changes first, including both names of a rename. Untracked entries in each top-level folder share a count, or show the full path for a single entry. Up to ten root files appear individually, followed by the number of additional root files. A live predecessor contributes up to 40 screen lines for `pack` or `adopt` and ten for `--accept`.
- The outgoing summary can be a work entry in the rolling State or a Handover entry. Cover results and evidence, decisions, live seats, owned uncommitted paths and next steps. Keep Handover within 20 lines and cite any longer summary. Run `cw handover context` for the same seat, `cw handover tokens` to switch between coordinator seats or `cw handover project <name>` to split off one held project. The launch prompt is printed and saved in the successor record.
- A launched successor runs `cw handover --accept`. This transfers the selected rows, updates its terminal and status, notifies the predecessor and records delivery. `--accept --no-notify` skips notification, records a skipped acceptance and exits successfully. Both forms print the pack with the new ownership and outgoing summary. Open other records if the pack lacks context, restate the summary to the user and continue coordination.
- For a cold takeover, paste the [cold-takeover prompt](../templates/adopt-prompt.txt) into a fresh Herdr tab. `cw handover adopt [--from <record>] [--project <name>] [--seat coordinator|coordinator-alt]` creates the successor record, moves the selected rows under the address-table lock, records a skipped acceptance and prints the pack. It inherits the outgoing seat by default. If the old terminal is live and working, ask the user to stop it first. Closing it later requires the user's consent.
- The successor record goes in the sole held named project, or in `_misc` when there are zero or multiple named projects. A single-project transfer uses that project's folder. A coordinator record can close once it holds no rows.

## Without Herdr

- Without `HC_TERMINAL_ID`, `cw init --apply` sets `cowork/coordinator.addr` to `* - -`; record commands (`project new`, `new`, `set`, `seat set`, `index`, `lessons`, `lint`, and lock state changes) work offline.
- `cowork/cw start <taskfile>` (or `--print` anytime) prints the exact `hc` launch commands without launching or editing records; `cowork/cw check <taskfile>` prints the `hc get` command plus the last 3 `State` lines.
- `cowork/cw status` lists active assigned terminals plus any task with unresolved report receipts, reporting `Herdr unavailable` while still flagging `BLOCKED:` in their `State`, plus closed or missing stale lock holders.
- `cowork/cw status` opens with `Needs you` (task drafts and Wrap-ups awaiting you, BLOCKED records), `Needs coordinator` (unread or undelivered reports, closed records with live terminals, stale lock holders) and `Running` (latest non-receipt State line, `-` when none), then the detailed lines under `Details:`. Running tasks have no fixed limit: keep about three items in `Needs you` at once, queue further Briefs and Wrap-ups, and start new work only when resources and your context allow. Above three `Needs you` items, print `! N items wait for the user; queue further Briefs/Wrap-ups` below its rows. A running long-life seat whose record folder is two or more days old is flagged `running >1d; hand over at next natural break`. Disposable fixtures go in `.tmp/<task>/`.
- `cowork/cw report` appends `REPORT (undelivered): ...` to `State`, prints a `Relay to coordinator:` line for manual relay, and exits 1. Handover launches and ownership transfers require `HC_TERMINAL_ID`. The read-only pack also works offline.

## Runtime prompt notifications

A successful live seat launch starts one watcher in the caller’s Herdr space. It observes assigned terminals from this root, including seats in other spaces. After a prompt persists for 2.5 seconds it notifies the current project coordinator. An exit or error waits 1.5 seconds for the record and report receipts to settle. When a running task's seat turns idle after a turn, the watcher sends once per idle episode: pending FYIs as `[cw watch] <tid> (<task>) idle (+N FYI: ...)`, recorded as `REPORT (carried) ... [fyi<=N]` so no later report repeats them; otherwise, if the turn sent no plain report, `[cw watch] <tid> (<task>) idle without a report; hc read <tid> and check its State.` Unread reports, an active `cw monitor` on the task (its FYIs wait for the next plain report), startup windows and the parent rule suppress it. When the screen shows a usage-limit notice with a reset time (for example `hit your 5-hour limit · resets 7pm`), it sends the seat itself a `continue` nudge about 2 minutes after the reset instead, once per reset, because the coordinator usually shares that quota; unrecognized notices get the usual alert. On its timer it also alerts the lock's project coordinator once per episode when a lock holder's terminal has been idle for 10 minutes (not while the holder task has an active `cw monitor`) or a free lock has kept `next` set for 10 minutes. Coordinator, discussion and research seats are excluded. Herdr supplies the note for a short seat with the same coordinator parent. Startup trust and update prompts belong to the launcher. At runtime the watcher can select the session option on agy’s exact plain `cowork/cw` permission menu. Its terminal logs actions.

Use `cw watch start --notify-only` for manual decisions. Stop an existing watcher before changing modes or restarting after an upgrade. Set `COWORK_NO_WATCH=1` to skip automatic startup. Offline and printed launches also skip it. `cw status` shows a recorded watcher from its root-local lock.

## Scheduled job checks

Use `cw monitor add <taskfile> --every 2h` for a detached long job; re-run with `--every 10m` near its end. Add `--until 2026-12-05T18:00:00+08:00` for an exclusive hard stop, or `--target t8` to override the task's current terminal. Durations accept positive integer seconds, minutes, hours or days (`s/m/h/d`, at most 3650d). Re-running add replaces the schedule and resets omitted options; the first check is one interval later. Use `cw monitor ls` to inspect and `cw monitor rm <taskfile>` to remove it. Removal is required before closing, even for expired schedules and `--keep-terminal`. Close holds a per-task flock through its final monitor check, terminal kill/rm and header write; add/rm uses the same lock. If add wins, close refuses before terminal removal. If close wins, add/rm waits up to two seconds and then reports `close in progress`. Other tasks remain free to proceed, and the final write preserves concurrent report receipts. The lock is released automatically on process exit; its empty `.lock` file stays in `.monitors/` and is not an installed schedule.

Schedules live in `cowork/.monitors/<yyyymmdd>-<task>.json`. Add records the path in State and starts `cw watch` if needed; if startup fails the schedule remains installed and the command reports recovery instructions. If a running watcher predates timer support, add and status explicitly tell you to run `cowork/cw watch stop` then `cowork/cw watch start`; there is no automatic restart. Checks use wall-clock deadlines and coalesce sleep/downtime gaps to one check. The target follows the current terminal header unless overridden. Idle/done targets get a scheduled-check message; working/blocked targets are skipped. Finished/missing targets alert the current coordinator once until recovery or replacement. Every claimed check appends its result to `monitor.log` in the task's default outputs. Delivery failures wait for the next interval; there is no catch-up burst. An already dispatched send cannot be recalled. `cw status` lists monitors and flags `! watcher stopped`; handover packs list them so explicit overrides can be reviewed. The watcher schedules messages; the receiving seat reads the job log.

## Troubleshooting

- **Cross-project `COWORK_ROOT`**: invoking another project's `cowork/cw` with this variable set stops before reading or changing its records. Pass `--root` or unset `COWORK_ROOT`; registered worktrees of the configured project are accepted.

- **Wrong terminal identity after resuming Claude Code**: a resumed session may run tools with another session's `HC_TERMINAL_ID`. Check `echo $HC_TERMINAL_ID` against `cowork/coordinator.addr`; if you are the recorded coordinator, pin the correct value, for example `HC_TERMINAL_ID=t22 cowork/cw start <taskfile>`. Callers without `COWORK_TASK` are checked before `start`, `lock next`, coordinator `lock take` / `release --force`, `handover context|tokens`, and `seat set`. Seat callers, `handover --accept`, `report`, and operation without Herdr are unaffected.
- **Trust and permission prompts**: `cw start` and `cw handover` invoke `cw approve` only for (a) a folder-trust prompt matching the exact project root (or the task’s assigned worktree during `cw start`), or (b) an `agy` permission prompt for a plain `cowork/cw ...` command (choosing "always allow in this conversation"). Standalone `cw approve` stays root-only; sibling folders are not allowed. Any other or repeated unmatched prompt exits 2 with the screen tail without pressing keys; inspect with `hc read <t> --lines 0` and answer manually, or run `cowork/cw approve <t>` on a recognized prompt. One startup exception: while `cw start` or `cw handover` launches a Codex seat, Codex's exact `Update available` menu (`Update now` / `Skip` / `Skip until next version`) gets `Skip` once and a `startup: skipped codex update prompt` State line; any other update screen stops the same way.
- **Permission prompts for commands in the Brief**: when a Herdr-started seat stops on a permission prompt for a command inside its approved Brief (including writes to a user-named folder outside the project), the user has pre-approved (2026-12-02) the session-scoped option (e.g. "Yes, and always allow in this conversation"); the coordinator may press it after reading the screen. Git writes, destructive or deletion commands, pushes/external publication and commands outside the Brief still go to the user; folder-trust and `cowork/cw` prompts are unchanged.
- **Codex start exits with an account error**: if Codex (or another agent) exits early while its task is known to be undelivered (for example, an account or routing error on startup), `cw start` reads and prints the screen tail, removes that failed terminal record, and relaunches once with the same name under the original 120 s startup deadline. A second early exit (or cleanup failure) prints the screen tail and stops without updating the task header; inspect the printed tail (and `hc read <name> --lines 0` if the second terminal remains), check Codex login/account status, and rerun `cowork/cw start <taskfile>`. Delivered or ambiguous task deliveries are never relaunched, and `cw handover` does not auto-relaunch.
- **Nested projects asking about external `CLAUDE.md` imports**: `cw init` adds `@AGENTS.md` to `CLAUDE.md`. In a nested project where Claude Code asks whether to allow external `CLAUDE.md` imports, `cw approve` intentionally refuses to press keys (exits 2 with the screen tail) because it is not a recognized root folder-trust prompt; confirm or decline the dialog manually in Herdr.
- **agy status lag**: Herdr can report `agy` as `done` before generation finishes. Wait for the seat's `cw report` message rather than terminal status alone, and check progress with `cowork/cw check <taskfile>`.

## Command reference

All `cw` commands (global flag: `--root <dir>`):

| Command | Purpose |
|---|---|
| `python3 ~/.agent-co-work/bin/cw init [--seat seat=agent:model:effort:life] [--upgrade] [--apply]` | Install or upgrade from the fixed GitHub release clone; plan the version and write `cowork/kit-version` on fresh install or upgrade |
| `cw upgrade [--kit <dir>] [--apply]` | Lock the shared release clone, pull with `--ff-only` and show the plan/SHA; apply without pulling, then run the new lint |
| `cw seats` | Print `cowork/seats.tsv` |
| `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` | Update the listed seats together and append one State entry |
| `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...'] [--all] [--apply]` | Preview changes by model or apply them locally and request changes from registered peers |
| `cw project new <name>` | Create `cowork/projects/<name>/README.md` and, when eligible, a plans-folder index |
| `cw new <task> --seat <seat> --kind task\|step [--project <name>] [--line main\|side\|-] [--parent <task>] [--agent agent:model:effort[:life]] [--args='...'] [--worktree]` | Create `cowork/projects/<project>/<today>/<task>.md` (and optional `.worktrees/<task>`). Stdout is the record path. Stderr shows the role and effective seat configuration, and the advisor mode for project tasks. |
| `cw set <taskfile> key=value ... [--keep-terminal] [--user-approved]` | Edit validated task fields and apply the terminal-close policy above; warn on closing with a remaining worktree/branch |
| `cw start <taskfile> [--print]` | Launch a gated task/step in Herdr, or print launch commands |
| `cw monitor add <taskfile> --every DURATION [--until TIME] [--target TID]` / `cw monitor rm <taskfile>` / `cw monitor ls` | Install/replace, remove or inspect scheduled checks |
| `cw watch [start\|stop] [--notify-only]` | Follow events in the foreground, start a visible watcher, or stop its recorded terminal |
| `cw check <taskfile>` | Show terminal `hc get` status and last 3 `State` lines |
| `cw approve <terminal>` | Answer a recognized root trust or `agy` `cowork/cw` prompt (exit 2 otherwise) |
| `cw status` | List terminals, undelivered/unread reports, pending FYIs and locks; flag closed live terminals, stale lock holders and long-life seats running >1d; summarize Git advisories |
| `cw lock next <resource> <task\|->` | Coordinator sets or clears the single queue head |
| `cw lock take <resource>` | Acquire an available or queued lock for the caller task |
| `cw lock expect <resource> <time>` | Send an advisory release estimate to the live successor, else the coordinator |
| `cw lock release <resource> [--evidence <path>] [--note <text>] [--force --holder <yyyymmdd/task>]` | Release lock, notify successor/coordinator, write one `State` line (`--force --holder`: coordinator only; post-mutation failure exits 3) |
| `cw report [--to <task>] "<conclusion>; <path>"` | Report to coordinator (and optionally a live task terminal); `--fyi` records without sending until the next plain report |
| `cw ack <taskfile>` | Coordinator acknowledges pending reports from State and Receipts, preserving history |
| `cw handover [context\|tokens \| project <name> \| --accept [--no-notify]]` | Launch a successor coordinator or accept its rows and print the pack |
| `cw handover pack [--from RECORD]` / `cw handover adopt [--from RECORD] [--project NAME] [--seat SEAT]` | Inspect the pack or take over from a fresh Herdr terminal |
| `cw index` | Regenerate `cowork/README.md` and per-project `INDEX.md` |
| `cw lessons [yyyymmdd]` | Collect Wrap-up/Debrief `- lesson:` lines into `cowork/lessons/<date>.md` |
| `cw lint` | Print installed `cowork/kit-version`; validate project/task/seat structure; warn about length guidelines and duplicates |

## Known limits

- **Fixed adapter set**: built-in launch and approval adapters support `claude`, `codex`, and `agy`; unknown agents error.
- **Narrow auto-approval**: only recognized prompts are automated; see [Troubleshooting](#troubleshooting).
- **No cryptographic enforcement**: `approved: user, yyyy-mm-dd` and seat roles are validated for format/date, not enforced as a security boundary against manual edits.
- **Bounded startup retry and manual recovery**: see [Troubleshooting](#troubleshooting) for startup recovery; stale locks are flagged (`! stale holder`) and never auto-released.
- **Naming and visibility caps**: names are 1-20 chars (`[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?`), terminal names are `yyyymmdd-<task>`, suffixed `-2`..`-9` on collision and never truncated, and callers without a `herdr.space` label launch hidden terminals with a warning.
- **Unit test scope**: `tests/` uses isolated fake `hc`/`herdr-app`/`git` binaries, loopback HTTP fixtures, local Git clone fixtures, captured prompt screens, and real competing lock processes; live multi-agent handover is not automated in the suite.

## Repository layout

- **Layout**: `bin/cw` (CLI entry point), `bin/cwlib/` (Python 3 standard-library modules), `skills/` (`cowork`, `cowork-worker`, `cowork-init`, `cowork-seat`, `cowork-consolidate`, `cowork-away`, `cowork-research`), `templates/` (including `plans-index.md`, `plans-readme.md` and `brief-template.md` for a target project's `docs/plans/`), `guide/` (workflow diagrams and agent reference), `tests/`, `index.html` (public overview), and `.nojekyll` (raw GitHub Pages serving).
- **Single source of rules**: [skills/cowork-worker/SKILL.md](../skills/cowork-worker/SKILL.md) holds the rules every seat follows (guideline 4 KB) and [skills/cowork/SKILL.md](../skills/cowork/SKILL.md) adds the coordinator rules (guideline 10 KB); the marked `AGENTS.md` block carries only an always-loaded core summary and reload pointer (launch and discussion prompts load `cowork-worker`; handover, adopt and coordinator prompts load `cowork`), and the other five skills link to them without restating rules.
- **Checks**: run `python3 -m unittest discover tests` in the kit checkout. Run `cowork/cw lint` in an initialized project to check its collaboration records.

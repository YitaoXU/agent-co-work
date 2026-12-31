English | [中文](reference.zh.md) | [README](../README.md)

# Reference for agents

## What the coordinator runs

These are reference commands for the coordinator, run from your project root with normal permissions outside the sandbox. You only review and confirm the resulting plan.

```sh
# Fresh install: clone once; otherwise update the fixed release clone.
git clone https://github.com/YitaoXU/agent-co-work.git ~/.agent-co-work
git -C ~/.agent-co-work pull --ff-only
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6.3-astra:high:long
# After table and plan confirmation, repeat exactly the chosen --seat options:
python3 ~/.agent-co-work/bin/cw init --seat worker-heavy=codex:gpt-6.3-astra:high:long --apply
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

- `upgrade --kit <dir>` selects another release clone (default `~/.agent-co-work`); use the same option for plan and apply.
- `--seat` accepts exactly four fields after `=`.
- Configure optional `args` afterward with `cw seat set --args='...'`; never set `-a never` seat-wide.

## Installation details

- The release clone at `~/.agent-co-work` is shared by all target projects.
- For a new project, the coordinator clones or updates `~/.agent-co-work`, reads `cowork-init`, probes available CLIs and models, installs via `python3 ~/.agent-co-work/bin/cw`, checks the installed version with `cowork/cw lint`, and loads the installed `cowork` skill (skill tool if present, else `.agents/skills/cowork/SKILL.md`).
- Upgrades run through `cowork/cw upgrade`, invoking the release clone's current CLI and assets, then reload `cowork` the same way.
- **Seats**: choose installed CLIs from [Choosing seats](#choosing-seats) and [Seats](../README.md#seats) (including single-CLI examples). Pass repeatable `--seat <seat>=<agent>:<model>:<effort>:<life>` before a fresh install, review the plan, then rerun with `--apply`. Inspect the table with `cowork/cw seats`.
- **Kit version**: the plan shows `kit: to <sha>` on fresh install or `kit: from <old|unknown> to <sha>` on a changed upgrade (omitted if unchanged). Fresh install or upgrade writes one-line `cowork/kit-version` with full HEAD SHA and credential-free origin URL.
- **Lint version & status lines**: `cowork/cw lint` prints the installed version to compare with the plan. It prints `Caps OK.` when clean, `Validation OK; <n> over guideline.` for length/duplicate advisories, and separate `git advisory (trunk=...)` lines (excluded from `<n>`).
- Plain `init` preserves an older project's version stamp (including missing stamps); use `--upgrade` to record the installed release. `init` keeps kit checks warn-only; `upgrade` refuses dirty or development clones.
- **Files created by fresh `init`**: `cowork/cw`, `cowork/cwlib/`, `cowork/.gitignore`, `cowork/kit-version`, `cowork/seats.tsv`, `cowork/coordinator.addr`, `cowork/projects/_misc/<today>/coordinator.md`, `cowork/projects/_misc/INDEX.md`, `cowork/README.md`, `cowork/lessons/README.md`, plus `docs/README.md` (when missing, including `--upgrade`, preserving docs casing).
- **Skills & instruction blocks**: copies the six skills (`cowork`, `cowork-worker`, `cowork-init`, `cowork-seat`, `cowork-consolidate`, `cowork-away`) into `.claude/skills/` and `.agents/skills/`, appends the marked always-loaded block to `AGENTS.md`, and adds `@AGENTS.md` to `CLAUDE.md` if absent.
- **Root `.gitignore`**: fresh install appends missing `/cowork/`, `/output/`, `/.scratch/`, `/.tmp/`, and `/.worktrees/` (anchored or unanchored lines count after trimming trailing whitespace). After installation, plain `init` and `--upgrade` preserve root `.gitignore` byte-for-byte and note missing defaults. Old installs with unanchored `cowork/` also ignore `.agents/skills/cowork/` and `.claude/skills/cowork/`; change it to `/cowork/` by hand to track skills.
- **Idempotence & `--upgrade` scope**: plain `init` preserves project text outside the marked block and prints `nothing to do` when up to date. `python3 ~/.agent-co-work/bin/cw init --upgrade` (then `--upgrade --apply`) refreshes only `cowork/cw`, `cowork/cwlib/`, `cowork/kit-version`, `cowork/.gitignore`, copied skills, and the marked `AGENTS.md` block.
- **Nested `cowork/.gitignore`**: sourced from `templates/cowork-gitignore` with five entries — `/.watch.lock`, `/.watch-start-*`, `/.coordinator.flock`, `/.monitors/`, and `/.inbox/`. Upgrades plan `create`, `replace` (any byte difference, including non-UTF-8), or `unchanged`, and refuse symlinks before writing.
- **Plans scaffolding on fresh install**: creates `docs/plans/README.md` and `docs/plans/brief-template.md` from shipped templates. It matches top-level `docs` case-insensitively: none uses `docs/plans/`; one non-symlink directory uses its on-disk casing (e.g. `Docs/plans/`) if no child matches `plans` case-insensitively. Existing `plans` entries suppress creation silently; ambiguous entries, files, symlinks, or listing errors print one note and skip. Plain post-install `init` and `--upgrade` never touch plans files and print one note if missing/skipped.
- **`cw project new <name>` plans README**: creates `<name>/README.md` only when a unique readable non-symlink `docs` has a unique readable non-symlink `plans` child and no matching project entry (all case-insensitive), preserving on-disk casing independently of `cowork-outputs:`. Otherwise it still creates the project record, leaves plans untouched, and prints a note.
- **Projects with a server**: the optional `cowork-init` step fills [templates/server.md](../templates/server.md) placeholders for user confirmation and saves to `docs/server.md` (or declared docs path) without overwriting existing files, adding a pointer outside the marked `AGENTS.md` block. Hardware stays unverified until probed outside the sandbox.

### Runtime requirements

- **Host OS (macOS / Linux / POSIX)**: `bin/cw` unconditionally imports `fcntl` and serializes resource locks with `fcntl.flock`; native Windows Python is not supported.
- **Python 3.9+**: standard library only; `bin/cw` has no third-party dependencies.
- **Herdr (`hc`, tested with 0.1.22)**: required for live launches, approvals, status, reports, and handover; optional for offline record management and command previews.
- **Agent CLIs (`claude`, `codex`, `agy`)**: install only the CLI(s) assigned in your `cowork/seats.tsv` or per-task overrides. None is required individually — a Claude-only setup needs only `claude` on `PATH` (and a Codex-only setup needs only `codex`).
- **`git`**: required to clone and update the GitHub release, identify its version, and create isolated checkouts with `cw new --worktree`. Installed record commands work without it.

### Upgrade details

- `cowork/cw upgrade` validates the release clone, runs `git pull --ff-only` (retrying once on failure, keeping configured upstream semantics), and prints the upgrade plan and SHA.
- After confirmation, `cowork/cw upgrade --apply` applies the current clone **without another pull**, then runs the new `cw lint`. Each plan/apply holds an exclusive lock on the clone's Git directory until asset reads finish (concurrent calls print one waiting line and block; no lock file is created). Keep the shared clone unchanged between review and apply; run legacy clients and direct Git updates separately.
- Compare the installed SHA against the confirmed plan. Upgrade refreshes the CLI, bundled templates, copied skills (removing retired `research` skill files while keeping old `research` records readable), version stamp, `cowork/.gitignore`, and marked `AGENTS.md` block, while preserving seats, records, `coordinator.addr`, root `.gitignore`, and project text outside the block.
- **Watcher restart after upgrade**: restart the watcher when `cw status` asks for it (`cw watch start` and `cw monitor add` print the same one-line warning when reusing an older watcher; upgrades never auto-restart it). For a managed watcher, run `cowork/cw watch stop` then `cowork/cw watch start` (preserving `--notify-only` if active); an unmanaged/foreground watcher cannot be stopped with `cw watch stop` and must be interrupted and restarted manually in its prior mode.
- **Before raising `draft_wait`**: every project must upgrade and restart its watcher first (older watchers use a shorter send timeout, and `cw compact` requires a restarted watcher for this release).
- **Upgrade refusals & fallback**: missing kit files, a non-root/non-Git kit dir, a development checkout, dirty/untracked kit files, incomplete project installs, or two failed pulls stop the upgrade. After two pull failures, the CLI suggests waiting (if another project is upgrading) or rerunning unsandboxed (if network/clone `.git` writes are blocked) and prints exact `init --upgrade` fallback commands. If an old CLI lacks `upgrade`, use the legacy bootstrap once.
- For paths moved in November and December 2026, look up original citations in `cowork/projects/MOVED.tsv`.

### Using the Herdr app

- Open Herdr, click `+` for a terminal in the project folder, start your coordinator CLI, and paste the [coordinator prompt](../README.md#coordinator-prompt).
- Herdr skill docs (`hc --skill` `~22.2 KB`, `herdr-app --skill` `~14.7 KB`) are strictly on-demand: routine operations use `cw` plus basic `hc ls/get/read/send/keys`; load `hc --skill` only when debugging Herdr outside `cw` and `herdr-app --skill` only for explicit UI layout requests.
- `cowork/cw start` passes the caller's `herdr.space=<id>` label to `hc run` without `herdr.tab` so new seats open in the same space. Long seats use `--no-parent`; short seats use `--parent <caller t-id>` and add `--no-notify` only when `COWORK_NO_WATCH != 1` and a live watcher already holds `cowork/.watch.lock` (preserving Herdr parent fallback notes otherwise).
- Fresh `init --apply`, delivered launches (including handover), `handover --accept`, and `cw rebind` name the matching frontend tab via `herdr-app` using terminal ID and space/tab labels (already named tabs stay unchanged; new background tabs retry up to 3 lookups 0.1 s apart; 5 s GUI timeout; nonfatal). Empty caller names fall back to hc title, then `<today>-coordinator` on init or `<yyyymmdd>-<task>` on acceptance.
- `agy` launches via run -> wait -> task send without an opening turn or `/rename` keys; Codex keeps its `/rename` key sequence.
- Caller `agy` conversation names sync via local `UpdateConversation` on fresh init/acceptance when hc identifies agy, or once per owned-task lookup (including `cw report`) when the record's terminal matches `HC_TERMINAL_ID`. Requires `ANTIGRAVITY_LS_ADDRESS` (loopback host:port only: localhost, 127.0.0.1, ::1, or [::1], ports 1–65535), `ANTIGRAVITY_CSRF_TOKEN`, and `ANTIGRAVITY_CONVERSATION_ID`; no proxy/redirects, 2 s timeout, nonfatal. Launching or handing over to a child never renames the caller's conversation.

## Choosing seats

- The default three-agent table in `templates/seats.tsv` is an example (see [Seats](../README.md#seats) for single- and multi-CLI presets). Any seat may use any supported adapter (`claude`, `codex`, `agy`) and any model/effort accepted by that CLI.
- An optional quoted sixth column `args` (`-` or absent means none) supplies extra adapter CLI options, split with shell-style quoting (inner quotes preserve spaces, no shell expansion) and appended verbatim to adapter argv.
- **Discovery & confirmation**: the coordinator detects installed CLIs/models outside the sandbox (`command -v claude codex agy`, `agy models`, `codex debug models`, Claude aliases), proposes a table from installed CLIs only (including `worker-text` and `discussion`), warns on missing CLIs, and offers single-CLI setups. Users choose keep defaults / adjust seats (`agent model effort [life]`); Claude coordinators use the question tool (<=4 questions per call), others ask in chat. Confirm the final table before apply.
- **Effort guidelines**: Claude uses `low`, `medium`, `high`, `xhigh`, `max`; agy uses the same levels and embeds effort in model names (e.g. `gemini-4-neon-high`), so keep them aligned. Codex efforts are model-dependent (check local listing). Do not pick `ultra` (auto sub-agent delegation); unlisted values stay unverified. These are discovery guidelines, not hard-coded validation.
- **Legacy seats**: existing projects keep `coder-heavy` / `coder-light` rows and records; upgrade never migrates them. Missing template-default seats fall back to bundled rows and can be appended with `cw seat set`.
- **Machine defaults**: stored in `${COWORK_CONFIG_DIR:-~/.config/agent-co-work}/seats.tsv` (five columns). Outside the sandbox, follow the seven presets in [cowork-init](../skills/cowork-init/SKILL.md#machine-seat-presets); fresh `init` copies readable defaults (else template), `init --seat` sets project overrides, and applying `init`/`upgrade` registers the project root once in the adjacent `projects` file (unless unwritable or `COWORK_NO_REGISTER=1`). Upgrade reports drift from defaults; ordinary commands resolve seats locally.
- **Update named seats**: `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` validates distinct nonempty names before writing; omitted `life` keeps each seat's lifetime.
- **Switch a model**: preview `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...']` (explicit rows only) and add `--apply` to write. Both commands preserve comments, keep omitted args on the same adapter, print and drop args on adapter switch (clear with `--args=-`), append one caller `State` line, and list running/blocked records keeping old configs until relaunch (excluding task `agent:` overrides).
- **Switch across projects**: run `cw seat swap ... --all` outside the sandbox to preview machine defaults, registered projects, local options, affected records, and `*` coordinators. `--apply` updates the current project and 5-column machine defaults, sends the local apply command to live peer `*` coordinators, prints it for offline peers, and marks missing roots `missing (skipped)`.
- **Per-task agent override**: pass `--agent <agent>:<model>:<effort>[:<life>]` to `cowork/cw new` or run `cowork/cw set <taskfile> agent=<agent>:<model>:<effort>[:<life>]` (`agent=-` restores default; omitted `life` inherits seat). Same-adapter overrides keep seat `args`; adapter switches omit seat `args` while task `args:` still apply.
- **Per-task extra arguments**: `cw new ... --args='-a never'` or `cw set <taskfile> 'args=-a never'` appends task options after seat options (`args=-` clears task options only; legacy missing `args:` means none; shell-style quoting without expansion; `args: --label "run # 1" # comment` preserves quoted `#`). Keep unattended flags only on tasks that need them.
- **Selecting seats per task**: match each task's dominant work — `worker-light` (`codex gpt-6.1-sol xhigh long` when Codex is installed) is the default for single-module, mechanical, batch, routine runs, and post-gate monitoring; reserve `worker-heavy` for cross-module, core-algorithm, or critical-path work only.
- **Warm reuse & batching**: keep one coarse owner-worker per line and chain follow-ups/narrow fixes within CLI warm-cache windows (`claude` ~`60m`/`1h`; `codex` ~`30m`, chain within ~`25-30m`; `agy` variable, observed ~`20-30m` idle survival, expiring by ~`38m` with occasional short-gap evictions on large contexts — do not assume a strict `5m` TTL). Batch local prep/reviews into one stage (no leaf-by-leaf micro-dispatches or speculative churn while GPU/host is blocked) and close done/idle workers promptly (`cw set <taskfile> status=closed --ack`).
- **Downstream & post-gate handoff**: launch short-cache/`agy` downstream seats (e.g. `worker-text`) only when upstream inputs are ready so they finish inside one warm window and close (`closed --ack`). After a long run passes its early acceptance gate, move routine monitoring and data return to a `worker-light` step (not an `agent:` override) that takes over `cw monitor`.
- **Brief specificity**: `worker-text` may run light shell commands for format conversion or figure rendering; its Brief names sources, deliverable, and audience (add an example if needed). `worker-light` Briefs name every file to touch. Project Plan tables carry a `Seat` column (`-` for grouped rows); explain seat choices in Summary only for exceptions.
- **Small-work routing (4-tier)**: pick the least expensive eligible route and never use a parentless or advisor step to evade approval (keep existing advisor mode, named files, and worker obligations; no new `ephemeral` kind):

| Tier | Boundary |
|---|---|
| **Direct** | One bounded, authorized lookup, count, or locator (answer with source). Coordinator direct edit limit stays 1–3 small docs/records, no code/tests. |
| **Warm owner** | Same approved question/risk; chain probes onto the warm owner and aggregate one result. Optionally uses authorized bounded read-only helpers for independent read slices with measured latency benefit. |
| **Lightweight `cw`** | Separate recoverable owner for bounded Green work under an approved parent (`cw new <id> --kind step --parent <name> --seat worker-light`), with exact inputs, budget, acceptance, normal start/Wrap-up/report/close. |
| **Full `cw`** | New scope, code ownership, substantial Yellow work, Red gates, shared resources, long-running jobs, or independent/user-facing roles (retain approval and role checks). |

### Bounded read-only helpers (Claude, Codex, AGY)

Outer `cw` owns **all** authority; inner CLI helpers are strictly opt-in (`0` by default) and authorized only via an explicit clause in the Brief's `Budget limits` line (see [templates/brief-template.md](../templates/brief-template.md), e.g. `local readers <=2 total, <=2 concurrent, 90 s, 12k combined tokens, read <paths> only; stop & join before handover/close`).

- **Outer `cw` authority**: independent non-author Red `auditor` and human gate, exclusive lock/GPU holder, long-running jobs and `cw monitor`, durable writer, permission escalation, `coordinator`, and user-facing `discussion`. A worker's helper can **never** validate its parent independently.
- **Inner helpers (opt-in, default `0`)**: strictly bounded read-only local code search, doc/log extraction, or side-effect-free micro-checks; the parent verifies citations, synthesizes, and reports once. **Forbidden inside helpers**: file edits, further spawning, worktrees, network access, locks, background jobs, approvals, user contact, or `cw` mutations.
- **Quota & accounting**: the coordinator partitions spare **Agent** slots before dispatch so `active seats + outstanding helper reservations <= global Agent cap` (across competing parents), with zero extra Task line, worktree, or Resource entitlement. Charge bootstrap, cache, output, retries, approvals, synthesis, time, and cost to the parent once under the strictest active constraint.
- **Lifecycle & evidence**: stop and join all helpers before handover or close (keeping uncertain slots reserved until verified terminated). Record `parent task / child ID / source@revision:lines or command+exit / finding / usage` in the parent's existing evidence, preserving disagreements.

| CLI / runtime | Native helper surface (when exposed & permitted) | Contract & graceful fallback |
|---|---|---|
| **Claude** | `Agent` | Identical read-only contract; never infer capability from brand |
| **Codex** | Native subagents | Identical read-only contract; never infer capability from brand |
| **AGY** | `invoke_subagent` | Identical read-only contract; never infer capability from brand |
| **Any CLI without native helpers** | None | Same worker executes the same bounded checks sequentially |

- **Fallback & partial failure**: if the helper tool is missing, delegation is disabled, scope is unclear, permissions/bounds are unenforceable, headroom is insufficient, or cancellation is unsupported, execute sequentially in the same worker and never silently spawn a substitute seat. On partial failure, keep verified results and finish only missing work within remaining budget.
- **3-tier audit & Red-only auditor boundary**: keep domain/GPU code project-local (`cw` has no GPU scheduler) and never rerun passed audits or runs. **Anti-pattern ban**: no per-run packages, seals, custody, receipts, or GO tickets; a new input, config, or budget is not new infra. Jobs run via committed project entry+config with soft task budgets:

| Audit tier | Change scope | Verification rule |
|---|---|---|
| **Green** | Runs via committed project entry+config (incl. new inputs, params, or budgets) | Worker self-verifies; escalate only data loss, foreign procs/files, or publish |
| **Yellow** | Default-off switches, user-approved behaviour edits, ordinary code, docs, plans | Worker targeted tests + coordinator reviews diff and tests (no fresh auditor) |
| **Red** | Formal headline claims/tables or unapproved default-behaviour core merges | Mandatory **non-author** `auditor` (`<=1` review + `1` recheck; findings -> tests, not new gates) + human gate |

- **Auditor minimal pack**: `auditor` is Red-only and non-author (`<=1` review + `1` recheck; turn findings into tests, not new gates). Supply a minimal Brief pack (`git diff`/commit range + SHA/dependency info + evidence paths only; full-repo/history scans are banned).
- **Task / Agent / Resource 3D concurrency & away mode**: separate concurrency along three axes in `cowork-away` `Limits:` and project protocols — **Task concurrency** (independent lines), **Agent concurrency** (active seats/worktrees and token burn), and **Resource concurrency** (project-managed hardware/GPU allocation via project protocols and `cw lock`). In away mode, approved Green runs proceed automatically without inventing new gates, audits, or sign-off flows (park hard questions as `BLOCKED` and continue independent tasks).
- **3-CLI role-fit & cost guidance** (flat-`1M` pricing economics):
  - `Claude Opus` fits `coordinator` (strong 1h cache reuse, low fresh input; prefer interactive user `/compact` around `~250–300k` and unattended `away` handover around `~350–450k` so `cache_read` does not dominate cost), `advisor`, and `discussion`.
  - `Codex` pairs `gpt-6.3-astra high` for `worker-heavy` (cross-module/core-algorithm/critical-path) and Red-only `auditor` with `gpt-6.1-sol xhigh` for default `worker-light` (single-module, mechanical, batch, routine runs, post-gate monitoring; cheap clean auto-compact, hand over at phase breaks or `1–2` compacts).
  - `AGY` (`gemini-4-carbon-high` / `neon`) fits `coordinator-alt`, `worker-text`, and light CPU/script seats (run `cw compact` before a long gap; let auto-compact (`~500k -> ~24k`) work otherwise, rather than cold handovers at `60%–80%`; ban routine per-wake `hc read --lines 0` self-polling).
  - Use `Claude Sonnet` for `worker-light` only on local coding/analysis or while strictly avoiding short `Bash` `sleep`/`ssh` polling loops.
- **Advisor mode**: at the first Plan, record `advisor:` in project header and Decisions (missing means `ask`). Offer "advisor review first" in `ask`, review before every approval in `always`, review only on request in `off`, and apply core-loop criteria in `auto` (logging `advisor: skipped (<reason>)` when skipping). See [Core task loop](../skills/cowork/SKILL.md#task-loop).

## Discussion seats

- Offload a topic/direction or heavy algorithm/experiment deep-dive to a `discussion` seat (optionally naming an agent) so coordinator context stays lean: the coordinator creates a standalone step with a Goal and context files, starts it, and gives the user the tab name.
- After greeting, the seat runs `cowork/cw report --fyi "started; <taskfile>"` once outside the sandbox (waking nobody while capturing `session:` for later resume), then discusses directly with the user.
- A `discussion` seat plans with the user, reads directed worker results, outputs hypotheses/controls/interpretation only (no acceptance code or sign-off gates), edits project files only when the user asks (derivations/notes in its outputs directory are allowed), and never stages or commits.
- **Who gets which message** (full table in [cowork-seat](../skills/cowork-seat/SKILL.md) step 8): the coordinator starts every worker. When a Brief routes results to a discussion seat, the worker sends results or science questions via `cw report --to <task>`, leaving a silent coordinator copy without waking it. Lock releases with `next`, `--urgent`, and failed peer deliveries still wake the coordinator; plain `cw report` stays mandatory for audit verdicts, stops, blockers, failed gates, GPU, locks, permissions, environment, and budget.
- A discussion seat sends the coordinator one message per approved run (quoted approval, plan path, resources) and one per result read (accepted or not, close the worker, next run if any); it does not message workers; no-action analysis goes to nobody; cross-direction facts go to that discussion seat via `cw report --to <task>`.
- When the user ends the discussion, the seat writes final conclusions and open questions in Wrap-up and reports back; the coordinator distills settled conclusions and excluded directions into the `<=25`-line `Plan Head` and closes the record.
- Keep chat formulas to short single-level expressions; write multi-line, fractional, matrix, or multi-character-subscript derivations once in a `.md` file and give only a 2-3 line plain-text conclusion plus `file://` link in chat (never compile LaTeX per turn for display).
- Old `research` records remain readable, upgrade removes old skill files, and new sessions use `discussion`.

## Resources and locks

- **Advisory estimate**: `cowork/cw lock expect <resource> <time>` notifies the live successor, or only the coordinator when none is live, and writes no `State` line.
- **Release and stale recovery**: the holder calls `cowork/cw lock release <resource> [--evidence <path>] [--note <text>]`, freeing the lock before notifying, preserving `next`, and adding one `State` line. A release with `--evidence` is that phase's report (send no extra `cw report`). `cowork/cw status` flags closed, missing, or exited holders with `! stale holder` (never auto-released); only the default (`*`) coordinator recovers one via `--force --holder <yyyymmdd/task>` (validated and compared under lock; missing/malformed/mismatched holders exit 1 unchanged).
- **Multi-GPU hosts**: use one lock per card (`gpu0`, `gpu1`, ...) for single-card jobs or one lock per pool (`gpus-a`) for whole-pool jobs. Multi-card jobs take locks in fixed order; `cowork/cw lock next <resource> <task>` reserves the single queue head.
- **Storage**: extensionless TSV files at `cowork/locks/<resource>` storing `yyyymmdd/<task>` identities, serialized with `fcntl.flock` on `cowork/locks/.flock` and shared across worktrees via `COWORK_ROOT`.
- **Exit codes**: lock commands return 1 on pre-mutation failure and 3 on mutation followed by a notification or receipt-write failure (including `expect`). After exit 3 or an ambiguous error, inspect `cw status` and holder/since fields before retrying (`--holder` guards against another task's acquisition, not a later re-acquisition by the same task). See [resource rules](../skills/cowork/SKILL.md#resources) and [seat lock rules](../skills/cowork-worker/SKILL.md#locks-and-jobs).
- **Logical dependency & lock wake loop**: use ordinary `cw report` completions for logical dependencies (no DAG engine in `cw`). `cw lock next` reserves one successor, `cw lock release` notifies successor and coordinator, `cw lock expect` is advisory only, and `cw watch` alerts after 10 m on an idle holder or stalled `next`. Prepare CPU inputs while GPUs are busy; on wake, recheck prerequisites, budget, real host state, and lock state before calling `cw lock take` in fixed order (never start early on an ETA or stale release; measure free-to-take lag before adding another wake).

## Records, Wrap-up, and lessons

- **Rules & formatting**: [record rules](../skills/cowork-worker/SKILL.md#outputs) cover ownership and immutable evidence; [cowork-consolidate](../skills/cowork-consolidate/SKILL.md) covers rolling State, Decisions/Plan, lessons, overview/handover, archives, outputs/scratch, and memory.
- **User-facing formatting**: messages needing a decision end with one `**▶ Decision needed**` block (in chat language, key names/paths/numbers in inline code). Open completions, Wrap-ups, failed gates, and escalated blockers/risks (never `cw report`) with at most one 2-3 line fenced `` ```diff `` block (`+` green: done/recommended, `-` red: problem/risk); skip `diff` on routine replies/Q&A/drafts, do not rely on bold, and never use ANSI, HTML, or LaTeX colour.
- **L1/L2/L3 lean docs**:
  - L1 hub: `cowork/projects/<project>/README.md` (`| # | Task | Seat | Status |`, open rows only, one short line each, plus one-line operational `Decisions`, seats, and locks). Optional tracked `docs/STATUS.md <= 45 lines` links active Plans and durable conclusions in 1–2 hops.
  - Preservation before shortening: move old text word for word to `history.md` or the record's `log.md` and check every moved line is there; never rewrite old records or evidence.
  - L3 Briefs: short Briefs stay in the task record; Briefs over ~20 lines, spanning tasks, or kept as project docs go in `docs/plans/<project>/` (`_misc` if project-less) with a 1-line Plan/subgoal pointer + budget limits (no spec copying), one instruction per line, and permission/budget history and evidence lists below the steps.
  - Numbering & L2 Plans: plans use `NNN-<slug>.md`, Briefs use `NNN-<slug>-brief.md` (three-digit numbers never reused; per-folder unless parent README declares shared); folder `README.md` is a pure static index (`| # | Plan | Brief | Scope |`, no live Status column). Active L2 Plans open with a `<=25`-line (`<=1 KiB`) Plan Head (`Status:`, `## Key Conclusions` Useful/Useless/Excluded, sole `## Subgoals` table); signed sub-plans stay frozen. Execution detail stays in task State and `output/<project>/<yyyymmdd>/<task>/log.md`.
- **Write once (single source of truth)**:
  - **Header** owns `status`, `seat`, `title`, `result`, `closed_on`; **State** owns changing operational facts and separate timestamped transitions.
  - **Wrap-up** owns conclusion, next action, decision, and evidence reference; **Report** (`cw report`) carries only the short 1-line conclusion and path. Omit extra `summary.md` unless explicitly requested as a deliverable; when written, `summary.md` opens with `<=8` lines (question, answer, usable or not, next step) and explains each label on first use.
  - **One home per number**: keep numbers on one authoritative page; other pages give the conclusion and a link.
  - **Coordinator State** carries cross-task changes only; project **`README.md`** keeps open Plan rows only, one-line operational `Decisions`, and `Resources` (no mutable README generator); generated **`INDEX.md`** lists finished work (open tasks + 30 recently closed + monthly pages) — do not keep hand-written output lists.
  - **Red verification**: trust verified Red findings without full re-derivation while confirming scope, SHA/dependencies, verdict, evidence, unresolved findings, and human gate (reopen affected evidence on mismatch).
- **Quiet coordinator, reply-once & bounded reads**: a worker wake is not a user reply. Accept, record, dispatch, or fix silently unless a new conclusion or user decision arises; answer user questions once cleanly and never restate answered items on later wakes (track answered vs unanswered across compact/handover). Read `output/` and `Docs/` head/summary (`<=40–60` lines) first and scope `rg`/`git diff` with `--stat`, paths, and line limits before full dumps.

| Event / wake | Coordinator action | User reply? |
|---|---|---|
| Routine worker report (step done, narrow fix, dispatch, accept+close) | Accept, record, dispatch next step or close silently | No, unless new conclusion or user decision |
| Peer report (`cw report --to <task>`, worker -> discussion or worker↔auditor `<=2` rounds) | Recorded as `REPORT (fyi)` without waking coordinator; no duplicate plain report same turn; auditor sends final verdict/PASS to coordinator | No (wakes only on verdict, discussion follow-up, `--urgent`, lock `next`, or failed delivery) |
| New conclusion, failed gate, or user decision | Summarize conclusion-first + evidence path + `**▶ Decision needed**` | Yes, once cleanly |
| Later wakes after a question was answered | Handle new items only; never re-answer completed items | Incremental new items only (track answered vs unanswered in `Handover`) |

- **One-pass audit & anti-ping-pong metrics**: the auditor consolidates findings in one pass and re-audits batched narrow fixes together (shared layer once, per-chain diffs only); a clean `PASS` never wakes the worker. Track wakes per batch, duplicate receipts, audit-fix rounds, and zero dropped urgent notices on multi-hop workflows.
- **Acknowledgement vs processing vs user-reply evidence**: `cw ack` / `- REPORT (read): <=N` marks receipts cleared in the record only — never coordinator processing, user approval, or a sent user reply. Only an explicit coordinator decision/action proves processing; preserve a reference to the actual user-facing response and track pending user replies separately under `Open decisions` (e.g. `task#N accepted, user reply pending`).
- **Delivery caveat**: delivery has no zero-gap exactly-once guarantee (crashes between `hc send` and receipt commit can replay, and `.inbox/` entries can be orphaned/invalid/unavailable); inspect ambiguous state before repeating side effects and never auto-ack or blindly replay.
- **Reporting (`cw report`)**:
  - Routes to the sender's project row (fallback `*`; when `COWORK_TASK` is unset and caller holds no coordinator rows, matches a unique open `discussion` or legacy `research` step on `HC_TERMINAL_ID`; `own_task` captures `session:` from the main conversation). Run `cowork/cw report` and `cowork/cw lock release`/`expect` unsandboxed.
  - **Idle-safe delivery**: `cw report [--urgent] "<conclusion>; <path>"` checks `hc get <dest> --json`, queues to `cowork/.inbox/` (`REPORT (queued)` in `## Receipts`) when `working`/`blocked` with a live watcher (else busy-waits), sends via `hc send --if idle` when `idle`, and bypasses queueing only with `--urgent` (stop-now emergencies only; excludes `--fyi`; never queued, timeout exits 1 as unconfirmed). Send one plain `cw report` per stage/completion (never duplicate after `--to` or `cw lock release --evidence`, though a genuine new emergency still passes).
  - **Peer reporting (`cw report --to`)**: `--to <task>` verifies the peer record is still open and bound to the target terminal before sending (including after waits and on queue flush) — a closed or reassigned peer never receives the report and it goes to the coordinator instead. Resolves `<task>` in sender's day first, else newest, sends idle-safe to the live peer, and **always** records the coordinator copy locally as `REPORT (fyi): [to <task>] <text>` without waking the coordinator, whatever watcher runs (skipping self-FYI when sender or target is coordinator; `--to` does not carry FYIs).
  - **Waking cases on peer reports**: lock releases with `next`, `--urgent`, closed/reassigned peers, and any failed peer delivery (target not live, delivery failure, or queued peer failure) still wake the coordinator; an offline target from the coordinator exits 1 cleanly.
  - **Local FYI (`--fyi`)**: `cw report --fyi "<conclusion>; <path>"` sends nothing, appends `REPORT (fyi)` (incompatible with `--to`/`--urgent`; also run once by quiet `discussion` seats after greeting to capture `session:`), and pending FYIs ride on the next delivered plain report or watcher idle note (`FYI pending` in `cw status`).
  - **Routine vs actionable**: keep routine non-blocking progress (preflight, launch, monitor, intermediate checkpoints, sub-batch counts, within-limit forecasts) in `State` only — coordinators tell workers to stop on the first routine plain report. Actionable notices (audit verdicts, stops, blockers, failed gates, decisions, sync, GPU/locks/permissions/env/budget, idle waiting) MUST use a plain `cw report`.
  - **Timeouts & retries**: up to three `210 s` attempts within one shared 10-minute budget (covering both destinations on `--to`); when a current watcher is running, non-`--urgent` sends wait `45 s` then queue on an unchanged turn (`--urgent` never queues and exits 1 as unconfirmed). Before retrying or queueing after timeout, `cw report` inspects `hc read <dest> --lines 100` and `turn` (full visible payload + advanced/working turn counts as delivered; changed `turn` aborts as unconfirmed).
  - **Local `EPERM` & output**: pre-send local `EPERM` (`Errno 1`, including `--to` lookup) fails fast with zero retries/receipts and asks to rerun unsandboxed; partial `--to` failure preserves delivered peer receipts and targets only the undelivered copy. Progress prints to stderr; stdout prints one outcome line (exit 0 delivered/queued, 1 failed). Lock notices share the idle-safe gate.
- **Receipts, ack & close**:
  - Undelivered reports stay in `State`; delivered, `queued`, and `read` reports plus delivered handover acceptance go in `Receipts` (excluded from length counts; `status`/`ack` read both including legacy State receipts). Pending `queued` items show as `queued report` in `cw status` (`! watcher stopped` if down; `! ` for `.inbox/` anomalies without creating `.inbox/`), suppress false idle/exit alerts, block `status=closed`/`--ack` until flushed, and can be cleared with standalone `cw ack` if the watcher died.
  - Inspect completions with `cw check <taskfile> --compact`, then close via `cw set <taskfile> status=closed --ack` (refusing `undelivered`/`queued`), or run standalone `cw ack <taskfile>` to keep open or clear reviewed `undelivered`/`queued` items.
  - Ack appends one compact watermark `- REPORT (read): <=N [receipt: M]` (supporting legacy `REPORT (read): <payload>`, per-report stdout, and close-race checks). Sequence numbers preserve cross-section order so later failures re-flag; closed records show only live-terminal or undelivered-report flags. `BLOCKED:` in State (`UNBLOCKED:` clears) or header `blocked` flags a blocker; quoted mentions are ignored.
- **Index, lessons & lint**:
  - `cw index` regenerates `cowork/README.md` (60-line guideline: active tasks/seats by project/line + last 7 days closed, folding steps into parent counts; warns on overflow) plus each project's `INDEX.md` and monthly `index/<yyyymm>.md` pages.
  - `cw lessons [yyyymmdd]` refreshes daily `From tasks` from Wrap-up/legacy Debrief lessons and preserves `Takeaways`.
  - `cw lint` prints kit version, validates headers/project status, and checks nonempty section lines and entry length: Goal <=3, State <=10, Handover <=20, Decisions <=20, Plan <=20 rows, and each entry <=300 chars (reporting longest; Receipts excluded). Soft file caps: lessons README <=40, overview <=60 (archived histories and generated `INDEX.md`/`index/*.md` excluded).
  - For flat `*.md` directly in `docs/plans/` or `Docs/plans/` (excluding `README.md`, `INDEX.md`, `brief-template.md`), `cw lint` warns if none of `## Summary`, `Summary:`, or `## Key Conclusions` appears in the first 30 lines, skipping line-1 `Superseded by ...` or first-10-line `Status: superseded|frozen` (`<=25 lines / <=1 KiB` stays a doc guideline). Length and >40-char exact duplicates print `over guideline: ...; consider cowork-consolidate` (exit 0; closed records excluded). Invalid headers, names, schemas, or path/symlink escapes exit 1.
- **Read-only Git advisories**: `cw status` and `cw lint` inspect local Git worktrees/branches without mutating Git, flagging prunable entries, worktrees outside root or `.worktrees/`, merged worktrees left behind, closed/missing task worktrees, merged branches without worktrees, and unmerged branches >7 days old (never called removable). Active task worktrees and reserved branches are excluded from merged-item findings.
- **Git advisory output & cleanup**: advisories name root checkout's current branch as trunk, group labels per item, and exit 0 (missing/non-Git root is silent). `status` prints a summary only when findings exist; `lint` adds `uncommitted=` via `--untracked-files=normal` (untracked dir = 1 entry) under `git advisory (trunk=...)`. Advisories never authorize cleanup; `cw new --worktree` records the worktree, `cw set ... status=closed` warns if worktree/branch remains, and weekly consolidation raises them with you.
- **Approval gate, creation & output paths**:
  - `cw start` gates tasks (user approval + approved/running/blocked) and worker child steps (same parent status); advisor steps, standalone steps, and seats bypass.
  - New outputs default to `output/<project>/<yyyymmdd>/<task>/`; optional `cowork-outputs: <template>` outside the marked `AGENTS.md` block overrides it with `{project}`, `{yyyymmdd}`, `{task}` (`cw start` prints resolved default). Declared layouts take precedence without moving files; a Brief-named path always wins.
  - `cw new` refuses retired `seat: research` and non-coordinator `COWORK_SEAT` (unset allowed). Pass `--title` at `cw new` (plain words, no commit IDs/paths/labels) and set `result=` at close (what came out and whether usable; closing stamps `closed_on` and prints a copyable `cw set` hint if `result` is missing; `title`/`result` reject whitespace before `#`). `templates/task.md` includes blank `title:`, `result:`, `args: -`, `session: -` without inline comments or trailing branch parenthetical; legacy `size:` and `## Debrief` remain readable. Edit headers with `cw set`.
- **Closing records & terminal handling**:
  - `cw set <taskfile> status=closed` kills and removes a live worker terminal (`hc kill`, `hc rm`) with a timestamped State entry; `not_found` needs no action or receipt.
  - Refuses unchanged if terminal is working or reports are undelivered/queued/unread; `--ack` (only with `status=closed`, coordinator guard) acks delivered reports and closes atomically after shutdown (still refusing `undelivered`/`queued`, active monitors, held coordinator rows, working terminals, and missing `--user-approved`; aborts unchanged if a new/repeated report arrives mid-close) and prints newly acked `REPORT (read)` plus non-placeholder `Wrap-up:` lines.
  - `--keep-terminal` skips terminal handling; `wrap-up` never touches terminals. Coordinator terminals stay open with a consent reminder unless `--user-approved` is passed. `cw status` flags `! closed, live terminal`. Seat lifetimes stay as configured.
- **Generated `INDEX.md` & monthly archives**:
  - `cw index` generates `cowork/projects/<project>/INDEX.md` (`Open tasks`: `What | Status | Record`; `Recently closed`: up to 30 most recent closed tasks by `closed_on` or folder date as `Date | What | Result | Record`; monthly archive links for older closed tasks, closed orphan steps, and closed seats; open orphan steps; active seats on one line) and `cowork/projects/<project>/index/<yyyymm>.md`.
  - Generated pages start with a generated-by comment; `cw index` never replaces a symlink or an existing month page it did not write (an older `INDEX.md` without the comment is replaced). **If a month page cannot be written, its records stay reachable from `INDEX.md`.**
  - Links use `<yyyymmdd>/<task>.md` plus existing `output/<project>/<yyyymmdd>/<task>/summary.md` in backticks; child steps link under their parent. Missing `title`/`result` falls back to the first `Goal` sentence or first `Result`/`结果` line in `Wrap-up` (`<=100` chars including `…`), else `—`. Invalid date folders skip with a note (validated by `cw lint`). Hand-written project READMEs are preserved and link to `INDEX.md`, as does the overview; `project new` and fresh `init` (`_misc`) seed `INDEX.md`; generated index files are excluded from lint header, length, and duplicate checks.

## Records layout and Git workflow

- Records live at `cowork/projects/<project>/<yyyymmdd>/<task>.md` (task's project, else parent's, else `_misc`, including seats and standalone discussions; steps share their parent's folder) and never move.
- `cw new` refuses any name already used that day anywhere in `projects/`; `project:` is immutable (`cw set project` refuses). Parents resolve across folders: same day first, else latest matching name. Locks and report targets use `yyyymmdd/<task>` identities. Project decisions and closed Plan rows roll verbatim into `history.md` beside each project README; lessons and locks keep their layout.
- `cw index` generates each project's `INDEX.md` (open tasks and 30 recently closed tasks with titles and results) and monthly `index/<yyyymm>.md` pages (if a month page cannot be written, its records stay reachable from `INDEX.md`), preserving hand-written `README.md` files and replacing hand-kept output lists. Fresh init and project creation seed these indexes.
- **Output path resolution**: a Brief-named output path always wins; else `AGENTS.md`'s optional `cowork-outputs: <template>` line outside the marked block (`{project}`, `{yyyymmdd}`, `{task}`, e.g. `output/{yyyymmdd}/{task}/`; `_misc` applies only where the layout names no folder for project-less work); else `output/<project>/<yyyymmdd>/<task>/` (`<project>` from task, parent, else `_misc`; project names never contain `_`). Launch prompts show the default in the main checkout via `COWORK_ROOT`. Ignored evidence is local and needs your own backup policy.

| Path | Contents | Fresh-install tracking | Durable evidence |
|---|---|---|---|
| `docs/` | Living guides, designs, accepted conclusions | Tracked | Yes |
| `docs/plans/<project>/` | Numbered plans (`<=25`-line Plan Head) and long Briefs with a static README index per folder | Tracked | Yes |
| `docs/archive/` | Dated rollups of superseded prose | Tracked | Yes |
| `cowork/` | Project-grouped records, seats, locks, lessons | Ignored | Yes, local records |
| `output/<project>/<yyyymmdd>/<task>/` | Results, audit findings, logs, rolled-up `log.md` | Ignored | Yes; protect cited paths |
| `.scratch/` | Host-local operational receipts and scheduler files | Ignored | Operational receipts only |
| `.tmp/` | Disposable clones, sandboxes, probes | Ignored | No; export needed evidence first |
| `.worktrees/` | Optional isolated checkouts | Ignored | No; remove in the merge step before closure |

### Git workflow

- `cw start` enforces the task/parent approval gate; `cw new --worktree` creates `.worktrees/<task>` and a task branch while keeping records in the main checkout via `COWORK_ROOT`. See [review and Git rules](../skills/cowork/SKILL.md#escalation-and-review) and [seat Git rules](../skills/cowork-worker/SKILL.md#git-and-code).
- Keep one trunk and use other branches only for short-lived steps. The coordinator checks Git status before dispatch, commits each accepted step with explicit paths, verifies the staged list, and defaults to a `<task>: ` prefix unless `AGENTS.md` says otherwise.
- Publish only via the remote/branch or tool authorized in project Decisions or `AGENTS.md`; other paths, force pushes, and history rewrites need user approval.
- Seats work only in the project root or their assigned `.worktrees/<task>`, never agent-app worktrees or ad-hoc checkouts (projects may document remote review-tree locations). Prefer `git archive` for review or publication copies.
- Merge and remove a task worktree and its branch in the same step before closing; Wrap-up records removal or why each remains, and Handover lists uncommitted paths with owner tasks.

## Project docs layout and restructuring

**Summary.** Docs answer ten roles (four core: plans, results, implementation, archive; the rest on demand). A project declares its role -> path map in `docs/README.md` ([template](../templates/docs-readme.md)) without moving files. Long or growing ordinary docs open with a ~5-line `Summary` and active plans open with a `<=25`-line (`<=1 KiB`) Plan Head, while short notes and signed frozen sub-plans stay untouched (see [Folder rules and page types](#folder-rules-and-page-types)). Optional once a project has three or more doc folders; keep the project's declared layout and on-disk casing.

### Roles and paths

| Tier | Role | Default path | Rule |
|---|---|---|---|
| core | plans / tasks | `docs/plans/<project>/[<line>/]` | Active L2 Plan Head (`<=25` lines / `<=1 KiB`: `Status:`, `## Key Conclusions`, sole `## Subgoals` table); static folder README; signed sub-plans frozen. |
| core | results / readouts | `docs/results/<line>/` | Readouts and registries below; executed evidence stays in `output/<project>/<yyyymmdd>/<task>/`. |
| core | implementation | `docs/implementation/` | How it is built and run; standing guides in `docs/instructions/`; module specs may stay next to code. |
| core | archive | `docs/archive/` | Superseded prose (an existing `history/` or per-folder `archive/` also counts). |
| on demand | background | `docs/background/<topic>/` | Literature and problem setting; PDFs stay local. |
| on demand | ideas | `docs/ideas/<line>/` | Owner: coordinator or discussion seat; user-authored notes stay the user's. |
| on demand | products | `docs/manuscripts/`, `docs/talks/` | What leaves the project; never named `outputs` (clashes with `output/`). |
| on demand | personal notes | `docs/notes/<person>/` | Daily notes and drafts, may be local-only; may link out, framework docs never link in. |
| not folders | decisions | `cowork/projects/<name>/README.md`; durable in tracked plans / `docs/STATUS.md` | Authorizations/locks in project README (coordinator); durable science/design in tracked docs. |
| not folders | entry | `docs/README.md` (+ optional `STATUS.md`, `AGENTS.md`) | Holds the role -> path map. |

Small projects start from plans and results; research projects promote ideas to core. A role may list several paths or be marked local-only (untracked) in the map; tracked docs do not link into local-only paths. `cw init` creates only `docs/plans/`; create other folders on first use.

### Folder rules and page types

1. Second level by line or topic; each folder has a static `README.md` index (one line per file, `| # | Plan | Brief | Scope |` for plans, no live status column or counters); split above ~15 files (advisory).
2. A file lives in the role of its main purpose; link from other roles instead of copying. Each number has one home; other pages give the conclusion and a link. Explain each label where it first appears.
3. **Head / Summary first**: ordinary docs open with a ~5-line `Summary` (what it is, conclusion/state, where details are) and active plans open with a `<=25`-line (`<=1 KiB`) Plan Head; signed sub-plans stay frozen. Docs over ~100 lines add a short TOC. Compatible with line-1 authority badges (`Sole Authority` / `Reference` / `Superseded by <path>`), custom layers (`directions/` or synthesis docs), on-disk casing (`Docs/`), and per-file named writers.
4. **Readout** (`docs/results/<line>/<yyyymmdd>-<slug>.md`): self-contained without `output/` (distilled public form of a fuller synthesis, not a replacement). Headings (English): `Summary`, `Question`, `Setup` (commit, config, data), `Result` (table), `Conclusion`, `Evidence` (backticked paths); content may use project language.
5. **Registry / ledger** (findings, tested options, inventories): `Summary` (scope, headline) plus `ID | Status | one-line entry | Evidence`. IDs are never reused; status changes carry dated notes.
6. **Plan doc** (`NNN-<slug>.md`): opens with an L2 Plan Head (`<=25` lines / `<=1 KiB`) containing `Status: draft | ready-for-brief | briefed | done | superseded | frozen`, `## Key Conclusions` (`Useful` / `Useless (anti-retry)` / `Excluded`, protocol boundary + backticked evidence), and the sole `## Subgoals` table (`| # | Subgoal | Status | Key Result / Evidence |`) — or `Summary` on legacy/light plans — followed by body (question, arms, outcome -> implication).
   - Optional `## Decisions` (science/design only, dated + evidence; coordinator adds one link line in project Decisions instead of copying; operational authorizations stay in project Decisions). Signed sub-plans stay frozen snapshots cited by later Briefs.

### Adopt without migration

An existing project does not move files to match defaults: it lists its own paths in `docs/README.md`. Example (a research project; moves come from its own restructure task):

| Role | Path |
|---|---|
| plans | `Docs/plans/` |
| results | `Docs/results/` (registries; index in Chinese, a project choice) |
| implementation | `Docs/instructions/`; `Docs/deployment-notes/<line>/` (scripted moves) |
| archive | `Docs/arc/` with `PATHMAP.tsv`; `handoff/`, `history/`, the personal-notes git bundle |
| background | `Docs/background/` (tracked), `Docs/papers/` (local-only) |
| ideas | `Docs/ideas/` (tracked) |
| products | `Docs/deliverables/` (local-only; avoids the `output/` clash) |
| personal notes | `Docs/private/` (local-only daily notes); `personal-notes/` (~275-280 files, 26 MB, own git) dissolved |
| decisions | project Decisions plus `Docs/decisions/` (README, `labels.md`, `discussions/`) |
| agent analyses | `Docs/notes/` sorted by content: discussions -> `decisions/discussions/`; code-review -> implementation; chat-exports -> archive; prior reports -> `background/prior-findings/` |

A fresh project uses the defaults above.

### Entry points and ownership

- The kit's 4-line marked `AGENTS.md` block (`<!-- agent-co-work:begin v2 -->` ... `<!-- agent-co-work:end -->`) points to `cowork/` (`seats.tsv`), states launch-name/ownership/`cowork/cw report` basics, and routes seats to load `cowork` or their launch skill at start and after compaction, resume, or handover.
- Keep a short "Read before doing" routing table in root `AGENTS.md` outside the marked block, pointing to existing owning guides rather than duplicating rules:

| Before doing | Read |
|---|---|
| Change implementation or tests | The owning module's spec and any nested `AGENTS.md` |
| Write or restructure documentation | `docs/AGENTS.md` and `docs/README.md` |
| Use a shared environment | The relevant guide in `docs/instructions/` |
| Resume a project | `docs/STATUS.md` for durable state; `cowork/projects/<name>/README.md` for live work |

- Limit `CLAUDE.md` to `@AGENTS.md` plus Claude-only notes; nested `CLAUDE.md` may import its adjacent `AGENTS.md` without duplicating shared rules.
- `docs/README.md`: thin folder/scope index without drifting live counters.
- `docs/AGENTS.md`: documentation-only writing, ownership, and layout rules routed from root.
- `docs/STATUS.md`: optional short milestone state, 1–2 hop links to active Plans, and durable conclusions (`<=45` lines; roll older snapshots into history). Operational hub `cowork/projects/<name>/README.md` owns live Plan, seats, locks, and authorizations; never duplicate task State or logs in tracked docs.
- `docs/instructions/`: group standing guides when there are three or more; a single guide can stay directly under `docs/`.
- The coordinator integrates shared living indexes from worker deltas at milestones/Wrap-up; standing rule changes need user approval. Use `docs/archive/` (or existing `history/` / per-folder `archive/`) for superseded prose; move old text word for word and verify every line before shortening; never rewrite old records or evidence. Operational decisions and closed Plan rows roll into `cowork/projects/<name>/history.md`.

### Tracked and local-only docs

- Track living guides and durable conclusions, not private materials or generated artifacts. Use whole-directory ignores for wholly local subtrees (including nested repos) or leaf/extension ignores for mixed trees; keep choices project-specific.
- Tracked docs must not live-link into gitignored `cowork/` or `output/`: distill conclusions into tracked docs and cite local paths in backticks. Match ignore and transfer exclusions; never assume an ignored file exists in another clone.
- Keep editor session state (e.g. `.obsidian/workspace.json`) untracked to avoid stale paths and churn; share only deliberate stable settings. Ignore rules are not retroactive for tracked files.

### Restructure an existing layout in two phases

Treat a restructure as its own approved task, not incidental cleanup.

**Phase A — read-only proposal and approval gate**

1. Inventory the union of `git ls-files -z` and on-disk untracked/ignored files in scope (including local binaries). Classify living docs, frozen prose, and immutable executed evidence (evidence stays in place).
2. Check Unicode normalization, case-insensitive destination collisions (including retained paths), and intended ignore status via `git check-ignore --no-index --stdin -z`. Deliver two-column `mapping.tsv` (old path, new path) and draft entry docs.
3. Stop with `BLOCKED:` for user approval of the mapping and completion of conflicting tasks. Move nothing during Phase A.

**Phase B — execution and verification**

1. Re-snapshot the inventory, resolve new files/drift against the approved mapping, and check `lsof` for open files/editor locks (defer affected files until closed and re-hash before moving).
2. Capture a pre-move SHA-256 manifest and link-check baseline. Move on the same volume with `mv` (never `git mv`, so workers do not stage); coordinator later stages explicit old and new paths for Git rename detection.
3. Rewrite relative Markdown, wiki, HTML, and script references only in living docs (old-source -> mapped target -> new-source, preserving directory targets and anchors). Keep frozen originals/archives byte-identical and evidence at original paths. In Obsidian vaults, keep basenames unchanged and unique and rewrite only path-qualified wikilinks.
4. Verify post-move SHA-256 parity for unchanged/frozen files (including ignored files), run a case-strict read-only link checker (zero broken links in living docs; frozen/evidence byte-identical with broken old links indexed), and check destination ignore status.
5. Commit `<yyyymmdd>-layout-map.tsv` (or `PATHMAP.tsv`) and `<yyyymmdd>-frozen-links.tsv` in the prose archive. Keep temporary hashes, diffs, and check scripts in the task's `output/`. Note stale editor session paths and reopen moved docs.

## Coordinator handover

- `coordinator.addr` is an address table: `*` receives `_misc`, project-less, and unassigned-project reports and owns upgrades, `seats.tsv`, the `AGENTS.md` block, distilled lessons, `cw index`, and forced stale-lock recovery. Project rows override `*` (`cw project new` copies `*`); one terminal may hold several rows. `cw index` lists all rows; `cw status` flags rows without a live non-closed coordinator seat.
- **Read-only pack (`cw handover pack`)**: run `cowork/cw handover pack [--from <record-or-id>]` anytime to see held rows, outgoing State/Handover (filtering generated launch/reason lines), status board, live terminals/locks, optional shared `Status doc` (`docs/STATUS.md` or `Docs/STATUS.md`, <=25 lines / 1.5 KiB, once per root), and filtered `Git:` status (omitting `cowork/`, `output/`, `.scratch/`, `.tmp/`).
  - Per held project, it shows `Direction` + `Must read:` links (`(missing)` marked), up to 8 active `Plan` rows (+ omitted count/`README.md` pointer), and last 3 `Decisions` (+ omitted count/pointer). `--accept` omits `Screen:` when outgoing `## Handover` has a real non-placeholder summary; `pack`, `adopt`, or missing summaries keep up to 40 live screen lines.
- **Outgoing summary & successor boot**: write `## Handover` in the 4-part format (`Now`, `Active`, `Open decisions`, `Next & guardrails`, <=12 lines; lint soft cap 20; cite overflow in outputs), tracking answered vs pending user-reply evidence separately from `cw ack` watermarks (e.g. `task#N accepted, user reply pending`) and citing the active `Plan Head` (`<=25` lines).
  - Successors boot from the `--accept` pack + active `Plan Head` + `cw check --compact` for gaps, skipping routine repeat `pack`, full `README`, setup-skill reloads, or bulk closed-record reads.
- **Compaction vs handover**: never self-poll `hc read --lines 0` per wake; prefer `/compact` on the same CLI (`cw compact` for `claude`/`agy` before a long gap; user `/compact` on Codex) over cold handover (see [cowork-seat](../skills/cowork-seat/SKILL.md) steps 6-7). For immediate handover, run `cw handover context` (same seat), `cw handover tokens` (toggle seat), or `cw handover project <name>` (split one project); immutable `handover:` frontmatter records scope.
- **Accepting handover (`cw handover --accept`)**: transfers matching rows under the address-table lock, updates terminal/status, commits acceptance in `Receipts`, and skips predecessor notification by default (`[no-notify]`; `--notify` opts in, mutually exclusive with `--no-notify`). Re-running `--accept` on an already-accepted successor is a strict read-only replay. Restate the summary conclusion-first to the user and continue.
- **Resume an exited worker or discussion seat (`cw start --resume <taskfile>`)**:
  - Reopens an exited `discussion` seat or mid-task worker in its original conversation (cold cache), reuses the old terminal name if free, sends `Check State and undelivered reports, then wait.`, records `TERMINAL resume <old> -> <new> (<session>)` in `State`, and never falls back to a fresh conversation or retries on early exit.
  - Uses a complete valid two-line exit footer (`claude`/`codex`/`agy`) even when different from saved `session:` (with stderr warning), falls back to optional `session: <agent>:<id>` when there is no footer, and refuses without scanning past when the last session line is incomplete or bare and does not name the saved ID.
  - `session:` is assigned on fresh `claude` launches (`--session-id`) and captured on `cw report`, `cw lock`, `cw rebind`, and `cw handover` from the single nonempty CLI ID env var for the main conversation only (`agy` root match, `codex` rollout `source == "cli"`), skipping ambiguous envs and conflicting explicit `agent:` overrides; quiet discussion seats run `cw report --fyi "started; <taskfile>"` once after greeting. Plain `cw start` on an exited `running`/`blocked` record with saved `session:` prints a stderr hint suggesting `--resume`.
  - **Refusals**: retired `seat: research`, coordinator seats (resume by hand + `cw rebind`), `draft`/`wrap-up`/`closed` records, missing terminal ID, `session:` adapter mismatch, live terminals, transport errors/unverifiable state (only explicit `not_found` proves removal), incomplete/bare last session line not matching saved ID, missing ID in footer and header (bare `Session ID:` cannot supply an ID), conflicting extra CLI `args`, duplicate open records or live argv (`hc ls` + `hc get`), in-progress resume lease, and concurrent edits.
  - **Limits**: without a valid footer, `not_found` needs a saved `session:` ID; manual interactive pickers without an ID in argv (and no matching open record) are invisible to live duplicate checks; a reset followed by old-terminal removal before capture can leave an older saved ID.
- **Rebinding after terminal death (`cw rebind [taskfile]`)**: for a coordinator whose terminal exited (`finished` or `not_found` — never `live`, even if idle), resume the CLI by hand in a new Herdr tab and run `cowork/cw rebind [taskfile]` inside the resumed shell (clearing stale `COWORK_TASK` via `unset COWORK_TASK` if inherited).
  - Omitting `taskfile` resolves the sole non-closed coordinator holding rows; explicit path also supports non-closed `discussion` (and legacy `research`) steps holding zero rows. It updates `terminal:`, captures `session:`, appends UTC `TERMINAL rebind <old> -> <new>` (status unchanged), transfers held rows with commit-point rollback, syncs tab/conversation name best-effort, and warns if an active monitor targets the old terminal. Recheck full `cw status` and resend undelivered items afterward.
- **Cold takeover (`cw handover adopt`)**: paste [cold-takeover prompt](../templates/adopt-prompt.txt) into a fresh Herdr tab to take over an idle/finished/missing coordinator without waking it. `cw handover adopt [--from <record>] [--project <name>] [--seat coordinator|coordinator-alt]` is coordinator-only: creates the successor record, transfers rows under lock, records skipped acceptance, inherits outgoing seat by default, and prints the pack.
  - If the old terminal is live and working, ask the user to stop it first; closing it later needs user consent. (Live `discussion` seats use their existing tab or handover.)
- **Successor folder & closure**: successor goes in the sole held named project, or `_misc` for zero or multiple named projects (single-project transfer uses that project). A coordinator record can close once it holds no rows.

## Without Herdr

- Without `HC_TERMINAL_ID`, `cw init --apply` sets `cowork/coordinator.addr` to `* - -`; record commands (`project new`, `new`, `set`, `seat set`, `index`, `lessons`, `lint`, lock state changes) work offline.
- `cowork/cw start <taskfile>` (or `--print` anytime) prints exact `hc` launch commands without launching or editing records.
- `cowork/cw check <taskfile>` (raw) prints `hc get` command/status (even for `-` or `not_found`), last 3 `State` lines, and up to 10 non-placeholder `Wrap-up` lines (`... (truncated)` when longer; never `Brief` or `Receipts`). `--compact` returns a read-only `<= 1 KiB` summary (identity, recorded/observed state, blockers/errors, last work line, pending receipt IDs/destinations, first result/evidence line, overflow + source path).
- `cowork/cw status` lists active assigned terminals, uncovered open records (approved unstarted steps, offline records), and unresolved report receipts, reporting `Herdr unavailable` while still flagging `BLOCKED:` in `State`, `.inbox/` orphan/invalid/unavailable anomalies (`! `, read-only without creating `.inbox/`), undelivered peer destinations, and stale lock holders.
- `cw status` opens with `Needs you` (drafts/Wrap-ups awaiting you, BLOCKED records; warns above 3), `Needs coordinator` (unread/undelivered reports with peer destinations, `! closed, live terminal`, stale lock holders, `queued report` with `! watcher stopped` and `! ` `.inbox/` anomalies), `Running` (latest non-receipt State line; `running >1d; hand over at next natural break` at >=2 calendar days), uncovered open records, and `Details:`.
- `Details` includes a read-only `Observed:` capacity row (`roots`, `standalone`, `seats`, `unknown_terminals`, `worktrees`, `locks`, `native_helpers=unmeasured`; `Limits` stays sole authority). Use `cowork/cw status --compact` routinely (non-empty summary sections + `! `, `lock `, `Observed:` lines, or `Status: OK`; no `>12h` hint) and plain `cw status` for full diagnostics. Put disposable fixtures in `.tmp/<task>/`.
- `cowork/cw report` appends `REPORT (undelivered): ...` to `State`, prints a `Relay to coordinator:` line, and exits 1. Handover launches and transfers require `HC_TERMINAL_ID`; read-only `pack` works offline.

## Runtime prompt notifications

- A successful live launch starts one watcher in the caller's Herdr space, observing assigned terminals from this root across spaces.
- **Idle-safe `.inbox/` & unified alert gating**: queued `cw report` items in `cowork/.inbox/`, coordinator-bound watcher alerts (`blocked`, `error`/`finished`, `idle`, lock stalls), `monitor` unavailable-target alerts, and `cw lock release`/`expect` notices share one per-destination idle-safe gate so nothing steers a `working` or `blocked` target.
- **Queue flushing**: queued items flush after a `2.5–3.0 s` settle in `idle`/`done` (`hc send --if idle` when `idle`), re-resolving logical targets across handover/rebind (cancelling and rerouting held sends if recipient changes via handover, rebind, or close; ~15 s grace before `REPORT (undelivered)`), joining `N >= 2` items onto one line separated by ` || ` (`[cw inbox] <N> updates: ...`), deduplicating repeats, evaluating pending FYIs at flush time, and atomically writing `REPORT (delivered)` + unlinking the `.inbox/` file.
- **Debounces & alerts**:
  - Blocked prompts wait 2.5 s (and any `agy` auto-answer), deduplicate by `(tid, dest, fingerprint)` (cleared on `idle`/`done`/`finished`/`error`/removal), hold while `dest` is busy, and coalesce surviving alerts per `dest` for 3.0 s (single vs batched `N >= 2`). Exits/errors wait 1.5 s.
  - Idle alerts wait 12 s after a turn and suppress completely if the turn gained any **recorded** supported receipt or lock notice (`REPORT (<outcome>): ...`, `REPORT to <dest> (<outcome>): ...`, `LOCK <resource> (released|expected)...`, or timestamped legacy notices; direct `cw lock expect` writes no State line) — excluding `fyi`, `carried`, `REPORT (read)`, and arbitrary prose bullets (e.g. `- REPORT coverage pending`) so a peer handoff (`cw report --to <peer>`) suppresses idle only for that turn without hiding later alerts.
  - Unread coordinator/failed reports (`coordinator_pending`), `queued` reports, active `cw monitor`, startup windows, and coordinator/discussion (or legacy `research`) seats also skip idle alerts. Otherwise the watcher sends pending FYIs once (`REPORT (carried)`) or `idle without a report`.
  - Usage-limit stops surface through existing `idle`/`error` alerts (no screen-scraped auto-resume).
  - Lock-stall timer alerts the project coordinator once per episode if a holder sits idle >=10 m (unless an active `cw monitor` covers it) or a free lock keeps `next` >=10 m.
- When a live watcher is running (and `COWORK_NO_WATCH != 1`), `cw start` passes `--no-notify` to short seats to avoid duplicate parent notes. At runtime the watcher auto-allows only `agy`'s exact plain `cowork/cw` menu; Codex runtime auto-keying stays deferred (see [Troubleshooting](#troubleshooting)).
- **Modes & watcher restart**: use `cw watch start --notify-only` for manual decisions and stop an existing watcher before changing modes or upgrading. The watcher advertises one release marker in `.watch.lock`; restart the watcher when `cw status` asks for it (`cw watch start` and `cw monitor add` print the same one-line warning without auto-restarting): run `cowork/cw watch stop` then `cowork/cw watch start` (preserving `--notify-only` if active) for managed watchers, or interrupt and restart foreground watchers manually. Set `COWORK_NO_WATCH=1` to skip auto-start.
- **`cw compact`**: a `claude` or `agy` coordinator records one request during its turn; after the turn ends, a restarted watcher types `/compact` only into an empty prompt with no message waiting. Anything else, or a watcher restart, drops it with one line (Codex is refused).
- **Message delivery & `draft_wait`**: `hc` holds automatic messages while someone types for `draft_wait` s after the last key (`60` default, `180` recommended in `~/.config/herdr-core/config.toml`), then submits the draft with the message. Send or clear a draft before leaving.
- **Send timeouts**: `cw` waits <=210 s; `cw report` waits 45 s then queues when a current watcher is running; `--urgent` never queues (timeout exits 1 as unconfirmed). A changed recipient cancels a held watcher send and reroutes; see [Upgrade details](#upgrade-details).

## Scheduled job checks

- Workers must not run short-interval `sleep`/`ssh`/`wait` polling loops for detached/remote jobs `>3-5m`: launch detached, register `cw monitor add` — preferring `--on-file <flag>` when a completion/error flag can be written, or ETA-based cadence (`<30m` -> `10-15m` or one blocking wait; `30m-2h` -> `30m`; `>2h` -> `1h-2h` or `--on-file`; reserve `10m` strictly for the final `<=90m` bounded by `--until`) — and end the turn. On wake, inspect job status/log tail only and end turn if unchanged.
- **Committed entry+config & `--on-file` bridge**: compute jobs run via committed project entry+config with soft task budgets (no per-run packages, seals, wrappers, or GO tickets) and may publish a run-specific local trigger flag atomically. Register `cw monitor add <taskfile> --on-file <fresh-path>` before the flag can appear (omitting `--every` keeps a `1h` liveness fallback). The flag signals inspection only — always verify real exit status and evidence and run `cw monitor rm <taskfile>` before closing.
- **Managing monitors**: `cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` requires at least `--every` or `--on-file` (`--on-file` rejects pre-existing files, symlinks, non-directory ancestors, or outside-root paths; durations accept positive `s/m/h/d` up to 3650d; `--until` is a future timezone-aware ISO 8601 exclusive hard stop; `--target` overrides terminal; re-running `add` replaces omitted options).
- **Short-interval guardrail**: `--every < 20m` over an unbounded or `>90m` window warns on stderr and appends ` ! short interval` in `cw monitor ls`, `cw status`, and `cw handover pack`.
- **Worker-only scope & removal**: `cw monitor` refuses coordinator/chat seats (including `away.md`), coordinator/chat targets, `wrap-up`/`closed`/`blocked` tasks, and State-only `BLOCKED:` (`UNBLOCKED:` clears it). Use `cw monitor ls` to inspect and `cw monitor rm <taskfile>` to remove before closing (even for expired/paused/stopped schedules and `--keep-terminal`), serialized via a per-task `.lock` in `cowork/.monitors/` (`close in progress` if close wins).
- **Schedule storage & pause rules**: schedules live in `cowork/.monitors/<yyyymmdd>-<task>.json`, log in `State`, and start `cw watch` if needed (startup failure leaves the schedule installed with recovery steps; see [Runtime prompt notifications](#runtime-prompt-notifications) for watcher restart).
  - The watcher checks deadlines and `--on-file` independently of terminal events, coalescing downtime and checking `--until` first. Ineligible tasks (`blocked`, State `BLOCKED:`, `wrap-up`, `closed`) silently pause/stop with zero `hc` calls or `monitor.log` writes while staying installed for close protection and recovery.
- **Wake delivery & status labels**: ready `idle`/`done` targets receive lean check or one-shot `--on-file` wakes (`--if idle` when `idle`, advancing `next_due` by `every`); busy/error targets skip (`--on-file` retries after 30 s); finished/missing targets alert the coordinator once via `.inbox/` (`--on-file` backs off to `next_due`).
  - Claimed checks log to `monitor.log` in default outputs. Listings label schedules `active`, `expired`, `paused (blocked)`, `stopped (wrap-up|closed)`, or `inactive (<reason>)`, show `; on-file <rel>` (`(fired)` when fired), and flag `! watcher stopped` when down. The watcher sends reminders; the seat checks the job.

## Offline telemetry and benchmark protocol

Before enabling bounded read-only helpers by default or promoting telemetry into `cw`, evaluate matched runs offline with the **source-repository-only** stdlib pilot `tools/cw-stats` (`tools/cw-stats --events <redacted.jsonl> [--events <more.jsonl> ...] [--json]`; `--json` emits compact JSON; tested by `tools/test_cw_stats.py`; `tools/` is excluded from public kit exports). No daemon, live scraping, runtime hook, or external dependency; promote to `cw stats` only after two independent exporters agree on the same fixtures.

- **Normalized redacted event schema**: defined by `tools/cw-stats --help` and `tools/test_cw_stats.py`:
  - **Required**: globally unique `event_id`, `timestamp`, `cli`, `scenario`, `arm` (`cw_only|native_only|hybrid`), `model`, `run`, `session_id`.
  - **Optional**: `task_id`, `parent_id`, `revision`, `role`, `operation`, single-assignment `phase` (`work` | `context` | `communications` | `management` | `audit` | `monitor` | `handover` | `unknown`), `elapsed_s`, `artifact_digest`, `evidence_ptr`, `user_intervention_reason`, `token_deltas` or cumulative `token_totals`, `resource_interval`, `recovery`, `outcome` (`accepted` | `failed` | `reworked` | `rejected`).
  - **Booleans**: `productive`, `verified` (coordinator `decision`/`synthesis`/`acceptance`/`dispatch` calls), `independent_check`, `evidence_resolved` (required on `operation=finding` rows for traceability), `child_inclusive`, `sequential_fallback`, `ineligible_safety`.
  - **Invariants**: deduplicates by `event_id` (preserving exclusions), differences cumulative totals per `session_id` (rejecting negative deltas), excludes `child_inclusive: true` rollups when summing children (keeping fully excluded arms missing rather than zero), rejects raw prompts and credential-like values, and reports `unknown` counts and metric `coverage` explicitly (`null` when unmeasured).
- **Three frozen benchmark scenarios** (identical frozen inputs, isolated copies, synthetic jobs; never rerun accepted work): **Short locator/count** (exact answer + citation vs sequential baseline), **Medium two-module change** (planted regression, same oracle, diff boundary, independent acceptance, rework count), and **Long unattended replay** (delayed completion, lock contention, forced coordinator restart: zero double launches, correct owner, all pending decisions recovered, zero duplicate user replies; never waive real Red gates).
- **Arms & matched comparison**: compare `cw_only`, `native_only` (safe fixtures only; unsupported safety functions marked `ineligible_safety`), and `hybrid` (durable seats + authorized helpers), labeling `sequential_fallback` and `ineligible_safety` separately. Within each CLI (`Claude`, `Codex`, `AGY`), hold model/effort, permissions, budget, initial cache state, and fixtures fixed; rotate arm order across three paired seeds after a smoke pass; report paired medians, min..max ranges, failures, and missing data separately per CLI.
- **Metrics**: track total tokens (`input_incl_cache + output`), `fresh_input`, cache hit rate (`cache_read / eligible_input`), per-phase `<phase>_tokens`/`<phase>_calls`, mean boot tokens/time, coordinator effective share (`verified` calls), and duplicate `read`/`write`/`run` share on unchanged inputs (excluding `independent_check`).
  - Also track user interventions by reason, `accepted/attempted`, `reworked/attempted`, wall time and tokens per accepted result, finding traceability (`evidence_resolved`), resource utilization (`useful busy / allocated available`), wake latency/idle gap, and recovery (`time_to_first_action_s`, `recovered / expected`).
- **Promotion bar**: promote only with equal safety, traceability, and acceptance, zero missed directives or cap breaches, and a repeatable latency or fresh-token benefit without material regression elsewhere; otherwise keep `0` helpers by default.

## Troubleshooting

- **Cross-project `COWORK_ROOT`**: invoking another project's `cowork/cw` with this variable set stops before reading or changing its records. Pass `--root` or unset `COWORK_ROOT`; registered worktrees of the configured project are accepted.
- **Recovering an exited seat or wrong terminal identity**:
  - To reopen an exited `discussion` seat or mid-task worker in its original conversation (cold cache), run `cowork/cw start --resume <taskfile>` (see [Coordinator handover](#coordinator-handover) for refusals and limits).
  - For a coordinator whose old terminal exited (`finished` or `not_found`), resume by hand in a new Herdr tab and run `cowork/cw rebind` (or `cowork/cw rebind <taskfile>`, which also supports `discussion` and legacy `research` steps) inside the resumed shell — run `unset COWORK_TASK` first if inherited — then recheck `cowork/cw status` and resend undelivered items.
  - If a live session runs tools with another session's `HC_TERMINAL_ID`, check `echo $HC_TERMINAL_ID` against `cowork/coordinator.addr` and pin it (e.g. `HC_TERMINAL_ID=t22 cowork/cw start <taskfile>`), or use `cowork/cw handover adopt` from a fresh tab to replace a live-idle coordinator. Callers without `COWORK_TASK` are checked before `start`, `lock next`, coordinator `lock take` / `release --force`, `handover context|tokens`, `set --ack`, and `seat set`; seat callers, `handover --accept`, `report`, and offline mode are unaffected.
- **Trust and permission prompts**: `cw start` and `cw handover` call `cw approve` only for (a) a folder-trust prompt matching the exact project root (or task worktree during `cw start`), or (b) an `agy` permission prompt for plain `cowork/cw ...` ("always allow in this conversation"). Standalone `cw approve` stays root-only (no sibling folders); unmatched/repeated prompts exit 2 with the screen tail (inspect via `hc read <t> --lines 0` or run `cowork/cw approve <t>`).
  - Startup exception: on Codex launch, Codex's exact `Update available` menu (`Update now` / `Skip` / `Skip until next version`) gets `Skip` once and a `startup: skipped codex update prompt` State line.
- **Permission prompts for commands in the Brief**: when a Herdr-started seat stops on a permission prompt for a command inside its approved Brief (including writes to a user-named folder outside the project), the user pre-approved (2026-12-02) selecting the session or safe command-prefix option ("Yes, and always allow in this conversation", or Codex's specific safe command-prefix option) after reading the screen.
  - **Never approve shell-wrapper prefixes (`zsh -c`, `bash -c`, `sh -c`, or `/bin/zsh -lc`)**, which would bypass the gate. Git writes, destructive/deletion commands, pushes/publication, out-of-Brief commands, and risky/unrecognized prompts still go to the user.
- **Codex command shapes & approval noise**: run `cowork/cw` standalone (no `&&`, `;`, `|` chains) and prefer simple single commands so Codex does not wrap in `/bin/zsh -lc ...`, breaking `~/.codex/rules/default.rules` and session-prefix matching. Codex runtime auto-keying in `cw watch` stays deferred; standalone commands, safe prefix rules, and watcher deduplication + 3.0 s batching keep approvals quiet safely.
- **Codex start exits with an account error**: on early exit while the task is known undelivered, `cw start` prints the screen tail, removes the failed terminal, and relaunches once with the same name under the original 120 s deadline. A second early exit (or cleanup failure) prints the tail and stops without editing headers; inspect the tail (and `hc read <name> --lines 0`), check Codex login/account status, and rerun `cowork/cw start <taskfile>`. Delivered/ambiguous starts and `cw handover` never auto-relaunch.
- **Nested projects asking about external `CLAUDE.md` imports**: `cw init` adds `@AGENTS.md` to `CLAUDE.md`. Where Claude Code asks whether to allow external `CLAUDE.md` imports, `cw approve` intentionally exits 2 with the screen tail; confirm or decline manually in Herdr.
- **agy status lag**: Herdr can report `agy` as `done` before generation finishes. Wait for `cw report` rather than terminal status alone, and check progress with `cowork/cw check <taskfile> --compact` (full: `cowork/cw check <taskfile>`).

## Command reference

All `cw` commands (global flag: `--root <dir>`):

| Command | Purpose |
|---|---|
| `python3 ~/.agent-co-work/bin/cw init [--seat seat=agent:model:effort:life] [--upgrade] [--apply]` | Install or upgrade from the release clone and write `cowork/kit-version`. |
| `cw upgrade [--kit <dir>] [--apply]` | Lock and pull the release clone to plan an upgrade, then apply and run lint. |
| `cw seats` | Print `cowork/seats.tsv`. |
| `cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [life]` | Update one or more seats atomically and log one State entry. |
| `cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...'] [--all] [--apply]` | Preview or apply model swaps locally and notify registered peers. |
| `cw project new <name>` | Create `cowork/projects/<name>/README.md` and an optional plans-folder index. |
| `cw new <task> --seat <seat> --kind task\|step [--title "..."] [--project <name>] [--line main\|side\|-] [--parent <task>] [--agent agent:model:effort[:life]] [--args='...'] [--worktree]` | Create a task or step record (and optional `.worktrees/<task>`). |
| `cw set <taskfile> key=value ... [--ack] [--keep-terminal] [--user-approved]` | Edit validated record headers and run close/terminal-shutdown rules. |
| `cw start <taskfile> [--resume] [--print]` | Launch a gated task or step in Herdr, reopen an exited session, or print commands. |
| `cw monitor add <taskfile> [--every DURATION] [--on-file PATH] [--until ISO8601] [--target TID]` / `cw monitor rm <taskfile>` / `cw monitor ls` | Install, remove, or inspect worker-only scheduled and trigger-file checks. |
| `cw watch [start\|stop] [--notify-only]` | Run the foreground event watcher, start a visible watcher, or stop it. |
| `cw check <taskfile> [--compact]` | Show terminal status, recent State, and Wrap-up (or a `<= 1 KiB` summary). |
| `cw approve <terminal>` | Answer a recognized root folder-trust or `agy` `cowork/cw` prompt. |
| `cw compact` | Queue one coordinator `/compact` request for the watcher after the current turn. |
| `cw status [--compact]` | Show the live task board, alerts, locks, capacity summary, and Git advisories. |
| `cw lock next <resource> <task\|->` | Set or clear a resource lock's single queue head (coordinator only). |
| `cw lock take <resource>` | Acquire a free or queued resource lock for the caller task. |
| `cw lock expect <resource> <time>` | Send an idle-safe advisory release estimate to the next task or coordinator. |
| `cw lock release <resource> [--evidence <path>] [--note <text>] [--force --holder <yyyymmdd/task>]` | Free a lock, notify next/coordinator, and log one State line. |
| `cw report [--to <task>] [--urgent] [--fyi] "<conclusion>; <path>"` | Send an idle-safe report to the coordinator or a live peer, or log a local FYI. |
| `cw ack <taskfile>` | Acknowledge pending reports with a compact `REPORT (read): <=N` watermark. |
| `cw rebind [taskfile]` | Rebind a manually resumed coordinator (or explicit discussion) tab after exit. |
| `cw handover [context\|tokens \| project <name> \| --accept [--notify\|--no-notify]]` | Launch a successor coordinator or accept transferred rows and print the pack. |
| `cw handover pack [--from RECORD]` / `cw handover adopt [--from RECORD] [--project NAME] [--seat SEAT]` | Print the read-only handover pack or take over a coordinator from a fresh tab. |
| `cw index` | Regenerate `cowork/README.md`, per-project `INDEX.md`, and monthly archive pages. |
| `cw lessons [yyyymmdd]` | Collect Wrap-up/Debrief `- lesson:` lines into `cowork/lessons/<date>.md`. |
| `cw lint` | Print kit version, validate structure, and report length, duplicate, and Git advisories. |

### Command details

- **`cw init` / `cw upgrade`**: see [Installation details](#installation-details) and [Upgrade details](#upgrade-details). `upgrade` locks the shared clone, pulls with `--ff-only` during plan, applies without pulling, and runs the new `cw lint`.
- **`cw seat set` / `cw seat swap`**: see [Choosing seats](#choosing-seats) for quoting, adapter-switch arg drops, and `--all` peer notices.
- **`cw new`**: creates `cowork/projects/<project>/<today>/<task>.md`; `--title` uses plain words (no commit IDs, paths, or labels); refuses retired `seat: research` and non-coordinator `COWORK_SEAT`. Stdout prints the record path; stderr prints role, effective seat config, and advisor mode for project tasks.
- **`cw set`**: validates headers (including `title=` and `result=`); `--ack` requires `status=closed`, atomically acks delivered reports, closes, and echoes non-placeholder `Wrap-up:` (refusing `undelivered` and pending `queued` reports). Closing a task stamps `closed_on`, prints a copyable `cw set ... result=...` hint if `result` is missing, and warns on a remaining worktree/branch.
- **`cw start`**: refuses retired `seat: research`; adds `--no-notify` on short seats when a watcher is live; fresh `claude` assigns `--session-id`. See [Coordinator handover](#coordinator-handover) for full `--resume` rules.
  - `--resume` reopens an exited `discussion` seat or mid-task worker in its original conversation (cold cache; complete valid footer overrides saved `session:`, else uses saved `session:`; refuses incomplete/bare last session line not matching saved ID, live terminals, coordinators, `draft`/`wrap-up`/`closed`, adapter mismatch, conflicting `args`, duplicate live/open sessions, transport errors, and missing IDs; never falls back to a fresh conversation).
- **`cw monitor`**: worker-only; requires `--every` or `--on-file` (`--on-file` alone defaults `--every` to `1h`); warns on `<20m` over unbounded/`>90m` windows; auto-pauses/stops on `blocked`/`wrap-up`/`closed` without unlinking. See [Scheduled job checks](#scheduled-job-checks).
- **`cw watch`**: runs foreground subscriber, starts one visible watcher (flushing `cowork/.inbox/` single-line ` || ` coalesced updates after idle settle; restart the watcher when `cw status` asks for it), or stops its recorded terminal. See [Runtime prompt notifications](#runtime-prompt-notifications).
- **`cw check`**: raw mode shows `hc get` status, last 3 `State` lines, and up to 10 non-placeholder `Wrap-up` lines; `--compact` returns a read-only `<= 1 KiB` view (identity, state, blockers/errors, last work line, pending receipt IDs/destinations, first result/evidence line, overflow + source path).
- **`cw approve`**: exits 2 without keys on any prompt other than recognized root folder trust or `agy`'s plain `cowork/cw` menu. See [Troubleshooting](#troubleshooting).
- **`cw compact`**: owning `claude`/`agy` coordinator only (requires a restarted watcher; refuses Codex). Records one request; after the turn ends, the watcher types `/compact` only into an empty prompt with no message waiting; anything else or a watcher restart drops it with one line.
- **`cw status`**: lists terminals, uncovered open records (approved unstarted steps, offline records), undelivered (with peer destinations)/unread/`queued` reports, `.inbox/` orphan/invalid/unavailable anomalies (`! `, read-only), pending FYIs, locks, and compact read-only `Observed:` capacity (`roots`, `standalone`, distinct live `seats`, `unknown_terminals` counting assigned open records, distinct `worktrees`, `locks`, `native_helpers=unmeasured`; `Limits` remains sole authority).
  - Flags closed live terminals, stale lock holders, and long-life seats running >1d (`>=2` calendar days); summarizes Git advisories. `--compact` shows filtered board + `! `/lock/`Observed:` details (`Status: OK` when clean; no `>12h` hint).
- **`cw lock`**: `next` (coordinator sets/clears queue head), `take` (caller acquires free/queued lock), `expect` (idle-safe advisory estimate), `release` (idle-safe notice to next/coordinator + one `State` line; `--force --holder` is default coordinator only; post-mutation failure exits 3). See [Resources and locks](#resources-and-locks).
- **`cw report`**: idle-safe to coordinator (queues to `cowork/.inbox/` when busy; `--urgent` bypasses for stop-now emergencies and never queues, exiting 1 as unconfirmed on timeout). `--fyi` logs without sending (also used once by quiet discussion seats to capture `session:`). Pre-send local `EPERM` fast-fails; `HCTimeout` checks `--lines 100` + `turn`; waits `45 s` then queues when a current watcher is running (`210 s` otherwise).
  - `--to <task>` targets an open live peer (closed/reassigned peers go to coordinator instead) and always records a silent coordinator FYI copy without waking the coordinator, whatever watcher runs (skipping self-FYI when sender/target is coordinator); `--urgent`, lock releases with `next`, closed/reassigned peers, and failed peer delivery wake the coordinator (offline peer from coordinator exits 1 cleanly).
- **`cw ack`**: coordinator acks pending undelivered/`queued`/unread reports across `State` and `Receipts` with a compact `REPORT (read): <=N` watermark (receipt clearance only, separate from processing/user reply), preserving history and legacy parsing.
- **`cw rebind`**: rebinds a manually resumed `coordinator` (or explicit `discussion` / legacy `research`) tab after old terminal exit (`finished`/`not_found`), capturing `session:`.
- **`cw handover`**: `context`/`tokens`/`project <name>` launches a successor; `--accept` transfers rows (default `[no-notify]` skips predecessor wake; `--notify` opts in) and prints the pack; `pack` inspects read-only; `adopt` takes over from a fresh Herdr terminal.
- **`cw index`**: regenerates `cowork/README.md`, per-project `INDEX.md` (open tasks + 30 recently closed tasks with titles/results), and monthly `index/<yyyymm>.md` pages (generated-by comment; never replaces a symlink or non-generated month page; if a month page cannot be written, its records stay reachable from `INDEX.md`).
- **`cw lint`**: prints `cowork/kit-version`, validates project/task/seat schemas, and warns on section counts, entries >300 chars (`Plan`, `Decisions`, `Goal`, `State`, `Handover`), duplicates, Git advisories, and flat plan docs missing `Summary`/`## Key Conclusions` (skipping `Superseded by`, `Status: superseded|frozen`, closed records, and generated `INDEX.md`/`index/*.md`).

## Known limits

- **Fixed adapter set**: built-in launch and approval adapters support `claude`, `codex`, and `agy`; unknown agents error.
- **Narrow auto-approval**: only recognized prompts are automated; see [Troubleshooting](#troubleshooting).
- **No cryptographic enforcement**: `approved: user, yyyy-mm-dd` and seat roles are validated for format/date, not enforced as a security boundary against manual edits.
- **Bounded startup retry and manual recovery**: see [Troubleshooting](#troubleshooting) for startup recovery; stale locks are flagged (`! stale holder`) and never auto-released.
- **Naming and visibility caps**: names are 1-20 chars (`[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?`), terminal names are `yyyymmdd-<task>`, suffixed `-2`..`-99` on collision (`8+1+20+3=32` chars; error `All terminal names {base} through {base}-99 are taken.`) and never truncated, and callers without a `herdr.space` label launch hidden terminals with a warning.
- **Unit test scope**: `tests/` uses isolated fake `hc`/`herdr-app`/`git` binaries, loopback HTTP fixtures, local Git clone fixtures, captured prompt screens, and real competing lock processes; live multi-agent handover is not automated in the suite.

## Repository layout

- **Layout**: `bin/cw` (CLI entry point), `bin/cwlib/` (Python 3 standard-library modules), `skills/` (`cowork`, `cowork-worker`, `cowork-init`, `cowork-seat`, `cowork-consolidate`, `cowork-away`), `templates/` (including `plans-index.md`, `plans-readme.md` and `brief-template.md` for a target project's `docs/plans/`), `guide/` (workflow diagrams and agent reference), `tests/`, `index.html` (public overview), and `.nojekyll` (raw GitHub Pages serving).
- **Single source of rules**: [skills/cowork-worker/SKILL.md](../skills/cowork-worker/SKILL.md) holds the rules every seat follows (guideline 4 KB) and [skills/cowork/SKILL.md](../skills/cowork/SKILL.md) adds the coordinator rules (guideline 10 KB); the marked `AGENTS.md` block carries only an always-loaded core summary and reload pointer (launch and discussion prompts load `cowork-worker`; handover, adopt and coordinator prompts load `cowork`), and the other four skills link to them without restating rules.
- **Checks**: run `python3 -m unittest discover tests` in the kit checkout. Run `cowork/cw lint` in an initialized project to check its collaboration records.

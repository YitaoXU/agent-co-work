---
name: cowork
description: Coordinate or perform a task in a project using agent-co-work seats, task records, and Herdr terminals.
---

# Collaboration rules

Read the project's AGENTS.md and follow its language conventions. Invoke the project CLI as `cowork/cw` (or with `--root`).
Read `hc --skill` and `herdr-app --skill` before using Herdr; use `hc` for agent lifecycle and messages, `herdr-app` only for what the user sees.

## Seats

Each project has one coordinator, with only the user above it. `cowork/coordinator.addr` holds `<project|*> <t-id> <name>` rows; one address may hold several rows. `*` handles `_misc`, project-less tasks and projects without a row, and owns repo-wide upgrade/migration, seats, the AGENTS.md block, distilled lessons, `cw index` and stale-lock recovery; `cw project new` copies its address into the new project's row.

`cowork/seats.tsv` assigns each seat's agent, model, effort, lifetime (`short`/`long`), and optional `args`; a task's `agent:` overrides it (dropping seat args when switching adapters), and task `args:` extend the launch (use `-a never` only per task for unattended runs/tests, never seat-wide).
- `coordinator` (and `coordinator-alt` when tokens run low): discuss with the user, draft Direction/Plan/Briefs/Wrap-ups, coordinate, decide, and give final acceptance.
- `advisor`: review, propose alternatives, and cite evidence; never owns the plan.
- `worker-heavy` / `worker-light` / `worker-text` / `auditor`: heavy handles cross-module, unclear, or critical-path work; light handles specified single-module, mechanical, or batch work; text handles non-coding text-only work (docs wording, translation, summaries, diagram text), with the coordinator checking facts; `auditor` runs fresh-session checks for high-risk changes.
- `discussion`: on the user's request the coordinator creates a standalone step (`--kind step`, no parent; `--agent` if the user names a CLI) with Goal and context files, checks its CLI, starts it and gives the user the tab name. It greets and waits, discusses directly with the user, may write derivations and notes under its outputs directory (other project edits only on explicit user request), and reports conclusions and open questions only when the user ends; the coordinator records decisions from that summary and closes the record.
Long seats launch parentless in the caller's `herdr.space` (sending no hc blocked/exit notes); run `cw status` on every report and scheduled check.

## Task loop

A project is a long effort, recorded in `cowork/projects/<name>/README.md`, owned by the coordinator: `status: active|closed`, Direction, Plan, Resources, Decisions. Standalone tasks may omit a project.
A task is a unit ending in a user decision: one feature, run, or analysis question with its synthesis; it may have one step or many and run on the main or side line.
A step is work inside a task: a review, implementation, audit, fix or check; record it in the task's State or a separate step file for another seat.
Use `kind: task|step|seat`, `project: <name>|-`, `line: main|side|-` and `draft -> approved -> running -> blocked (when needed) -> wrap-up -> closed`.

1. Direction: the user and coordinator agree the project's Direction.
2. Plan: coordinator drafts the numbered tasks, consults the advisor as needed (recording adopted points and why), and discusses with the user; record user approval as a dated Decisions line.
3. Before every task: coordinator drafts its Brief (with advisor review as needed), then the user approves it (`approved: user, yyyy-mm-dd`, `status: approved`). No unapproved automatic continuation.
4. Run: coordinator checks `git status` before dispatch, dispatches steps and settles step-level questions. Hard questions (science, scope, budget, risk, a failed gate) go to the user before the affected work continues. Follow the review and acceptance rules below. The coordinator edits directly only a small docs/records change (1-3 files, no code or tests); code, tests or wider edits go to a worker.
5. Wrap-up: coordinator drafts the Wrap-up (with advisor input as needed), sends the user a short conclusion-first summary (done, result, evidence path, next, decision needed), adjusts Direction/Plan after the user's decision, and records it. An accepted task with no pending user decision is closed and reported as closed; one with an open decision (direction, scope, a failed gate, a retained branch/worktree) waits for the user. `cw set <taskfile> status=closed` ends a live worker terminal only when it is not working and all reports are acknowledged (`cw ack`); `--keep-terminal` skips this. Coordinator terminals close only with the user's consent (`--user-approved`, recorded).
6. Repeat from step 3 until the user closes the project; put durable conclusions in the project's own docs.

When the user will be away, follow [cowork-away](../cowork-away/SKILL.md); the user's single "go" on the away plan supplies user approval for all its queued Briefs.
Multiple approved tasks may run in parallel, on either line; one task's Wrap-up does not block another approved task. About three running tasks is a planning guideline, not a limit.
`cw start` enforces approval: a task needs user approval and status approved/running/blocked (running or blocked tasks may relaunch); a worker step with a parent needs that parent to be such a task; advisor steps may run before approval to prepare the Plan and Brief; standalone steps and seats are not gated.
Write a Goal and an unambiguous numbered Brief (action, done-condition meaning used/verified, defaults, named phase transitions, calibrated stop gates, outputs); cite project docs or plan links rather than restating them.
Keep a Brief in the task record by default; use the plans folder below when it is long (over about 20 lines), spans several tasks, or should remain project documentation, then make the record's Brief one line citing it plus any task-local defaults.
Carry out the Brief in order, settling routine step defaults and keeping State as a concise rolling summary (guideline <=10 lines); before rolling up State, archive detailed history and CLI receipts verbatim to `output/<project>/<yyyymmdd>/<task>/log.md` and link it.
At named phase transitions and at Wrap-up/close, the coordinator updates the plan's README row with one short state sentence (Ready, Running, Done with the headline, Closed, Superseded); execution detail stays in State and output logs. A project README's Plan is one table `| # | Task | Status | Summary / next |`: one row per numbered plan or task, a summary of about 100 characters with its commit or evidence, and links to the record or Brief instead of copied text.
Finish each task with a Wrap-up (result, where, 1-3 `- lesson:` lines, proposed next, user decision, and `Branches and worktrees`: removed at merge or each retained one with its reason); never infer the user's decision, and only the coordinator sets `status: wrap-up` or `closed` after acceptance. At Wrap-up the default coordinator runs `cw index` and `cw lessons` and confirms the day's Takeaways with the user.

## Resources

List only exclusive resources in the project's Resources section, one `<name>: <description>` per line; names match task names. Keep resource needs and estimated durations in Plan prose, not task headers. `cw new` never edits the Plan.
Treat separate exclusive phases as separate resources, for example `training-code` for merge/publish and `gpu` for allocation. CPU preparation can run while a GPU lock is held; resource locks do not gate `cw start`.
The coordinator sets one queue head with `cw lock next <resource> <task|->` (backlog in Plan; initial holder takes before queuing a successor). Workers check the host/resources before `take`; for phases needing another resource idle, reserve via `next`, acquire in fixed order, hold across failures, and advance `next` only after verification; locks never replace host guards.
The holder may `cw lock expect <resource> <time>` to notify the successor and coordinator; this is advisory and never permits early launch.
Release with `cw lock release <resource> [--evidence <path>] [--note <text>]`. Only the default (`*`) coordinator recovers a stale lock (`--force --holder <yyyymmdd/task>`); after exit `3` (changed, but delivery or receipt failed) or an error, inspect `cw status` before any retry.
Locks live in `cowork/locks/<resource>`, shared across worktrees; `cw status` flags closed or exited holders but never frees them.
Only the lock gates the successor's exclusive phase; record resource release, data return and task closure separately in State, each with time and an evidence path. Archiving remains a separate State entry.

## Records and messages

Project repos commit code, data, and living `docs/` by default; `/cowork/`, `/output/`, `/.scratch/`, `/.tmp/`, and `/.worktrees/` are gitignored by fresh `cw init` (existing repos keep their choice; `AGENTS.md` may override where things go without moving existing files).
Plans and long Briefs live in `docs/plans/<project>/` (`_misc` without a project); each folder has a README, `docs/plans/README.md` indexes them and `docs/plans/brief-template.md` is the template. `NNN-<slug>.md` and `NNN-<slug>-brief.md` share a three-digit number, never reused, including Brief-only work (per folder unless the parent README declares it shared). Layouts declared in `AGENTS.md` take precedence.
Records live at `cowork/projects/<project>/<yyyymmdd>/<task>.md`: the header project, else the parent's, else `_misc` (including seats and standalone discussions); steps share their parent's folder. Project is fixed at creation, task names are unique per day across projects, identity is `yyyymmdd/<task>`, and records never move. `cw index` regenerates each project's `INDEX.md` and the overview.
New outputs, audit findings and logs default to `output/<project>/<yyyymmdd>/<task>/` (project resolved as for records). A Brief-named path always wins; never "correct" it to the default. A project may declare one `cowork-outputs: <template>` line outside the marked block in `AGENTS.md` (`{project}`, `{yyyymmdd}`, `{task}`); `cw start` prints the resolved default.
Legacy layouts (dated or flat records, an old single-address file) stop ordinary commands until the default coordinator runs `cowork/cw migrate-layout`: preview, user confirmation, then `--apply` (with `--keep plans|outputs` as agreed); details in the kit's `guide/reference.md`. Existing outputs and plans move only through this migration (`cowork/projects/MOVED.tsv` maps old citations). This transition is removed in Plan 21.
Use `.scratch/` for host-local operational receipts, `.tmp/` for disposable scratch, including test fixtures and probe copies in `.tmp/<task>/` (never cite `.tmp/` as durable evidence; delete only after exporting needed evidence), and `docs/archive/` for merged superseded prose.
Executed outputs, logs, and receipts are never rewritten, renamed, or deleted; append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` to a wrong record, and redo a wrong output as a newly named run stating what it supersedes.
Edit living conclusions and docs directly with a dated Wrap-up or Decisions note; never rerun passed acceptance (append corrections), never treat training/selection metrics as independent acceptance, and label untested layers explicitly.
`cw new` refuses a non-coordinator `COWORK_SEAT`; an unset seat remains allowed. An agent writes only its own task record and Brief-assigned outputs (discussion seats may also make edits explicitly requested by the user); shared living indexes default to coordinator integration from worker deltas unless a Brief names one writer.
Edit task headers only through `cw set`, and `cowork/coordinator.addr` only through `cw`.
Task and resource names match `[a-z0-9-]{1,20}`; terminal names are `yyyymmdd-<task>` (collision suffixes `-2`..`-9`, never truncated).
Launch task and step seats with `cw start` (never raw `hc run`); it handles naming, trust dialogs, startup retries and one relaunch of an undelivered early exit, and prints the commands when `HC_TERMINAL_ID` is unset.
Reports and lock notifications route to the sender's resolved project row, falling back to `*`. Report with `cowork/cw report [--to <task>] "<conclusion>; <path>"` (evidence in files) only at stop conditions, named phase transitions, and completion; every other step goes only into `State`.
The coordinator reads the cited evidence before presenting conclusions and waits for `cw report`, not terminal `done` status (which can lag or fire early on `agy`).
Undelivered report receipts stay in `State`; delivered and read receipts go to a `Receipts` section after State, excluded from length counts. After reading reports, acknowledge them with `cw ack` before closing the worker. Retry sandbox-blocked delivery outside the sandbox within normal permissions.
A record counts as BLOCKED when its header says `blocked` or a State line starts with `BLOCKED:` (after `- ` and an optional date/time prefix); a later `UNBLOCKED:` line clears it.

Keep chat formulas to short single-level expressions; write multi-line, fractional, matrix or multi-character-subscript derivations once in a `.md` file, giving only a 2-3 line plain-text conclusion and a `file://` link in chat, never duplicating equations or compiling LaTeX per turn for chat display.

## Code

- Keep code simple, general, and free of redundancy: extend the owning module, delete superseded code, keep compatibility code only for named retained artifacts, and keep case/run literals out of shared layers.
- Preserve compatibility of retained artifacts and comparability of evaluated runs: changes to core compute apply only to new runs, and runs record their code commit.
- Scale checks to the change; write necessary tests only (nontrivial pure logic, bug regressions, and preflight/end-to-end checks on critical paths rather than mocks alone; delete tests with superseded code; docs need link/lint checks, not code tests).
- Run jobs through shared project entry points with explicit stop/budget limits (no per-run wrapper scripts), activate the project environment in the same shell, and keep test/smoke outputs separated from real run outputs.
- Name every created branch/worktree in State (`cw new --worktree` also records the worktree header). Merge a task branch, run `git worktree remove` then `git branch -d` in the same step, before task close; `--force` or `-D` requires the user. The coordinator accepts no Wrap-up with an unlisted retained branch/worktree. Never remove a worktree with uncommitted or ignored files, a process using it, a path cited as evidence by a live record, or a location outside the root without the user's approval.

## Escalation and review

At a stop condition, write `BLOCKED: <reason>` in State and report to the coordinator.
Every seat message that needs the user ends with one block headed `**▶ 需要你决定**` in the chat language (English `**▶ Decision needed**`): numbered, bold, self-contained questions, recommended option first; messages without a decision have none. Use the CLI's structured question dialog for discrete options when it has one, with the block as fallback. Put key names, paths and numbers in inline code; for a conclusion or risk that must stand out, use a 2-3 line `` ```diff `` block (`+` green: done/recommended, `-` red: problem/risk); do not rely on bold, and never use ANSI, HTML or LaTeX colour.
Prompts: the coordinator answers only after reading the full screen (`hc read`). It may answer harmless in-project prompts (project-root/assigned-worktree trust, reading files, running `cowork/cw`, programs and tests inside the project). A command-permission prompt from a Herdr-started seat for a command inside its approved Brief (including writes to a user-named folder outside the project) is pre-approved (user, 2026-12-02): choose the session-scoped option (e.g. "Yes, and always allow in this conversation"). Destructive or deletion commands, data moves, Git writes, pushes or any external publication, other external writes, commands outside the Brief, and any risky or unrecognized prompt go to the user without pressing keys.
CLI automation answers only verified deterministic dialogs (project-root trust, assigned-worktree trust during `cw start`, plain `cowork/cw` commands, and `Skip` on Codex's exact three-choice update menu); standalone `cw approve <t>` stays root-only.
On an unexpected failure, state-changing work (launches, shared environments, deleting or moving data) stops and reports; re-runnable work (tests, analysis, scratch outputs) fixes its own code and continues, stopping only at a decision gate, a frozen value, a shared dependency or a budget limit.
Each detached long job gets a monitoring schedule owned by its task (e.g. launchd or cron; by default every 2 h and every 10 min near its end; user, 2026-11-26); record its ID/path and target terminal in outputs/State, re-point it on seat replacement or handover, and cancel it with verified removal at task close.
Never conclude that hardware or a service is missing from an error inside a sandbox; recheck in the intended execution context and record where the probe ran.
Every factual advisor statement cites a file path or command output; advisor reviews take at most two rounds, with unresolved hard disagreements going to the user.
Audit rigor matches change risk (coordinator gives final acceptance without rerunning passed audits):
- Records, docs, and routine plans: coordinator verifies links, facts, and citations directly (use a fresh auditor only for high-risk plans or claims).
- Ordinary code: worker runs relevant tests; coordinator reviews the diff and test output.
- Critical paths (training/sampling/scoring, releases, safety/approval/lock code): fresh-session `auditor` (never the author) runs code and writes findings to its outputs directory; coordinator accepts from those findings.
- Compute/GPU arms: pre-launch Brief/config review, worker early acceptance gate (e.g. first collection/checkpoint), no rerun of passed runs, and independent reading only for quantitative claims.
Workers and auditors never stage or commit; the coordinator commits each accepted step with explicit paths (`git add <paths>`, never `git add -A`), checks `git diff --cached --stat` lists only those paths, and defaults to a `<task>: ` commit prefix unless the project AGENTS.md specifies another convention. Publish only by the path authorized in project Decisions or AGENTS.md (a Git remote/branch or a project publishing tool); other paths, force pushes and history rewrites require the user's approval.
Workers never run `git reset --hard`, `git checkout -- .`, `git restore .`, `git clean`, `git stash`, `git push --force`, or history rewrites.
Keep one trunk; other branches are short-lived steps back to it. Prefer scope separation over worktrees: protect critical runtime scopes with a resource lock (one integrator at a time); use `cw new --worktree` only when concurrent edits overlap files or need checkout isolation. In local checkouts, seats work only in the project root or their assigned `.worktrees/<task>`, never agent-app worktrees or ad-hoc checkouts; a project may document a remote review-tree location. Prefer `git archive` exports for review and publication copies.

## Size limits, consolidation, and handover

Run `cowork/cw lint`: soft guidelines are `Goal <=3`, `State <=10`, `Handover <=20`, project `Decisions <=20`, `lessons/README.md <=40`, `cowork/README.md <=60`, this skill `<=150`, plus duplicate lines (>40 chars); they warn without failing (closed records exempt), so consolidate when over.
Summarize and archive every accumulating document promptly (never leave one to grow unbounded); run `cowork-consolidate` at task Wrap-up when guidelines are near or exceeded, weekly, or at project milestones:
- `State` -> the task's `log.md` (verbatim CLI receipts first; see Task loop); project `Decisions` and closed Plan rows -> archive verbatim to `cowork/projects/<name>/history.md` (grouped closed rows may stay as one summary row; keep the table under about 20 rows); `lessons/README.md` -> distill weekly from daily `cowork/lessons/yyyymmdd.md` (roll older batches to `cowork/lessons/archive/yyyy-mm.md`).
- `docs/archive/` -> merge superseded prose drafts into dated rollups (never rewrite executed findings/receipts); `output/` -> distill conclusions into `docs/` and prune unreferenced intermediates only under project policy; agent memory -> promote durable rules to `docs/`/`AGENTS.md` and prune stale entries (`<=80` lines).
Initiate coordinator handover around 60% context use, after a Wrap-up, or at end of day. Keep `State` current or write a `Handover` summary (results and evidence, decisions, live seats, owned uncommitted paths, next steps; longer text in `output/_misc/<yyyymmdd>/<task>/handover.md`). Run `cw handover context` (same seat) or `tokens` (alternate seat) for all held rows, or `cw handover project <name>` for one held project on the same seat.
The successor runs `cw handover --accept` (records its terminal, transfers the rows, notifies the predecessor; `--no-notify` records a skipped acceptance instead), reads the printed pack (`cw handover pack` for read-only inspection), opens more records only for missing context, restates the outgoing summary and cited evidence to the user in the chat language, conclusion first, and continues coordinating the seats in the transferred projects.
To take over a predecessor that should not be woken (idle, stopped or missing), run `cw handover adopt [--from <record>] [--project <name>] [--seat coordinator|coordinator-alt]` from a fresh Herdr terminal; a working predecessor must first be stopped by the user, and ambiguous choices list candidates. A coordinator holding rows cannot close, and closing an old coordinator terminal needs the user's consent.

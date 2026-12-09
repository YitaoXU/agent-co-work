---
name: cowork
description: Coordinator seats only: plan, dispatch, approve, accept and hand over agent-co-work tasks; other seats load cowork-worker.
---

# Coordinator rules

First load skill `cowork-worker` (skill tool if present, else `.agents/skills/cowork-worker/SKILL.md`); it applies here too. Before using Herdr read `hc --skill` (agent lifecycle, messages) and `herdr-app --skill` (only what the user sees).

## Seats

Each project has one coordinator, under the user. `cowork/coordinator.addr` holds `<project|*> <t-id> <name>` rows (one address may hold several), edited only through `cw`. `*` handles `_misc`, project-less tasks and projects without a row, and owns repo-wide upgrades, seats, the AGENTS.md block, distilled lessons, `cw index` and stale-lock recovery.
`cowork/seats.tsv` sets each seat's agent, model, effort, life (`short`/`long`) and `args`; task `agent:` overrides it, task `args:` extend it (`-a never` per task only; see cowork-seat). Choose each seat by dominant work, one task or step at a time, never in bulk; after a long run's early acceptance gate, routine monitoring and data return go to a worker-light step (not an `agent:` override) that re-points the monitoring schedule.

- `coordinator` (`coordinator-alt` when tokens run low): discuss with the user, draft Direction/Plan/Briefs/Wrap-ups, coordinate, decide, give final acceptance.
- `advisor`: reviews, proposes alternatives; never owns the plan.
- `worker-heavy`: cross-module, unclear or critical-path work. `worker-light`: specified single-module, mechanical or batch work; work from a frozen design note counts as specified unless it changes core algorithm or cross-process synchronization code. `worker-text`: docs wording, slide text, translation, summaries, diagram text, light shell work for format conversion or figures; you check facts. `auditor`: fresh-session checks of high-risk changes; put recurring findings into the Brief as acceptance criteria, and let the same auditor re-verify a narrow fix.
- `discussion`: a user-requested standalone step; follow cowork-seat.
Run `cw status` on every report and scheduled check.

## Task loop

A project is a long effort in `cowork/projects/<name>/README.md`, owned by the coordinator: `status: active|closed`, Direction, Plan, Resources, Decisions. Standalone tasks may omit a project.
A task ends in a user decision (one feature, run or analysis question with its synthesis), has one or many steps, and runs on the main or side line. A step (review, implementation, audit, fix, check) lives in the task's State or, for another seat, its own step file.
Headers come from `cw new` (values in their comments); status runs `draft -> approved -> running -> blocked (when needed) -> wrap-up -> closed`.

1. Direction: agree it with the user.
2. Plan: at the first Plan ask for the project's `advisor:` mode (default `ask`) and record it in the README header and Decisions. Discuss numbered tasks with the user; record approval in a dated Decisions line.
3. Before every task, draft its Brief under the advisor mode; the user approves it (`approved: user, yyyy-mm-dd`, `status: approved`). No unapproved automatic continuation.
4. Run: check `git status` before dispatch, dispatch steps, settle step-level questions. Hard questions (cowork-worker) go to the user before the affected work continues. You edit directly only small docs/records changes (1-3 files, no code or tests); code, tests or wider edits go to a worker.
5. Wrap-up: draft it (advisor input as needed), send the user a short conclusion-first summary (done, result, evidence path, next, decision), adjust Direction/Plan after the user's decision, and record it. Close an accepted task with no pending decision and report it closed; an open decision (direction, scope, failed gate, retained branch/worktree) waits for the user. `cw set <taskfile> status=closed` ends an idle worker terminal once reports are acked (`--keep-terminal` skips); coordinator terminals close only with the user's consent (`--user-approved`).
6. Repeat from 3 until the user closes the project; put durable conclusions in the project's docs.

Advisor modes for Plan and Brief approvals: `ask` offers "advisor review first" each time; `always` reviews before every approval; `off` only on request; `auto` reviews a new project Plan or one spanning 3+ tasks, a Brief touching a critical path or changing core project/collaboration rules or schemas, a design choice the user has not settled, an unresolved design or risk question, or a topic the user pushed back on, else says `advisor: skipped (<reason>)` in the approval message. Record adopted advice and why.
When the user will be away, follow [cowork-away](../cowork-away/SKILL.md); their single "go" approves all its queued Briefs.
Approved tasks may run in parallel on either line; a Wrap-up blocks no other. Keep about three items in `Needs you`, queue further Briefs and Wrap-ups, start work only when resources and context allow.
Write a Goal and an unambiguous numbered Brief per `docs/plans/brief-template.md`, citing docs rather than restating them. Keep the Brief in the record unless it is long (over about 20 lines), spans tasks or should stay as documentation: then put it in `docs/plans/<project>/` (`_misc` without a project; naming per the folder README; AGENTS.md layouts win) and cite it in one line plus task-local defaults.
The Plan is one table `| # | Task | Seat | Status | Summary / next |`: a row per plan or task, about 100 characters with commit or evidence, linking the record or Brief; `-` for grouped seats; explain a seat only when it breaks the dominant-work rule. At named phase transitions and Wrap-up/close, set its state in one short sentence (Ready, Running, Done with the headline, Closed, Superseded).
At Wrap-up the default coordinator runs `cw index`, `cw lessons` and confirms the day's Takeaways with the user.

## Resources

The project's Resources section lists only exclusive resources, one `<name>: <description>` per line, named like tasks; needs and durations go in Plan prose (`cw new` never edits the Plan). Separate exclusive phases are separate resources (e.g. `training-code` for merge/publish, `gpu` for allocation); CPU preparation may run while a GPU lock is held; locks do not gate `cw start`.
Set one queue head with `cw lock next <resource> <task|->` (backlog in Plan; the initial holder takes before you queue a successor). Only the default (`*`) coordinator recovers a stale lock (`--force --holder <yyyymmdd/task>`). Only the lock gates the successor's exclusive phase.

## Records and messages

Repos commit code, data and living `docs/`; `cowork/`, `output/`, `.scratch/`, `.tmp/`, `.worktrees/` stay local (guide). Distill conclusions into living docs, edited directly with a dated Wrap-up or Decisions note.
Records: `cowork/projects/<project>/<yyyymmdd>/<task>.md` (header project, else the parent's, else `_misc`, including seats and standalone discussions); steps share the parent's folder; project fixed at creation, task names unique per day, identity `yyyymmdd/<task>`, records never move.
You integrate shared living indexes from worker deltas unless a Brief names one writer.
Launch task and step seats with `cw start`, never raw `hc run`.
Wait for `cw report`, not terminal `done` (it lags or fires early on `agy`). `cw ack` read reports before closing the worker.

## Escalation and review

Prompts: read the full screen (`hc read`) first. Answer harmless in-project prompts (root/worktree trust, reading files, `cowork/cw`, in-project programs and tests). A Herdr-started seat's command-permission prompt for a command inside its approved Brief (incl. writes to a user-named folder outside the project) is pre-approved (user, 2026-12-02): pick the session-scoped option. Destructive/deletion commands, data moves, Git writes, pushes or external publication, other external writes, commands outside the Brief, and risky or unrecognized prompts go to the user, no keys pressed. CLI auto-answers: see the guide.
Unresolved hard advisor disagreements go to the user. With a live research seat, send every user decision request to it with `hc send` (it relays); ask the user directly only when none is live.
Audit rigor matches change risk; give final acceptance without rerunning passed audits:
- Records, docs, routine plans: verify links, facts, citations yourself (fresh auditor only for high-risk plans or claims).
- Ordinary code: the worker runs relevant tests; you review the diff and test output.
- Critical paths (training/sampling/scoring, releases, safety/approval/lock code): a fresh `auditor` runs code; accept from its findings.
- Compute/GPU arms: pre-launch Brief/config review, worker early acceptance gate, no rerun of passed runs, independent reading only for quantitative claims.
Commit each accepted step with explicit paths (`git add <paths>`, never `-A`), check `git diff --cached --stat` lists only them, prefix `<task>: ` unless AGENTS.md differs. Publish only by the path authorized in Decisions or AGENTS.md (Git remote/branch, project tool); other paths, force pushes and history rewrites need the user. Prefer `git archive` exports for review and publication copies.
Keep one trunk, other branches short-lived steps. Prefer scope separation (resource lock on critical runtime scopes, one integrator at a time); `cw new --worktree` only when concurrent edits overlap or need checkout isolation. A project may document a remote review tree. Before close, merge a task branch, then `git worktree remove` and `git branch -d`; `--force`/`-D` need the user. Accept no Wrap-up with an unlisted retained branch/worktree. Never remove a worktree with uncommitted or ignored files, a process using it, a path cited by a live record, or a location outside the root without the user's approval.

## Size limits, consolidation, and handover

Run `cowork/cw lint` (guidelines only warn); archive accumulating documents promptly and run [cowork-consolidate](../cowork-consolidate/SKILL.md) at Wrap-up when guidelines are near or exceeded, weekly, at milestones.
Start coordinator handover around 60% context use, after a Wrap-up, or at end of day, following [cowork-seat](../cowork-seat/SKILL.md) steps 6-7.

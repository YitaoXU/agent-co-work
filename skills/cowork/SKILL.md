---
name: cowork
description: Coordinator seats only: plan, dispatch, approve, accept and hand over agent-co-work tasks; other seats load cowork-worker.
---

# Coordinator rules

First load and follow `cowork-worker` (skill tool, else `.agents/skills/cowork-worker/SKILL.md`). Before Herdr read `hc --skill` (lifecycle/messages) + `herdr-app --skill` (user UI). On `agy` run `hc` and Herdr-backed `cw` (status/check/start/handover/approve/rebind/terminal close incl. `set --ack`) unsandboxed. Sandbox edits/tests/git/lint.

## Seats

1 coordinator/project under user. `cowork/coordinator.addr` holds `<project|*> <t-id> <name>` rows (1 address may hold several), edited via `cw` only. `*` handles `_misc`, project-less/unlisted projects, and owns repo upgrades, seats, AGENTS.md block, distilled lessons, `cw index`, stale-lock recovery.
`cowork/seats.tsv` sets agent, model, effort, life (`short`/`long`), `args`; task `agent:` overrides, `args:` extends (`-a never` per-task only; see cowork-seat). Choose each seat individually by dominant work, never in bulk; after a long run's early acceptance gate, routine monitoring/data return go to `worker-light` step (not `agent:` override) re-pointing the monitor.

- `coordinator` (`coordinator-alt` on low tokens): talk with user, draft Direction/Plan/Briefs/Wrap-ups, coordinate, decide, give final acceptance.
- `advisor`: reviews, proposes alternatives; never owns plan.
- `worker-heavy`: cross-module, unclear or critical-path. `worker-light`: specified single-module/mechanical/batch (frozen design notes count unless changing core algorithm or cross-process sync). `worker-text`: docs/slides wording, translation, summaries, diagram text, light shell format/figure work (you check facts). `auditor`: fresh-session high-risk checks; put recurring findings in Brief acceptance, let same auditor re-verify narrow fixes.
- `discussion`: user-requested standalone step (cowork-seat).
Run `cw status --compact` on routine reports/checks (`cw status` for full watcher/git/terminal diagnostics).

## Task loop

Projects live in `cowork/projects/<name>/README.md` (coordinator-owned): `status: active|closed`, Direction, Plan, Resources, Decisions. Standalone tasks may omit project.
Tasks end in a user decision (feature/run/analysis+synthesis), have 1+ steps, main/side line. A step (review/impl/audit/fix/check) lives in task State or its own step file for another seat.
Headers come from `cw new`; status: `draft -> approved -> running -> blocked (as needed) -> wrap-up -> closed`.

1. Direction: agree with user.
2. Plan: at first Plan ask `advisor:` mode (default `ask`), record in README header + Decisions. Agree numbered tasks with user; log dated approval in Decisions.
3. Before every task, draft its Brief under advisor mode; user approves (`approved: user, yyyy-mm-dd`, `status: approved`). No unapproved auto-continuation. Research-mode exception: when live `research` reports `Status: ready-for-brief` with user's quoted execution approval for that frozen plan rev (advisor mode satisfied), log auth/date/plan path in README Decisions, write a 1-line numbered Brief citing exact plan sections (commands, choices, scope, budgets, acceptance, stop conditions, outputs), run `cowork/cw set <taskfile> status=approved "approved=user, YYYY-MM-DD"`, and dispatch directly; any gap, parameter change, new cost, deletion, data move or publication uses normal approval.
4. Run: check `git status` before dispatch, dispatch steps, settle step questions. Hard questions (cowork-worker) go to user before affected work continues. Edit directly only small docs/records (1-3 files, no code/tests); code/tests/wider edits go to workers.
5. Wrap-up: draft (advisor as needed), send user short conclusion-first summary (done, result, evidence path, next, decision), adjust/record Direction/Plan after user's decision. Close accepted tasks with no pending decision, report closed; open decisions (direction, scope, failed gate, retained branch/worktree) wait for user. `cw set <taskfile> status=closed --ack` acks read reports and ends idle worker terminals in one call; reads+close commit together after shutdown (`--keep-terminal` skips); coordinator terminals need user consent (`--user-approved`).
6. Repeat from 3 until user closes project; distill durable conclusions into project docs.

Advisor modes (Plan/Brief): `ask` offers "advisor review first" each time; `always` reviews before every approval; `off` on request; `auto` reviews new/3+-task Plans, Briefs touching critical paths or changing core rules/schemas, unsettled design choices, unresolved design/risk questions, or topics user pushed back on, else notes `advisor: skipped (<reason>)` in approval message. Record adopted advice and why.
Away mode: [cowork-away](../cowork-away/SKILL.md); user's single "go" approves all queued Briefs.
Approved tasks run in parallel on either line; Wrap-ups block nothing. Keep ~3 items in `Needs you`, queue more Briefs/Wrap-ups, start work only as resources and context allow.
Write Goal + unambiguous numbered Brief per `docs/plans/brief-template.md`, citing docs instead of restating. Keep Briefs in-record unless >~20 lines, multi-task or kept as docs: then put in `docs/plans/<project>/` (`_misc` if none; per folder README; AGENTS.md layouts win), citing in 1 line + task defaults.
Plan table `| # | Task | Seat | Status | Summary / next |`: 1 row per plan/task (~100 chars with commit/evidence, linking record/Brief); `-` for grouped seats; explain seat only if breaking dominant-work rule. At phase transitions and Wrap-up/close, update state in 1 short sentence (Ready, Running, Done + headline, Closed, Superseded).
At Wrap-up `*` runs `cw index`, `cw lessons` and confirms daily Takeaways with user.

## Resources

Project Resources: exclusive resources only, `<name>: <description>`/line, task-named; needs/durations go in Plan prose (`cw new` never edits Plan). Split separate exclusive phases (e.g. `training-code` merge/publish, `gpu` alloc); CPU prep may run while GPU is locked; locks never gate `cw start`.
Set 1 queue head via `cw lock next <resource> <task|->` (backlog in Plan; initial holder takes before queuing successor). Only `*` recovers stale locks (`--force --holder <yyyymmdd/task>`). Only the lock gates a successor's exclusive phase.

## Records and messages

Repos commit code, data, living `docs/`; `cowork/`, `output/`, `.scratch/`, `.tmp/`, `.worktrees/` stay local (guide). Distill conclusions directly into living docs with a dated Wrap-up/Decisions note.
Records: `cowork/projects/<project>/<yyyymmdd>/<task>.md` (header project, else parent's, else `_misc`, incl. seats/standalone discussions); steps share parent folder; project fixed at creation, names unique/day, ID `yyyymmdd/<task>`, never moved.
Integrate shared living indexes from worker deltas unless a Brief names one writer.
Launch task/step seats with `cw start`, never raw `hc run`.
If only waiting, end turn for `cw report`/watch. Don't poll (`hc wait`, sleep, ssh) or trust `done` (early/late on `agy`). Confirm completion via `cw check` before full records. Read conclusions and evidence Summary/head first, full files only as decisions require. Close per step 5 or `cw ack` if keeping open.

## Escalation and review

Prompts: read full screen (`hc read`) first. Answer harmless in-project prompts (root/worktree trust, file reads, `cowork/cw`, in-project programs/tests). Herdr-started seat permission prompts for commands in its approved Brief (incl. writes to user-named outside folder) are pre-approved (user, 2026-12-02): pick session option. Destructive/deletion cmds, data moves, Git writes, pushes/publication, other external writes, out-of-Brief cmds, risky/unrecognized prompts go to user, no keys pressed. CLI auto-answers: guide.
Unresolved hard advisor disagreements go to user. With live `research`, verify completeness, operational gates/acceptance and required audits. Send `evidence ready: <path>` without duplicate full science reads. `hc send` urgent decisions/failed gates/blockers immediately for relay (ask user directly only if none live). Batch nonurgent relays in `State`, skip FYIs, carry undelivered relays across handover.
Match audit rigor to risk; accept without rerunning passed audits:
- Records/docs/routine plans: verify links, facts, citations yourself (fresh auditor only for high-risk plans/claims).
- Ordinary code: worker runs tests; you review diff + test output.
- Critical paths (training/sampling/scoring, releases, safety/approval/lock code): fresh `auditor` runs code; accept from findings.
- Compute/GPU arms: pre-launch Brief/config review, worker early acceptance gate, no rerun of passed runs, independent reading only for quantitative claims.
Commit accepted steps with explicit paths (`git add <paths>`, never `-A`), verify `git diff --cached --stat`, prefix `<task>: ` unless AGENTS.md differs. Publish only via Decisions/AGENTS.md-authorized path (remote/branch/tool); other paths, force pushes, history rewrites need user. Prefer `git archive` for review/publication exports.
Keep 1 trunk, other branches short-lived steps. Prefer scope separation (resource lock on critical runtime scopes, 1 integrator at a time); `cw new --worktree` only when edits overlap or need checkout isolation. Projects may document a remote review tree. Before close, merge branch, then `git worktree remove` + `git branch -d` (`--force`/`-D` need user). Accept no Wrap-up with unlisted retained branches/worktrees. Never remove a worktree with uncommitted/ignored files, active process, path cited by live record, or outside root without user approval.

## Size limits, consolidation, and handover

Run `cw lint` (guidelines warn only); archive accumulating docs promptly and run [cowork-consolidate](../cowork-consolidate/SKILL.md) at Wrap-up when near/over guidelines, weekly, at milestones.
Hand over at ~50-60% window (~128-154k/256k) or ~150-200k/long report streak on 1M CLIs, before auto-compaction. Before likely >1h idle, archive `State` (<=3 lines), refresh `Handover`, no idle launch. Queues continue under limits. On return continue if light, cold-`adopt` in a fresh tab if heavy on 1h caches ([cowork-seat](../cowork-seat/SKILL.md) 6-7).

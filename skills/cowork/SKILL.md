---
name: cowork
description: Coordinator seats only: plan, dispatch, approve, accept and hand over agent-co-work tasks; other seats load cowork-worker.
---

# Coordinator rules

Load+follow `cowork-worker` first (skill tool, else `.agents/skills/cowork-worker/SKILL.md`). Before Herdr read `hc --skill` (lifecycle/msgs) + `herdr-app --skill` (UI). On `agy` run `hc`/Herdr-backed `cw` (status/check/start/handover/approve/rebind/close incl. `set --ack`) unsandboxed; sandbox edits/tests/git/lint.

## Seats

Default single-coordinator (1/project under user; `research` opt-in for large multi-week ops-heavy projects). `cowork/coordinator.addr` holds `<project|*> <t-id> <name>` rows (1 addr may hold several), via `cw` only. `*` handles `_misc`/project-less/unlisted; owns upgrades, seats, AGENTS.md block, distilled lessons, `cw index`, stale-lock recovery.
`cowork/seats.tsv` sets agent/model/effort/life (`short`/`long`)/`args`; task `agent:` overrides, `args:` extends (`-a never` per-task; cowork-seat). Pick seat by dominant work; 1 coarse owner-worker/line, chain follow-ups/fixes while warm (`codex` <=25-30m; no seat/worktree micro-splits). Don't launch downstream short-cache/`agy` seats (e.g. `worker-text`) early across long runs; start once inputs ready to finish in 1 warm window + `closed --ack`. Post-early-gate monitoring/data return -> `worker-light` re-pointing monitor.

- `coordinator` (`coordinator-alt` on low tokens): talk to user, draft Direction/Plan/Briefs/Wrap-ups, coordinate, decide, final acceptance.
- `advisor`: reviews, proposes alternatives; never owns plan.
- `worker-heavy`: cross-module/unclear/critical-path. `worker-light`: specified single-module/mechanical/batch (frozen design counts unless core algo/sync). `worker-text`: docs/slides/translation/summaries/diagrams + light format/figure shell (verify facts). `auditor`: fresh Red checks; put recurring findings in Brief acceptance, same auditor re-verifies narrow fixes.
- `discussion`: user-requested standalone step (cowork-seat).
Routine checks: `cw status --compact` (full diagnostics: `cw status`).

## Task loop

Projects: `cowork/projects/<name>/README.md` (coordinator-owned): `status: active|closed`, Direction, Plan, Resources, Decisions. Standalone tasks may omit project.
Tasks end in user decision (feature/run/analysis+synthesis), 1+ steps, main/side line. Steps (review/impl/audit/fix/check) live in task State or own step file (other seat).
Headers via `cw new`; status: `draft -> approved -> running -> blocked (as needed) -> wrap-up -> closed`.

1. Direction: agree with user.
2. Plan: first Plan asks `advisor:` mode (default `ask`), record in README header+Decisions. Agree numbered tasks; log dated approval in Decisions.
3. Draft Brief under advisor mode; user approves (`approved: user, yyyy-mm-dd`, `status: approved`). No unapproved auto-continuation. Research-mode exception: live `research` reports `Status: ready-for-brief` + quoted user exec approval for frozen plan rev (advisor mode met) -> log auth/date/plan path in README Decisions, write 1-line numbered Brief citing plan sections (cmds/choices/scope/budgets/acceptance/stops/outputs), `cw set <taskfile> status=approved "approved=user, YYYY-MM-DD"`, dispatch directly; any gap/param change/new cost/delete/move/publish needs normal approval.
4. Run: check `git status` before dispatch; settle questions. Hard questions (cowork-worker) -> user before affected work continues. Direct-edit only small docs/records (1-3 files, no code/tests); code/tests/wider edits -> workers.
5. Wrap-up: draft (advisor as needed), send short conclusion-first summary (done/result/evidence path/next/decision), update Direction/Plan after decision. Close accepted tasks with no pending decision & report closed; open decisions (direction/scope/failed gate/retained branch or worktree) await user. `cw set <taskfile> status=closed --ack` ends idle worker terminals, then commits read-ack+close (`--keep-terminal` skips); ending coordinator terminal needs user consent (`--user-approved`; close alone keeps it live).
6. Repeat from 3 until user closes project; distill durable conclusions into project docs.

Advisor (Plan/Brief): `ask` offers "advisor review first"; `always` reviews every approval; `off` on request; `auto` reviews new/3+-task Plans, critical-path/core-rule/schema Briefs, unsettled choices, unresolved design/risk, or user pushback, else notes `advisor: skipped (<reason>)` in approval msg. Log adopted advice+why.
Away mode: [cowork-away](../cowork-away/SKILL.md); user's single "go" approves all queued Briefs.
Approved tasks run in parallel; Wrap-ups block nothing. Keep ~3 in `Needs you`, queue further Briefs/Wrap-ups, start as resources/context allow.
Briefs (`docs/plans/brief-template.md`): 1-line Plan/subgoal pointer+budget limits, zero spec copying; short stay in-record, else `docs/plans/<project>/` (`_misc` if none; AGENTS.md wins).
L1/L2 docs: `cowork/projects/<p>/README.md` = ops hub (1 row/Plan `| # | Task | Seat | Status | Summary / next |`, `-` grouped; refresh at phase/Wrap-up/close; authorizations/locks); active Plan Heads (<=25 lines/1 KiB): `Status`, `## Key Conclusions` (Useful/Useless/Excluded), sole `## Subgoals` table; `plans/<p>/README.md` static, signed sub-plans frozen.
At Wrap-up `*` runs `cw index`, `cw lessons`, confirms daily Takeaways with user.

## Resources

Project Resources: exclusive only, `<name>: <description>`/line, task-named; needs/durations in Plan prose (`cw new` never edits Plan). Split exclusive phases (e.g. `training-code` merge/publish, `gpu` alloc); CPU prep may run while GPU locked; locks never gate `cw start`.
Set 1 queue head via `cw lock next <resource> <task|->` (backlog in Plan; holder takes before queuing next). Only `*` recovers stale locks (`--force --holder <yyyymmdd/task>`). Only the lock gates successor's exclusive phase.

## Records and messages

Commit code, data, living `docs/`; `cowork/`, `output/`, `.scratch/`, `.tmp/`, `.worktrees/` stay local (guide). Distill conclusions directly into living docs with dated Wrap-up/Decisions note.
Records: `cowork/projects/<project>/<yyyymmdd>/<task>.md` (header project, else parent's, else `_misc`, incl. seats/discussions); steps share parent folder; project fixed at creation, names unique/day, ID `yyyymmdd/<task>`, never moved.
Integrate shared living indexes from worker deltas unless Brief names 1 writer.
Launch task/step seats via `cw start`, never raw `hc run`.
If only waiting, end turn for `cw report`/watch (plain report for completion/stops/gates/idle, never `--fyi`; preflight/launch/monitor-install/progress -> `State`/`--fyi`, no wake). Monitor Briefs: `--on-file` or ETA cadence (<30m `10-15m`, 30m-2h `30m`, >2h `1h-2h`/`--on-file`; `10m` final stretch `<=90m` `--until` only, never across multi-hour runs). Don't poll (`hc wait`/sleep/ssh) or trust `done` (early/late on `agy`). Check completion via `cw check` before full records; read conclusions + Summary/head first, full files as needed. Close per step 5 or `cw ack` if open.

## Escalation and review

Prompts: `hc read` full screen first. Answer harmless in-project prompts (root/worktree trust, reads, `cowork/cw`, in-project programs/tests). Herdr seat prompts for approved-Brief cmds (incl. user-named outside folder writes) are pre-approved (user, 2026-12-02): pick session/safe-prefix option (never `zsh/bash/sh -c`). Destructive/deletion, data moves, Git writes, pushes/publishes, other external writes, out-of-Brief, risky/unknown -> user (no keys). CLI auto-answers: guide.
Unresolved hard advisor disagreements -> user. With live `research`, verify completeness/ops gates/acceptance/audits; send `evidence ready: <path>` without re-reading full science. `hc send` urgent decisions/failed gates/blockers immediately for relay (ask user only if none live). Batch nonurgent relays in `State`, skip FYIs, carry undelivered across handover.
3-tier risk/audit (never rerun passed audits/runs):
- Green (routine/low-risk): worker self-verifies autonomously.
- Yellow (ordinary code/docs/plans): worker self-tests/checks; coordinator reviews diff/links/facts/test output (no fresh auditor).
- Red (irreversible/high-cost launches, core shared pipeline/safety/lock/release code, headline claims): fresh `auditor` runs code + human gate (accept from findings; compute arms: pre-launch config check, early gate, independent reading for quant claims).
Commit accepted steps with explicit paths (`git add <paths>`, never `-A`), check `git diff --cached --stat`, prefix `<task>: ` unless AGENTS.md differs. Publish only via Decisions/AGENTS.md-authorized path (remote/branch/tool); other paths/force pushes/history rewrites need user. Prefer `git archive` for review/publish exports.
Keep 1 trunk; other branches short-lived steps. Prefer scope separation (lock critical runtime scopes, 1 integrator at a time); `cw new --worktree` only for overlapping edits/checkout isolation. Projects may document a remote review tree. At close: merge, `git worktree remove` + `git branch -d` (`--force`/`-D` need user). Reject Wrap-up with unlisted retained branches/worktrees. Never remove worktree with uncommitted/ignored files, active process, live-record cited path, or outside root without user approval.

## Size limits, consolidation, and handover

Run `cw lint` (warn-only); archive growing docs promptly; run [cowork-consolidate](../cowork-consolidate/SKILL.md) at Wrap-up if near/over guidelines, weekly, or milestones.
Prefer user warm `/compact` (same CLI) over cold handovers; hand over on heavy context (~50-60% / ~128-154k of 256k, ~250-350k+ pre-auto-compact on flat-1M CLIs), CLI switch, or cold cache (`claude` ~60m, `codex` ~30m, `agy` ~20-30m, expires ~38m + large-context evictions; not 5m TTL). Compact `Handover` (<=12 lines): `Now`, `Active`, `Open decisions`, `Next & guardrails`.
Before `Go`/long gap (wait/away/overnight): if heavy (~250k+ on 1M, ~50-60% on 256k) + >=20-30 calls ahead, remind user `/compact` (user-only; skip <20-call tails); mid-away keep reads lean. Archive `State` (<=3 lines), refresh `Handover`, no idle launch; on return continue if light/warm, else cold-`adopt` ([cowork-seat](../cowork-seat/SKILL.md) 6-7).

---
name: cowork
description: Coordinator seats only: plan, dispatch, approve, accept and hand over agent-co-work tasks; other seats load cowork-worker.
---

# Coordinator rules

Load+follow `cowork-worker` first (skill tool, else `.agents/skills/cowork-worker/SKILL.md`). Run `hc --skill` only to debug Herdr outside `cw`; `herdr-app --skill` for UI layout only (routine: `cw`+`hc ls/get/read/send/keys`). On `agy` run `hc`/Herdr `cw` (status/check/start/handover/approve/rebind/close incl. `set --ack`) unsandboxed; sandbox edits/tests/git/lint.

## Seats

Default single-coord (1/project; `research` opt-in for large multi-week ops-heavy projects). `cowork/coordinator.addr`: `<project|*> <t-id> <name>` rows (1 addr may hold several), via `cw` only. `*` handles `_misc`/unlisted; owns upgrades, seats, AGENTS.md block, distilled lessons, `cw index`, stale-lock recovery.
`cowork/seats.tsv`: agent/model/effort/life (`short`/`long`)/`args`; task `agent:` overrides, `args:` extends (`-a never` per-task; cowork-seat). Pick seat by dominant work; 1 coarse owner/line, chain warm (`codex` <=25-30m); batch local prep/reviews into 1 coarse stage (no leaf micro-dispatches or speculative local churn while GPU/host blocked). Start downstream short-cache/`agy` seats (`worker-text`) once inputs ready (1 warm window + `closed --ack`); post-early-gate monitor/return -> `worker-light`.

- `coordinator` (`coordinator-alt` on low tokens): user comms, Direction/Plan/Briefs/Wrap-ups, coordinate, decide, final acceptance.
- `advisor`: reviews, proposes alternatives; never owns plan.
- `worker-heavy`: cross-module/unclear/critical-path. `worker-light`: single-module/mechanical/batch (frozen design counts unless core algo/sync). `worker-text`: docs/slides/summaries/diagrams + light shell (verify facts). `auditor`: non-author Red (fresh scope; warm narrow fixes/diffs/batched infra); recurring findings -> Brief acceptance.
- `discussion`: standalone step (cowork-seat); offload heavy algo/experiment dives (or `research`) & distill conclusions+excluded into <=25L Plan Head.
Routine: `cw status --compact` (full: `cw status`).

## Task loop

Projects: `cowork/projects/<name>/README.md` (`status: active|closed`, Direction, Plan, Resources, Decisions); standalone tasks may omit project.
Tasks end in user decision (feature/run/analysis), 1+ steps, main/side line. Steps live in State or step file.
Headers via `cw new`; status: `draft -> approved -> running -> blocked -> wrap-up -> closed`.

1. Direction: agree w/ user.
2. Plan: first Plan asks `advisor:` (default `ask`), log in README header+Decisions. Agree numbered tasks; log dated approval.
3. Draft Brief (advisor mode); user approves (`approved: user, yyyy-mm-dd`, `status: approved`). No unapproved auto-continuation. Research exception: live `research` reports `Status: ready-for-brief` + quoted user exec approval for frozen plan rev (advisor met) -> log auth/date/plan in README Decisions, write 1-line Brief citing plan sections (cmds/choices/scope/budgets/acceptance/stops/outputs), `cw set <taskfile> status=approved "approved=user, YYYY-MM-DD"`, dispatch; gaps/param/cost/delete/move/publish need approval.
4. Run: check `git status` pre-dispatch; settle routine asks. Hard asks (`cowork-worker`) -> user first. Direct-edit only small docs/records (1-3 files, no code/tests); wider/code/tests -> workers.
5. Wrap-up: draft (advisor if needed), conclusion-first (done/result/path/next/decision), update Direction/Plan post-decision. Close accepted/done idle workers promptly (`cw set <taskfile> status=closed --ack`: ends idle terminal, acks+closes so closed terminals don't linger; `--keep-terminal` skips; coord needs `--user-approved`, close keeps live) & report closed; open decisions (direction/scope/failed gate/branch/worktree) wait.
6. Repeat from 3 until user closes project; distill durable conclusions into project docs.

Advisor: `ask` offers "advisor review first"; `always` every approval; `off` on request; `auto` reviews new/3+-task Plans, critical/core-rule/schema Briefs, unsettled choices/design/risk, pushback, else notes `advisor: skipped (<reason>)`. Log adopted advice+why.
Away mode: [cowork-away](../cowork-away/SKILL.md); user's single "go" approves all queued Briefs.
Approved tasks run in parallel; Wrap-ups block nothing. Separate Task/Agent/Resource concurrency (`cowork-away` `Limits:` & project protocol; no GPU scheduler in `cw`). Keep ~3 in `Needs you`, queue rest, start as resources/ctx allow.
Briefs (`docs/plans/brief-template.md`): 1-line Plan/subgoal pointer+budgets, no spec copy; short in-record, else `docs/plans/<project>/` (`_misc`; AGENTS.md wins).
L1/L2: `cowork/projects/<p>/README.md` = ops hub (1 row/Plan `| # | Task | Seat | Status | Summary / next |`, `-` grouped; refresh at Plan changes; auths/locks); active Plan Heads (<=25L/1 KiB): `Status`, `## Key Conclusions` (Useful/Useless/Excluded), sole `## Subgoals`; `plans/<p>/README.md` static, signed sub-plans frozen.
At Wrap-up `*` runs `cw index`, `cw lessons`, confirms Takeaways.

## Resources

Resources: exclusive only, `<name>: <description>`/line, task-named; needs/durations in Plan prose (`cw new` never edits Plan). Split exclusive phases (`training-code`, `gpu`); CPU prep runs while GPU locked; locks never gate `cw start`.
Queue 1 head via `cw lock next <resource> <task|->` (backlog in Plan; holder takes before next). Only `*` recovers stale locks (`--force --holder <yyyymmdd/task>`). Only lock gates successor's exclusive phase.

## Records and messages

Commit code, data, living `docs/`; `cowork/`, `output/`, `.scratch/`, `.tmp/`, `.worktrees/` stay local (guide). Distill conclusions into living docs w/ dated Wrap-up/Decisions note.
Records: `cowork/projects/<project>/<yyyymmdd>/<task>.md` (project, else parent, else `_misc`, incl. seats/discussions); steps share parent folder; project fixed, unique/day, ID `yyyymmdd/<task>`, never moved.
Integrate shared living indexes from worker deltas unless Brief names 1 writer.
Launch task/step seats via `cw start`, never raw `hc run`.
Wait silently (end turn) for `cw report`/watch; follow `cowork-worker` report/monitor rules (no `hc wait`/sleep/ssh polls; don't trust `agy` `done`; never pass `--fyi-cc` as coord). Quiet coord: worker wake != user reply; accept/record/dispatch/fix silently unless new conclusion/decision; answer user once (never restate answered items on later wakes; mark answered vs unanswered across compact/handover). Use `cw check --compact` first; bounded reads (`output/`/`Docs/` head/summary <=40-60L, scoped `rg`/`git diff --stat`/paths/lines before full dumps); close per step 5 or `cw ack`.

## Escalation and review

Prompts: `hc read` full screen first. Answer harmless local prompts (root/worktree trust, reads, `cowork/cw`, local programs/tests). Pre-approved (user, 2026-12-02) for approved-Brief cmds (incl. user-named outside writes): session/safe-prefix (never `zsh/bash/sh -c`). Destructive/delete, data moves, Git writes, push/publish, other external writes, out-of-Brief, risky/unknown -> user (no keys). Auto-answers: guide.
Unresolved hard advisor disagreements -> user. With live `research`, check completeness/ops gates/acceptance/audits; send `evidence ready: <path>` w/o re-reading full science. `hc send` urgent decisions/failed gates/blockers immediately (user only if none live). Batch nonurgent relays in `State`, skip FYIs, carry undelivered on handover.
3-tier risk/audit aligned w/ `Pilot`/`Exploration`/`Formal` (never rerun passed audits/runs; uniform safety/permissions/data/budgets via frozen Layer-1 entry+SHA):
- Green (`Pilot`/routine on frozen infra; param/matrix/sample sweeps inheriting SHA qualification): worker self-verifies + auto/coord check; escalate on new risk.
- Yellow (`Exploration`/ordinary code/docs/plans; algo diff on frozen infra): worker targeted tests; coord reviews diff/links/facts/test output (no fresh auditor).
- Red (`Formal`, new infra, resource/eviction/lock/budget/shared core edits, irreversible/high-cost launches, headline claims): non-author `auditor` + human gate (fresh scope; warm narrow fixes/diffs/batched infra; minimal `diff+SHA/dep+evidence` pack, no repo scans; pipeline next review during active GPU runs; compute: pre-launch config, early gate, independent quant reading).
Commit accepted steps w/ explicit paths (`git add <paths>`, never `-A`), check `git diff --cached --stat`, prefix `<task>: ` unless AGENTS.md differs. Publish only via Decisions/AGENTS.md-authorized path; else/force push/rewrite need user. Prefer `git archive` for exports.
1 trunk; other branches short-lived steps. Prefer scope separation (lock critical runtime scopes, 1 integrator); `cw new --worktree` only for overlapping edits/checkout isolation. Projects may doc remote review tree. At close: merge, `git worktree remove` + `git branch -d` (`--force`/`-D` need user). Reject Wrap-up w/ unlisted branches/worktrees. Never remove worktree w/ uncommitted/ignored files, active process, live-cited path, or outside root w/o user OK.

## Size limits, consolidation, and handover

Run `cw lint` (warn-only); archive growing docs promptly; run [cowork-consolidate](../cowork-consolidate/SKILL.md) at Wrap-up if near/over limits, weekly, or milestones.
Compact/handover: prefer warm user `/compact` (same CLI) over cold handover; ban routine per-wake `hc read --lines 0` self-poll for `%`. `agy`: auto-compact (`~500k->~24k`, `1-2`x in `away`) over `60-80%` cold handover; hand over only on quota/CLI switch, `2-3` compacts/drift, or cold cache+heavy ctx. Claude: `/compact` `~250-300k`, `away` handover `~350-450k`. Codex: phase breaks/`1-2` compacts. `Handover` (<=12L): `Now`, `Active`, `Open decisions` (answered vs unanswered), `Next & guardrails` (cite active `Plan Head`; boot reads pack+Head only, never bulk-read closed records/deep reports, lazy-load on demand).
Before `Go`/long gap (wait/away/overnight): on Claude/Codex if heavy (`~250k+` 1M, `~50-60%` 256k) + >=20-30 calls ahead, remind user `/compact` (skip <20-call tails); mid-away lean reads. Archive `State` (<=3L), refresh `Handover`, no idle launch; on return continue light/warm, else cold-`adopt` ([cowork-seat](../cowork-seat/SKILL.md) 6-7).

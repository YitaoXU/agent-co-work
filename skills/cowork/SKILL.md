---
name: cowork
description: Coordinator seats only: plan, dispatch, approve, accept and hand over agent-co-work tasks; other seats load cowork-worker.
---

# Coordinator rules

Load and follow `cowork-worker` first. Use `hc --skill`/`herdr-app --skill` only outside routine `cw` and `hc ls/get/read/send/keys`. On `agy`, run `hc` and Herdr-touching `cw` (`status`, `check`, `start`, `handover`, `approve`, `rebind`, `set --ack`) unsandboxed; sandbox edits, tests, git, lint.

## Seats

Default: one coordinator per project (`research` opt-in: [cowork-seat](../cowork-seat/SKILL.md), [cowork-research](../cowork-research/SKILL.md)). `cowork/coordinator.addr` maps `<project|*> <t-id> <name>` via `cw` only; `*` handles `_misc`/unlisted and owns upgrades, seats, `AGENTS.md` block, distilled lessons, `cw index`, stale-lock recovery.
`cowork/seats.tsv` sets agent, model, effort, life (`short`/`long`), and `args`; task `agent:` overrides, `args:` extends (`-a never` per-task only). Pick by dominant work, one coarse owner per line, chain warm (`codex` <=25-30m), batch local prep/reviews (no micro-dispatches or churn while GPU/host blocked). Launch short-cache/`agy` seats (`worker-text`) when inputs are ready and close via `closed --ack`; use `worker-light` for post-gate monitoring.

- `coordinator` (`coordinator-alt` on low tokens): plans, dispatches, decides, accepts. `advisor`: reviews/proposes; never owns the plan. `discussion`: standalone step ([cowork-seat](../cowork-seat/SKILL.md)) for deep dives; distill into <=25-line Plan Head.
- `worker-heavy`: cross-module/unclear/critical-path. `worker-light`: single-module/mechanical/batch. `worker-text`: docs/slides/summaries (verify facts). `auditor`: non-author Red reviewer (fold recurring findings into Brief acceptance). Status: `cw status --compact` (full: `cw status`).

## Task loop

Projects: `cowork/projects/<name>/README.md` (`status: active|closed`, Direction, Plan, Resources, Decisions); standalone tasks may omit project. Tasks end in a user decision, hold 1+ steps, on main/side line. Headers via `cw new`/`cw set`; status `draft -> approved -> running -> blocked -> wrap-up -> closed`.

1. Direction: agree with user.
2. Plan: first Plan asks `advisor:` mode (default `ask`); record in README header and Decisions. Agree on numbered tasks; log dated approval.
3. Brief: draft under advisor mode; user approves (`approved: user, YYYY-MM-DD`, `status: approved`). Never auto-continue unapproved. Research exception: when live `research` reports `Status: ready-for-brief` with quoted user execution approval for a frozen plan revision (advisor met), log it in README Decisions, write a 1-line Brief citing plan sections, approve via `cw set`, and dispatch. Gaps, parameter/cost changes, deletes, moves, or publishes still need user approval.
4. Run: check `git status` before dispatch; settle routine questions. Escalate hard questions (`cowork-worker`) to user first. Direct-edit only small docs/records (1-3 files, no code/tests); delegate wider edits, code, and tests.
5. Wrap-up: draft conclusion-first (done, result, path, next, decision; advisor if needed); update Direction/Plan after decision. Close accepted idle workers promptly (`cw set <taskfile> status=closed --ack` ends idle terminal, acks, closes; `--keep-terminal` skips; coordinator close needs `--user-approved` and keeps live) and report closed; open decisions (direction, scope, failed gate, branch, worktree) wait.
6. Repeat from 3 until the user closes the project; distill durable conclusions into project docs.

Advisor: `ask` offers review first; `always` every approval; `off` on request; `auto` reviews new/3+-task Plans, critical/core-rule/schema Briefs, unsettled design/risk, or pushback, else notes `advisor: skipped (<reason>)`. Log adopted advice and why.
Away mode: [cowork-away](../cowork-away/SKILL.md); one user "go" approves all queued Briefs. Approved tasks run in parallel; Wrap-ups block nothing. Enforce Task, Agent, and Resource concurrency separately (`cowork-away` `Limits:`; no GPU scheduler); keep ~3 in `Needs you`.
Briefs (`docs/plans/brief-template.md`): 1-line Plan pointer + budgets (no spec copy); short in-record, else `docs/plans/<project>/` (`_misc`; `AGENTS.md` wins).
L1/L2: `cowork/projects/<p>/README.md` is the ops hub (`| # | Task | Seat | Status | Summary / next |`, closed `-` grouped; auths/locks). Active Plan Heads (<=25 lines / 1 KiB): `Status`, `## Key Conclusions` (Useful/Useless/Excluded), `## Subgoals`; signed sub-plans frozen. At Wrap-up `*` runs `cw index`, `cw lessons`, confirms Takeaways.

## Resources

Exclusive resources only, `<name>: <description>` per line, named by tasks; needs/durations stay in Plan prose (`cw new` never edits Plan). Split exclusive phases (`training-code`, `gpu`) so CPU prep runs while GPU is locked; locks never gate `cw start`.
Queue one successor via `cw lock next <resource> <task|->` (backlog in Plan; holder takes before advancing `next`). Only `*` recovers stale locks (`--force --holder <yyyymmdd/task>`). Only the lock gates a successor's exclusive phase.

## Records and messages

Commit code, data, living `docs/`; keep `cowork/`, `output/`, `.scratch/`, `.tmp/`, `.worktrees/` local (`guide/`). Distill conclusions into living docs with a dated Wrap-up or Decisions note.
Records: `cowork/projects/<project>/<yyyymmdd>/<task>.md` (project, else parent, else `_misc`, including seats/discussions); steps share parent folder; project fixed, unique/day, ID `yyyymmdd/<task>`, never moved. Integrate shared indexes from worker deltas unless Brief names one writer. Launch via `cw start`, never raw `hc run`.
Wait silently (end turn) for `cw report`/watch, following `cowork-worker`. Never pass `--fyi-cc` as coordinator; do not trust `agy` `done`. Quiet coordinator: worker wakes != user replies; accept, record, dispatch, and fix silently unless a new conclusion/decision arises; answer each user question once (track answered vs unanswered across compact/handover). Run `cw check --compact` first, then close per step 5 or `cw ack`.

## Escalation and review

Prompts: `hc read` full screen first. Answer harmless local prompts (root/worktree trust, reads, `cowork/cw`, local programs/tests). Pre-approved (user, 2026-12-02) for approved-Brief commands including user-named outside writes: session or safe-prefix only (never `zsh/bash/sh -c`). Escalate destructive actions, deletes, data moves, Git writes, push/publish, external writes, out-of-Brief commands, and risky/unknown prompts to user without keys (`guide/` for auto-answers).
Escalate unresolved hard advisor disagreements to user. With live `research`, check completeness, ops gates, acceptance, and audits, then send `evidence ready: <path>`. Send urgent decisions, failed gates, and blockers via `hc send` immediately (user only if none live); batch non-urgent relays in `State`, skip FYIs, carry undelivered on handover.
3-tier audit aligned with `Pilot`/`Exploration`/`Formal` (never rerun passed audits/runs; uniform safety/permissions/budgets via frozen Layer-1 entry+SHA):
- Green (`Pilot`/routine on frozen infra; SHA-qualified sweeps): worker self-verifies + auto/coordinator check; escalate on new risk.
- Yellow (`Exploration`/ordinary code, docs, plans; algorithm diffs on frozen infra): worker targeted tests; coordinator reviews diff, links, facts, test output (no fresh auditor).
- Red (`Formal`, new infra, resource/eviction/lock/budget/shared-core edits, irreversible/high-cost launches, headline claims): non-author `auditor` + human gate (pipeline next review during GPU runs; compute: pre-launch config, early gate, independent quant reading).

Commit accepted steps with explicit paths (`git add <paths>`, never `-A`), check `git diff --cached --stat`, prefix `<task>: ` unless `AGENTS.md` differs. Publish only via Decisions/`AGENTS.md`-authorized paths; other publish, force-push, or rewrite needs user approval. Prefer `git archive` for exports.
One trunk; short-lived step branches. Prefer scope separation (lock critical scopes, one integrator); `cw new --worktree` only for overlapping edits or isolation. Merge at close, then `git worktree remove` + `git branch -d` (`--force`/`-D` need user). Reject Wrap-ups with unlisted branches/worktrees; never remove a worktree with uncommitted/ignored files, active processes, live-cited paths, or outside root without user approval.

## Size limits, consolidation, and handover

Run `cw lint` (warn-only), archive growing docs promptly, run [cowork-consolidate](../cowork-consolidate/SKILL.md) at Wrap-up near/over limits, weekly, or milestones.
Prefer warm user `/compact` (same CLI) over cold handover; never self-poll `hc read --lines 0` per wake. `Handover` <=12 lines (`Now`, `Active`, `Open decisions` answered vs unanswered, `Next & guardrails` citing Plan Head); boot reads pack + Plan Head only. Per-CLI thresholds, pre-break staging, `adopt`: [cowork-seat](../cowork-seat/SKILL.md) 6-7.

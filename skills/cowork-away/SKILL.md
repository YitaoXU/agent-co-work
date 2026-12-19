---
name: cowork-away
description: Prepare and run a user-approved task queue while the user is away, then report results, decisions, current work, and pending tasks on return.
---

# Work while the user is away

Use when the user says they will be away (directly or quoted via research seat; record the latter as `user via research seat, quoted`). Follow [cowork](../cowork/SKILL.md) and [cowork-worker](../cowork-worker/SKILL.md) for records, approvals, audits, warm-cache reuse, report/monitor rules, and per-CLI compact/handover; each project coordinator owns its queue (`*` owns repo-wide work).

1. **Window first.** Ask duration, expected return, and window-end condition (default: only when the user says they are back or ends away, directly or quoted via research seat). Estimate durations with ~20% buffer, order to maximize finished work, and add optional extras. At expected return, finish the current step, start nothing new, and keep checks running.
2. **Before.** Ask all questions now. Create `cowork/projects/<project>/<date>/away.md` (`kind: task`, `seat: coordinator`); its Brief is the away plan:

```markdown
Window: <duration; expected return; window-end condition>
Queue with Briefs: <ordered tasks + optional extras; duration and complete numbered Brief each>
Pre-answers: <likely decisions per task with user's answer or rule>
Authorized actions: <pre-authorized actions by name, e.g. named release push or server publish>
Limits: <tokens, time, cost; 3D caps — Task concurrency (research lines), Agent concurrency (hard cap on active seats & worktrees; no autonomous spawning), Resource concurrency (project-managed GPU/hardware allocation, e.g. 1 task sharding multiple GPUs under a task cap; no GPU scheduler in cw)>
```

3. **Approve once.** Show the task list and plan. Remind `/compact` before "go" only per [cowork](../cowork/SKILL.md#size-limits-consolidation-and-handover) (`claude`/`codex` heavy + `>=20-30` calls ahead; skip light, `<20`-call tails, and `agy`). The user's single "go" approves all listed Briefs + extras: run `cw set` for `approved: user, <date>` (note `away plan` in State) and `status: approved` on `away.md` and queued tasks. Start nothing outside the queue.
4. **During.** Ask no user questions/approvals; follow quiet-coordinator (worker wakes != user replies). Window ends only on explicit user return/end-away; mid-window user answers = pre-answers (apply, log `decided`, continue queue, no return summary).
   - **Concurrency & seats**: enforce Task / Agent / Resource `Limits:` separately (never spawn seats/worktrees beyond Limits); reuse warm owner-workers and don't start downstream short-cache/`agy` seats early ([cowork](../cowork/SKILL.md#seats)).
   - **Unforeseen issues**: hard questions (science/scope/budget/risk/failed gate) or un-authorized deletions, data moves, destructive Git, pushes, or external writes park the task (`status: blocked`, `BLOCKED:` in State, log `parked`); continue independent tasks. Other unforeseen items take the reversible conservative choice (`decided`).
   - **Context & handover**: keep State current and reads lean/bounded; never self-poll `hc read --lines 0`. Use per-CLI handover rules ([cowork](../cowork/SKILL.md#size-limits-consolidation-and-handover)): `agy` lets natural auto-compact (`~500k->~24k`, `1–2`x) run instead of `60%–80%` cold handovers; `claude` `~350–450k`; `codex` phase breaks/`1–2` compacts.
   - **Monitoring, reporting & closure**: apply [cowork-worker](../cowork-worker/SKILL.md#reports-and-stops) & [cowork-worker](../cowork-worker/SKILL.md#locks-and-jobs) (1 plain `cw report`/stage, `--to --fyi-cc`, `--urgent`, non-blocking -> `State`/`--fyi`; detached jobs -> `cw monitor add --on-file` or ETA cadence, no short polling). Never attach `cw monitor` to `away.md` or coordinator seats/terminals. Global `cw watch` + idle-safe `.inbox/` alerts while tasks run. Close accepted tasks without pending decisions per `cowork`; rest stop at `wrap-up`; Takeaways wait for user.
   - **Quiet gap**: before a long idle gap or once all queued tasks/detached jobs finish or park, update `away.md` State + `away/log.md`, archive `State` (`<=3L`), refresh `Handover` without launching an idle successor, and end turn silently.
   - **Event log**: append 1 line per event to `output/<project>/<yyyymmdd>/away/log.md`:

```text
- <time> [decided|parked|issue|done|check] <task>: <what>; <evidence>
```

5. **Return.** When the user returns or ends away, first send this summary in the user's language (translating headings), then continue. Fill `away.md` Wrap-up and set `status: wrap-up` until the user answers; never infer decisions.

```markdown
Window: <start to return>; Queue progress: <n/m completed>
1. Done
   <each task: result; evidence path>
2. Decided for you
   <each pre-answer or default applied, for review>
3. Current phase
   <each running task: phase; next step; ETA>
4. Still pending
   <unstarted tasks; parked tasks with reasons>

**▶ Decision needed** (only when decisions remain; skill cowork Escalation)
1. **<self-contained question with context>** Options, recommended first.
```

6. **Handover continuity.** Preserve approved plan, queue progress, pre-answers, named authorizations, 3D limits, log path, and active checks in `away.md` State/Handover so a successor continues the window under [cowork](../cowork/SKILL.md#size-limits-consolidation-and-handover).

---
name: cowork-away
description: Prepare and run a user-approved task queue while the user is away, then report results, decisions, current work, and pending tasks on return.
---

# Work while the user is away

Use when the user says they will be away. The request and the user's go may come through the research seat, which quotes them in its report; record such approval as `user via research seat, quoted`. Read [cowork](../cowork/SKILL.md) for records, approval commands, audits, scheduled checks, and handover; each project coordinator owns its queue under the user; repo-wide work belongs to the default (`*`) coordinator.

1. **Window first.** Ask roughly how long the user will be away, their expected return, and what ends the window (default: only when the user says they are back or ends away, directly or quoted via the research seat). Estimate each task's duration, reserve about 20% buffer, and order the queue to leave the most finished work. Include optional extra tasks for an early finish. At the expected return time, finish the current step, start nothing new, and keep checks running.
2. **Before.** Ask all questions now. Create `cowork/projects/<project>/<date>/away.md` (`kind: task`, `seat: coordinator`, project as fits); its Brief is the away plan, with these sections:

```markdown
Window: <rough duration; expected return; what ends the window>
Queue with Briefs: <ordered tasks and optional extras; each duration and complete numbered Brief>
Pre-answers: <likely decisions per task, each with the user's answer or a rule>
Authorized actions: <actions pre-authorized by name, e.g. a named release push or server publish>
Limits: <tokens, GPU, time, cost, max active seats & worktrees (hard cap; no autonomous spawning of extra seats/worktrees)>
```

3. **Approve once.** Show the formatted task list and full plan. If coordinator context is heavy (`~250k+` on `1M` CLIs / `~50-60%` on `256k` CLIs) with a long queue (`>=20-30` calls ahead), remind the user to run `/compact` (user-only, or `handover` if switching CLI) before issuing "go"; skip if light or on a short tail (`<20` calls). The user's single "go" approves the plan and every listed Brief, including optional extras; use `cw set` to record `approved: user, <date>` (note `away plan` in each State) and `status: approved` on the away record and queued tasks. Begin only after that approval; start nothing outside the approved queue.
4. **During.** Ask no questions and request no approvals from the user. The window ends only when the user says they are back or ends away (directly or quoted via the research seat); answers the user gives during the window are pre-answers. Apply a pre-answer and log `decided`; continue the queue, no return summary. Never spawn extra seats or worktrees beyond Limits; reuse warm owner-workers within their CLI warm-cache window (`claude` ~60m; `codex` ~30m—chain follow-ups within ~25-30m to avoid cold starts; `agy` shorter/variable ~20-30m idle survival, expiring by ~38m with occasional large-context evictions, not a strict 5m TTL) and do not launch downstream short-cache/`agy` seats (e.g., `worker-text` drafting docs/notes) early to wait idly across long upstream runs—launch them once upstream inputs are ready so they finish contiguously inside one warm window and close (`closed --ack`). An unforeseen hard question (science, scope, budget, risk, a failed gate), or any deletion, data move, destructive Git, push, or external write not pre-authorized by name, parks the affected task: use `cw set` for `status: blocked`, write `BLOCKED:` in its State, and log `parked`. Continue independent queued tasks. For other unforeseen questions, take the reversible conservative choice and log `decided`.
   Keep State current and keep mid-away reads lean (since `/compact` is user-only while the user is away); hand over mid-away only if context grows truly heavy (`~250-350k+` on `1M` CLIs / `~50-60%` on `256k` CLIs, pre-auto-compact) with substantial queue remaining. Scheduled checks and audit tiers apply unchanged; the coordinator accepts steps and drafts Wrap-ups. Workers must not run short `sleep`/`ssh`/`wait` polling loops on remote or long (`>3-5m`) jobs: launch detached + `cw monitor add` (`--on-file <flag>` preferred when a completion/error flag can be written, or ETA-based cadence: `<30m` -> `10-15m` or 1 remote wait, `30m-2h` -> `30m`, `>2h` -> `1h-2h` or `--on-file`; reserve `10m` strictly for the final stretch `<=90m` bounded by `--until`, never across multi-hour runs) and end turn, or wait via one remote script; on scheduled-check wakes, inspect job status/log tail only and end turn if unchanged (defer full audits/analysis until completion or error). Workers must still send plain `cw report` (never downgraded to `--fyi`) for completions/stage wrap-ups, stops/blockers (`BLOCKED`, unexpected failure, hard decision), explicit coordinator gates (early gate, awaited phase/job, lock release/`next`), and idle/waiting, while non-blocking preflight-pass, job-launched, monitor-installed, intermediate sub-stage, routine mid-run batch-count, or checkpoint updates while continuing autonomously stay in `State` only (or `--fyi` if notable) without waking the coordinator. Accepted tasks without a pending user decision close as in skill cowork; the rest stop at `wrap-up`. Takeaways wait for the user. Never attach `cw monitor` to `away.md`, a coordinator seat, or a coordinator terminal (`cw monitor` is only for worker tasks watching detached external jobs). Global `cw watch` still alerts on active blocked workers, errors, or exits while tasks run; before an expected long quiet/idle gap (long wait, overnight, or once no active queued tasks or detached jobs remain—all done, at `wrap-up`, or parked `blocked`), update `away.md` State and `away/log.md`, archive `State` (`<=3` lines) and refresh `Handover` without launching an idle successor, end your turn, and wait silently for user return.
   Append every decision, parked task, issue, completion, and check to `output/<project>/<yyyymmdd>/away/log.md`, one event per line:

```text
- <time> [decided|parked|issue|done|check] <task>: <what>; <evidence>
```

5. **Return.** When the user explicitly says they are back or ends away (directly or quoted via the research seat), first send this summary in the user's language (per AGENTS.md), then continue. Translate the template headings for that response. Fill the away record's Wrap-up and set its status to `wrap-up` until the user answers; never infer their decisions.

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

6. **Handover continuity.** The away record is recovery context: preserve its approved plan, queue progress, pre-answers, named authorizations, limits, log path, and active checks in State/Handover. A successor reads that record and log and continues the same window and queue under [cowork's handover rules](../cowork/SKILL.md#size-limits-consolidation-and-handover).

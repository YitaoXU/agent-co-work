---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow `AGENTS.md`; run `cowork/cw` standalone (one command; no `&&`, `;`, `|`).

## Work

- Follow Brief in order, settle defaults; stop and report hard questions (science, scope, budget, risk, failed gate) first.
- Edit only your record and Brief outputs (discussion: +user-requested); index deltas unless sole writer; headers via `cw set`.
- `State` <=10 lines; archive history and receipts verbatim to `log.md`. Undelivered stay in `State`; delivered/queued/read -> `Receipts`.
- Wrap-up: result, path, 1-3 `- lesson:`, next, decision, `Branches and worktrees` (why kept). Never infer decisions; coordinator sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/` (Brief wins); `.scratch/` host receipts; `.tmp/<task>/` scratch (export first, never cite).
- Outputs, logs, receipts immutable: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or new run naming superseded. Never rerun passed acceptance; training != acceptance; label untested layers.
- Cite gitignored `cowork/`/`output/` in backticks in tracked docs, never links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` (1 line, never `--fyi`): once per stage/done, plus stops, blockers, decisions, syncs, gates, or idle waits. Log routine progress in `State`. `--urgent`: stop-now only. Run `report` + `lock release`/`expect` unsandboxed.
- `--to <task> --fyi-cc`: worker-auditor fix loops (<=2 rounds) only; no duplicate plain `cw report` same turn (emergencies pass; watcher quiet after recorded handoffs; pending `--fyi` rides next report). Auditor sends verdict/PASS to coordinator.
- Stop: `State` `BLOCKED: <reason>` (`UNBLOCKED:` clears), then report. Unexpected fail: stop and report state-changing work (launch, shared env, move, delete); re-runnable code fixes until decision, frozen asset, or budget. Recheck sandbox errors unsandboxed.
- Bounded reads (<=40-60L; scoped search/`git diff --stat` first). Advisors cite path/command/fact (<=2 rounds). Auditors: non-author (fresh Red; warm fixes/diffs), diff+SHA+evidence pack, findings in outputs.
- User replies: end decisions with `**▶ Decision needed**` (numbered bold options, rec first, user language/question tool); open done/Wrap-up/failed-gate/escalation with 2-3L `diff` (`+` done, `-` risk); backtick code/paths; no color; long math in `.md`.

## Git and code

- Never stage/commit (`mv`, not `git mv`), reset hard, discard, clean, stash, force-push, or rewrite history. Work in root or `.worktrees/<task>`.
- Code: simple, general, owning module; drop superseded code/tests (retained compat); no literals; rerun + log SHA after core edits. Test logic, regressions, preflight/e2e; lint docs.
- Jobs: frozen Layer-1 entry+SHA (no per-task monitor/eviction/budget rewrites), stop/budget limits, no wrappers, same-shell env, separate test out.

## Locks and jobs

- Check host/resources before `cw lock take`. Multi-resource: reserve `next`, fixed-order take, hold on fail, advance `next` post-verify. Locks != host guards.
- `cw lock expect`: advisory (no early launch; direct calls write no `State` line). `cw lock release <r> --evidence <path>`: phase report (no extra report); exit 3/error -> `cw status` first. Separate `State` lines: release, return, close, archive.
- Detached/remote (>3-5m): no short polls; one wait or `cw monitor add <taskfile>` (`--on-file` or ETA cadence; `cw monitor rm` before close) and end turn. Wakes check status/tail only.

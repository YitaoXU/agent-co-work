---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow `AGENTS.md`; run `cowork/cw` standalone (one command; no `&&`, `;`, `|`).

## Work

- Follow Brief in order, settle defaults; stop and report hard questions (science, scope, budget, risk, failed gate) first.
- Edit only your record and Brief outputs (discussion: +user-requested); index deltas unless sole writer; headers via `cw set`.
- `State` <=10 lines of <=300 chars; archive history and receipts verbatim to `log.md`. Undelivered stay in `State`; delivered/queued/read -> `Receipts`.
- Wrap-up: result, path, 1-3 `- lesson:`, next, decision, `Branches and worktrees` (why kept). Never infer decisions; coordinator sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/` (Brief wins); `.scratch/` host receipts; `.tmp/<task>/` scratch (export first, never cite).
- A `summary.md` opens with <=8 lines: question, answer, usable or not, next step. Explain each label where it first appears. Give each number one home; other pages state the conclusion and link there.
- Outputs, logs, receipts immutable: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or new run naming superseded. Never rerun passed acceptance; training != acceptance; label untested layers.
- Cite gitignored `cowork/`/`output/` in backticks in tracked docs, never links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` (1 line; never `--fyi` for actionable notices): once per stage/done, plus stops, blockers, decisions, syncs, gates, or idle waits. Log routine progress in `State`. Counts of sub-batches and forecasts within the limit stay in `State`; a coordinator who gets one as a plain report tells the worker to stop the first time. `--urgent`: stop-now only. Run `report` + `lock release`/`expect` unsandboxed.
- Who gets which message: follow [cowork-seat](../cowork-seat/SKILL.md) step 8; never send a duplicate plain `cw report` in the same turn.
- Stop: `State` `BLOCKED: <reason>` (`UNBLOCKED:` clears), then report. Unexpected fail: stop and report state-changing work (launch, shared env, move, delete); re-runnable code fixes until decision, frozen asset, or budget. Recheck sandbox errors unsandboxed.
- Bounded reads (<=40-60L; scoped search/`git diff --stat` first). Advisors cite path/command/fact (<=2 rounds). Auditors: Red-only, non-author (<=1 review + 1 recheck; findings -> tests, not new gates), diff+SHA+evidence pack in outputs.
- User replies: end decisions with `**▶ Decision needed**` (numbered bold options, rec first, user language/question tool); open done/Wrap-up/failed-gate/escalation with 2-3L `diff` (`+` done, `-` risk); backtick code/paths; no color; long math in `.md`.

## Git and code

- Never stage/commit (`mv`, not `git mv`), reset hard, discard, clean, stash, force-push, or rewrite history. Work in root or `.worktrees/<task>`.
- Code: simple, general, owning module; drop superseded code/tests (retained compat); no literals; rerun + log SHA after core edits. Test logic, regressions, preflight/e2e; lint docs.
- Jobs: committed project entry+config (no per-run packages/seals/wrappers/GO tickets), soft task budget, same-shell env, separate test out.

## Locks and jobs

- Check host/resources before `cw lock take`. Multi-resource: reserve `next`, fixed-order take, hold on fail, advance `next` post-verify. Locks != host guards.
- `cw lock expect`: advisory (no early launch; writes no `State`). `cw lock release <r> --evidence <path>`: phase report (no extra); exit 3/err -> `cw status` first. Separate `State` lines: release, return, close, archive.
- Detached/remote (>3-5m): no short polls; one wait or `cw monitor add <taskfile>` (`--on-file` or ETA cadence; `cw monitor rm` before close) and end turn. Wakes check status/tail only.

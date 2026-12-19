---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow AGENTS.md; run `cowork/cw` standalone (no `&&`/`;`/`|`), prefer single cmds.

## Work

- Do Brief in order, settle defaults; stop+report hard questions (science/scope/budget/risk/failed gate) first.
- Edit only your record/Brief outputs (discussion: +user-requested); give index deltas unless writer. Headers: `cw set`.
- State <=10 lines; archive history/CLI receipts verbatim to `log.md`. Undelivered stay; delivered/queued/read -> `Receipts`. Name branches/worktrees.
- Wrap-up: result, path, 1-3 `- lesson:`, next, decision, `Branches and worktrees` (why kept). Don't infer decisions; coord sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/`; Brief path wins (never "correct").
- `.scratch/` host receipts; `.tmp/<task>/` scratch/probes (never cite; export first).
- Outputs/logs/receipts immutable: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or new run naming superseded.
- Never rerun passed acceptance; train/select metrics != independent acceptance; label untested layers.
- Tracked docs cite gitignored `cowork/`/`output/` in backticks, never links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` (1-line; never `--fyi`): 1/stage or completion (no split PASS+Wrap-up or registered/locked wakes), stops/blockers/decisions, sync, gates (early/awaited/`next`), idle/waiting. Non-blocking preflight/launch/monitor/progress -> `State`/`--fyi`. `--to <task> --fyi-cc`: authorized worker-auditor loops; `--urgent`: stop-now only. Run `cw report` + lock release/expect unsandboxed.
- Stop: State `BLOCKED: <reason>` (`UNBLOCKED:` clears), then report.
- Unexpected failure: stop+report state-changing work (launch/shared env/move/delete); re-runnable fixes code until decision/frozen/dep/budget.
- Sandbox errors don't prove missing hardware/services: recheck in real context, note where.
- Read evidence first (bounded: `output/`/`Docs/` head/summary <=40-60L; scoped `rg`/`git diff --stat`/paths/lines). Advisors cite path/cmd/fact (<=2 rounds). Auditors: non-author (fresh new Red; reuse warm narrow fixes/diffs), diff+SHA+evidence pack (no full-repo scans), findings in outputs.
- To user (not `cw report`): end decisions with 1 `**▶ Decision needed**` block (chat lang/question tool); open completions/Wrap-ups/failed gates/escalations with 2-3L `diff` (`+` done/rec, `-` risk; skip routine); numbered bold questions (rec first); code-quote names/paths/nums; no ANSI/HTML/LaTeX color; long math once in `.md` (chat: 2-3L+`file://`).

## Git and code

- Never stage/commit (`mv`, not `git mv`), `git reset --hard`, `checkout -- .`, `restore .`, `clean`, `stash`, `push --force`, rewrite history.
- Work only in project root or `.worktrees/<task>`.
- Code: simple/general; extend owning module; delete superseded code/tests; compat only for retained artifacts; no case/run literals; core compute edits -> new runs (log commit).
- Tests: nontrivial logic, regressions, critical preflight/e2e (not mocks alone); docs: link/lint checks.
- Jobs: cite frozen Layer-1 infra entry+SHA (no per-task monitor/eviction/budget rewrites), stop/budget limits, no per-run wrappers, env in same shell, separate test outputs.

## Locks and jobs

- Check host/resources pre-`cw lock take`; multi-resource: reserve via `next`, fixed-order take, hold on fail, advance `next` after verify; locks != host guards.
- `cw lock expect`: advisory (no early launch); `cw lock release <r> --evidence <path>` = phase report; exit 3/error -> `cw status` first.
- Lock release, data return, close, archive: separate State lines (time+path).
- Detached/remote >3-5m: no short `sleep`/`ssh`/`wait` polls; 1 remote wait or detached + `cw monitor add <taskfile>` (`--on-file <flag>` or <30m `10-15m`, 30m-2h `30m`, >2h `1h-2h`/`--on-file`; `10m` final <=90m `--until` only; `cw monitor rm` pre-close) & end turn. Wakes: status/tail only; end turn if unchanged (no mid-run audit).

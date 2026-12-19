---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow AGENTS.md; run `cowork/cw` standalone (no `&&`/`;`/`|`), single cmds.

## Work

- Do Brief in order, settle defaults; stop+report hard asks (science/scope/budget/risk/failed gate) first.
- Edit only own record/Brief outputs (discussion: +user-asked); index deltas unless writer. Headers: `cw set`.
- State <=10L; archive history/CLI receipts verbatim -> `log.md`. Undelivered stay; delivered/queued/read -> `Receipts`. Name branches/worktrees.
- Wrap-up: result, path, 1-3 `- lesson:`, next, decision, `Branches and worktrees` (why kept). No inferred decisions; coord sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/`; Brief path wins. `.scratch/` host receipts; `.tmp/<task>/` scratch/probes (never cite; export first).
- Outputs/logs/receipts immutable: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or new run naming superseded. Never rerun passed acceptance; train/select != independent acceptance; label untested layers.
- Tracked docs cite gitignored `cowork/`/`output/` in backticks, never links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` (1-line; never `--fyi`): 1/stage or done (no PASS+Wrap-up or registered/locked wakes), stops/blockers/decisions, sync, gates (early/awaited/`next`), idle/waiting. Non-blocking preflight/launch/monitor/progress -> `State`/`--fyi`. `--urgent`: stop-now only. Run report + lock release/expect unsandboxed.
- `--to <task> --fyi-cc`: bounded worker-auditor narrow-fix loops (<=2 rounds) only; never follow w/ duplicate plain `cw report` same turn (watcher silent after handoffs; FYIs ride next plain report); auditor sends final verdict/PASS straight to coord (no PASS bounce to worker).
- Stop: State `BLOCKED: <reason>` (`UNBLOCKED:` clears), then report. Unexpected fail: stop+report state-changing work (launch/shared env/move/delete); re-runnable fixes code until decision/frozen/dep/budget. Sandbox error != missing hardware/services: recheck real context, note where.
- Bounded reads (`output/`/`Docs/` head/summary <=40-60L; scoped `rg`/`git diff --stat`/paths/lines). Advisors cite path/cmd/fact (<=2 rounds). Auditors: non-author (fresh Red; warm narrow fixes/diffs), diff+SHA+evidence pack (no repo scan), findings in outputs.
- To user (not report): end decisions w/ 1 `**▶ Decision needed**` block (chat lang/question tool); open done/Wrap-up/failed-gate/escalation w/ 2-3L `diff` (`+` done/rec, `-` risk; skip routine); numbered bold asks (rec first); `code` names/paths/nums; no ANSI/HTML/LaTeX color; long math once in `.md` (chat: 2-3L+`file://`).

## Git and code

- Never stage/commit (`mv`, not `git mv`), `git reset --hard`, `checkout -- .`, `restore .`, `clean`, `stash`, `push --force`, rewrite history. Work only in root/`.worktrees/<task>`.
- Code: simple/general; extend owning module; drop superseded code/tests; compat for retained artifacts; no case/run literals; core compute edits -> new runs (log SHA).
- Tests: nontrivial logic, regressions, preflight/e2e (not mocks only); docs: link/lint.
- Jobs: cite frozen Layer-1 entry+SHA (no per-task monitor/eviction/budget rewrite), stop/budget limits, no per-run wrappers, env same shell, separate test out.

## Locks and jobs

- Check host/resources pre-`cw lock take`; multi-resource: `next` reserve, fixed-order take, hold on fail, advance `next` post-verify; locks != host guards.
- `cw lock expect`: advisory (no early launch); `cw lock release <r> --evidence <path>` = phase report (no extra `cw report`); exit 3/error -> `cw status` first. Release/data return/close/archive: separate State lines (time+path).
- Detached/remote >3-5m: no short `sleep`/`ssh`/`wait` polls; 1 wait or detached + `cw monitor add <taskfile>` (`--on-file <flag>` or <30m `10-15m`, 30m-2h `30m`, >2h `1h-2h`/`--on-file`; `10m` final <=90m `--until` only; `cw monitor rm` pre-close) & end turn. Wakes: status/tail only; unchanged -> end (no mid-run audit).

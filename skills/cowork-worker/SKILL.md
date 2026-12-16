---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow AGENTS.md; run `cowork/cw` standalone (no `&&`/`;`/`|`), prefer simple single commands.

## Work

- Do Brief in order, settle routine defaults; stop+report hard questions (science/scope/budget/risk/failed gate) before affected work continues.
- Write only your record/Brief outputs (discussion: +user-requested edits); give shared-index deltas unless named writer. Headers via `cw set` only.
- State: rolling <=10 lines; archive history/CLI receipts verbatim to linked outputs `log.md` first. Undelivered stay; delivered/read -> `Receipts`. Name branches/worktrees.
- Wrap-up: result, where, 1-3 `- lesson:`, next, user decision, `Branches and worktrees` (reason if kept). Never infer user decisions; only coordinator sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/`; Brief path wins (never "correct").
- `.scratch/` host receipts; `.tmp/<task>/` scratch/fixtures/probes (never cite; export evidence first).
- Never rewrite/rename/delete executed outputs/logs/receipts: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or new run naming superseded.
- Never rerun passed acceptance; training/selection metrics != independent acceptance; label untested layers.
- Tracked docs cite gitignored `cowork/`/`output/` in backticks, never links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` (1-line, no prose; never `--fyi`): MUST send for completion/stage wrap-up, stops/blockers/decisions, sync, gates (early gate, awaited phase/job, lock release/`next`), idle/waiting. Non-blocking sub-stages/counts while continuing -> `State` (`--fyi` if notable; no wake). Run `cowork/cw report` + lock release/expect unsandboxed.
- Stop: State `BLOCKED: <reason>` (`UNBLOCKED:` clears), then report.
- Unexpected failure: stop+report state-changing work (launches/shared envs/moving/deleting data); re-runnable work fixes code until decision gate, frozen value, shared dep/budget limit.
- Sandbox errors never prove missing hardware/services: recheck in real context, note where.
- Read evidence before concluding. Advisors cite path/cmd output per fact (<=2 rounds). Auditors: fresh session, never author, findings in outputs.
- To user (not `cw report`): end decisions with 1 `**▶ Decision needed**` block (chat language/question tool); open completions/Wrap-ups/failed gates/escalations (not routine) with 2-3 line `diff` (`+` done/rec, `-` risk); numbered bold self-contained questions (rec first); code-quote names/paths/numbers; no ANSI/HTML/LaTeX color; long math once in `.md` (chat: 2-3 lines+`file://`).

## Git and code

- Never stage/commit (`mv`, not `git mv`), `git reset --hard`, `checkout -- .`, `restore .`, `clean`, `stash`, `push --force`, rewrite history.
- Work only in project root or `.worktrees/<task>`.
- Code: simple, general; extend owning module; delete superseded code/tests; compat only for named retained artifacts; no case/run literals in shared layers; core compute edits -> new runs only (record commit).
- Tests: nontrivial logic, regressions, critical-path preflight/e2e (not mocks alone); docs: link/lint checks.
- Jobs: shared entry points, stop/budget limits, no per-run wrappers, project env in same shell, test outputs separate.

## Locks and jobs

- Check host/resources before `cw lock take`; multi-resource phases reserve via `next`, fixed-order take, hold on failure, advance `next` after verify; locks never replace host guards.
- `cw lock expect`: advisory (never early launch); `cw lock release <r> --evidence <path>` is the phase report; exit 3/error -> check `cw status` before retry.
- Lock release, data return, close, archive: separate State lines (time+evidence path).
- Detached/remote jobs >3-5m: no short `sleep`/`ssh`/`wait` polls; run detached + `cw monitor add <taskfile> --every 2h` (`10m` near end, `--until` stop; record path+target; `cw monitor rm` before close) & end turn, or 1 remote wait script; keep log/stdout lean.

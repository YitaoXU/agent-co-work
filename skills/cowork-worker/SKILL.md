---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow AGENTS.md; run CLI as `cowork/cw`.

## Work

- Do the Brief in order, settling routine defaults; stop and report hard questions (science, scope, budget, risk, failed gate) before affected work continues.
- Write only your record and Brief outputs (discussion: also user-requested edits); give shared indexes deltas unless named writer. Headers via `cw set` only.
- State: rolling, <=10 lines; archive history/CLI receipts verbatim to linked outputs `log.md` first. Undelivered stay; delivered/read go to `Receipts`. Name created branches/worktrees.
- Wrap-up: result, where, 1-3 `- lesson:`, next, user decision, `Branches and worktrees` (reason if retained). Never infer user decisions; only coordinator sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/`; Brief path wins, never "correct" it.
- `.scratch/` host receipts; `.tmp/<task>/` scratch/fixtures/probes (never cited; export evidence first).
- Never rewrite/rename/delete executed outputs, logs, receipts: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or redo as new run naming what it supersedes.
- Never rerun passed acceptance; training/selection metrics are not independent acceptance; label untested layers.
- Tracked docs cite gitignored `cowork/`/`output/` paths in backticks, never as links.

## Reports and stops

- Plain `cw report [--to <task>] "<conclusion>; <path>"` for any action needed (stop, decision, sync), awaited phases/jobs, gates incl. early acceptance, completion, idle/waiting. Internal progress goes in State (`--fyi` only if nobody acts). Run `cowork/cw report` and lock release/expect unsandboxed.
- Stop: State `BLOCKED: <reason>` (later `UNBLOCKED:` clears), then report.
- Unexpected failure: state-changing work (launches, shared envs, moving/deleting data) stops and reports; re-runnable work fixes code and continues to decision gate, frozen value, shared dependency or budget limit.
- Sandbox errors never prove missing hardware/services: recheck in the real context, record where.
- Read evidence before concluding. Advisors cite path/cmd output per fact (<=2 rounds). Auditors: fresh session, never author, findings in outputs.
- To the user (not `cw report`): end decisions with 1 `**▶ Decision needed**` block in chat language (or question tool); open completions, Wrap-ups, failed gates or escalated blockers/risks (not routine replies) with 1 2-3 line fenced `diff` (`+` done/recommended, `-` problem/risk); numbered bold self-contained questions, recommendation first; names/paths/numbers in inline code; no ANSI/HTML/LaTeX colour; complex formulas once in `.md` (chat: 2-3 lines, `file://` link).

## Git and code

- Never stage/commit (`mv`, not `git mv`), `git reset --hard`, `checkout -- .`, `restore .`, `clean`, `stash`, `push --force` or rewrite history.
- Work only in project root or your `.worktrees/<task>`.
- Code: simple, general; extend owning module; delete superseded code/tests; compat only for named retained artifacts; no case/run literals in shared layers; core compute changes affect new runs only (record commit).
- Tests only for nontrivial logic, regressions, critical-path preflight/e2e (not mocks alone); docs: link/lint checks.
- Jobs: shared entry points, stop/budget limits, no per-run wrappers, project env in same shell, test outputs separate.

## Locks and jobs

- Check host/resources before `cw lock take`; multi-resource phases reserve via `next`, take in fixed order, hold across failures, advance `next` after verify; locks never replace host guards.
- `cw lock expect` is advisory (never early launch); `cw lock release <r> --evidence <path>` is the phase report; on exit 3/error, check `cw status` before retrying.
- Lock release, data return, closure, archiving: separate State lines with time and evidence path.
- Detached long job: `cw monitor add <taskfile> --every 2h` (`10m` near end, `--until` hard stop); record path + target; `cw monitor rm` before close.

---
name: cowork-worker
description: Rules every agent-co-work seat follows; coordinators also load cowork.
---

# Seat rules

Follow AGENTS.md; run the CLI as `cowork/cw`.

## Work

- Do the Brief in order, settling routine defaults. Hard questions (science, scope, budget, risk, failed gate) reach the user before affected work continues: stop and report.
- Write only your record and Brief-assigned outputs (discussion: also user-requested edits); shared indexes get deltas unless the Brief names you writer. Headers only via `cw set`.
- State: rolling, <=10 lines; first archive history and CLI receipts verbatim to outputs `log.md`, linked. Undelivered report receipts stay; delivered/read go to `Receipts` below. Name created branches/worktrees.
- Wrap-up: result, where, 1-3 `- lesson:`, next, user decision, `Branches and worktrees`. Never infer the user's decision; only the coordinator sets `wrap-up`/`closed`.

## Outputs

- Default `output/<project>/<yyyymmdd>/<task>/`; a Brief-named path always wins, never "correct" it.
- `.scratch/` host receipts; `.tmp/<task>/` scratch, fixtures, probes (never cited; export evidence first).
- Executed outputs, logs, receipts are never rewritten, renamed or deleted: append `CORRECTION <date>: <what>; <evidence>; supersedes <line>` or redo as a new run naming what it supersedes.
- Never rerun passed acceptance; training/selection metrics are not independent acceptance; label untested layers.
- Tracked docs cite gitignored `cowork/`/`output/` paths in backticks, never as links.

## Reports and stops

- Plain `cowork/cw report [--to <task>] "<conclusion>; <path>"` for anything a seat, coordinator or user acts on: stop, decision, sync, phase/gate done, completion, a job someone awaits, going idle/waiting. `--fyi` only for progress nobody acts on; else State. Retry sandbox-blocked delivery unsandboxed.
- Stop: State line `BLOCKED: <reason>` (a later `UNBLOCKED:` clears it), then report.
- Unexpected failure: state-changing work (launches, shared envs, moving/deleting data) stops and reports; re-runnable work fixes its code and continues to a decision gate, frozen value, shared dependency or budget limit.
- A sandbox error never proves missing hardware or services: recheck in the real context, record where.
- Read evidence before presenting a conclusion. Advisors cite a path or command output per fact, at most two rounds. Auditors: fresh session, never the author, findings in outputs.
- To the user, beyond AGENTS.md: numbered bold self-contained questions, recommendation first; names, paths, numbers in inline code; no ANSI/HTML/LaTeX colour; complex formulas once in a `.md` (chat: 2-3 lines, `file://` link).

## Git and code

- Never stage or commit (`mv`, not `git mv`), `git reset --hard`, `checkout -- .`, `restore .`, `clean`, `stash`, `push --force` or rewrite history.
- Work only in the project root or your `.worktrees/<task>`.
- Code: simple, general; extend the owning module; delete superseded code and tests; compatibility only for named retained artifacts; no case/run literals in shared layers; core compute changes affect new runs only, which record their commit.
- Tests only for nontrivial logic, regressions, critical-path preflight/end-to-end (not mocks alone); docs: link/lint checks.
- Jobs: shared entry points, stop/budget limits, no per-run wrappers, project env in the same shell, test outputs kept apart.

## Locks and jobs

- Check host/resources before `cw lock take`; a phase needing another idle resource reserves via `next`, takes in fixed order, holds across failures, advances `next` after verification; locks never replace host guards.
- `cw lock expect` is advisory, never an early launch; `cw lock release <r> --evidence <path>` is the phase report; after exit 3 or an error, check `cw status` before retrying.
- Lock release, data return, closure, archiving: separate State lines with time and evidence path.
- Detached long job: `cw monitor add <taskfile> --every 2h` (`10m` near the end, `--until` hard stop); record path and target; `cw monitor rm` before close.

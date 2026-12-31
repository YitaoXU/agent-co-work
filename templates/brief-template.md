# Plan NNN: <title>, brief

Role: `<seat>` (`<agent> <model> <effort>`). Task file: `cowork/projects/<project>/<yyyymmdd>/<task>.md`. Plan/subgoal: `<plan-path>#<section>` (1-line pointer; cite instead of copying spec). Tier (optional): `<Pilot (Green) | Exploration (Yellow) | Formal (Red)>`.

## Goal

State the question or deliverable, and why it matters for the plan, in 1–2 plain sentences.

## Steps

1. **<location/path>** <exact action or command>. Done when <observable condition is verified>.
2. **<location/path>** <next action or command>. Done when <observable condition is verified>.

Write one instruction per line. Name phase transitions, owners, required reports, and any discussion seat receiving results. Follow `cowork-worker` and `cowork-seat` step 8 for reporting (plain `cw report`, `--to <task>`, `--urgent`, `--fyi`, `cw lock release --evidence`; routine progress in `State`; no duplicate plain report). Decide every choice or give a default (no "if needed", "as appropriate", "consider"). Each gate states what it rules out, failure action, and control calibration in the same setting.

## Inputs, history, and evidence

- Exact paths, entry points, commits, and budgets (nothing to search for). Read summary or TOC first; open sections on demand.
- Frozen Layer-1 infra (jobs): `<entry point>@<SHA>` — verify clean/exact SHA before launch; never rewrite monitoring, eviction, or hard-budget guards (escalate to Red if infra must change).
- Auditor minimal pack (`seat: auditor`): `<git diff / range>`, `<SHA & deps>`, `<evidence paths>` (cited inputs only; no repo/history scans).
- Permission history, budget history, and evidence lists go here, below the steps.

## Non-goals and constraints

- Allowed files: `<exact paths>`; do not touch `<out-of-scope paths>`.
- Budget limits: `<time / GPU / tokens; Task / Agent / Resource caps; reuse warm worker; no autonomous seats or worktrees; bounded read-only helpers: default 0 — opt-in: local readers <=2 total, <=2 concurrent, 90 s, 12k combined tokens, read <paths> only; stop & join before handover/close>`.
- Disallowed actions: `<e.g. staging/commits, schema/seat edits>`; scratch/fixtures go in `.tmp/<task>/`.

## Acceptance checks

- `<exact command>` -> `<expected exit code or output>`.
- `git diff --check` -> clean; only allowed files changed.

## Stop and report if

Conditions that change a conclusion or next step. Write `BLOCKED: <reason>` in `State` and run `cowork/cw report "<conclusion>; <evidence path>"`.

## Outputs

Exact paths this task writes (Brief wins over `output/<project>/<yyyymmdd>/<task>/` and `AGENTS.md`; preserve citations). Sweeps name a `<50`-line readout (counts, exclusions, failures, units, outcome rows, raw paths/row IDs) with raw data. Omit `summary.md` unless a deliverable (open `<=8` lines, explain labels: `cowork-worker`). `worker-light`: every file; `worker-text`: sources, deliverable, audience; add an example if unclear.

## Completion summary

Write once in `## Wrap-up`, then run `cowork/cw report "<conclusion>; <evidence path>"` (1 line): Result, Where, `- lesson:` (1–3), Proposed next, User decision (pending).

# Plan NNN: <title>, brief

Role: `<seat>` (`<agent> <model> <effort>`). Task file: `cowork/projects/<project>/<yyyymmdd>/<task>.md`. Plan/subgoal: `<plan-path>#<section>` (1-line pointer; cite instead of copying spec). Experiment tier (optional): `<Pilot (Green) | Exploration (Yellow) | Formal (Red)>`.

## Goal

State the question this answers or the deliverable it produces, and why it matters for the plan, in one or two sentences.

## Inputs

- Frozen Layer-1 infra (when running jobs): `<entry point>` at commit `<SHA>` (verify clean/exact SHA before launch; never rewrite monitoring, eviction, or hard-budget guards per task).
- Auditor minimal pack (when `seat: auditor`): `<git diff / commit range>`, `<SHA & dependency manifest>`, `<evidence paths>` (read only cited inputs; no full-repo or history scans).
- List exact paths, existing entry points, commits, and budgets; leave nothing the agent has to search for. Read a doc's summary or TOC first and open sections only on demand.

## Steps

1. **<location and path>** <action with the exact command>. Done when <observable condition has been used or verified>.
2. **<location and path>** <next action with the exact command>. Done when <observable condition has been used or verified>.

Write one action per step. Name phase transitions, who acts and which reports are required (name the discussion seat here if worker results go to it). Send one plain `cw report` per stage/completion (no split `PASS` + `Wrap-up` double wakes or `"registered"`/`"locked"` plain wakes), stops, decisions, sync, gates (early acceptance, awaited phases/jobs, `next`), and idle/waiting; use `--to <task>` to report worker results or science questions to the named discussion seat or for authorized worker↔auditor narrow-fix loops (recording a silent coordinator FYI; plain `cw report` stays mandatory for audit verdicts, stops, blockers, failed gates, GPU, locks, permissions, env, or budget) and `--urgent` strictly for stop-now emergencies. Lock release with evidence is its phase report. Keep internal progress in State. Use `--fyi` only when nobody acts. Avoid "if needed", "as appropriate", and "consider"; decide every choice or give a default. Each gate states what it rules out and what happens on failure; calibrate stop thresholds against a control in the same setting.

## Non-goals and constraints

- Files allowed to change: `<exact paths>`; do not touch `<out-of-scope paths>`.
- Frozen Layer-1 infra guard: use `<entry point>@<SHA>` as-is (verify before launch; no per-task monitoring/eviction/hard-budget guard rewrites; escalate to Red if infra changes are needed).
- Budget limits: `<time / GPU / tokens; Task / Agent / Resource concurrency caps; reuse warm worker on this line; no autonomous extra seats or worktrees; optional bounded read-only helpers: default 0 — if authorized: local readers <=2 total, <=2 concurrent, 90 s, 12k combined tokens, read <paths> only; stop & join before handover/close>`.
- Actions not allowed: `<e.g. staging/commits, schema or seat edits>`; put disposable scratch and test fixtures in `.tmp/<task>/`.

## Acceptance checks

- `<exact command>` -> `<expected exit code or output>`.
- `git diff --check` -> clean, and only the allowed files above changed.

## Stop and report if

List conditions whose outcome changes a conclusion or what runs next. At a stop, write `BLOCKED: <reason>` in the task's State and run `cowork/cw report "<conclusion>; <evidence path>"`.

## Outputs

For sweeps, name a compact readout (<50 lines) with counts, exclusions, failures, units, outcome rows and raw paths/row IDs alongside raw data. List exact paths of all files this task writes, including records and durable evidence (default `output/<project>/<yyyymmdd>/<task>/`, subject to the AGENTS.md layout). These exact Brief paths take precedence over defaults; preserve existing citations. Omit an extra `summary.md` unless it is an explicit deliverable ("Write once": `## Wrap-up` owns conclusion, next action, decision, and evidence reference).
A `worker-light` Brief names every file to touch. A `worker-text` Brief names the sources, target deliverable and audience. Include an example when the output format is unclear.

## Completion summary

Write once: `## Wrap-up` in the task record owns conclusion, next action, decision, and evidence reference (do not duplicate it in an extra `summary.md` unless required as a deliverable). Fill `## Wrap-up`, then run `cowork/cw report "<conclusion>; <evidence path>"` (1-line conclusion + evidence path only, no prose walls):

- Result: what was carried out and verified.
- Where: output paths, evidence, and commits.
- lesson: <one to three lesson lines>.
- Proposed next: the next action for the coordinator to review.
- User decision: pending until the user decides.

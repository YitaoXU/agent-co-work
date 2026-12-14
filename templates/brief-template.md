# Plan NNN: <title>, brief

Role: `<seat>`. Task file: `cowork/projects/<project>/<yyyymmdd>/<task>.md`. Plan/subgoal: `<plan-path>#<section>` (1-line pointer; cite instead of copying spec).

## Goal

State the question this answers or the deliverable it produces, and why it matters for the plan, in one or two sentences.

## Inputs

List exact paths, existing entry points, commits, and budgets; leave nothing the agent has to search for. Read a doc's summary or TOC first and open sections only on demand.

## Steps

1. **<location and path>** <action with the exact command>. Done when <observable condition has been used or verified>.
2. **<location and path>** <next action with the exact command>. Done when <observable condition has been used or verified>.

Write one action per step. Name phase transitions, who acts and which reports are required. Report gates (including early acceptance), awaited phases/jobs, stops, decisions, sync, completion and idle/waiting immediately. Lock release with evidence is its phase report. Keep internal progress in State. Use `--fyi` only when nobody acts. Avoid "if needed", "as appropriate", and "consider"; decide every choice or give a default. Each gate states what it rules out and what happens on failure; calibrate stop thresholds against a control in the same setting.

## Non-goals and constraints

- Files allowed to change: `<exact paths>`; do not touch `<out-of-scope paths>`.
- Budget limits: `<time / GPU / tokens / max seats & worktrees; reuse warm worker on this line; no autonomous extra seats or worktrees>`.
- Actions not allowed: `<e.g. staging/commits, schema or seat edits>`; put disposable scratch and test fixtures in `.tmp/<task>/`.

## Acceptance checks

- `<exact command>` -> `<expected exit code or output>`.
- `git diff --check` -> clean, and only the allowed files above changed.

## Stop and report if

List conditions whose outcome changes a conclusion or what runs next. At a stop, write `BLOCKED: <reason>` in the task's State and run `cowork/cw report "<conclusion>; <evidence path>"`.

## Outputs

For sweeps, name a compact readout (<50 lines) with counts, exclusions, failures, units, outcome rows and raw paths/row IDs alongside raw data. List exact paths of all files this task writes, including records and durable evidence (default `output/<project>/<yyyymmdd>/<task>/`, subject to the AGENTS.md layout). These exact Brief paths take precedence over defaults; preserve existing citations.
A `worker-light` Brief names every file to touch. A `worker-text` Brief names the sources, target deliverable and audience. Include an example when the output format is unclear.

## Completion summary

Fill `## Wrap-up` in the task record, then run `cowork/cw report "<conclusion>; <evidence path>"` (1-line conclusion + evidence path only, no prose walls):

- Result: what was carried out and verified.
- Where: output paths, evidence, and commits.
- lesson: <one to three lesson lines>.
- Proposed next: the next action for the coordinator to review.
- User decision: pending until the user decides.

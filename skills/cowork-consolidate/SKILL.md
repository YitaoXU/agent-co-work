---
name: cowork-consolidate
description: Consolidate accumulating agent-co-work records, decisions, lessons, archives, outputs, and agent memory at length guidelines, Wrap-ups, weekly reviews, or milestones.
---

# Consolidate records

Read [cowork-worker](../cowork-worker/SKILL.md) for ownership and immutable evidence; length guidelines are below. Project coordinators integrate their project records; the default (`*`) coordinator owns repo-wide indexes and distilled lessons; workers roll up only their own State and assigned outputs.

1. At weekly consolidation, run `cw lint` and raise its Git advisories with the user. Inspect the requested scope at task Wrap-up when length guidelines approach or are exceeded, weekly, or at project milestones. Inventory the classes below, their current counts, active constraints, and cited evidence before editing.
2. Before shortening a page, move the old text word for word to `history.md` or the record's `log.md`, and check that every moved line is there. Keep dates, provenance, active decisions, blockers, and links to original evidence. Never infer a user decision or rewrite old records or evidence.

| Class | Trigger / guideline | Consolidation action |
|---|---|---|
| Task State | Near 10 nonempty lines or >300 chars | Move old history and verbatim LOCK/HANDOVER/REPORT receipts to `log.md` (default `output/<project>/<yyyymmdd>/<task>/log.md`), check every moved line is there, then keep a rolling summary, milestone timestamps/paths, and that link in `State` (`Receipts` rules: [cowork-worker](../cowork-worker/SKILL.md)). |
| Project Decisions / Plan | Near 20 lines/rows or >300 chars; milestone | Move closed Plan rows and older Decisions verbatim to `cowork/projects/<name>/history.md`, check every moved line is there, and link it. Keep open Plan rows only and one-line Decisions ([cowork](../cowork/SKILL.md#task-loop)); promote durable rules to `docs/`. Plan doc `## Decisions` over 20 lines: move older lines verbatim to its archive note. |
| Lessons | Daily at Wrap-up; weekly or near 40 README lines | Run `cw lessons [yyyymmdd]`, inspect task sources, and discuss Takeaways with the user. Distill equivalent lessons into `cowork/lessons/README.md` with source links and Last consolidation date; remove rules now in docs/skills, roll older batches (e.g. over 30 days) into `cowork/lessons/archive/yyyy-mm.md`, and preserve source task Wrap-ups. |
| Overview / Goal / Handover | Before index/handover; guidelines 60 / 3 / 20 | Close accepted tasks with `result=` ([cowork](../cowork/SKILL.md#task-loop)), then run `cw index`: `cowork/README.md` drops closed tasks after 7 days; per-project `INDEX.md` lists open tasks, 30 recently closed tasks (title and result), and monthly `index/<yyyymm>.md` pages. Condense Goal and Handover without moving records. |
| Prose archives | Wrap-up/milestone; advisory 10 loose drafts | Merge superseded prose verbatim into dated `docs/archive/` (or existing `history/` or per-folder `archive/`) rollups and note the merge in Wrap-up or Decisions. Executed findings, logs, and receipts stay at their original paths. |
| Outputs / scratch | Wrap-up/milestone; project storage policy | Distill conclusions into `docs/` (`summary.md` opening and one home per number: [cowork-worker](../cowork-worker/SKILL.md#outputs); no hand-kept output lists: [cowork](../cowork/SKILL.md#task-loop)). Prune unreferenced intermediates only under project policy or a user-approved manifest; cited evidence and receipts stay protected. |
| Agent memory | Wrap-up/milestone or duplication; advisory 80 lines | Promote durable conventions to `docs/` or `AGENTS.md`, remove stale task pointers, and retain a compact index of active, non-obvious pointers. Verify memory against project docs and records. |

3. Have `*` run `cw index`, `cw lessons` for relevant days, and `cw lint`; review duplicate diagnostics and resolve redundancy within authorized scope. Regenerating lessons preserves Takeaways; confirm changed Takeaways with the user.
4. Report changed paths, preserved history locations, remaining warnings, and cleanup needing a policy or user decision.

`cowork/cw lint` guidelines: `Goal <=3`, `State <=10`, `Handover <=20`, project `Decisions <=20`, `Plan <=20` rows; an entry in these sections has at most 300 characters (`cw lint` warns above that). Also `lessons/README.md <=40`, `cowork/README.md <=60`, skill `cowork-worker <=4 KB`, `cowork <=10 KB`, and duplicate lines >40 chars (closed records and generated `INDEX.md`/`index/*.md` exempt).

Length and duplicate warnings are advisory; they do not block index, init or lint. Invalid project/header/seat schemas, names and paths remain hard failures.

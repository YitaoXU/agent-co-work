# Docs

## Summary
This file maps each documentation role to a path in this project, so agents know where to read and write. Keep it short and free of live counters. Open a section only when you need it.

Read before doing: see the routing table in the root `AGENTS.md`. Live work is in `cowork/projects/<name>/README.md`; durable state is in `STATUS.md` (if present).

## Role -> path

Core: plans, results, implementation, archive. Add the others when needed. Small projects start from plans and results; research projects promote ideas to core.

| Role | Path | Owner | Notes |
|---|---|---|---|
| plans / tasks | `plans/` | coordinator | `Status:` draft / ready-for-brief / briefed / done / superseded, then `Summary`. |
| results / readouts | `results/` | | Readouts (question, setup, result, conclusion, evidence) and registries (ID, status, evidence). |
| implementation | `implementation/` | | How it is built and run. |
| archive | `archive/` | | Superseded prose. |
| background | `background/` | | Literature, problem setting. |
| ideas | `ideas/` | research seat (pilot), else coordinator | User-authored notes stay the user's. |
| products | `manuscripts/`, `talks/` | | What leaves the project. Not called `outputs`. |
| personal notes | `notes/<person>/` | each person | Daily notes and drafts; may be local-only. May link out; nothing links in. |
| decisions | `STATUS.md` | coordinator | Working decisions live in `cowork/projects/<name>/README.md`. |

Edit the Path column to match this project's folders; a role may list several paths; delete unused roles. Mark a role `local-only` if its files are untracked. Existing folders stay where they are.

## Folder rules

- Second level by line or topic; each folder has a README index (one line per file); split above about 15 files.
- Start every doc with a `Summary` of about 5 lines (what it is, conclusion or state, where the details are); add a short TOC above about 100 lines. Read the summary first, sections on demand.
- A restructure keeps an old -> new path map in the archive (for example `archive/PATHMAP.tsv`).
- Executed evidence stays in `output/<project>/<yyyymmdd>/<task>/`; tracked docs cite it in backticks and never link into `cowork/` or `output/`.
- Obsidian vaults: an agent `mv` does not update links; keep basenames unchanged and unique, and rewrite path-qualified links.

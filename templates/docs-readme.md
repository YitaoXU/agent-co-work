# Docs

## Summary
This file maps each documentation role to a path in this project, so agents know where to read and write. Keep it short and free of live counters. Open a section only when you need it.

Read before doing: see the routing table in the root `AGENTS.md`. Live operational state (active Plans, seats, locks, authorizations) is in `cowork/projects/<name>/README.md`; optional tracked `STATUS.md` (`<=45` lines) holds 1–2 hop links to active Plans and durable conclusions.

## Role -> path

Core: plans, results, implementation, archive. Add the others when needed. Small projects start from plans and results; research projects promote ideas to core.

| Role | Path | Owner | Notes |
|---|---|---|---|
| plans / tasks | `plans/` | research seat (opt-in) for plans, else coordinator | Active L2 Plan Head (`<=25` lines / `<=1 KiB`: `Status:`, `## Key Conclusions` Useful/Useless/Excluded, sole `## Subgoals` table); folder README is a static index; signed sub-plans stay frozen; coordinator writes Briefs. |
| results / readouts | `results/` | | Readouts (question, setup, result, conclusion, evidence) and registries (ID, status, evidence). |
| implementation | `implementation/` | | How it is built and run. |
| archive | `archive/` | | Superseded prose. |
| background | `background/` | | Literature, problem setting. |
| ideas | `ideas/` | research seat (opt-in), else coordinator | User-authored notes stay the user's. |
| products | `manuscripts/`, `talks/` | | What leaves the project. Not called `outputs`. |
| personal notes | `notes/<person>/` | each person | Daily notes and drafts; may be local-only. May link out; nothing links in. |
| decisions | `STATUS.md` / tracked plans | coordinator (plan science/design: opt-in research seat) | Durable scientific/design conclusions in tracked Plan/synthesis/`STATUS.md` (written by opt-in research seat in plan `## Decisions` when active, linked once by coordinator); operational authorizations/locks in `cowork/projects/<name>/README.md` (coordinator). |

Edit the Path column to match this project's folders; a role may list several paths; delete unused roles. Mark a role `local-only` if its files are untracked. Existing folders stay where they are.

## Folder rules

- Second level by line or topic; each folder has a static README index (one line per file, no live status counters); split above about 15 files.
- Start every ordinary doc with a `Summary` of about 5 lines (what it is, conclusion or state, where the details are) and every active plan with a `<=25`-line (`<=1 KiB`) Plan Head; keep signed sub-plans frozen and add a short TOC above about 100 lines. Read the head/summary first, sections on demand.
- Project-owned conventions remain fully compatible: line-1 authority badges (such as `Sole Authority`, `Reference`, or `Superseded by <path>`), custom layers (such as `directions/` or synthesis docs), existing on-disk casing (such as `Docs/`), and per-file named writers.
- A restructure keeps an old -> new path map in the archive (for example `archive/PATHMAP.tsv`).
- Executed evidence stays in `output/<project>/<yyyymmdd>/<task>/`; tracked docs cite it in backticks and never link into `cowork/` or `output/`.
- Obsidian vaults: an agent `mv` does not update links; keep basenames unchanged and unique, and rewrite path-qualified links.

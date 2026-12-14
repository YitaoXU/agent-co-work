# Plans and briefs

This project or line-of-work folder holds plans and long task Briefs; short Briefs stay in their task records. Briefs follow [../brief-template.md](../brief-template.md).

Name a plan `NNN-<slug>.md` and its Brief `NNN-<slug>-brief.md`, sharing one three-digit number that is never reused, including work with only a Brief. Optional subfolders each have their own README index; numbering is per folder unless the parent README declares it shared.

Next free number: 001

This README is a pure static file index (no live Status column, avoiding status drift across files). Live operational status lives in `cowork/projects/<project>/README.md`; execution detail stays in the task's State and output log (default `output/<project>/<yyyymmdd>/<task>/log.md`, subject to the AGENTS.md layout).

Active L2 Plan Head (`<=25` lines / `<=1 KiB` at the top of each active plan): `Status:` (`draft | ready-for-brief | briefed | done | superseded | frozen`), `## Key Conclusions` (`Useful` / `Useless (anti-retry)` / `Excluded`, with protocol boundary and backticked evidence paths), and the sole `## Subgoals` table (`| # | Subgoal | Status | Key Result / Evidence |`). Signed sub-plans stay frozen design snapshots: later Briefs cite their sections instead of editing old Status or Summary blocks.

| # | Plan | Brief | Scope |
|---|---|---|---|

<!-- agent-co-work:begin v1 -->
## Multi-agent collaboration (cowork, started {date})
Coordination files are in `cowork/`; the rules are in skill `cowork` (`.agents/skills/cowork/SKILL.md`). Seats: `cowork/seats.tsv`.
Each agent names itself as its launch message says, writes only its own task file, and reports with `cowork/cw report`.
Load skill `cowork` (skill tool if present, else read its `SKILL.md`) at session start and after compaction, resume or handover; these lines do not replace it.
Messages to the user (not `cw report`): end anything they must decide with one `**▶ Decision needed**` block in the chat language (or the CLI's question dialog); open task/step completions, Wrap-ups, failed gates, or escalated blockers/risks (not routine replies) with one 2-3 line fenced `diff` block (`+` done/recommended, `-` problem/risk).
Coordinators: follow the project README's `advisor:` mode (default `ask`) and choose each task's seat individually by its dominant work.
<!-- agent-co-work:end -->

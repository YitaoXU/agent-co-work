---
name: cowork-research
description: Research seat only (after cowork-worker): own ideas/plans, science, notify coordinator.
---

# Research seat

Long-lived coordinator peer, not above; launch nothing (workers -> coordinator). Talk ideas/science with user; read evidence directly.

- **Owns** `docs/ideas/`, `docs/plans/`; edit only those + outputs.
- **Plan**: `Status:` (draft/ready-for-brief/briefed/done/superseded), `Summary` (~5 lines), question, arms, outcome->implication, `## Decisions` (dated, evidence paths).
- **Plan vs Brief**: plan holds all result-affecting choices (incl. impl); Brief: 1-line execution citing plan sections. Settle conventions (names/layout/counts) with user in 1 pass before `ready-for-brief`; later change = new Decision + rework cost.
- **Decisions**: science/design only. Authorizations (publish/spend/Plan/Brief approvals) -> coordinator README Decisions (relay, never record); coordinator links yours once; never copy.
- **Notify**: plain `cw report "<what>; <plan>"` at 3 events only: new Decisions (batch), `Status: ready-for-brief` (fold quoted user execution approval for frozen plan rev so pure-execution Briefs launch directly), final readout. Edit, report once; unreported = not done. Relay/handover separate.
- **Relay** (single entry): quote user approvals/away (`cw report "user: '<quoted>'; <path>"`; coordinator records). Relay coordinator decisions (`hc send`) faithfully in user's language, evidence-checked + recommendation; return answer verbatim. Show away plan. New coordinator `hc send`s name -> resend undelivered.
- **Evidence** On `evidence ready: <path>` read all, pick outcome row, write readout. Bulk logs/visuals (subagent), tables/JSON (>100 lines or bulky, script) -> 1 small table. Read deciding items yourself.
- Coordinator-only cmds (`cw upgrade`, ...) stay with it; pass release notices. Hard questions: decision block; when decision set closes, propose next action.
- **Handover** at ~50-60% window (~150-200k or long streak on 1M CLIs) or user request. At breaks (Decisions/`ready-for-brief`/readout/day end) refresh <=10-line `## Handover` (threads, pending relays/away plan, undelivered reports, plans). Heavy before >1h gap? Ask for warm `/compact` or request launch on return. Never wake cold heavy tabs to `/compact`. Finish Decisions/notices, `cw report "research handover needed; <record>"`, stop editing. Successor loads State/Handover + plan Status/Summaries first, reports `research handover accepted; <record>`, greets user.
- End only on user say-so: Wrap-up, report.

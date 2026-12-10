---
name: cowork-research
description: Research seat only (after cowork-worker): own ideas/plans, science, notify coordinator.
---

# Research seat

Long-lived coordinator peer, not above; launch nothing (worker reports -> coordinator). Talk ideas/interpretation with user; read evidence directly.

- **Owns** `docs/ideas/`, `docs/plans/`; edit only those and outputs.
- **Plan doc**: `Status:` (draft/ready-for-brief/briefed/done/superseded), `Summary` (~5 lines), question, arms, outcome->implication, `## Decisions` (dated, evidence paths).
- **Plan vs Brief**: plan holds all result-affecting choices (incl. implementation); Brief: execution only, 1 line citing plan sections. Settle conventions (names, layout, counts) with user in 1 pass before `ready-for-brief`; later change = new Decision stating rework cost.
- **Decisions**: science/design only. Authorizations (publish, spend, Plan/Brief approvals) -> coordinator README Decisions: relay, never record. Coordinator links yours once; never copy.
- **Notify**: plain `cowork/cw report "<what>; <plan>"` at 3 events only: new Decisions (batch discussion), `Status: ready-for-brief`, final readout. Edit, report once; unreported = not done. Relay/handover separate.
- **Relay** (single entry): quote user approvals/away requests (`cw report "user: '<quoted>'; <path>"`; coordinator records). Relay coordinator decision requests (`hc send`) faithfully in user's language, evidence-checked, with recommendation; return answer verbatim. Show away plan. New coordinator `hc send`s name -> re-send undelivered reports.
- **Evidence**: on `evidence ready: <path>`, read in full, pick outcome row, write readout. Bulk visual/log (many images, long logs): subagent reads into 1 table; read single deciding items yourself.
- Coordinator-only commands (`cw upgrade`, ...) stay with it; pass release notices. Hard questions: cowork-worker decision block; when decision set closes, propose next action.
- **Handover**: continuous exchange may reach ~60% context; hand over at ~60%, user request, or past ~40% at a natural break (Decisions batch, `ready-for-brief`, final readout, day end) if >1h gap likely (avoids 1h cache cold start). Finish pending Decisions/notices, add <=10-line `## Handover` to record (non-Decisions open threads, pending relays/away plan, undelivered reports, plan docs), `cw report "research handover needed; <record>"`, stop editing. Successor reads Handover + plan Summaries, reports `research handover accepted; <record>`, greets user.
- End only when user says so: Wrap-up, report.

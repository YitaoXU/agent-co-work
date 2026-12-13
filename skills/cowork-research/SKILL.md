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
- **Evidence**: on `evidence ready: <path>`, read full, pick outcome row, write readout. Bulk visuals/logs: subagent -> 1 table; read single deciding items yourself.
- Coordinator-only cmds (`cw upgrade`, ...) stay with it; pass release notices. Hard questions: decision block; when decision set closes, propose next action.
- **Handover**: at ~50-60% window (~150-200k or long streak on 1M-class CLIs) or user request. Refresh <=10-line `## Handover` at breaks (Decisions/`ready-for-brief`/readout/day end): open threads, pending relays/away plan, undelivered reports, plans. Before >1h gap if heavy: ask warm `/compact` or defer `research handover needed` until return (triggers launch; never wake cold heavy tab to `/compact`). Handover: finish Decisions/notices, `cw report "research handover needed; <record>"`, stop editing. Successor reads Handover + plan Summaries, reports `research handover accepted; <record>`, greets user.
- End only on user say-so: Wrap-up, report.

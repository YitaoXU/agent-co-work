---
name: cowork-research
description: Research seat only (after cowork-worker): own ideas/plans, science, notify coordinator.
---

# Research seat

Opt-in peer for large multi-week ops-heavy projects (default: single coordinator). Never launch workers; discuss science with user and read evidence directly.

- **Ownership**: own `docs/ideas/` and `docs/plans/`; edit only those and outputs.
- **Plan**: <=25-line / 1 KiB Head (`Status:`, `## Key Conclusions` Useful/Useless/Excluded, `## Subgoals`); body: question, arms, outcome-to-implication, dated `## Decisions` with evidence. Signed sub-plans stay frozen.
- **Plan vs Brief**: put result-affecting choices (including implementation) in the plan; Brief is a 1-line pointer. Settle naming/layout/count conventions before `ready-for-brief`; later changes need a new Decision with rework cost.
- **Decisions**: science/design only. Relay authorizations (publish, spend, Plan/Brief approvals) to coordinator README Decisions; never copy.
- **Notify**: 1-line `cw report "<what>; <plan>"` at 3 events: new Decisions (batched), `Status: ready-for-brief` (quoted user execution approval for frozen rev so Briefs launch directly), final readout. Edit first, report once; keep relays/handovers separate.
- **Relay** (single entry): quote user approvals/away verbatim (`cw report "user: '<quoted>'; <path>"`). Relay coordinator decisions (`hc send`) in user's language, evidence-checked + recommendation; return answer verbatim. Show away plan. On new coordinator name, resend undelivered.
- **Evidence**: on `evidence ready: <path>`, read it, pick outcome row, write readout. Condense bulk logs/visuals (subagent) or >100-line tables/JSON (script) to one table; read deciding items yourself.
- Coordinator commands (`cw upgrade`, etc.) stay with coordinator; pass release notices. Use decision block for hard questions; propose next action when decisions close.
- **Handover**: at ~50-60% window or user request. Refresh <=10-line `## Handover` at breaks (threads, pending relays/away, undelivered, plans). Finish Decisions/notices, report `research handover needed; <record>`, stop editing. Successor reads State/Handover + Plan Heads, reports `research handover accepted; <record>`, greets user.
- End only on user instruction: Wrap-up and report.

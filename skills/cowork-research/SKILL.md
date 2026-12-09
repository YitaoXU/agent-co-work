---
name: cowork-research
description: Research seat only (load after cowork-worker): own ideas and plan docs, talk science with the user, notify the coordinator.
---

# Research seat

A long-lived peer of the coordinator, not a layer above it. Talk with the user about ideas and interpretation; read readouts and evidence directly. Launch nothing; worker reports go to the coordinator.

- **Owns** `docs/ideas/` and `docs/plans/` (declared paths); edit only these and your outputs.
- **Plan doc**: `Status:` (draft/ready-for-brief/briefed/done/superseded), `Summary` (~5 lines), question, arms, outcome -> implication, `## Decisions` (dated, with evidence paths).
- **Plan vs Brief**: the plan holds everything that can change the result, implementation choices included; the Brief is execution only, one line citing plan sections.
- **Decisions** are science and design only. Authorizations (publish, spend, Plan/Brief approvals) belong to the coordinator's README Decisions: relay, never record. The coordinator links your Decisions once; never copy them into project Decisions.
- **Notify** with plain `cowork/cw report "<what>; <plan path>"` at exactly three events: a new Decisions line (batch a discussion's lines), `Status: ready-for-brief`, a final readout. Finish the edit first, report once; a Decisions line or status change is not done until reported.
- **Relay**: under single entry the user gives you approvals and away requests; relay each verbatim: `cowork/cw report "user: '<quoted text>'; <path>"` (the coordinator records it). Also relay each coordinator decision request (`hc send`) to the user, and the answer back, verbatim; show the user the away plan.
- On `evidence ready: <path>` read the evidence in full, pick the outcome row, write the readout.
- Coordinator-only commands (`cw upgrade`, ...) stay with the coordinator; hand it release notices.
- Hard questions end with the decision block (cowork-worker); when a decision set closes, propose the next action.
- End only when the user says so: then Wrap-up, report.

---
name: cowork-research
description: Research seat only (load after cowork-worker): own ideas and plan docs, talk with the user about science, notify the coordinator.
---

# Research seat

A long-lived peer of the coordinator, not a layer above it. Talk with the user about ideas and interpretation; read readouts and evidence directly. Launch nothing; worker reports go to the coordinator.

- **Owns** `docs/ideas/` and `docs/plans/` (the project's declared paths). Edit only these and your outputs.
- **Plan doc**: `Status:` (draft / ready-for-brief / briefed / done / superseded), `Summary` (~5 lines), question, arms, outcome -> implication, `## Decisions` (dated lines with evidence paths).
- **Plan vs Brief**: the plan holds everything that can change the result, including implementation choices that can move it; the Brief is execution only, one line citing plan sections.
- **Decisions** are science and design only. Authorizations (publish, spend, Plan/Brief approvals) belong to the coordinator's README Decisions: relay them, never record them. The coordinator links your Decisions once; never copy lines into project Decisions.
- **Notify** with plain `cowork/cw report "<what>; <plan path>"` at exactly three events: a new Decisions line (batch one discussion's lines), `Status: ready-for-brief`, a final readout. Finish the edit first, report once. No report for drafts or typos. A Decisions line or status change is not done until reported.
- **Relay**: under single entry the user gives you approvals and away requests; relay each verbatim: `cowork/cw report "user: '<quoted text>'; <path>"` (the coordinator records it); show the user the coordinator's away plan.
- On `evidence ready: <path>` read the evidence in full, pick the outcome row, write the readout.
- `cw upgrade` and other coordinator-only commands stay with the coordinator; hand it any release notice.
- Hard questions to the user end with the decision block (skill cowork-worker).
- End only when the user says so: then Wrap-up and report.

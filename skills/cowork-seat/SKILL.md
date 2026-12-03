---
name: cowork-seat
description: Change an agent-co-work seat, start or inspect its tasks, or perform coordinator handover.
---

# Operate a seat

Read [cowork](../cowork/SKILL.md) for seat selection, launch, approval, and handover rules.

1. Run `cowork/cw seats` and select the requested seat. Missing template-default seats remain available through fallback; `cw seat set` can append such a seat to an older project's table.
2. Follow [cowork-init's seat questions](../cowork-init/SKILL.md#initialize-a-project): outside the sandbox probe `command -v claude codex agy`, discover models and model-dependent efforts, and propose only installed CLIs (including single-CLI presets). Show the table and ask keep defaults / adjust seats; for adjustments ask each seat's default / type your own `agent model effort [life]`, listing valid values. Claude uses its question tool (at most four questions per call); other coordinators ask in chat. Include discussion when relevant, warn about missing CLIs, and confirm the full resulting table. Do not offer `ultra`.
3. For named seats, run `cowork/cw seat set [--args='...'] <seat[,seat...]> <agent> <model> <effort> [short|long]`. The list is validated together. Each seat keeps its life when omitted. To change explicit rows using a model, preview `cowork/cw seat swap <old-model> <new-model> [--agent A] [--effort E] [--args='...']`, then add `--apply`. Both commands preserve omitted args on the same adapter and print any args dropped on an adapter switch. Use `--args=-` to clear or supply replacement options. Never set `-a never` seat-wide. Inspect the affected running/blocked records and the caller's single State entry. Changes take effect on relaunch.
   For multiple projects, add `--all` to the swap preview outside the sandbox. Review the machine defaults, registered roots, matching seats, args and each default coordinator. After confirmation add `--apply`. This updates the machine defaults and current project, requests local applies from other live default coordinators and prints the commands for offline projects. Missing roots are skipped.
4. To launch a prepared task, inspect `cowork/cw start <taskfile> --print`, then run `cowork/cw start <taskfile>`.
5. Inspect progress with `cowork/cw check <taskfile>` or `cowork/cw status`; use `cowork/cw approve <t>` to inspect a blocked prompt under cowork's approval rules.
6. For handover, prepare the outgoing record using [cowork’s handover rules](../cowork/SKILL.md#size-limits-consolidation-and-handover). Inspect the read-only `cw handover pack` if needed. Run `cowork/cw handover context` or `tokens` for all held rows, or `cw handover project <name>` for one held project. The successor record preserves the launch prompt.
7. In a launched successor, read its seat record and run `cowork/cw handover --accept`. From a fresh tab, use `cowork/cw handover adopt` for a cold takeover, optionally selecting the predecessor with `--from`, a single project with `--project`, or the seat with `--seat`. Read the printed pack, open additional records when context is missing, restate the outgoing summary in the user's language, conclusion first, and continue. Obtain the user's consent before closing the previous terminal.

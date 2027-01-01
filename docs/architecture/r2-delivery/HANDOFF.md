# R2 Delivery Handoff

<!-- handoff-state
state: idle
active_task: null
last_completed: null
stop_reason: null
release: R2
entry_gate: 065a
updated_at: 2026-12-26T00:30:00Z
-->

## Current state

R2 (Engine-first before mid-2027,
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md),
[ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
is **ready to activate immediately after R1 finishes** (`065` release +
[`065a`](../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)
frozen `B0-R1-065a` baseline on `unpolar-performance`). R2 is unblocked from
`BYOM-01` (which gates R5).

- **Delivery contract:** [`docs/specs/r2-delivery-contract.yaml`](../specs/r2-delivery-contract.yaml)
- **Backlog & DAG:** [`docs/r2-delivery/README.md`](README.md)
- **Selector command:**
  `python3 .agents/skills/implement-next-r1-ticket/scripts/next_ticket.py --release R2 --check`
- **Closure card:** [`REL-R2-01`](tasks/REL-R2-01-r2-release-signoff-and-cutover-closure.md)

## Activation procedure after `065a` closes

1. Verify `065` and `065a` are `status: Done` in `docs/r1-delivery/tasks/`.
2. Use `active_r2_cards` in the [delivery contract](../specs/r2-delivery-contract.yaml).
   Change all 28 cards under `docs/r2-delivery/tasks/` from `Deferred` to
   `Planned`, including `ENG-CLI-01`..`ENG-CLI-03`, `CLASS-R2-01`, `RULESET-R2-01` and `DEV-REACH-R2-01`.
   The seven cards in `optimization_r2` are already planned.
3. Update this handoff to reflect active R2 delivery. Run
   `next_ticket.py --release R2 --check` and `verify_architecture.py all`.
4. Follow the [dependency graph](README.md) from the start gates through
   `REL-R2-01`. After `ENG-05` and `OPT-GUARD-R2-01`, run `O12a`–`O12d` before
   `O12`. Wait for `078c`, `ENG-05b` and `O12` before `O14`, then run `O15`.

## Session log

- `2026-12-26`: Initialized R2 handoff and executable contract
  (`docs/specs/r2-delivery-contract.yaml`) after pre-R2 architecture audit.
  Awaiting R1 `065` + `065a` completion.

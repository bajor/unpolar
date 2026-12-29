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

R2 (Engine-first before the June 2027 Data Science Summit talk,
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
2. Flip the 22 R2 cards in `docs/r2-delivery/tasks/` (`PERF-R2-01`, `POL-R2-01`,
   `CI-R2-01`, `DEAD-R2-01`, `ARCH-SYNC-R2-01`, `BMB-R2-01`, `ENG-01`, `FV-01`,
   `ENG-02`, `ENG-02a`, `FV-02`, `ENG-03`, `ENG-04`, `ENG-04b`, `ENG-04c`,
   `PERF-R2-02`, `FV-03`, `OPT-GUARD-R2-01`, `ENG-06`, `ENG-05`, `ENG-05b`,
   `REL-R2-01`) from `status: Deferred` to `status: Planned`.
3. Run `next_ticket.py --release R2 --check` and `verify_architecture.py all`.
4. Start with the R2 start gates (`PERF-R2-01`, `POL-R2-01`, `CI-R2-01`,
   `DEAD-R2-01`, `ARCH-SYNC-R2-01`, optional `BMB-R2-01`, plus `ENG-06` in
   parallel), then execute the Rust engine and formal verification chain
   through `ENG-05b`, `O12` -> `O14` -> `O15`, and `REL-R2-01`.

## Session log

- `2026-12-26`: Initialized R2 handoff and executable contract
  (`docs/specs/r2-delivery-contract.yaml`) after pre-R2 architecture audit.
  Awaiting R1 `065` + `065a` completion.

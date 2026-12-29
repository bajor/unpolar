# Optimization Delivery Handoff (`OPT`)

<!-- handoff-state
state: idle
active_task: null
last_completed: null
stop_reason: null
release: OPT
updated_at: 2026-12-26T00:30:00Z
-->

## Current state

Standalone pre-cutover optimization experiments (`O01`..`O11`, `O13` under
`docs/optimization-delivery/tasks/`) are tracked here independently of R2
engine delivery (`O12`, `O14`, and `O15` belong to R2 under
[`docs/specs/r2-delivery-contract.yaml`](../specs/r2-delivery-contract.yaml)).

- **Backlog:** [`docs/optimization-delivery/README.md`](README.md)
- **Selector command:**
  `python3 .agents/skills/implement-next-r1-ticket/scripts/next_ticket.py --release OPT --check`

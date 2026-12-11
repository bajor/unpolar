---
id: "050"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["045a", "041"]
status: Planned
---
# 050. Harden X and Instagram pre-inference lifecycle and isolation

**[design choice, split 2026-12-10]** Harden extraction, observation,
permission-loss and `Degraded` isolation across X and Instagram before
inference exists. End-to-end inference, active-filter, dim/reveal and
global-disablement isolation run in [task 050b](050b-x-instagram-inference-isolation.md)
after task 075; runbook updates belong to [task 061](061-user-guide-and-runbook.md).

## Read first

- [Agent protocol](../agent-protocol.md)
- [R1 plugins](../../adr/0062-r1-bundles-x-and-instagram.md)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decisions 12 and 13)
- [Plugin resilience](../../06-plugin-architecture.md#compatibility-and-resilience)
- [Failure authority](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)

## Deliver

1. Audit coverage, then exercise both plugins for SPA navigation, back/forward,
   text edits, virtualized node recycling (visual `boundingClientRect.top`
   ordering), multiple tabs/windows, permission loss, and
   `Extension context invalidated` / disconnected background channel handling
   in the content script (synchronously stripping active state, `fail-open`) on
   task 020a's isolated fixtures (using `045a`'s test-only `ModelReadiness =
   .ready` + `hasActiveFilter = true` `020a` bridge stub, excluded from Release
   under `SITE-01`/`REL-01`, so active observation runs before tasks `072a`/`073`;
   no real post content enters evidence).
2. Reproduce background/native termination and app-side consent withdrawal or
   site disablement during active observation. Verify stale extraction
   snapshots are dropped cleanly and the supported private/profile contract holds.
3. With both X and Instagram open, prove independent switches, Safari access,
   Instagram `EmptyText`/out-of-scope handling and `Degraded` status in both
   directions: an off, denied or degraded site does zero content work while the
   other continues observing normally.
4. Repair shared root causes in `content-filtering` and keep plugin degradation
   strictly local.

## Verification and evidence

SITE-01 and SMK-01: use distinct X and Instagram fixtures including identical
source-local IDs on different sites. Assert observations never cross sites or
sessions, inactive tabs submit no work, and failures remain local.

## Stop conditions

Do not add global retry loops, retain raw page snapshots for diagnostics, mask
unsupported extraction as success or depend on inference/filters (those run in
task 050b).

## Acceptance

Both R1 plugins have reproducible pre-inference lifecycle fault coverage and
independent activation and failure boundaries across X and Instagram.

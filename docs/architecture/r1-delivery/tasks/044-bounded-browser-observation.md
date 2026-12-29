---
id: "044"
trail: F
repository: github.com/bajor/unpolar
depends_on: ["042"]
status: Done
completed_at: 2026-12-29
completed_commit: "c8f3ef50a89a207ceb0ad9cc5faa8cc7abe606f4"
completed_ref: "https://entire.com/gh/bajor/-/trails/293/changes/unpolar/54"
---
# 044. Implement bounded browser observation

**[design choice]** Observe only active-site items through the declared viewport lifecycle.

## Read first

- [Agent protocol](../agent-protocol.md)
- [SitePlugin contract](../../06-plugin-architecture.md#siteplugin-contract)
- [PERF-04 to PERF-06](../../20-enforcement.md#203-gate-catalog)
- [Activation adapter](042-page-activation-and-refresh.md)

## Deliver

1. Add thin DOM/viewport adapters with the qualified observer mechanisms and bounded
   per-page state. Do not introduce per-item native status calls or scroll polling.
2. Track item entry/exit, session and content revision via a `WeakMap` covering
   **all mounted containers** (not only dimmed ones): on in-place DOM recycling
   where `itemId` or `contentRevision` changes, synchronously strip dimming if
   present and `unobserve` + re-`observe` the container with
   `IntersectionObserver` before scheduling evaluation; snapshot within the byte
   cap before a virtualized node can change identity, and split outbound native
   batches early whenever serialized JSON payload size would exceed
   `native_batch.max_bytes` (`32,768 B` in `perf/budgets.yaml`) even when item
   count is `<= native_batch.max_items` (`8`).
3. Detach observers and release transient references on disablement, navigation,
   permission loss and page teardown. Keep native domain decisions out of the DOM shell.

## Verification and evidence

Use a synthetic feed with repeated insertion/recycling and fake bridge counters.
Assert bounded observations, retained snapshots and messages, not timing or private
DOM layout. Repeated activation/teardown must not accumulate observers or raw text.

## Stop conditions

Do not read an entire document body then truncate, retain an unbounded feed cache,
or use a broad generic scraping engine to simplify one adapter.

## Acceptance

Active page observation remains bounded and lifecycle-safe, and inactive pages
perform no content extraction or candidate retention.

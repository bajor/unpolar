---
id: "003"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: ["001"]
status: Done
completed_at: 2026-12-11
completed_commit: "0f7ed25bbf35601ad7999c1ef74c1863f120da53"
completed_ref: "https://github.com/bajor/unpolar-architecture/commit/0f7ed25bbf35601ad7999c1ef74c1863f120da53"
---
# 003. Specify authoritative consent and site-state freshness

**[design choice]** Close stale-authorization paths without a running companion.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Page activation](../../06-plugin-architecture.md#activation-on-a-page)
- [Contract authority](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)
- [F02](../../research/2026-11-14-architecture-review.md#f02-app-side-site-switches-and-withdrawal-can-miss-pages)

## Deliver

1. Reconcile authorization and revision ownership across app, popup, background,
   page and native handler directly in
   [section 06](../../06-plugin-architecture.md#activation-on-a-page) and
   [section 07](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority).
   Name the check immediately before the extension reads a page or presents a decision.
2. Cover app-side changes while Safari stays visible on macOS, cached background
   state for a new tab, return from another app and native/background termination.
3. Specify bounded refresh and stale-response behavior. Separate preventing a
   durable write from stopping page extraction; do not claim one proves the other.
4. Align SITE-01, LEGAL-01 and PERF-06 with the proposed message counts. List the
   exact Safari assumptions task 023 must demonstrate before feature work.

## Verification and evidence

Trace disablement/withdrawal before dispatch, during processing and before commit.
Show the decision authority and expected page behavior for each interleaving.
Run link/REQ checks; mark platform mechanisms unverified until task 023 runs.

## Stop conditions

No unsupported app-to-page push, constant polling or always-running app is an
acceptable implicit workaround. Obtain a narrow owner decision if the stated
observable rule cannot be met on a supported platform.

## Acceptance

Every lifecycle case has an explicit bounded mechanism, gate and closing experiment;
browser cache state cannot authorize reading or filtering after durable authorization changes.

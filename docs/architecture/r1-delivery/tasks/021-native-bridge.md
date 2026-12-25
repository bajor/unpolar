---
id: "021"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["020", "020a"]
status: Done
completed_at: 2026-12-24
completed_commit: "b0046c29ab1f846a65b5da506b122dd5511bdf69"
completed_ref: "https://entire.com/gh/bajor/-/trails/196/changes/unpolar/37"
---
# 021. Implement the native bridge adapters

**[design choice]** Prove message transport independently of any persistence.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Sandbox constraints](../../06-plugin-architecture.md#official-platform-constraints)
- [Boundary semantics](../../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)
- [Smoke verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Qualified fixture route](020a-safari-fixture-route.md)

## Deliver

1. Connect content-to-background-to-native request/reply adapters using synthetic
   fixture operations. The containing app is not a transport server.
2. Validate available trusted sender/origin information, schema, bounds, deadline
   and correlation at each boundary. Do not trust a page's self-declared origin.
3. Handle timeout, cancellation, duplicate delivery, late reply and background
   restart through explicit outcomes and bounded retry ownership.

## Verification and evidence

Exercise the actual Safari route with the containing app closed, plus deterministic
malformed/stale/duplicate fixtures. Ensure a no-reply cannot become a saved receipt.
Inspect privacy-safe error output; no synthetic text needs to enter logs.

## Stop conditions

If trusted origin validation or a required route is unavailable, record the platform
gap. Do not expose arbitrary native invocation or bypass consent in a production path.

## Acceptance

The qualified bridge transports only its typed operations and fails predictably
under process/lifecycle faults without fabricated success or sensitive diagnostics.

---
type: ADR
status: Proposed
would_supersede: "0005,0007,0008,0009"
---
# ADR-0017: Typed asynchronous contracts, causal recovery and privacy

## Context

The prior contracts omit cancellation/idempotency/authority, version-aware caches,
causal undo and erasure. Artifact hashes/signatures lack signer trust and fitted
calibration. The platform message path must survive real process boundaries.

Open risks: [section 18](../18-risks-and-unknowns.md).

## Decision

**[design choice]** Use validated sum types, immutable transitions and explicit effect ownership.
Bind presentation/cache to exact semantic generations; capture independently of
inference; project causal undo/conflicts deterministically. Validate complete
model/calibration/profile tuples and local activation authority. Separate undo,
erasure, transient IPC and consented external transfer.

## Consequences

Some state/IO remains in the shell and needs native/crash/privacy tests. Formal
models state finite assumptions and map to actual transitions. Reject clock-only
conflict winners, perpetual historical validation, incompatible adapters and any
claim that deletion recalls uncontrolled exports or removes model influence.

## Verification

Specification: [owned architecture section](../07-module-catalog-contracts.md).
Required fitness functions: CON-01, SEC-01, FORM-01 and contract-specific behavioral properties; see the
[gate catalog](../20-enforcement.md) for exact IDs/commands.
Acceptance includes passing baseline and meaningful deliberate violation, current
source/policy evidence, independent review and the relevant
[infrastructure PRs](../25-roadmap.md). This proposed decision is
not evidence that those checks are implemented or its supersession ratified.

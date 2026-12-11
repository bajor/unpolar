---
type: ADR
status: Superseded
superseded_by: "0023"
---
# ADR-0021: Measured device floor and energy budgets before first submission

**Superseded on 2026-11-11 by [ADR-0023](0023-device-coverage-and-model-caps.md).**
The product owner rejected App Store device gating: the app supports every
device its deployment target supports, and models are sized to fit instead.
The text below is kept as the rejected proposal.

## Context

The product runs a classifier while the user browses. It must not drain the
battery or make Safari slow. Older devices may not manage this. App Store
Connect rejects updates that add stricter `UIRequiredDeviceCapabilities`, so a
device floor cannot be introduced after release. Whether inference fits in the
Safari extension process on iPhone is unverified.

## Decision

**[design choice]** Phase 0 measures the candidate model and runtime on
physical devices before feature work. Budgets in `perf/budgets.yaml` come from
those measurements. The floor is the oldest device class meeting every budget,
expressed with the narrowest Apple performance capability key and a deployment
target, and fixed before the first external build. macOS targets macOS 27
(Apple silicon only). Runtime guards pause inference and fail open on thermal
pressure, Low Power Mode, memory warnings or a failed first-run self-check.

## Consequences

Some older devices cannot install the app. A device-lab Mac with tethered
devices is required infrastructure. Raising a budget is a protected change.
If no runtime path meets the budgets, sections 3, 6 and 8 must be revised.

## Verification

Specification: [section 29](../29-device-performance.md). Gates PERF-01 and
PERF-02 in [section 20](../20-enforcement.md). Status changes to Accepted only
with Phase 0 measurements and a human decision on the floor.

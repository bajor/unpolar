---
type: ADR
status: Accepted
amends: "0065 and 0073 (simulator fallback for functional device checks; measurement and hardware checks stay physical)"
amended_by: "0099 (physical floor-mobile tries iPhone Air iPhone18,4 first, then iPad Air M3 iPad15,3; falls back to simulator for functional checks only when neither is available)"
---
# ADR-0078: Simulator fallback for functional device checks

## Context

`ADR-0065` names one physical mobile floor device (`floor-mobile`, default
`iPad Air M3`, `iPad15,3`; optional `iPhone Air`, `iPhone18,4`) plus
`floor-mac`. `ADR-0073` runs R1 `PERF-09` and `perf-check` on `floor-mobile`
only. Until now the delivery workflow
([`implement-next-r1-ticket`](../../.agents/skills/implement-next-r1-ticket/SKILL.md),
[agent protocol](../r1-delivery/agent-protocol.md)) stopped a ticket whenever
its device check needed `floor-mobile` and the iPad was offline, locked or
unreachable, and no simulator stood in for a physical floor-device check
except the layout screenshots of `P12` and the minimum-OS and compact-screen
simulator rows of [section 22.4](../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions).

On 2026-12-20 UTC the owner decided: when neither a physical iPad nor a
physical iPhone is available, simulate those devices locally on the Mac,
except where performance or hardware must be measured.

## Decision

1. **Functional device checks fall back to the Mac's iOS Simulator [owner decision, 2026-12-20].**
   This applies to local verification during ticket delivery. A functional
   check asserts behavior, not a measured number or a hardware
   property: build, install and launch, XCUITest journeys, Safari Web
   Extension behavior and lifecycle events, App Group file access, layout and
   orientation, and `@device` scenarios with behavioral assertions.
   - First discover physical devices (`xcrun devicectl list devices` or the
     `mobilebuild` MCP `list_devices` tool). A paired, unlocked, reachable
     `floor-mobile` always runs the check.
   - When no physical iPad or iPhone the workflow may use is available, run
     the check on the local Mac. In R1 delivery that means the iPad Air M3,
     because the
     [`implement-next-r1-ticket`](../../.agents/skills/implement-next-r1-ticket/SKILL.md)
     workflow runs no tests on an iPhone. Run it against iOS Simulator destinations of the floor devices:
     `iPad Air 11-inch (M3)` (the simulator type of `iPad15,3`) and, for
     compact-screen checks, `iPhone Air`. **[verified]** Both device types
     and the `iOS 26.5` runtime are listed by `xcrun simctl list devicetypes`
     and `xcrun simctl list runtimes` on the lab Mac (Xcode at
     `/Applications/Xcode.app`, 2026-12-20).
   - A check that needs a manual step on the simulator, such as switching on
     the Safari extension in Settings, is not passed until the owner does the
     step once on that simulator; until then the ticket records
     `state: blocked` in `HANDOFF.md` with the step to do.
   - A passing simulator run satisfies the functional check. Its evidence
     records `simulated`, the simulator device type and the runtime version,
     so it is never mistaken for a physical record.
2. **Measurement and hardware checks stay physical [owner decision, 2026-12-20].**
   No simulator result satisfies these checks; a missing device blocks them
   as before (`ADR-0065`, `ADR-0073`, [section 29](../29-device-performance.md)):
   - performance: every `PERF-*` gate, `perf-check`, `device-perf`, `bench/`,
     latency, throughput, launch time, memory footprint and Jetsam limits,
     `handler-limit-probe`, energy, battery and thermal measurements;
   - hardware: Data Protection classes, GPU, Metal, Neural Engine and Core ML
     compute-unit behavior, hardware accessibility checks, device capability
     admission, TestFlight or App Store installs, physical canaries, and the
     `@device` runs of the self-hosted `device-lab` and `release-signing`
     runners (`017b`, `017c`), where a missing device still fails the run;
   - release evidence: every `@release` check, such as the sealed-candidate
     journeys of [064](../r1-delivery/tasks/064-exact-candidate-review.md);
   - model loading: opening, mapping or running the model inside the Safari
     extension on `floor-mobile`, because the extension memory limit decides
     the result (071a B3, 071e B3, 071g B4);
   - device qualification: cards that record how real devices behave to set
     a contract, such as the Safari lifecycle qualification
     ([023](../r1-delivery/tasks/023-safari-lifecycle-qualification.md)),
     and the required physical rows of the scheduled and release
     compatibility matrix
     ([060](../r1-delivery/tasks/060-accessibility-and-compatibility.md)).
3. **Readiness reporting does not change.** `device_lab_preflight.py` still
   reports physical readiness only and never counts a simulator as
   `floor-mobile`, because it gates the physical checks of point 2.

## Enforcement

The hard part of this decision, point 2, is enforced by the existing gates:
the `PERF-*` rows of [section 20](../20-enforcement.md), `perf-check` exit `2`
(`PERF-09: BLOCKED`) and `device_lab_preflight.py`. Point 1 is a permission
with a labeling rule and stays guidance in the delivery workflow; it adds no
gate.

## Trade-offs and consequences

- **Fewer stopped tickets:** an offline iPad no longer stops a ticket whose
  device checks are all functional.
- **Accepted risk:** the simulator runs on the Mac's CPU, memory and sandbox.
  **[assumption]** It does not enforce the iOS extension memory limits.
  **[verified]** Its GPU behavior differs from hardware
  ([section 22.4](../22-apple-verification.md#224-compatibility-matrix-and-performance-decisions)).
  The Safari extension enable switch is not reachable by automation there
  ([section 29.7](../29-device-performance.md#297-metrics-and-benchmarks), **[verified]** by its not-run
  record).
  A behavior that differs only on hardware can pass on the simulator and is
  found by the next physical run (the `device-lab` runs on `main` and the
  measurement checks of point 2).
- **No change to performance history [design choice]:** simulator runs never write records
  under `performance/measurements/` and never feed `PERF-09` comparisons.

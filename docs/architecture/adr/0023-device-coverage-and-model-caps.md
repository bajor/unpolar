---
type: ADR
status: Partly superseded
supersedes: "0021"
superseded_by: "0026 (device coverage) and 0032 (the iOS model)"
amended_by: "0065 (one required mobile floor device: iPad Air M3 or iPhone Air, not both)"
---
# ADR-0023: Support every device; cap model size per platform

**Device coverage superseded on 2026-11-11 by
[ADR-0026](0026-app-store-device-restriction.md) and amended on 2026-12-10 by
[ADR-0065](0065-single-mobile-floor-device.md):** installs are restricted at
the App Store to Apple silicon Macs and gaming-tier iPhones and iPads, and
qualification requires only one mobile floor device (`floor-mobile`, defaulting
to `iPad Air M3`) plus `floor-mac`. The caps, envelope and model profiles below
still apply.

## Context

ADR-0021 proposed excluding older devices from the App Store. The product
owner rejected that on 2026-11-11: unpolar must be available on every iPhone,
iPad and Mac its deployment target supports. The probe in
[measurement M-2026-11-10](../measurements/2026-11-10-extension-memory-probe/index.md)
shows the Safari extension handler held about 187.1 MB on iPhone Air and iPad
Air M3 before being replaced, and at least 2,152 MB on a 16 GiB MacBook Air M4.
iOS 27 attributes Neural Engine memory to the calling process and restricts
background Neural Engine access ([release notes](https://developer.apple.com/documentation/ios-ipados-release-notes/ios-ipados-27-release-notes)).

## Decision

**[design choice]** No `UIRequiredDeviceCapabilities` performance keys and no
device allowlist. Deployment target 26.0 on iOS, iPadOS and macOS, the oldest
OS versions measured. One iOS model profile and one macOS model profile, each
with a hard model artifact cap and a hard peak handler footprint cap defined
once in [section 29.3](../29-device-performance.md#293-budgets-and-hard-caps).
The caps are enforced in pre-commit, Buildkite, the app's model validation and
the handler's runtime memory guard. Devices that are slower degrade (fewer
items, shorter inputs, CPU, pause) and fail open; they are never blocked.

## Consequences

The iOS model must be small enough for the weakest supported device, so it is
a compact encoder, not a language model. Superseded on 2026-11-20 by
[ADR-0032](0032-basal-runtime-prompts.md): the iOS model is `pico-t`, a basal
GGUF decoder. Older or low-RAM devices are
unmeasured; until measured they rely on the 30% iOS margin and runtime guards.
Raising a cap is a protected change that needs a new measurement. Lowering the
deployment target needs the probe re-run on that OS.

**Revised 2026-11-11 from [M-2026-11-11](../measurements/2026-11-11-extension-model-load/index.md):**
both peak caps are 70% of the limit the kernel reports. iOS stays at 130 MB
(limit 188.7 MB, enforced); macOS drops from 1,200 to 730 MB (limit 1,048.6 MB
reported, enforcement unknown). The resident-weights cap is replaced by a rule
that weights are only mapped read-only, because mapped weights cost under
0.5 MB. Required performance devices are the owner's target devices (iPhone
Air, iPad Air M3, MacBook Air M4); weaker devices still install and are
informational rows (section 29.5).

## Verification

Gates MODEL-01, MODEL-02, MODEL-03, PERF-01, PERF-03 and PERF-08 in
[section 20](../20-enforcement.md). Device matrix and governors:
[section 29](../29-device-performance.md).

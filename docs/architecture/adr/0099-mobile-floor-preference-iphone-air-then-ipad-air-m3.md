---
type: ADR
status: Accepted
amends: "0065 (sets physical iPhone Air iPhone18,4 as primary floor-mobile default with physical iPad Air M3 iPad15,3 as single-device fallback), 0073 (extends R1 floor-mobile PERF-09 / perf-check to prefer physical iPhone Air before physical iPad Air M3), 0078 (falls back to the Mac's iOS Simulator for functional checks only when neither physical iPhone Air nor physical iPad Air M3 is available), 0095 (updates floor-mobile priority order in DEV-REACH-01)"
---
# ADR-0099: Default physical mobile testing prefers iPhone Air before iPad Air M3 (single device, then simulator fallback)

## Context

[ADR-0065](0065-single-mobile-floor-device.md) reduced required physical mobile
verification from two simultaneous iOS/iPadOS devices to **one** mobile floor
device (`floor-mobile` beside `floor-mac`), defaulting to `iPad Air M3`
(`iPad15,3`) while marking `iPhone Air` (`iPhone18,4`) optional.
[ADR-0073](0073-r1-informational-perf-regressions-and-ipad-only-perf-check.md)
and the R1 delivery workflow later restricted physical mobile testing strictly
to `iPad Air M3` and forbade testing on an iPhone.
[ADR-0078](0078-simulator-fallback-for-functional-device-checks.md) added local
iOS Simulator fallback for functional device checks when no permitted physical
device is available, while keeping performance, hardware, `@release`,
in-extension model loading, and device qualification checks strictly physical.

Both `iPhone Air` (`iPhone18,4`, 12 GiB RAM) and `iPad Air 11-inch (M3)`
(`iPad15,3`, 8 GiB RAM) are paired with the owner's Mac (`Mac16,12`), run the
exact same `ios-decision` profile (`pico-t` Q8_0, Metal-free CPU+BLAS,
`180 MiB` kernel Jetsam handler limit, `124 MiB` peak cap, `< 115 MiB`
real-load qualification gate `078p`), and share `iOS/iPadOS 27.2.1` (`24B156`).

On 2026-12-31 UTC the owner decided **[owner decision, 2026-12-31]**: default
to testing on a physical mobile device whenever one is available, trying
**`iPhone Air` (`iPhone18,4`) first** and **`iPad Air M3` (`iPad15,3`)
second**; test on **only one** mobile device per run; and when neither physical
device is available, fall back to the Mac's iOS Simulator exactly as already
governed by [ADR-0078](0078-simulator-fallback-for-functional-device-checks.md).

## Decision

1. **Mobile floor selection priority (`floor-mobile`, single device) [owner decision, 2026-12-31].**
   Every local mobile verification, benchmark, qualification, live-site check,
   and preflight tool across all `unpolar` repositories selects **at most one**
   physical mobile device in strict priority order:
   1. **Priority 1 — physical `iPhone Air` (`iPhone18,4`, `floor-iphone`):**
      selected whenever paired, Developer Mode enabled, unlocked/reachable
      (USB cable or local network via `xcrun devicectl`), and listed as an
      eligible physical destination by `xcodebuild` (matched by UDID or
      CoreDevice identifier, never by user-assigned device name).
   2. **Priority 2 — physical `iPad Air M3` (`iPad15,3`, `floor-ipad`):**
      selected automatically whenever `iPhone Air` is unpaired, offline,
      unreachable, locked, missing Developer Mode, or ineligible in
      `xcodebuild`, provided `iPad Air M3` is ready.
   3. **Single-device rule:** never require or run on both physical mobile
      devices in the same test/benchmark pass unless a future frozen
      multi-device baseline card (`065a`, `O15`, `REL-R2-01`) explicitly
      requests all owned devices.
2. **Simulator fallback unchanged (`ADR-0078`) [owner decision, 2026-12-31].**
   - When **neither** physical `iPhone Air` **nor** physical `iPad Air M3` is
     available:
     - Functional device checks ([ADR-0078](0078-simulator-fallback-for-functional-device-checks.md)
       point 1) fall back to the Mac's iOS Simulator (preferring `iPhone Air`,
       or `iPad Air 11-inch (M3)` where iPad-specific layout/matrix checks
       apply) and record `simulated`, the simulator device type, and the OS
       runtime version.
     - Measurement, hardware, `@release`, in-extension model loading, live-site
       (`LIVE-01`), and device qualification checks ([ADR-0078](0078-simulator-fallback-for-functional-device-checks.md)
       point 2, `PERF-*`, `078`, `078p`) **never** fall back to a simulator;
       they report `blocked` and fail closed.
3. **Baseline separation and metadata integrity.**
   - Every measurement record continues to log `device_class: "floor-mobile"`,
     exact `device_model` (`"iPhone18,4"` or `"iPad15,3"`), and exact
     `os_version.name` (`"iOS"` for `iPhone18,4`, `"iPadOS"` for `iPad15,3`).
   - Because `os_version` (`"iOS"` vs `"iPadOS"`) is part of the `PERF-09`
     baseline matching key (`device_class`, `os_version`, `tool_versions`,
     `workload`), `iPhone Air` and `iPad Air M3` runs compare cleanly only
     against baselines from the same OS/device identity and record an explicit
     initial baseline (`baseline_record: null`) when a device switches for the
     first time.
   - Historical `iPad Air M3` records, feasibility numbers, and completed card
     logs stay immutable and append-only.
4. **Lift the iPhone prohibition across all repositories.**
   - Remove all "iPad Air M3 only" and "Do not run tests on an iPhone" rules
     from `unpolar-architecture`, `unpolar`, `unpolar-inference`,
     `unpolar-sites`, and `unpolar-performance`, replacing them with the
     `iPhone Air -> iPad Air M3 -> simulator fallback (functional only)`
     single-device policy.

## Enforcement

- `unpolar-architecture`: `.agents/skills/verify-unpolar-architecture/scripts/device_lab_preflight.py`
  and `tests/test_device_lab_readiness.py` enforce `iPhone18,4` priority 1,
  `iPad15,3` priority 2 fallback, and simulator rejection for physical readiness.
- `unpolar`: `tools/repo/perf_runner.py` (`_detect_floor_mobile`),
  `tools/repo/ux_runtime.py`, and `perf/budgets.yaml` enforce `iPhone18,4` ->
  `iPad15,3` selection with UDID/identifier destination matching and fail-closed
  `PERF-09: BLOCKED` when neither physical device is available.
- `unpolar-inference`: `bench/qualification/ios/run_ios_qualification.py` and
  `bench/qualification/ios/run_ios_real_load_qualification.py` admit both
  `iPhone18,4` (12 GiB) and `iPad15,3` (8 GiB) in priority order
  (`iPhone18,4` first, `iPad15,3` fallback).
- `unpolar-sites`: `.agents/skills/verify-live-sites/scripts/verify_live_sites.py`
  (`LIVE-01`, which allows any paired physical iPhone/iPad) applies this ADR's
  default priority (`iPhone18,4` first, falling back to `iPad15,3` when the
  two floor devices are paired, and preferring other paired physical iPhones
  before other paired physical iPads only if non-floor physical devices are
  used; simulators are always rejected).

## Trade-offs and consequences

- **More resilient single-device lab:** Having `iPhone Air` checked first with
  automatic fallback to `iPad Air M3` eliminates unnecessary blocks when one of
  the two owned devices is sleeping, locked, or offline, while keeping lab
  effort at one mobile device per run.
- **Tighter default latency coverage:** Historical `M-2026-11-27` measurements
  show `iPhone Air` is `1.26x–1.30x` slower than `iPad Air M3` (`~225–270 ms`
  per question vs `192.5 ms`) and had the tightest app-process memory margin
  (`113.37–113.64 MiB`). Running `iPhone Air` by default exercises the stricter
  latency/memory floor earlier while `iPad Air M3` remains a valid fallback.
- **First-run baseline note:** The first `PERF-09` run on `iPhone Air` creates
  an initial `iOS` baseline under `performance/measurements/` alongside the
  existing `iPadOS` history without invalidating or rewriting prior records.

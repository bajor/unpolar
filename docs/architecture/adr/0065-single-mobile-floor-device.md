---
type: ADR
status: Accepted
amends: "0023, 0050, 0052 and 0064 (single required mobile floor device)"
amended_by: "0067 (split local device-lab readiness 017a from Buildkite device-lab workers 017b), 0073 (iPad-only floor-mobile for R1 PERF-09 / perf-check and informational R1 regression deltas), 0078 (simulator fallback for functional device checks), 0099 (default floor-mobile priority: physical iPhone Air iPhone18,4 first, physical iPad Air M3 iPad15,3 fallback, single device)"
---
# ADR-0065: One required mobile floor device (iPad or iPhone, not both)

## Context

`ADR-0023` and `docs/29-device-performance.md` section 29.5 previously marked
**both** the floor iPhone (`iPhone Air`, `iPhone18,4`) and the floor iPad
(`iPad Air 11-inch M3`, `iPad15,3`) as `required: true` alongside the floor
Mac (`MacBook Air M4`, `Mac16,12`), requiring three physical devices for every
`device-lab` CI run, `PERF-01`/`PERF-02`/`PERF-09`/`PERF-10`/`PERF-11` gate,
`33.4` qualification, and release verification.

Both mobile floor devices run the exact same `ios-decision` profile (`pico-t`
Q8_0, Metal-free CPU+BLAS, 180 MiB Jetsam handler limit measured on both in
`M-2026-11-10`, and `33.4` passed inside the real `SafariWebExtensionHandler`
on the floor iPad Air M3 in `M-2026-12-09` at `107.89 MiB` / `113.13 MB` peak
with `72.11 MiB` headroom). Requiring two separate physical iOS/iPadOS devices
to be tethered, unlocked, and maintained in parallel doubles lab friction for
a solo developer without adding a second runtime profile.

On 2026-12-10 UTC the owner decided that **one** physical iOS/iPadOS floor
device — either the floor iPad **or** the floor iPhone — is sufficient beside
the floor Mac.

## Decision

1. **Two required physical floor devices, not three [owner decision, 2026-12-10].**
   Every required device gate, `device-lab` CI run, `PERF-01`, `PERF-02`,
   `PERF-09`, `PERF-10`, `PERF-11`, `MODEL-05` on device, `33.4` qualification,
   and release verification requires:
   - **One mobile (`ios-decision`) floor device:** either `floor-ipad`
     (`iPad Air 11-inch M3`, `iPad15,3`) **or** `floor-iphone` (`iPhone Air`,
     `iPhone18,4`). Never both simultaneously.
   - **One desktop (`macos-decision`) floor device:** `floor-mac` (`MacBook Air
     M4`, `Mac16,12`).
2. **Active default mobile floor and CI routing [design choice].**
   - In `perf/budgets.yaml` (`docs/specs/budgets.example.yaml`),
     `mobile_floor_policy` is `one_of_ios_devices`. `floor-ipad` is
     `required: true` (active mobile floor) and `floor-iphone` is
     `required: false` (optional/substitute: may replace `floor-ipad` as the
     single mobile device or run additionally, but its absence never blocks a
     gate or release).
   - Buildkite pipelines (`ci.example.yml`, `nightly.example.yml`,
     `release.example.yml`, `model-artifact.example.yml`) replace the duplicate
     `floor-iphone` + `floor-ipad` steps with a single required
     `DEVICE_CLASS=floor-mobile` step targeting agent tag `device: floor-mobile`
     (satisfied by whichever single iOS/iPadOS floor device is connected — via
     USB cable or over the local network — in the lab, defaulting to `floor-ipad`).
3. **Experiment `33.4` status.** Because the floor iPad Air M3 passed `33.4`
   inside the real `SafariWebExtensionHandler` in
   [M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md),
   experiment `33.4` is **passed (feasibility, 1 valid PID; 3-fresh-process
   protocol runs in card 078)** for the required mobile floor.

## Trade-offs and consequences

- **Accepted risk:** The unattached mobile device class (e.g. iPhone Air when
  iPad Air M3 is the lab's mobile device) moves to optional/non-gating coverage
  alongside admitted-but-untested devices (`docs/18-risks-and-unknowns.md`).
  Historical `M-2026-11-27` measurements on iPhone Air (`119.16 MB` app peak,
  `1.26x–1.30x` slower than iPad, sustained `5,728 ms` for 10 filters /
  `~2.1 s` for 1 filter) remain recorded as reference, and the `130 MB` cap,
  `5,000 ms` latency budget, and runtime governor (`29.9`) continue to protect
  both iPhone and iPad.
- **No schedule change:** The June 2027 schedule and optimization card ordering
  in `docs/34` and `docs/optimization-delivery/` are unchanged.

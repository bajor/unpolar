---
id: "078a"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["069a", "017b"]
status: Planned
---
# 078a. Measure floor-device inference runs (`PERF-11`) and chart each metric

**[user requirement, 2026-12-04 UTC; amended 2026-12-09 by ADR-0064]** The inference
repository's verification skills measure performance on `main`, `perf/*`,
`bump/*`, nightly and release `device-lab` runs (plus explicit `device-lab`
PRs, keeping local `pre-push` host-safe), enforce the device limits there, and
draw for each performance metric a chart with the commits on the horizontal axis
and the metric on the vertical axis
([ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) decisions 2
and 3). It runs after task 078, because `bench/` measures in a real extension
handler only from then on.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0052](../../adr/0052-engine-releases-flow-into-the-app.md) and [ADR-0037](../../adr/0037-inference-repository.md) decision 6
- [Task 069a](069a-inference-metrics-history.md), whose `metrics-history` skill and history format this task extends, and the record fields of [task P01a](P01a-performance-reports-for-every-repository.md#terms)
- [Task 078](078-decision-runtime-qualification.md), whose protocol and values every push now repeats
- [Validation protocol](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail) and [the Metal build in the Safari handler](../../30-inference-placement.md#the-metal-build-in-the-safari-handler)

## Deliver

1. Extend `metrics-history` and the GitHub Actions `device-lab` pipeline so that
   every `main`, `perf/*`, nightly, and release run (plus explicit device-lab
   triggered PRs, skipping `docs-only` changes and ordinary host-safe feature PRs)
   executes task 078's `bench/` protocol for every delivered workload on the
   **two** required floor devices (`floor-mobile` — iPad or iPhone,
   [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus `floor-mac`,
   Metal build and CPU reference), under the device lab's per-device locks:
   on `main`, nightly, and release CI runs (`device-lab`), it executes `bench/`
   directly on the merged commit and uploads the passing `PERF-11` measurement
   record + chart summary as GitHub Actions artifacts (without requiring a
   pre-committed `docs/measurements/history/` entry inside that merged feature
   commit, preventing a CI-to-`main` deadlock with `078b`); on `perf/*`
   evidence branches (and explicit `metrics-history` updates), it appends one
   entry per required device and build, recording every value task 078 records
   plus the tree hash without the evidence directories (`docs/measurements/history/`,
   `docs/measurements/charts/`), so a rebased merge with the same tree keeps the
   entry valid.
2. Add `PERF-11` and commit-freshness `HIST-01` to `make check-device-perf` and
   this repository's GitHub Actions `device-lab` step (keeping local `pre-push`
   `make check` host-safe so feature branches without tethered hardware never
   deadlock, consistent with `section 20.3` and ADR-0064). Compare each value
   with its baseline, the newest entry from `main` with the same device class,
   OS and tools; a changed OS or tool records a new baseline, never a comparison.
   Fail when a value breaks a limit `contract/profiles.yaml` declares (the
   profile's engine peak, its model artifact cap, its envelope shapes or its
   binary digests — allowing `bench/`-only `experiment: true` via
   `ExperimentalEnvelopeOverride` exclusively on `perf/*` exploration
   branches), and when a value past its noise threshold, either way, has no
   `cause`. For such a value the skill investigates as
   [section 29.8.1](../../29-device-performance.md#2981-r1-pre-publication-regression-check)
   step 4 asks and writes the `cause`.
3. Add `perf-charts`, an executable target of the package that uses only the
   standard library, and `make perf-charts`. From the history alone it
   renders one SVG per performance metric and profile into
   `docs/measurements/charts/<profile>/<metric>.svg`, and an index page
   `docs/measurements/charts/README.md`, in the form of ADR-0052 decision 3.
   Whenever `metrics-history` appends entries, it regenerates charts in the
   same evidence commit (`docs/measurements/history/` + `docs/measurements/charts/`
   only); `HIST-02` in `make check-fast` fails when a committed chart differs from
   a fresh render (with no physical device required).

## Verification and evidence

Seed on a disposable branch: a push with no entry for one device; a push
whose measured iOS engine peak exceeds the declared bound; a decode slowdown
past its threshold with no `cause`; the same slowdown with a `cause`; a
hand-edited chart. The first three fail PERF-11 naming the device, the value
and the limit or threshold; the fourth passes, and its chart shows the point
above the noise band; the fifth fails HIST-02. Two renders of one history are
byte-identical. Record the first chart index and name its commit.

## Stop conditions

Do not raise a declared limit, widen a threshold or use a simulator to make a
push pass. Do not delete or rewrite a failing entry. No quality metric and no
comparison between models (HIST-01). An unavailable device on a required
`device-lab` run (`main`/`perf/*`/nightly/release) is recorded as blocked and
fails that CI check; it is never skipped silently (while host-safe local
`pre-push` `make check` does not require tethered hardware).

## Acceptance

Every `main`, `perf/*`, nightly and release `device-lab` run of the inference
repository has fresh entries from the required floor devices (`floor-mobile` — iPad or iPhone, [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus `floor-mac`) for its code, PERF-11 fails one that breaks a declared limit, and the committed charts show each performance metric against the measured commits.

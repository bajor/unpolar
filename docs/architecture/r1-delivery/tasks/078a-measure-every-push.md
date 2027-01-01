---
id: "078a"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["069a", "017a"]
status: Done
completed_at: 2026-12-31
completed_commit: "1c6f6186e36b5fe1b3c22883f7e07c28fa06dbfd"
completed_ref: "https://entire.com/gh/bajor/-/trails/342/changes/unpolar-inference/46"
---
# 078a. Measure floor-device inference runs (`PERF-11`) and chart each metric

**[user requirement, 2026-12-04 UTC; amended by ADR-0064 and ADR-0092]** The
inference repository's local verification skills (`metrics-history`,
`verify-inference-contract`) and local `.githooks/pre-push` gate measure
performance locally on physical floor devices under `tools/device-lock` (zero
self-hosted GitHub Actions runners per
[ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)),
enforce the device limits there, commit the measurement records + charts, let
GitHub-hosted CI validate the committed evidence and charts portably, and draw
for each performance metric a chart with the commits on the horizontal axis and
the metric on the vertical axis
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

1. Extend `metrics-history` and local `.githooks/pre-push` (zero self-hosted
   GitHub Actions runners per [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md))
   so that every local `main`-bound, `perf/*`, `bump/*`, and release-tag push
   touching measured engine paths (skipping `docs-only` changes) executes task
   078's `bench/` protocol locally on the required physical floor devices
   (`floor-mobile` = iPad Air M3, [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
   plus `floor-mac`, Metal build and CPU reference) under `tools/device-lock`,
   appends one entry per required device and build under
   `docs/measurements/history/`, and records every value task 078 records plus
   the tree hash without the evidence directories (`docs/measurements/history/`,
   `docs/measurements/charts/`), so a rebased merge with the same tree keeps
   the entry valid.
2. Add `PERF-11` and commit-freshness `HIST-01` to `make check-device-perf`
   (invoked by the protected `metrics-history` verification skill and local
   `.githooks/pre-push` on measured changes) and validate the committed
   evidence JSON + tree-hash freshness portably on GitHub-hosted `ubuntu-latest`
   CI (no self-hosted runner required). Compare each value with its baseline,
   the newest entry from `main` with the same device class, OS and tools; a
   changed OS or tool records a new baseline, never a comparison.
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
comparison between models (HIST-01). An unavailable device during a required
local `pre-push` / `metrics-history` run on measured changes is recorded as
blocked and fails that local gate; it is never skipped silently.

## Acceptance

Every measured push (`main`-bound, `perf/*`, `bump/*`, release) of the
inference repository has fresh local physical floor-device entries
(`floor-mobile` + `floor-mac`, [ADR-0065](../../adr/0065-single-mobile-floor-device.md),
[ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md))
verified by `.githooks/pre-push` and `metrics-history`, GitHub-hosted CI
validates committed evidence and charts (`HIST-01`/`HIST-02`/`PERF-11`),
`PERF-11` fails any entry that breaks a declared limit, and the committed
charts show each performance metric against the measured commits.

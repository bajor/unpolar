---
type: Issue
id: "R3-08"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar
depends_on: ["R3-07b"]
owner_gate: true
execution_host: "floor-mac"
required_devices: ["floor-mac", "floor-mobile"]
status: Deferred
---
# R3-08. R3 Apple-first engine optimization release sign-off (`Mac` + `iPad`), `unpolar-performance` publication (performance report), and R4 unlock

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-first by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md)]**
Formal R3 release closure and owner sign-off gate integrating the optimized R3
`unpolar-inference` engine across Apple Safari targets (`iOS/iPadOS Safari` on
`floor-mobile` `iPad Air M3` and `macOS Safari` XPC on `floor-mac` `Mac16,12`),
verifying full Apple `PERF-13`, `078p`, `DEV-REACH-01`, and `OPT-01`
qualification, publishing the complete adopted/rejected OSIE optimization
ledger and `B0-R1-065a -> R2 -> R3` trajectory on `unpolar-performance` (ready
as measured evidence for the engine evaluation), and unlocking Release R4
(multi-platform Chrome & Firefox + Vulkan/Android optimization, `R4-01`..`R4-08`).

## Read first

- [Task R3-00a](R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md),
  [Task R3-00b](R3-00b-r3-osie-pre-triage-and-parallel-analysis-completion.md),
  [Task R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md)
  through [Task R3-07b](R3-07b-r3-apple-perf13-frontier-promotion-and-three-repo-docs.md)
- [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
  [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Section 38](../../38-r4-engine-optimization.md)
- [Gate catalog (`OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, `PERF-09`, `PERF-13`, `MODEL-05`, `TCB-01`, `MOD-01`, `BUILD-01`, `REL-01`)](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Integrated R3 Apple engine cutover & full gate audit in `unpolar`:**
   - Run `DEV-REACH-01` preflight on `floor-mac` verifying `floor-mac` and
     `floor-mobile` (`iPad Air M3`) are `reachable_local`.
   - Bump the pinned `DecisionKit` / `unpolar-inference` release across Apple
     apps (`iOS/iPadOS`, `macOS` XPC).
   - Verify green `OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`
     (`verify-engine-classification --mode full-models` archived for `floor-mac`
     and `floor-mobile` on `basal-omni-pico` and `pico-t`), `PERF-09`,
     `PERF-13`, `MODEL-05`, `TCB-01`, `FORM-01`, `FORM-02`, `MOD-01`,
     `BUILD-01`, `TOK-02`, `078p` mobile real-load `< 115 MiB` pressure,
     `FREE-01`, `OSS-01`, and `REL-01` across owned Apple floor devices,
     confirming zero R4 multi-platform browser/Android code, zero R5
     BYOM/ANE/imported-site code, zero training code, zero collection, and zero
     paid code entered R3.
2. **Adopted & rejected catalog publication (`unpolar-performance` & benchmark evidence):**
   - Publish frozen R3 Apple baselines, cumulative trajectory charts
     (`B0-R1-065a -> R2 -> R3`), and the full table of adopted and rejected
     techniques from `github.com/bajor/open-source-inference-engines` (with
     measured M1, M2, M3, and M5 deltas and links to measurement records) on
     `github.com/bajor/unpolar-performance` via `refresh-limits` +
     `bro-visual-review`.
3. **Owner-authorized R3 Apple release & R4 unlock:**
   - Publish owner-authorized R3 Apple builds (TestFlight / App Store per
     owner channel decision) and record owner sign-off closing R3 and unlocking
     Release R4 multi-platform Chrome & Firefox + Vulkan/Android optimization
     ([R4-01](R4-01-r4-cross-platform-browser-limits-and-hardware-floor-study.md)
     through
     [R4-08](R4-08-r4-release-signoff-multi-platform-closure-and-r5-unlock.md)).

## Verification and acceptance

- Owned Apple floor devices (`floor-mobile` `iPad Air M3` and `floor-mac`
  `Mac16,12`, plus optional `floor-iphone` if paired) have green archived R3
  evidence with zero regressions on any `(configuration × language)` row.
- `unpolar-performance` passes `make build && make check` and
  `verify_performance_sync.py all`.
- Owner sign-off is recorded before any R4 card starts.

## Stop conditions

Do not start before `R3-07b` is `Done`. Never publish builds without explicit
owner authorization or bypass `OPT-01` / `OPT-GUARD-01` / `DEV-REACH-01` /
`CLASS-01` / `PERF-13` / `MODEL-05`.

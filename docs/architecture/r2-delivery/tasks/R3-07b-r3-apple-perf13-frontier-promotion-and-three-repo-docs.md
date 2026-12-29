---
type: Issue
id: "R3-07b"
trail: R3-CORE
release: R3
repository: github.com/bajor/unpolar-inference
depends_on: ["R3-02", "R3-03", "R3-04", "R3-05", "R3-06"]
owner_gate: true
execution_host: "floor-mac"
required_devices: ["floor-mac", "floor-mobile"]
status: Deferred
---
# R3-07b. Authoritative Apple (`Mac` + `iPad`) physical `PERF-13` promotion (`opt/linux-frontier -> main`), bisect guard, and 3-repo documentation closure

**[user requirement, 2026-12-27 UTC; swapped to R3 Apple-only Mac+iPad verification by [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md); Deferred to R3; [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)]**
Authoritative **Mac + iPad** promotion gate moving Linux-server-screened
optimization wins from `opt/linux-frontier` (plus `R3-06` macOS Metal branches)
onto `unpolar-inference` `main` strictly after `DEV-REACH-01` host/device
verification (`execution_host: floor-mac`, confirming `floor-mac` local AND
`floor-mobile` `iPad Air M3` reachable from the Mac) and full local physical
verification on **Apple devices only** (`floor-mobile` = `iPad Air M3`,
`floor-mac` = `Mac16,12`, plus optional `floor-iphone` if paired; zero
Windows/Android target testing in R3, while keeping `x86_64-unknown-linux-gnu`
CI & `MOD-01` green)
([ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md))
— with automated `git bisect` isolation for any Apple regression and mandatory
3-repo documentation parity across `unpolar-inference`, `unpolar-architecture`,
and `unpolar-performance`.

## Read first

- [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md),
  [ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
  and [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)
- [Section 38: R3 Apple-First Engine Optimization Program](../../38-r4-engine-optimization.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
  and [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
- [Task R3-02](R3-02-r3-cpu-quantized-gemm-panel-dequant-and-isa-dispatch.md)
  through [Task R3-06](R3-06-r3-macos-metal-gdn-fusions-and-command-pipelining.md)
- Gate catalog (`OPT-01`, `OPT-GUARD-01`, `DEV-REACH-01`, `CLASS-01`, `PERF-13`, `TCB-01`,
  `MODEL-05`, `MOD-01`, `BUILD-01`, `FORM-01`, `FORM-02`, `ARCH-SYNC-01`)

## Deliver

1. **`DEV-REACH-01` host & Apple device preflight (`floor-mac` + `floor-mobile`):**
   - Run `device_reachability_check.py --ticket R3-07b --json` and verify
     `executing_host == floor-mac`, `floor-mac == reachable_local`, and
     `floor-mobile` (`iPad Air M3`) `== reachable_local` (fail-closed if run on
     `linux-opt-host` without bridge or if `iPad Air M3` is disconnected/locked).
2. **Authoritative Apple (`Mac` + `iPad`) physical `PERF-13` qualification of
   `opt/linux-frontier` + `R3-06` Metal:**
   - Execute full `cargo xtask perf-matrix run` + `compare --enforce-tcb01`,
     `CLASS-01` (`cargo xtask verify-classification --mode full-models` via
     `verify-engine-classification` on both `floor-mac` and `floor-mobile`
     against immutable frozen R1 `llama.cpp b12110` references across
     `basal-omni-pico` and `pico-t`, archiving reports under
     `docs/measurements/classification-parity/`),
     `MODEL-05` against frozen references (`<= 0.01` calibrated prob / `<= 1e-2`
     centered option-logit diff), `TCB-01`, `MOD-01` (verifying zero Apple-only
     leakage into core/arena/tokenizer/runtime/FFI and clean
     `x86_64-unknown-linux-gnu` check), `BUILD-01`, `FORM-01`, and `FORM-02`
     locally on owned Apple hardware under `tools/device-lock`:
     - **`floor-mobile` (`iPad Air M3`):** `ios-decision` ARM64 CPU (EN + PL)
       + `078p` real-load Safari tab-pressure check (`< 115 MiB` peak
       `phys_footprint`, `0` Jetsam kills);
     - **`floor-mac` (`Mac16,12`):** `macos-decision` Metal (`MTL0` proof +
       `wired_memory_delta_mib`, EN + PL) and `macos-cpu-ref`.
     - Windows and Android builds/variants are explicitly NOT tested in R3
       (handled in R4 `R4-02`..`R4-08`).
3. **Automated `git bisect` isolation of Apple regressions (on owner promotion
   branch `promote/r3-<YYYY-MM-DD>` outside `opt/*`):**
   - Create an owner promotion branch `promote/r3-<YYYY-MM-DD>` from
     `opt/linux-frontier` (integrating `R3-06` `opt/metal-*` commits). Using a
     branch outside `opt/*` ensures any owner-approved `engine-build-config.yaml`
     profile-scoping edit goes through standard `POL-01` maintainer approval
     rather than triggering `opt/*` anti-tamper.
   - If any accumulated commit on `opt/linux-frontier` won on the Ryzen 5
     2600X Linux server but regressed **any** Apple row (`ios-decision` ARM64
     CPU / `TCB-01` / `078p`, `macos-decision` Metal, `macos-cpu-ref`) or
     either language (`pl` vs `en`), bisect `main..opt/linux-frontier`
     automatically to pinpoint the exact trial commit(s) and resolve each
     either by:
     (a) cleanly scoping the optimization behind a declarative profile flag in
     `engine-build-config.yaml` (`BUILD-01` + `POL-01` on
     `promote/r3-<YYYY-MM-DD>`, re-verified green on all active Apple rows), or
     (b) dropping the commit from the promoted series while retaining its
     dated rejection record naming the regressed Apple configuration.
4. **Owner-approved merge to `unpolar-inference` `main` & `REL-02` tag:**
   - Merge only the fully verified optimization series onto `unpolar-inference`
     `main` (`gh pr merge --rebase`), confirming green GitHub-hosted CI
     (`ci-gate` including `verify-opt-trial-guard` and `linux-check-and-unit`)
     and clean `REL-02` release tagging.
5. **Mandatory 3-repo documentation completeness audit:**
   - Verify every merged optimization (and every rejected trial from
     `R3-02`..`R3-06`) is fully documented across all three repositories:
     1. **`github.com/bajor/unpolar-inference`:** dated measurement record
        under `docs/measurements/`, `HIST-01` history entries, regenerated
        `HIST-02` SVG charts, and `verify-engine-arch-sync` (`ARCH-SYNC-01`)
        for any topology/kernel change.
     2. **`github.com/bajor/unpolar-architecture`:** updated adopted/rejected
        catalog table in [section 38](../../38-r4-engine-optimization.md) with
        verified `open-source-inference-engines` SHAs, measured M1/M2/M3/M5
        deltas, and any updated limits/ADRs (`verify_architecture.py all`
        green).
     3. **`github.com/bajor/unpolar-performance`:** refreshed limits,
        `silnik-r2.html`, `raporty.html`, and `postep.html` trajectory via
        `refresh-limits` + `sync-engine-architecture` + `bro-visual-review`
        (`make build && make check`, pushed to `main`, strict
        `verify_performance_sync.py all` green).

## Verification and acceptance

- `DEV-REACH-01` confirmed `executing_host == floor-mac` with both `floor-mac`
  and `floor-mobile` (`iPad Air M3`) `reachable_local`.
- Every promoted commit on `unpolar-inference` `main` passes `OPT-01`,
  `OPT-GUARD-01`, `CLASS-01` (`--mode full-models` on `floor-mac` and
  `floor-mobile`), `PERF-13` (all active Apple `(configuration × language)` rows
  on owned `floor-mobile` and `floor-mac`), `TCB-01`, `078p` (`< 115 MiB`),
  `MODEL-05`, `MOD-01`, `BUILD-01`, `FORM-01`, `FORM-02`, and
  `x86_64-unknown-linux-gnu` CI hygiene.
- 100% of merged and rejected R3 trials have complete cross-linked
  documentation in `unpolar-inference`, `unpolar-architecture`, and
  `unpolar-performance`.

## Stop conditions

Do not start before `R3-02` through `R3-06` are `Done` (or an owner-approved
periodic promotion checkpoint is explicitly authorized mid-R3). Never run
`R3-07b` on `linux-opt-host` bypassing `DEV-REACH-01` or merge
`opt/linux-frontier` into `main` without physical `floor-mac` + `floor-mobile`
(`iPad Air M3`) `PERF-13` + `078p` evidence.

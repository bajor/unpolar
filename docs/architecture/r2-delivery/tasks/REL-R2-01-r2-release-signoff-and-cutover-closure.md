---
type: Issue
id: "REL-R2-01"
trail: R2-REL
release: R2
repository: github.com/bajor/unpolar
depends_on: ["ENG-05b", "O15", "OPT-GUARD-R2-01", "RULESET-R2-01", "DEV-REACH-R2-01"]
owner_gate: true
status: Deferred
---
# REL-R2-01. R2 release sign-off, distribution channel decision, frozen 3-device baseline, and cutover closure

**[user requirement, 2026-12-26 UTC, `SG-04`]** Formal R2 release closure and
owner sign-off gate before the mid-2027 milestone ([ADR-0075](../../adr/0075-r2-rust-engine.md),
[ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)).
Verifies that the Rust inference engine cutover ([ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md))
and the post-cutover R2 optimization sequence (`O12` -> `O14` -> `O15`,
[section 34](../../34-inference-optimization.md)) satisfy every mandatory R2
exit gate, freezes the 3-device R2 baseline on `unpolar-performance`, records
the owner's R2 distribution-channel decision, and unlocks R3 delivery
([R3-00a](R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md) /
[R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md),
[ADR-0091](../../adr/0091-r4-engine-optimization-from-open-source-catalog-and-release-shift.md),
[ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).

## Read first

- [R2 delivery README](../README.md), [R2 handoff](../HANDOFF.md), and
  [`r2-delivery-contract.yaml`](../../specs/r2-delivery-contract.yaml)
- [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)
  (TestFlight beta vs public App Store distribution decision)
- [ADR-0075](../../adr/0075-r2-rust-engine.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md),
  [065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md),
  [078p](../../r1-delivery/tasks/078p-ios-real-load-jetsam-mmap-qualification.md), and
  [section 34](../../34-inference-optimization.md) (`O12`, `O14`, `O15`)
- [Gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Owner distribution-channel decision ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)):**
   confirm and record whether R2 ships as a TestFlight beta update or a public
   App Store release. If the owner selects public App Store submission, verify
   the App Store additions explicitly (EU DSA Art. 30–31 trader declaration,
   App Store Connect metadata, `APP-01` privacy manifest + App Privacy answers
   with zero collected data, and `WEB-01` website link alignment — or record a
   dedicated App Store submission follow-up card before public launch).
2. **Mandatory green R2 exit-gate audit:** verify and archive passing evidence
   on the final R2 release candidate commits across `unpolar`,
   `unpolar-inference`, `unpolar-sites`, `unpolar-architecture`, and
   `unpolar-post-training` (if created; otherwise record the `065a(a)`
   contingency) for every mandatory R2 exit gate:
   - `REL-01` (live R2 closure: zero `LlamaRuntime` / `LlamaReference` /
     `BasalRuntime`, zero R4 cross-platform/non-Safari build dependencies,
     zero R5 BYOM paths, zero training, billing, collection, or sync code,
     while preserving R1's `SITE-02` imported-site path and `URL-01` prompt
     freshness after engine cutover per
     [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md));
   - `REL-02` (immutable `DecisionKit` MAJOR/MINOR release tag from green
     `main` measured on every floor device);
   - `CFG-01` (zero sync or iCloud entitlements in any release closure);
   - `MOD-01` (`cargo xtask check-modularity`: strict crate DAG isolation and
     independent `--no-default-features` crate compilability green);
   - `PERF-09` (blocking product regression check on `floor-mobile` and
     `floor-mac` with temporary `engine-cutover` mode **sunsetted/disabled**)
     and `PERF-13` (every active `required` `(configuration × language)` row
     passing against both its own baseline and the `ENG-05` milestone
     `cumulative_anchor`);
   - `TCB-01` (blocking physical residual parity against
     `formal/hardware-tcb.yaml` on `floor-mobile` and `floor-mac` with exact
     `calibrated_on` match for release sign-off, zero `null` TCB entries,
     `tcb_headroom_mib >= 0`, `0 B` Rust hot-path allocations, and split
     `malloc_zones` / `phys_footprint` `native_alloc_stability` within
     calibrated jitter bounds);
   - `FORM-01` (`EngineSessionIsolation.tla` on `ubuntu-latest` via `/statechart`),
     `FORM-02` (parametric small-`N` `Kani`, `Miri`, `trybuild`, split
     `ASan+UBSan` / `TSan` / CPU-only Swift sanitizer CI matrix, and committed
     `cargo-fuzz` + pinned Hugging Face `tokenizers` differential corpus), and
     `CLASS-01` (`cargo xtask verify-classification --mode full-models` on
     `floor-mac` and `floor-mobile` proving same-model EN+PL classification
     parity and non-inferiority on `basal-omni-pico` and `pico-t` against
     frozen R1 `b12110` references, with reports archived under
     `docs/measurements/classification-parity/`);
   - `BUILD-01` (all active R2 profiles built and verified via `nm` /
     `otool -L`, zero Metal on iOS, zero `llama.cpp` symbols);
   - `TOK-02` (3-tier deterministic tokenizer compatibility, Single Vocab
     Ownership, `.uvocab` v1 read-only `mmap` + `<= 16 MiB` streaming compiler,
     and EN+PL prompt-fit checks green);
   - `OPT-GUARD-01` (`OPT-GUARD-R2-01` + `RULESET-R2-01` autonomous
     hill-climbing guardrails: `cargo xtask opt-trial`, serialized
     `tools/bench-lock`, pre-commit/pre-push anti-tamper checks,
     `verify-opt-trial-guard` CI job, live GitHub Branch Rulesets audited via
     `tools/check_rulesets.py`, and protected `opt-hillclimb` skill green);
   - `DEV-REACH-01` (`DEV-REACH-R2-01` cross-host physical device reachability
     preflight verified across all `(executing_host -> target_device)` matrix
     combinations and green on owned Apple floor devices before sign-off);
   - `DEAD-01` (`verify-dead-code` green across all active repositories,
     including `unpolar-post-training` when created or recorded `065a(a)`
     contingency);
   - `ARCH-SYNC-01` (`verify-engine-arch-sync` green with strict `main` SHA
     parity in `unpolar-performance`);
   - `078p` real-load Safari tab-pressure qualification on the tightest
     admitted `>= 8 GB` mobile floor (`12–15` active tabs, `20` sequential
     posts × `3–5` filters, `< 115 MiB` peak `phys_footprint`, `0` Jetsam
     kills).
3. **Freeze the R2 baseline on `github.com/bajor/unpolar-performance`:**
   capture and publish the complete R2 release baseline across all three owned
   devices (`floor-mac` `Mac16,12`, `floor-ipad` `iPad Air M3`, and
   `floor-iphone` `iPhone18,4`; if physical `floor-iphone` remains unpaired per
   [`device-lab-readiness.yaml`](../../specs/device-lab-readiness.yaml)
   `optional_third_device`, record an explicit owner-approved `POL-01` 2-device
   waiver matching `065a(b)` / `O15` with a visible follow-up note in
   `unpolar-performance`), mirroring `065a`'s R1 baseline format, updating
   `raporty.html`, `postep.html` (R1->R2 trajectory), `plan.html`, and
   `silnik-r2.html`, and running `refresh-limits` + `bro-visual-review` +
   `make build && make check`.
4. **Owner sign-off and R3 unlock:** record explicit owner sign-off, release
   tags (`unpolar`, `unpolar-inference`, `unpolar-sites`), distribution channel
   artifact / build ID, and the 3-device R2 baseline URLs in
   [../HANDOFF.md](../HANDOFF.md), unlocking R3 Apple-first engine
   optimization
   ([R3-00a](R3-00a-r3-linux-multitrack-supervisor-and-host-provisioning.md) /
   [R3-01](R3-01-r3-engine-optimization-catalog-and-profiling-gate.md),
   [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)).

## Verification and acceptance

- Every mandatory R2 exit gate (`REL-01`, `REL-02`, `CFG-01`, `MOD-01`,
  `PERF-09` with `engine-cutover` disabled, `PERF-13`, `TCB-01`, `FORM-01`,
  `FORM-02`, `CLASS-01`, `BUILD-01`, `TOK-02`, `OPT-GUARD-01` + `RULESET-R2-01` ruleset
  audit, `DEV-REACH-01`, `DEAD-01`, `ARCH-SYNC-01`, and `078p` with `0` Jetsam
  kills) is verified green on the final R2 release commits with recorded
  evidence links.
- The R2 baseline (`floor-mac`, `floor-ipad`, and `floor-iphone` — or
  owner-approved 2-device `POL-01` waiver if `floor-iphone` is unpaired) is
  published and frozen on `github.com/bajor/unpolar-performance` with strict
  `verify-performance-sync` and `verify-engine-arch-sync` green.
- The owner's distribution-channel decision (`ADR-0069`) and formal R2
  sign-off are recorded in [../HANDOFF.md](../HANDOFF.md), unlocking R3.

## Stop conditions

Do not start before [ENG-05b](ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md)
and `O15` are Done and merged. Never waive a failing exit gate, a `null` TCB
entry, a `078p` Jetsam kill, or a missing floor-device measurement to ship R2
early.

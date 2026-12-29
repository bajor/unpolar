---
type: Issue
id: "FV-01"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-01"]
owner_gate: false
status: Deferred
release: R2
---
# FV-01. Pin formal verification skills, `formal/hardware-tcb.yaml` schema, and `FORM-02` CI wiring

**[design choice]** Prepare `linux-opt-host` for local R2 engine verification
using the same tool versions as CI. Keep physical Apple checks on their
designated devices and all required hosted jobs in CI.

*(Note: this file retains its historical `-adr-` filename slug for link
stability; [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
already lives in `unpolar-architecture`, `FV-A14`.)*

**[user requirement, 2026-12-21 UTC]** Establishes the R2 pragmatic formal
verification foundation in `github.com/bajor/unpolar-inference` — vendoring the
shared formal verification skills from `github.com/bajor/skills` and locking
`verify-engine-formal` metadata, creating `POL-01`-protected
`formal/hardware-tcb.yaml` (deliberately placed under `formal/` outside
`contract/` so OS-patch TCB recalibrations do not force a breaking `MODEL-08`
MAJOR `contract/VERSION` bump) seeded from `ENG-01`'s physical iPad
measurements, pinning the `FORM-01` / `FORM-02` toolchains and split sanitizer
CI matrix, and defining `LINT-01` / `BUDGET-03` schema rules — without
introducing interactive theorem-prover overhead
([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).
The `cargo xtask check-formal` CLI subcommand scaffolding itself is created in
[ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) alongside the
Cargo workspace and `xtask/` crate (`DC-02`), so `FV-01` never assumes a Cargo
workspace before `ENG-02` exists.

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`hardware-tcb.example.yaml`](../../specs/hardware-tcb.example.yaml) and
  [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) (owns the Cargo workspace and `cargo xtask check-formal` CLI scaffolding)
- [Section 23.3 Formal checks](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01) and [Section 21 Skills](../../21-skills.md)
- `FORM-01`, `FORM-02`, `TCB-01`, `BUDGET-03`, and `LINT-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Vendor `create-formal-verification-skill`, `maintain-formal-verification-skill`,
   and `statechart` from pinned `github.com/bajor/skills` into
   `unpolar-inference/skills.lock.json` (`SKL-01`) and stage the
   `verify-engine-formal` skill lock entry (`unpolar/skills.lock.json`
   vendoring belongs to [FV-04](FV-04-product-tla-jetsam-probe-activation-sync-and-skill.md)).
2. Add `POL-01`-protected `formal/hardware-tcb.yaml` in
   `github.com/bajor/unpolar-inference` from
   [`hardware-tcb.example.yaml`](../../specs/hardware-tcb.example.yaml),
   seeding the `ios-decision` residuals from [ENG-01](ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)'s
   measurement record and marking `formal/**` (including
   `formal/hardware-tcb.yaml` and `formal/kani/**`) as protected paths
   (`POL-01`, section 20.8; outside `contract/` so recalibrations never force a
   `MODEL-08` MAJOR bump). Define and enforce `BUDGET-03` schema validation
   rules in `verify_inference_contract.py`:
   - every `tcb_axioms_mib.*` entry with `measured_mib != null` MUST carry a
     non-null `cites` path to a committed `docs/measurements/` record or
     canonical `unpolar-architecture` measurement URL;
   - `measured_mib: null` (with `cites: null`) is permitted pre-`PERF-R2-02`
     (e.g., `macos-decision.allocator_slack_mib` prior to `floor-mac`
     calibration) and is rejected by `CalibratedTcb` on release builds
     (`FV-A07`, `RC-16`);
   - `total_tcb_mib` MUST equal the exact sum of `max_mib` entries.
3. Pin the formal and sanitizer toolchains and specify the split CI matrix
   contract ([`inference-ci.example.yml`](../../specs/inference-ci.example.yml),
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   for `ENG-02`'s `cargo xtask check-formal` and `.github/workflows/ci.yml`:
   - keep toolchain count minimal and cached (3 Rust toolchains: pinned stable
     in `rust-toolchain.toml` for Apple cross-compile and `trybuild`, pinned
     `Kani` release, and ONE pinned `nightly-YYYY-MM-DD` with `rust-src`
     shared by `Miri`, `cargo-fuzz`, and Rust sanitizers — plus pinned
     `clang` matching LLVM version, and pinned SHA-256 `tla2tools.jar` + JRE
     on `ubuntu-latest` for `FORM-01`);
   - define the explicit **split sanitizer CI matrix** (`FV-A02`) — never
     combining ASan + TSan in one binary, never combining ASan with
     `global-tracking-alloc` / `strict-alloc-audit`, never exporting global
     `CFLAGS` into Cargo `build.rs`, and never mixing Rust nightly
     `compiler-rt` with Xcode `libclang_rt.*.dylib`:
     - `ubuntu-latest` job 1 (`ASan` Rust+C + `UBSan` C++ harness): target-scoped
       `CFLAGS_x86_64_unknown_linux_gnu` + pinned `clang` over Rust + `ggml-sys`
       (CPU) + C `unpolar-ffi` harness built **without** `global-tracking-alloc`;
     - `ubuntu-latest` job 2 (`TSan` with `-Z build-std` + `rust-src`):
       target-scoped `CFLAGS_x86_64_unknown_linux_gnu` + pinned `clang` over
       Rust + `ggml-sys` (CPU) + C `unpolar-ffi` harness built **without**
       `global-tracking-alloc`;
     - `macos-26` separate steps: `UNPOLAR_SANITIZER_BACKEND=cpu-ref swift test
       --sanitize=address` and `--sanitize=thread` over CPU-only
       `UnpolarReference` (root `Package.swift`, zero Metal under sanitizers,
       zero `global-tracking-alloc`);
   - specify parametric small-`N` `Kani` proofs (explicit bounded symbolic
     scopes and a 30 min CI hang-safety timeout so CBMC never stalls runners
     for 6 h), `Miri` over pure slice cores (including `unpolar-arena`),
     `trybuild`, `linux-tla` on `ubuntu-latest`, and `cargo-fuzz`
     (deterministic `-runs=0` corpus replay on PRs under pinned `+nightly`;
     250k mutation on Nightly);
   - wire `LINT-01` checking that `formal/kani/**` (included via
     `#[cfg(kani)] #[path = "../../formal/kani/..."]`) is the **sole legal path**
     for `kani::assume(...)` annotations (`FV-A06`, so `POL-01` path globs
     enforce maintainer review cleanly) and that every `kani::assume(...)`
     inside `formal/kani/**` cites an explicit contract invariant.

## Verification and acceptance

- Before running local proofs, compare the installed Kani, Rust nightly,
  Miri, rust-src, Clang/LLVM, JRE and TLC jar digest with the pins above.
  Record versions and mismatches. A mismatch invalidates local evidence.
  Use standalone tool checks here, before `ENG-02` supplies `xtask`.
- For R2 work on this host, run one heavy verification job at a time in
  a user scope with `systemd-run --user --scope -p MemoryMax=10G`. Check
  that the scope's `memory.max` reads `10737418240` and at least 10 GiB
  is available before launch. Defer on insufficient memory or unavailable
  limits. Record the source SHA, command, peak memory and outcome. Timeouts
  and memory kills are inconclusive and cannot count as passing proofs.
  This local workflow needs neither an Actions runner nor the R3 supervisor.
- `SKL-01` passes with the vendored formal verification skills locked in
  `unpolar-inference`.
- `formal/hardware-tcb.yaml` parses strictly, passes with `measured_mib: null`
  for uncalibrated pre-`PERF-R2-02` entries while failing `BUDGET-03` on a
  seeded `measured_mib != null` entry with `cites: null`, stays outside
  `contract/` (no `MODEL-08` MAJOR bump on recalibration), and triggers `POL-01`
  on an unapproved edit.
- `LINT-01` rejects any `kani::assume(...)` placed outside `formal/kani/**`
  as well as any unjustified `kani::assume(...)` inside `formal/kani/**`.
- Pinned toolchain versions and the split sanitizer CI matrix spec match
  [`inference-ci.example.yml`](../../specs/inference-ci.example.yml) with zero
  `ASan+TSan` or `ASan+global-tracking-alloc` combined binaries; `cargo xtask
  check-formal` wiring is deferred cleanly to `ENG-02`.

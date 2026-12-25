---
type: Issue
id: "FV-01"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-01"]
status: Deferred
release: R2
---
# FV-01. Pin formal verification skills, `contract/hardware-tcb.yaml` schema, and `FORM-02` CI wiring

**[user requirement, 2026-12-21 UTC]** Establishes the R2 pragmatic formal
verification foundation in `github.com/bajor/unpolar-inference` — vendoring the
shared formal verification skills from `github.com/bajor/skills`, creating
protected `contract/hardware-tcb.yaml` seeded from `ENG-01`'s physical iPad
measurements, and pinning the `FORM-02` toolchain — without introducing
interactive theorem-prover overhead
([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [`hardware-tcb.example.yaml`](../../specs/hardware-tcb.example.yaml)
- [Section 23.3 Formal checks](../../23-feature-maps-and-formal-verification.md#233-formal-checks-form-01) and [Section 21 Skills](../../21-skills.md)
- `FORM-01`, `FORM-02`, and `TCB-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Vendor `create-formal-verification-skill`, `maintain-formal-verification-skill`,
   and `statechart` from pinned `github.com/bajor/skills` into
   `unpolar-inference/skills.lock.json` (`SKL-01`; `unpolar/skills.lock.json`
   vendoring belongs to [FV-04](FV-04-product-tla-jetsam-probe-activation-sync-and-skill.md)).
2. Add protected `contract/hardware-tcb.yaml` in `github.com/bajor/unpolar-inference`
   from [`hardware-tcb.example.yaml`](../../specs/hardware-tcb.example.yaml),
   seeding the `ios-decision` residuals from [ENG-01](ENG-01-ios-rust-staticlib-and-tokenizer-memory-spike.md)'s
   measurement record and marking `contract/hardware-tcb.yaml` and `formal/**`
   as protected paths (`POL-01`, section 20.8), with `BUDGET-03` citation
   validation.
3. Pin the formal and sanitizer toolchains and add `cargo xtask check-formal`
   CI scaffolding with caching ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - keep toolchain count minimal and cached (3 toolchains: pinned stable in
     `rust-toolchain.toml` for Apple cross-compile and `trybuild`, pinned `Kani`
     release, and ONE pinned `nightly-YYYY-MM-DD` shared by `Miri`,
     `cargo-fuzz`, and Rust sanitizers — plus pinned JRE/TLC for `FORM-01`);
   - run parametric small-`N` `Kani` proofs (with explicit bounded symbolic
     scopes and a 30 min CI hang-safety timeout so CBMC never stalls runners
     for 6 h), `Miri` over pure slice cores, `ASan` + `UBSan` + `TSan` over
     `ggml-sys` + C++ shims + `unpolar-ffi` + `DecisionKit`, `trybuild`, and
     the committed 250k `cargo-fuzz` corpus on PR Stage `B`, Nightly, and
     release;
   - wire `LINT-01` checking that every `kani::assume(...)` cites an explicit
     contract invariant.

## Verification and acceptance

- `SKL-01` passes with the vendored formal verification skills locked in
  `unpolar-inference`.
- `contract/hardware-tcb.yaml` parses strictly and fails `BUDGET-03` on a
  seeded uncited value or `POL-01` on an unapproved edit.
- A seeded unjustified `kani::assume(...)` fails `LINT-01` / `check-formal`.

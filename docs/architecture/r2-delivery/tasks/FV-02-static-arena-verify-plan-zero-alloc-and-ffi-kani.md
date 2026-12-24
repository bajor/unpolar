---
type: Issue
id: "FV-02"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02"]
status: Deferred
release: R2
---
# FV-02. Static Arena `verify_plan`, `TrackingSystemAlloc` (`0 B` hot path), and `FORM-02` Kani/Miri for FFI and Arena

**[user requirement, 2026-12-21 UTC]** Implements the pure `#![no_std]` Static
Arena plan validator (`verify_plan`), the zero-allocation hot-path allocator
guard (`TrackingSystemAlloc`), and `Kani` + `Miri` verification (`FORM-02`)
over `verify_plan`, `BoundedArenaBackend` pointer slicing, `unpolar-ffi`, and
`unpolar-admission` ([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md) and [FV-01](FV-01-formal-verification-adr-tcb-schema-and-skills.md)
- `FORM-02`, `PURE-01`, and `BUILD-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Implement pure `#![no_std]` `verify_plan` (zero `unsafe`) in
   `crates/unpolar-core` / `crates/unpolar-admission`:
   - checks non-overlapping byte intervals for all live tensor pairs
     (`live(a) ∩ live(b) => disjoint(a, b)`), alignment (`64 B` CPU / `16 KiB`
     GPU/page), and checked `u64` arithmetic;
   - checks `steady_arena_bytes + compute_arena_bytes + total_tcb_bytes + product_reserve_bytes <= profile_cap_bytes`
     against `contract/hardware-tcb.yaml` and `artifact_bytes <= artifact_cap_bytes`;
   - checks backend/ISA admissibility (no forbidden backends, `MMAP` only,
     `repack = false`, `mlock = false`, `sequences_per_decode = 1`) and
     `PromptFit` / `vocab_size <= embed_rows`.
2. Implement `BoundedArenaBackend` pointer binding (`arena_base + plan.offset[i]`)
   in `crates/unpolar-ffi/src/arena_bind.rs` and verify the `TrackingSystemAlloc`
   hot-path guard implemented by [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md)
   (`IN_DECODE_HOT_PATH` + `HOT_PATH_VIOLATIONS`, returning `null_mut()` ->
   `UNPOLAR_ERR_OOM` fail-open on any Rust heap allocation during `eval_item`).
3. Write `FORM-02` `Kani` (`#[kani::proof]`) harnesses and `Miri` suites
   covering:
   - `verify_plan` overflow/cap/disjointness invariants;
   - `BoundedArenaBackend` pointer slicing (never escapes `[base, base + arena_len)`,
     proper alignment, zero `&mut` aliasing under Miri);
   - `unpolar-ffi` (`null`, `len = 0`, `len > isize::MAX`, simulated OOM, zero
     panic/unwind, zero heap alloc on error formatting);
   - `TrackingSystemAlloc` hot-path guard and `Drop` restoration;
   - `unpolar-admission` GGUF/archive integer-overflow bounds (`MODEL-06`).

## Verification and acceptance

- `cargo xtask check-formal --fast` passes within `<= 3 min` on PR Stage `B`,
  and `--full` passes with zero UB, panics, or overflows.
- Seeded breaks each fail `FORM-02` deterministically:
  - removing the live-interval overlap check or exceeding `profile_cap_bytes`
    by 1 byte fails `verify_plan` / `Kani`;
  - allowing `offset + aligned_len > arena_len` fails `BoundedArenaBackend` `Kani`;
  - removing `null`/`len` validation or `try_reserve` fails `unpolar-ffi` `Kani`;
  - allocating `1 B` inside `eval_item` triggers `TrackingSystemAlloc` and fails.

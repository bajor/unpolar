---
type: Issue
id: "FV-03"
trail: FV
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-03", "ENG-04", "DTI-02", "FV-02", "PERF-R2-02"]
status: Deferred
release: R2
---
# FV-03. `.uvocab` v1 `Kani`/`Miri`/`cargo-fuzz`, `EngineSessionIsolation.tla`, blocking `TCB-01`, and `verify-engine-formal` skill

**[user requirement, 2026-12-21 UTC]** Completes engine-side formal
verification and blocking hardware-TCB calibration before `ENG-05` replaces
`llama.cpp` ([ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)).

## Read first

- [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)
- [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md), [ENG-04](ENG-04-pluggable-backend-adapters-apple-and-cuda.md), [FV-02](FV-02-static-arena-verify-plan-zero-alloc-and-ffi-kani.md), and [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
- Draft skill [`verify-engine-formal`](../../../agents/unpolar-inference/.agents/skills/verify-engine-formal/SKILL.md)
- `FORM-01`, `FORM-02`, `TCB-01`, and `PERF-13` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Extend `FORM-02` in `github.com/bajor/unpolar-inference`:
   - `Kani` + `Miri` harnesses over `.uvocab` v1 read-only `mmap` header/table
     parsing (valid monotonic UTF-8 offsets `<= file_len`, `8 B`/`4 B`
     alignment on `aarch64`, open-addressed `piece_hash_table` termination
     `occupied < capacity = 2^k` in `<= capacity` steps);
   - `Kani` bounds over the streaming `.uvocab` compiler state machine
     (`<= 16 MiB` working buffer cap);
   - committed deterministic `cargo-fuzz` corpus exercising `.uvocab` v1 and
     GGUF parsers up to 250k vocabularies in `--full` Nightly/release runs.
2. Add `formal/tla/EngineSessionIsolation.tla` (`FORM-01`, checked via pinned
   JRE/TLC and `/statechart`) modeling `prefill`, `seq_copy`, `eval_question`,
   `cancel`, `evict`, and `handler_restart` for `DTI-02` (`DEC-03`), proving
   zero cross-item KV/GDN state leak (`A, B, A` invariance) and no stale
   generation writing results, paired with `PROP-01` `proptest` coverage.
3. Wire blocking gate **`TCB-01`** into `make check-device-perf` (`PERF-11`),
   building on [PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)'s
   `cargo xtask perf-matrix compare` (`PERF-13`) `TCB-01` check:
   - verify `certified_arena_mib`, `measured_residual_mib = engine_peak_mib - certified_arena_mib`,
     and `tcb_headroom_mib = total_tcb_mib - measured_residual_mib` against
     `contract/hardware-tcb.yaml` on `floor-mobile` and `floor-mac`, failing
     (blocking merge/release) on `tcb_headroom_mib < 0`, `null` TCB entries on
     release, or `HOT_PATH_VIOLATIONS > 0`;
   - publish the Static Arena vs TCB residual split in `unpolar-performance`
     reports (`PERF-12`, `pamiec.html` / `raporty.html`).
4. Generate and qualify `.agents/skills/verify-engine-formal/SKILL.md` using
   `create-formal-verification-skill` (from the draft), recording exact covered
   files and `sync_commit`, and wire `sync_commit` drift detection into
   `verify_inference_contract.py`.

## Verification and acceptance

- `cargo xtask check-formal --fast`, `--full`, `/statechart` on
  `EngineSessionIsolation.tla`, and `TCB-01` on `floor-mobile` and `floor-mac`
  all pass with zero errors.
- Seeded breaks each fail deterministically:
  - removing `occupied < capacity` in `.uvocab` v1 fails `FORM-02`;
  - removing state clear on `cancel` yields a `/statechart` counterexample in
    `EngineSessionIsolation.tla`;
  - lowering `total_tcb_mib` below measured residual fails blocking `TCB-01`;
  - editing a covered Rust file without updating `sync_commit` flags drift.

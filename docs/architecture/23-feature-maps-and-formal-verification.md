---
type: Architecture View
status: Proposed
---
# 23. Feature map, requirement traceability and formal checks

**[design choice]** The feature map is not a separate document that agents must
keep in sync by hand. It is `modules.yaml` plus test tags, and a gate checks it.

## 23.1 Map sources

| Question | Source of truth | Checked by |
|---|---|---|
| Which module owns this file? | `modules.yaml` `path` | OWN-01 |
| What does this module depend on? | `modules.yaml` `depends_on` | DEP-01 against real imports |
| Which requirements does it implement? | `modules.yaml` `requirements` | TRACE-01 |
| Which tests prove a requirement? | REQ tags on native behavioral tests (Swift Testing `@Test` traits/names, Vitest test names, pytest markers, XCUITest names; `@task-<ID>` specs in [bdd-follow-ups.md](r1-delivery/bdd-follow-ups.md), [ADR-0064](adr/0064-architecture-review-hardening.md)) | TRACE-01 |
| Which sites have a plugin? | `sites` in the `content-filtering` entry of `modules.yaml` ([section 6](06-plugin-architecture.md#site-plugins)) | GEN-01, SITE-01 |
| How do I run and observe it? | Local `verify-unpolar` skill, one section per module | Human review |

TRACE-01 checks delivered portions from the [release matrix](25-roadmap.md#254-releases-after-bootstrap)
against the sole [REQ table](02-product-business-architecture.md#stable-requirement-references)
and test tags. Missing current coverage or unknown IDs fail; future portions
cannot substitute for current tests. A module's first release is not completion
of all its requirements (REL-01).

## 23.2 Local verification skill

`verify-unpolar` lives only in the product repository
([section 21.5](21-skills.md#215-application-specific-skills-monorepo-only)).
It is generated once with `create-verification-skill` when the app first runs,
then edited by hand. For each module it records: how to launch, how to reach
the feature, the expected observable result, and how to reset state.
`maintain-verification-skill` may be run manually to refresh it. No bot rewrites
it on every PR: a skill that changes its own expectations to match the code
hides regressions.

## 23.3 Formal checks (FORM-01)

**[design choice, amended by [ADR-0080](adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md)]**
Formal checks (`FORM-01`, plus R2 `FORM-02` and `TCB-01`) are applied pragmatically where tests reach the least and a bug
breaks hard runtime safety or memory bounds, without introducing interactive
theorem-prover friction (`Charon`/`Aeneas`/`Lean 4` on production Rust is
explicitly rejected in `ADR-0080`). In R1 (`025`), `make check-formal-canary`
verifies the pinned JRE/TLC toolchain against a minimal canary specification on
`ubuntu-latest`. In R2+, formal verification spans three complementary gates:

1. **`FORM-01` (TLA+ / TLC via `/statechart`) — three production state machines (the capture and sync model is withdrawn by [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)):**

| Model (R2+) | Owner / card | Invariants |
|---|---|---|
| `EngineSessionIsolation.tla` (`unpolar-inference`) | `FV-03` / `ENG-04b` | Interleavings of the 9 `ADR-0085` actions (`PrefillChunk`, `EvalChunk`, `seq_copy`, `LangSwitchReprefill`, `AbortToDirty`, `SupersedeTimeout`, `Reset`, `Evict`, `Reload`) enforce the 4 invariants `NoEvalOnDirtyArena`, `Seq0MatchesActiveItemAndLang`, `MonotonicGenerationNoStaleWrite`, and `CleanAfterResetOrEvict` (zero cross-item KV/GDN state leak and no stale generation writing results) |
| `ByomJetsamProbe.tla` (`unpolar`) | `FV-04` / `BYOM-03` | Non-deterministic `JetsamSigkill` at any step of `OnDeviceQualificationProbe` never corrupts the active `ModelTuple` (`REQ-MODEL-ATOMIC`) and enforces `NoAutoResumeCrashLoop` (refuses automatic resume on next launch so zero crash loop can occur, while allowing an explicit user-initiated retry after warning) |
| `ModelActivationRollback.tla` (`model-management`) | `FV-04` / `077`, `BYOM-04` | Never activate an unvalidated or mismatched tuple, including one whose context cannot hold the saved filters' longest prompt; at most one active generation; an interrupted swap leaves the previous tuple usable |

Each model is TLA+, checked with the `statechart` skill's checker at a pinned
version, and stored in the owning feature/repository directory. A model run
records its bounds and fails on timeout, zero explored states, or a stale
`covered_tree_sha256`. Each invariant also has a property test against the real
Swift/Rust transition (`PROP-01`): the model checks the interleavings, the
property test checks the code.

2. **`FORM-02` (`Kani` + `Miri` + `ASan`/`UBSan`/`TSan` + `cargo-fuzz` corpus in `unpolar-inference`, cards `ENG-02a`, `FV-02`, `FV-03`):**
   verifies the Rust engine's pure dual-threshold integer `Bytes(u64)` plan
   validator (`verify_plan`), pragmatic type-level design (`ENG-02a` `trybuild`
   compile-fail tests), thin `unsafe` shell (`crates/unpolar-ggml-runtime`
   two-domain Static Arena `arena_ptr + offset` pointer bounds and alignment,
   `unpolar-ffi` versioned `extern "C"` ABI contracts, TLS fail-open
   `TrackingSystemAlloc` `0 B` hot-path allocation guard), `.uvocab` v1 `mmap`
   parser and open-addressed `piece_hash_table` termination (`occupied < capacity`),
   `<= 16 MiB` 2-pass streaming compiler state bounds, BPE differential fuzzing,
   and GGUF/archive `MODEL-06` integer-overflow checks directly on real Rust
   code, plus `ASan`/`UBSan`/`TSan` over the compiled `ggml` C/C++ boundary.
   Optimizing strictly for correctness ([ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md),
   [ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)),
   `cargo xtask check-formal` runs parametric small-`N` Kani harnesses (`N <= 8`
   tensor intervals / `capacity <= 8` hash slots, `30 min` hard wall-clock
   timeout to catch hung CBMC solvers), Miri, `trybuild`, sanitizers, and the
   committed `cargo-fuzz` corpus on PR Stage `B`, Nightly, and release without
   artificial `<= 3 min` / `<= 20 min` CI time throttling.
   Every `kani::assume(...)` must cite an explicit contract invariant (`LINT-01`,
   `POL-01`).

3. **`TCB-01` (blocking hardware TCB residual calibration + C/C++ `libmalloc` guard, cards `FV-03`, `PERF-R2-02`):**
   connects static Arena bounds to physical hardware on empty-cache `bench/`
   runs (`result_cache_bytes = 0`) by checking
   `measured_residual_mib = engine_peak_mib - certified_arena_mib <= total_tcb_mib`,
   `0 B` Rust hot-path allocations (TLS fail-open `TrackingSystemAlloc`),
   backend-aware `malloc_get_all_zones` (`malloc_statistics_t.size_in_use`,
   with `vm_deallocate` and `@autoreleasepool` on Metal) and bounded-delta
   stability (`delta(10->200) <= max_jitter_kib && delta(100->200) <= max_jitter_kib`)
   on `malloc_zones` and `ledger_phys_footprint` separately across `eval_item`
   iterations `10..100..200` ([ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   against `POL-01`-protected [`formal/hardware-tcb.yaml`](specs/hardware-tcb.example.yaml)
   on every `floor-mobile` and `floor-mac` run in `PERF-11` and `PERF-13`.

4. **`CLASS-01` (blocking same-model engine classification parity verification, card `CLASS-R2-01`, R2 and R3+, [ADR-0096](adr/0096-r2-r3-formal-engine-classification-parity-verification.md)):**
   bridges memory/session safety (`FORM-01`/`FORM-02`/`TCB-01`) to end-to-end
   real-model classification correctness on the exact same R1 bundled models
   (`basal-omni-pico` and `pico-t`), comparing every post-engine R2, R3, and R4
   build directly against immutable `llama.cpp b12110` references frozen in
   `CLASS-R2-01` (`perf/parity-ref-b12110-{floor-mac,floor-mobile,linux-x86_64}.jsonl`,
   never chaining across steps) under `POL-01`-protected
   [`formal/engine-classification-parity.yaml`](specs/engine-classification-parity.example.yaml):
   `100%` exact post-NFC `.uvocab` v1 `token_ids`/`state_end`/`code_ids`,
   non-degenerate finite probabilities and `100%` accuracy on reference-admitted
   EN+PL probes (`bench/fixtures/class-probes-pl-en.jsonl`), per-model and
   per-language (`overall`, `en`, `pl`) `0` `FilterGate.covers` flips outside
   the `0.01` threshold band at `0.5`/`0.7`/`0.85` plus ground-truth
   non-inferiority (`min_labeled_items_per_slice >= 50`, `0` additional
   outside-band errors, `Delta Accuracy >= -0.01`, `Delta F1 >= -0.01`,
   `Delta Brier <= +0.005`, `Delta ECE <= 0.005`), centered option-logit
   `<= 1e-2`, 1/3/9-question `seq_copy` and sequential order-invariance (zero
   cross-post bleed), automatic `DebugTap` localization on frozen probes &
   `DEC-01` prompts on failure, `code_tree_hash`-bound append-only reports
   under `docs/measurements/classification-parity/`, and 7 deterministic seeded
   negative proofs (`SEED-CLASS-01`..`SEED-CLASS-07`).

**Anti-drift upkeep:** repo-local skills `verify-engine-formal`
(`unpolar-inference`), `verify-engine-classification` (`unpolar-inference`,
card `CLASS-R2-01`), and `verify-product-formal` (`unpolar`) are generated
with `create-formal-verification-skill` and kept synchronized via
`maintain-formal-verification-skill` (rebase-invariant `covered_tree_sha256` /
`module_tree_sha256` tracking and mandatory seeded-break checks whenever a
harness, parity contract, or model is added or edited).

**Acceptance:** an untested REQ ID, an unknown REQ tag, a removed guard in the
activation or probe-marker transition, a removed bounds check in `.uvocab` v1
or `BoundedArenaBackend`, an allocation in `eval_item`, a residual exceeding
`formal/hardware-tcb.yaml`, and any seeded classification parity defect
(`SEED-CLASS-01`..`SEED-CLASS-07`) each fail their respective gate.

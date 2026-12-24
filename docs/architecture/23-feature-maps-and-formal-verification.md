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
| `EngineSessionIsolation.tla` (`unpolar-inference`) | `FV-03` / `DTI-02` | Interleavings of `prefill`, `seq_copy`, `eval_question`, `cancel`, `evict`, and `handler_restart` never leak KV/GDN state across items (`A, B, A` invariance, `DEC-03`) and never let a canceled generation write results |
| `ByomJetsamProbe.tla` (`unpolar`) | `FV-04` / `BYOM-03` | Non-deterministic `JetsamSigkill` at any step of `OnDeviceQualificationProbe` never corrupts the active `ModelTuple` (`REQ-MODEL-ATOMIC`) and permanently rejects a killed candidate on next launch (zero crash loop) |
| `ModelActivationRollback.tla` (`model-management`) | `FV-04` / `077`, `BYOM-04` | Never activate an unvalidated or mismatched tuple, including one whose context cannot hold the saved filters' longest prompt; at most one active generation; an interrupted swap leaves the previous tuple usable |

Each model is TLA+, checked with the `statechart` skill's checker at a pinned
version, and stored in the owning feature/repository directory. A model run
records its bounds and fails on timeout, zero explored states, or a stale
`sync_commit`. Each invariant also has a property test against the real
Swift/Rust transition (`PROP-01`): the model checks the interleavings, the
property test checks the code.

2. **`FORM-02` (`Kani` + `Miri` + `cargo-fuzz` corpus in `unpolar-inference`, cards `FV-02`, `FV-03`):**
   verifies the Rust engine's pure plan validator (`verify_plan`), thin `unsafe`
   shell (`BoundedArenaBackend` `arena_ptr + offset` pointer bounds and
   alignment, `unpolar-ffi` `extern "C"` null/length/OOM contracts,
   `TrackingSystemAlloc` `0 B` hot-path allocation guard), `.uvocab` v1 `mmap`
   parser and open-addressed `piece_hash_table` termination (`occupied < capacity`),
   `<= 16 MiB` streaming compiler state bounds, and GGUF/archive `MODEL-06`
   integer-overflow checks directly on real Rust code (`<= 3 min` fast PR subset in Stage `B`;
   full unwind bounds and committed `cargo-fuzz` corpus in Nightly/release).
   Every `kani::assume(...)` must cite an explicit contract invariant (`LINT-01`,
   `POL-01`).

3. **`TCB-01` (blocking hardware TCB residual calibration, cards `FV-03`, `PERF-R2-02`):**
   connects static Arena bounds to physical hardware by checking
   `measured_residual_mib = engine_peak_mib - certified_arena_mib <= total_tcb_mib`
   against protected [`contract/hardware-tcb.yaml`](specs/hardware-tcb.example.yaml)
   on every `floor-mobile` and `floor-mac` run in `PERF-11` and `PERF-13`.

**Anti-drift upkeep:** repo-local skills `verify-engine-formal`
(`unpolar-inference`) and `verify-product-formal` (`unpolar`) are generated
with `create-formal-verification-skill` and kept synchronized via
`maintain-formal-verification-skill` (`sync_commit` tracking and mandatory
seeded-break checks whenever a harness or model is added or edited).

**Acceptance:** an untested REQ ID, an unknown REQ tag, a removed guard in the
activation or probe-marker transition, a removed bounds check in `.uvocab` v1
or `BoundedArenaBackend`, an allocation in `eval_item`, and a residual exceeding
`contract/hardware-tcb.yaml` each fail their respective gate.

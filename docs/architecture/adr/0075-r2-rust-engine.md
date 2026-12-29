---
type: ADR
status: Accepted
amends: "0055 (until the mid-2027 milestone the project ships R1 and R2, and R2 delivers the project's own engine), 0058 and 0059 (R2 ships before the mid-2027 milestone), 0071 (R2 ships before the mid-2027 milestone), 0072 (ANE-01 moves before the mid-2027 milestone with R2), 0074 (R2 ships before the mid-2027 milestone; llama.cpp is removed in R2; no kernel of the project's own, so backend-custom-pico is withdrawn), section 34.6 (Gate G1 is decided)"
amended_by: "0080 (requires Static Arena + verify_plan + TrackingSystemAlloc and green FORM-01, FORM-02 and TCB-01 via FV-03 before ENG-05 removes llama.cpp), 0081 (the training loops move to R3; renumbered R4 by 0084), 0082 (dense models only; MoE refused at import), 0083 (withdraws deterministic inference and track DTI), 0084 (splits R2 into R2 engine-first before mid-2027 and R3 BYOM/ANE/sites after mid-2027 or earlier if R2 finishes ahead of schedule, unblocks ENG-01 from BYOM-01, and replaces the binary ggml patch ban with POL-01-protected ggml.patches[]), 0085 (splits ENG-04b hybrid graph + sliced lm_head and ENG-05b product cutover; hardens FFI ABI, type-level design, formal verification, and PERF-13)"
---
# ADR-0075: R2 ships before the mid-2027 milestone, and the project's own Rust engine on existing kernels replaces llama.cpp

**Amended on 2026-12-21 UTC by
[ADR-0080](0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md):**
`ENG-05` additionally waits for card `FV-03` so `llama.cpp` is replaced only
once the Rust engine runs on validated Static Arenas with `0 B` hot-path
allocation and passes `FORM-01`, `FORM-02`, and blocking `TCB-01` on both floor
devices.

## Context

**[user requirement, 2026-12-17 and 2026-12-18 UTC]** The owner chose to ship all of R2,
including the project's own engine, by the mid-2027 milestone. The pull requests that recorded it with kernels of
the project's own (this repository's #33, `unpolar-inference` #5 and
`unpolar-performance` #6) were closed unmerged on 2026-12-18; the owner
preferred [ADR-0074](0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md).
The owner then asked for ADR-0074 as the base with these changes: from R2
the project runs its own engine; in R2 llama.cpp is removed; the engine
uses existing kernels and the project writes none; and the deadline moves,
so all of it ships by the mid-2027 milestone.

Facts:

1. [ADR-0055](0055-inference-only.md) placed every R2 track
   after the mid-2027 milestone, and ADR-0074 kept that: "For R2 (after the mid-2027 milestone and
   `BYOM-01`)" **[verified in this repository]**.
2. ADR-0074 runs compute in backend adapters over ggml, the tensor library
   of llama.cpp (`backend-ggml-cpu`, `backend-ggml-metal`,
   `backend-ggml-cuda`), adds `backend-coreml-ane`, rejects kernels written
   from scratch, and keeps an optional `backend-custom-pico` for the case
   that Gate G1 adopts branch B **[verified in this repository]**.
3. Gate G1 ([section 34.6](../34-inference-optimization.md#346-gate-g1-patch-llamacpp-or-write-an-engine),
   card O09, week T13, 2027-03-01) chooses between a patch series on
   llama.cpp (branch A, the default) and an engine of the project's own for
   `pico-t` in C (branch B) **[verified in this repository]**.
4. llama.cpp `b12110` runs `pico-t` on ggml's operations on both floor
   devices
   ([M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md))
   **[verified]**.
5. ADR-0055 records the owner's time: about 5 to 6 hours a week on the
   engine. R2 holds 35 cards besides P2-01 of R3
   ([R2 backlog](../r2-delivery/README.md)), and it reconciles the R1 cards
   marked `Deferred` (61 by `next_ticket.py --check`)
   **[verified 2026-12-18]**.

## Decision

1. **R1 and R2 both ship before the mid-2027 milestone [user requirement, 2026-12-17;
   confirmed 2026-12-18].** R1 (llama.cpp `b12110`, ended by the TestFlight
   external beta of [ADR-0069](0069-r1-testflight-beta-and-website-invitations.md))
   and then R2 with its whole scope (ADR-0071 and ADR-0074: tracks ENG,
   BYOM, COL, DTI, ANE, D and PERF-R2, imported site documents and the
   training repository) ship before the mid-2027 milestone. R2 still starts
   only after R1's authorized release and the close of `BYOM-01`. R3
   Premium is unchanged: R3 or later.
2. **Evaluate the project's own engine [user requirement].**
   Section 34's program measures the Rust engine of track ENG. B0, measured
   on llama.cpp `b12110` by card O01, stays the start of the trajectory
   documented in the evaluation.
3. **An own engine on existing kernels [user requirement, 2026-12-18].**
   The engine is ADR-0074's Rust core, and it owns everything above the
   kernels: each architecture family's forward graph (for `pico-t`: the
   embeddings, 18 Gated DeltaNet and 6 attention layers, the final norm and
   the readout), the tokenizer (`ENG-03`), prompt rendering, the state copy
   per question, the option-code readout, memory planning and scheduling.
   Every kernel is an existing one, reached through ADR-0074's backend
   adapters: ggml's CPU, Metal and CUDA backends, and Core ML through
   `backend-coreml-ane`. The project writes no kernel:
   `backend-custom-pico` is withdrawn, and a model that needs an operation
   no existing kernel provides is refused by the adapter.
4. **llama.cpp is removed in R2 [user requirement, 2026-12-18].** The
   adapters link ggml's backends, not llama.cpp's model layer: no R2 build
   holds `llama_model`, `llama_context`, `llama_vocab`, `llama_tokenize` or
   a sampler. Card
   [ENG-05](../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md)
   removes llama.cpp's model layer, `BasalRuntime`, their XCFrameworks and
   any choice of engine in one change, after the Rust engine qualifies on
   `floor-mobile` and `floor-mac`; DecisionKit is then the thin Swift
   facade over the Rust core alone. R2 is not released before that change
   (REL-01, card
   [ENG-06](../r2-delivery/tasks/ENG-06-r2-release-holds-no-llama-cpp.md)). Before that change, fixtures recorded
   from llama.cpp `b12110` on each floor device, with their build digests,
   freeze MODEL-05's reference; after it, the engine is compared with those
   fixtures.
5. **Gate G1 is decided [design choice, derived from the user requirements
   of decisions 3 and 4].** Branch A patches llama.cpp, which R2 removes.
   Branch B is an engine of the project's own in C beside llama.cpp, with
   its own code for what Accelerate lacks; this ADR keeps its idea, an own
   engine, as ADR-0074's Rust core on existing kernels, replacing llama.cpp.
   Card O09 records this instead of choosing, and card O12 works on the
   Rust core above the kernels: graph build, scheduling, thread start and
   barriers, and copies, the work G1's condition 1 names.

Rejected:

- **R2 after the mid-2027 milestone** (ADR-0055; ADR-0074 as merged on 2026-12-18). The
  owner moved it before the mid-2027 milestone.
- **Kernels of the project's own, or kernel sources copied into the
  project's backends** (the closed proposal of 2026-12-17). The owner
  chose existing kernels, used as they are.
- **llama.cpp kept under the Rust core** (ADR-0074 as merged). The owner
  removes it in R2; ggml stays as the library of kernels.
- **Only the engine before the mid-2027 milestone, the other R2 tracks after it.** The
  owner chose the whole of R2 on 2026-12-17.

## Consequences

- Every document that placed R2 after the mid-2027 milestone now places it before; the
  earlier ADRs keep their text, and ADR-0055, ADR-0058, ADR-0059, ADR-0071,
  ADR-0072 and ADR-0074 list this ADR among their amendments.
- Gates MODEL-05, PERF-08, TOK-01 and REL-01 state how they run once ENG-05
  merges: through the Rust core, against the frozen fixtures, and with no
  llama.cpp runtime in an R2 release closure.
- ADR-0074: without llama.cpp's model layer there is no `llama_vocab`, so
  Single Vocab Ownership holds by construction; TOK-02 keeps the rule for
  every build. Every R2 profile's `forbidden_links` names `llama`, checked
  by BUILD-01 once ENG-05 merges.
- The optimization backlog's weekly plan published before this ADR (T05
  to T21, ending 2027-04-26): O01 to O11 and O13 keep their weeks and
  measure R1's engine; O09 records this decision. A result of O05 to O08,
  O10 or O11 (threads, build flags, product paths, micro-batch, state
  precision) carries over to the Rust engine only
  where its core reproduces it, and O12 re-measures it there
  **[assumption]**. O12, O14 and O15 measure the Rust engine after ENG-05;
  the owner sets their weeks on the published plan
  **[design choice: open until the owner sets them]**.
- **Closed on 2026-12-24 by [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md) (controlled `ggml.patches[]`):**
  instead of a binary ban on patching `ggml` (which could block carrying a
  proven R1 optimization such as `O07` or `O05` into the Rust engine),
  `engine-build-config.yaml` permits an explicit, `POL-01`-protected
  `ggml.patches[]` list (each entry with `path`, `sha256`, and `upstream_pr`
  URL). Unlisted edits to `ggml` still fail `BUILD-01`, and hand-written
  kernels from scratch remain forbidden.
- **Risk [assumption].** R1 and 35 R2 cards before June 2027 at about 5 to
  6 owner hours a week is unmeasured; what does not fit is the owner's to
  cut.
- **Risk [assumption].** ggml runs every operation of `pico-t` inside
  llama.cpp (fact 4); that its graph API exposes them all without
  llama.cpp's model layer is checked by ENG-04, which builds the graphs of
  both bundled defaults, before ENG-05.
- Every architecture family R2 admits needs a forward graph in the Rust
  core, so BYOM's admitted families are those the core implements
  (section 36.4).
- [ANE-01](../r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md) moves
  before the mid-2027 milestone with R2.

## Verification

`verify-unpolar-architecture` on this repository; REL-01 holds each
release to its scheduled capabilities; ENG-05's acceptance; BUILD-01 finds
no `llama` link in any R2 profile after ENG-05; MODEL-05 compares the Rust
engine with the frozen llama.cpp fixtures
([section 20.3](../20-enforcement.md#203-gate-catalog)).

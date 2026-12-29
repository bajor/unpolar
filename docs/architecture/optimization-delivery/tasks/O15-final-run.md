---
id: "O15"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O14"]
status: Planned
week: "after O14, before the mid-2027 milestone; the owner sets the week (ADR-0075)"
---
# O15. Run the final 3-device `PERF-13` comparison against `B0-R1-065a` and freeze the evidence

**Question.** From the frozen shipped-R1 baseline `B0-R1-065a` (and R1 start
`B0-078`) to the final adopted R2 Rust engine (`ENG-05b`/`O14`), what changed
in M1 to M5 across **all three physical Apple devices** (`floor-mac`,
`floor-ipad`, `floor-iphone`, matching
[065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)),
and which step caused each change?

## Read first

- [Section 34.7](../../34-inference-optimization.md#347-engine-evaluation): the engine evaluation
- [Card 065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md): frozen 3-device shipped-R1 baseline (`B0-R1-065a`)
- [PERF-R2-02](../../r2-delivery/tasks/PERF-R2-02-engine-configuration-performance-matrix.md) and [ADR-0076](../../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md) / [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md): `PERF-13` per-`(configuration x language)` matrix, `TCB-01` residual accounting, and 7-phase `PhaseTimingsUs`
- [ENG-05b](../../r2-delivery/tasks/ENG-05b-unpolar-rust-engine-cutover-and-uvocab.md) and [REL-R2-01](../../r2-delivery/tasks/REL-R2-01-r2-release-signoff-and-cutover-closure.md): R2 cutover closure that consumes `O15`'s frozen evidence

## Deliver

1. Run the full R2 **`PERF-13`** matrix (`cargo xtask perf-matrix`) and the
   3-device physical protocol matching `065a` (`B0-R1-065a`: `floor-mac`,
   `floor-ipad`, and `floor-iphone` — or `optional` `floor-iphone` only under
   an explicit signed `POL-01` contingency matching `065a` — separately for
   `en` and `pl`, with `warmup >= 3`, `measured >= 20`, 3 fresh processes,
   thermal canary gate, `TCB-01` residual check, and `7-phase PhaseTimingsUs`)
   on the final adopted R2 Rust engine build (`ENG-05b`/`O14`), including the
   `floor-mac` Metal (`macos-decision`) vs. CPU (`macos-cpu-ref`) reference
   comparison ([section
   30.4](../../30-inference-placement.md#the-metal-build-in-the-safari-handler)),
   side-by-side against `B0-R1-065a` on the exact same fixtures.
2. Record the full trajectory: `B0-078` through every step from `O01` to `O11`
   (R1 `llama.cpp`), `B0-R1-065a` (`065a` frozen R1 reference), `ENG-05`/
   `ENG-05b` (Rust engine cutover), and `O12` to `O14`, adopted or rejected,
   with its M1, M2, M3, and `TCB-01` residual record, as the progress page and
   `baseline-r1.html` R1-vs-R2 table of `unpolar-performance` show it.
3. Freeze the list of numbers in the final report, each linked to its
   immutable record, closing the R2 optimization loop ahead of
   [REL-R2-01](../../r2-delivery/tasks/REL-R2-01-r2-release-signoff-and-cutover-closure.md):
   a later change gets a new record and does not rewrite these.

## Acceptance

A frozen 3-device `PERF-13` record on the adopted R2 Rust engine compared 1:1
against `B0-R1-065a` that the report and `REL-R2-01` can cite for every number,
and `unpolar-performance` (`postep.html` + `baseline-r1.html`) published at
the same state.

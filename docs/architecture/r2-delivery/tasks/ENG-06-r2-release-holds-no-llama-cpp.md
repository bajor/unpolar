---
type: Issue
id: "ENG-06"
trail: ENG
repository: github.com/bajor/unpolar
depends_on: ["BYOM-01"]
status: Deferred
tier: Free
release: R2
---
# ENG-06. An R2 release cannot hold llama.cpp (REL-01 fixture)

**[design choice, 2026-12-18 UTC]** ADR-0075 decision 4 says R2 is not
released before card ENG-05 removes llama.cpp. This card gives that rule its
gate where releases are checked, in `github.com/bajor/unpolar`, at the start
of R2 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).

## Read first

- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and
  [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md)
- REL-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. A REL-01 fixture in `tools/repo check-release`: a release closure for
   R2 that holds `LlamaRuntime`, `LlamaReference` or `BasalRuntime`, or a
   pinned DecisionKit that links `llama`, fails.
2. The R1 release closure, which holds llama.cpp `b12110` by design, still
   passes.
3. `make check` runs the seeded fixtures only; the check of the live R2
   release closure runs in the R2 release pipeline, so pull requests stay
   green while ENG-05 is open.

## Verification and acceptance

- A seeded R2 closure holding `LlamaRuntime` fails `check-release`; a
  seeded R2 closure without llama.cpp passes; R1's closure passes.
- Until ENG-05 merges and DecisionKit is re-pinned, every R2 release
  candidate fails REL-01.

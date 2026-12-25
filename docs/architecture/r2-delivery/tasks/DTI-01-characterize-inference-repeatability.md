---
type: Issue
id: "DTI-01"
trail: Determinism
repository: github.com/bajor/unpolar-inference
depends_on: ["BYOM-01", "065-bdd", "ENG-04"]
status: Withdrawn
release: R2
---
# DTI-01. Locate the first difference in repeated inference

**Withdrawn, 2026-12-24** ([ADR-0083](../../adr/0083-withdraw-deterministic-inference.md)): the deterministic-inference requirement (`REQ-DETERMINISTIC-INFERENCE`, `DEC-03`) is withdrawn from the architecture, so this card does not run. The following material records the earlier design.

**[design choice]** Starts after the R1 release, in R2, which ships before
the June 2027 talk **[user requirement, 2026-12-17]**
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)).
Implements the characterization part of REQ-DETERMINISTIC-INFERENCE, before
choosing a runtime fix. A repeatable current path is a valid finding.

## Read first

- [ADR-0061](../../adr/0061-deterministic-inference-in-r2.md)
- [Pipeline contract and test matrix](../../35-deterministic-inference.md)
- [Research and pinned sources](../../research/0001-inference-nondeterminism.md)
- [Agent and follow-up protocol](../../r1-delivery/agent-protocol.md)

## Deliver

1. The inference owner extends `bench/` with the section 35.4 matrix on
   each floor device separately, over the actual release engine and bundled
   model: in R2 that is the Rust core of ENG-04, not llama.cpp
   ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)). Cache-bypassed cold/warm runs record input/prompt/token digests,
   option logits and probability bits, hiding sums and decisions. Public
   records contain synthetic fixtures only.
2. Find the first differing stage for each mismatch. Separate identical-path
   repeated-run variation from deterministic differences caused by chunking,
   reuse, runtime settings or a new model. Audit actual CPU/Metal build
   options, state reset and buffer synchronization against the pinned source.
3. Record per-device results and latency/peak memory; propose the smallest
   canonical execution change for DTI-02, with a reproducer for each failure.
   Do not copy CUDA/PyTorch flags into the Apple app or claim a seed fixes it.

## Verification and acceptance

Given fixed fixtures, when cold/warm, `A, B, A`, reuse, eviction and restart
cases run, then every discrepancy has a first differing stage and complete
identity. Given a changed model or micro-batch configuration, then its drift
is reported separately, not called repeated-run randomness. Given a seeded
stale-state or input-order defect, then the harness exposes it.

Accept a reproducible record from every floor device, including zero
mismatches where observed. Missing hardware blocks characterization;
unexplained differences block the DTI-02 handoff. Write DTI-01-bdd when this
card starts; DTI-02 waits for that verified follow-up. No runtime fix is
selected merely to make the harness green.

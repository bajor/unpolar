# Optimization backlog: from B0 to the mid-2027 milestone

**[user requirement, 2026-12-06; design choice]** The cards of the
[inference optimization program](../34-inference-optimization.md), in the
order the owner works through them from January 2027 to the mid-2027 milestone
([ADR-0055](../adr/0055-inference-only.md)).
**[design choice, derived from the user requirement of 2026-12-18 UTC]**
Gate G1 is decided: the program's engine is the project's own Rust core of
track ENG on existing ggml kernels, which replaces llama.cpp in R2, before
the mid-2027 milestone
([ADR-0075](../adr/0075-r2-rust-engine.md)). O01 to
O09 keep their weeks and measure R1's engine; O10, O11, and O13 are subject to
the `2027-03-01` calendar cutoff below
([ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
if R2 `ENG-04` has not started by `2027-03-01`, `llama.cpp`-only runs of `O10`,
`O11`, and `O13` are paused, and `O10`/`O11`/`O13` remain eligible to run as
Rust-engine variants after `ENG-04b`/`ENG-05` (using the Rust `ExecutionPlan`,
`ggml.patches[]`, and `madvise`/warm-up hooks rather than post-cutoff
`llama.cpp` edits). They stay soft optional inputs to `O14` so the cutoff never
blocks `O14` or `O15`. Pre-cutoff R1 findings carry over to the Rust engine
only where its core reproduces them, which O12 re-measures **[assumption]**.
O12 waits for [ENG-05](../r2-delivery/tasks/ENG-05-replace-llama-cpp-with-the-rust-engine.md)
and focuses strictly on post-cutover optimizations above the mandatory
`ENG-04`/`ENG-04b` baseline (graph caching/reuse, `O05`–`O11` carryover
tuning, `POL-01`-protected `ggml.patches[]`, and bounded `madvise`/prefetch);
O12, O14 and O15 run after `ENG-05`/`ENG-05b`, in weeks the owner sets before
the mid-2027 milestone and before
[REL-R2-01](../r2-delivery/tasks/REL-R2-01-r2-release-signoff-and-cutover-closure.md). Section 34 owns
the limits, the metrics M1 to M6, the baseline B0, the rules for an
experiment and gate G1; a card names only its question, its prediction, what
to change and what to measure. Like the [R1 backlog](../r1-delivery/README.md),
this is a plan, not evidence: a card is done when its measurement record
exists.

## How to execute

1. Read [section 34](../34-inference-optimization.md), then the card.
   `depends_on` is the order; a card starts when the cards it names have
   their records.
2. Every `O*` card besides `O14` runs in `github.com/bajor/unpolar-inference` (`O14`
   runs inside `github.com/bajor/unpolar`), on a branch of its own, with the
   `bench/` harness of card
   [078](../r1-delivery/tasks/078-decision-runtime-qualification.md) and the
   push measurement of card
   [078a](../r1-delivery/tasks/078a-measure-every-push.md). Before R1 reaches
   078a, a card may run as a feasibility measurement with the reference
   harnesses of
   [M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md) and
   [M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md) on
   `floor-ipad` / `floor-mac`, which qualify nothing
   ([section 33.1](../33-r1-experiments.md#331-rules-for-every-experiment)).
3. Write the prediction into the record before the run (34.4 rule 2), then
   measure M1 to M3 on `floor-mobile` (`iPad Air M3` or `iPhone Air`,
   [ADR-0065](../adr/0065-single-mobile-floor-device.md)), and M4 to M6 where
   the card asks.
4. The owner adopts or rejects the change in the record (34.4 rule 4). An
   adopted change merges with its record; a rejected one keeps its record and
   its branch is closed.
5. The week in each card is the owner's plan, published at
   <https://bajor.github.io/unpolar-performance/plan.html>. A card that takes
   longer moves the later weeks, not its acceptance.

## Order

```text
Legend: --> must have its record before. [O09] records gate G1 of 34.6,
        decided by ADR-0075; O12a-O12d unblock directly from ENG-05 +
        OPT-GUARD-R2-01 and feed consolidated O12 (O09 optional).

[078a] --> [O01 B0] --+--> [O02 profile] --+--> [O03 bounds] --> [O06 ARM]
                          |                    |                        |
                          |                    +--> [O05 threads]       v
                          |                    +--> [O08 GDN path]   [O07 int8]
                          +--> [O04 memory] ----------------------------^
                          +--> [O13 fresh vs warm]

[O07] (+ optional [O05]/[O08] pre-2027-03-01) --> [O09 G1] (optional for O12)
[ENG-05] + [OPT-GUARD-R2-01] --> [O12a ARM/BLAS]  \
                             --> [O12b GraphCache] \
                             --> [O12c Mac Prefix]  +--> [O12] --> [O14]
                             --> [O12d Warmup]     /
[ENG-05b] (R2 unpolar cutover) + [078c] -------------------------> [O14]
[O14] --> [O15 final run] --> [REL-R2-01]
Optional inputs to O12a-O12d/O12/O14 when run: [O09], [O10], [O11], [O13].
```

**[owner schedule guard, 2026-12-24 UTC, [ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Calendar cutoff `2027-03-01` (`O09`): if R2 `ENG-04` has not started by
`2027-03-01`, pause `llama.cpp`-only R1 experiments (`O05`, `O08`, `O10`,
`O11`, `O13`) and focus strictly on transferable `ggml`/hardware findings
(`O06`, `O07`) so R2 lands cleanly before the mid-2027 milestone. `O01`..`O11`
and `O13` are runnable independently via `next_ticket.py --release OPT` and
never deadlock R2 (`O12a`–`O12d` depend strictly on `ENG-05` and
`OPT-GUARD-R2-01` and feed consolidated `O12`, consuming `O09`/`O10`/`O11`/
`O13` as optional inputs when recorded). After `2027-03-01`, `O10`, `O11`, and
`O13` are eligible only as Rust-engine variants on top of `ENG-04b`/`ENG-05`
(never as new `llama.cpp`-only work).

## Cards

| Card | Question | Week |
|---|---|---|
| [O01](tasks/O01-baseline-and-cost-model.md) | What does one item cost on `floor-mobile`, and how does it split into state and question? | T05, 2027-01-04 |
| [O02](tasks/O02-time-profile.md) | Where does the time of one item go? | T06, 2027-01-11 |
| [O03](tasks/O03-bound-analysis.md) | Is each part bound by compute, by memory traffic or by overhead? | T07, 2027-01-18 |
| [O04](tasks/O04-memory-by-step.md) | Where do the `107.89 MiB` (iPad handler) / `113.64 MiB` (iPhone app) go? | T08, 2027-01-25 |
| [O05](tasks/O05-threads-and-pool.md) | How many threads, and does a persistent pool help? | T09, 2027-02-01 |
| [O06](tasks/O06-arm-target.md) | Which ARM instructions can the build use on every admitted device? | T10, 2027-02-08 |
| [O07](tasks/O07-int8-matmul.md) | Is an int8 product faster and lighter than dequantize-and-SGEMM? | T11, 2027-02-15 |
| [O08](tasks/O08-gated-deltanet-path.md) | Which Gated DeltaNet prefill path is faster on the CPU? | T12, 2027-02-22 |
| [O09](tasks/O09-gate-g1.md) | Gate G1, decided: how much item time lies above the kernels? | T13, 2027-03-01 |
| [O10](tasks/O10-spend-the-margin.md) | What should the freed memory buy: a larger micro-batch or a longer state? | T14, 2027-03-08 (Rust-engine post-`ENG-04b`/`ENG-05` if cutoff fires) |
| [O11](tasks/O11-state-precision.md) | Can a smaller state or cache stay inside the drift budget? | T15, 2027-03-15 (Rust-engine post-`ENG-04b`/`ENG-05` if cutoff fires) |
| [O12a](tasks/O12a-arm-isa-and-blas-scratch-elimination.md) | ARM ISA (`O06`), `25.6 MiB` `ggml-blas` scratch elimination (`O07`), and conditional `n_ubatch = 128` (`O10`) on the Rust engine | after ENG-05, before O12 closure |
| [O12b](tasks/O12b-bucketed-graph-cache-provider.md) | Data-driven `BucketedGraphCacheProvider` on `GraphProvider` (adopted only if `graph_bind_us >= 3%` or `>= 10 ms`) | after ENG-05, before O12 closure |
| [O12c](tasks/O12c-macos-system-prefix-3slot.md) | 37-token `SystemPrefix3Slot` reuse on `macos-decision` only (hard-rejected on `ios-decision`) | after ENG-05, before O12 closure |
| [O12d](tasks/O12d-rust-cold-start-warmup-and-prefetch.md) | Rust cold-start warmup & bounded prefetch (`unpolar_engine_warmup` / `madvise`, `O13` carryover) | after ENG-05, before O12 closure |
| [O12](tasks/O12-branch-work.md) | Consolidated R2 Rust-engine optimization integration (`O12a`–`O12d`) and `DecisionKit` handoff | after ENG-05 and O12a–O12d, before the mid-2027 milestone |
| [O13](tasks/O13-fresh-and-warm.md) | Can the first item after a handler starts cost what a warm one costs? | T19, 2027-04-12 (Rust-engine post-`ENG-04`/`ENG-05`) |
| [O14](tasks/O14-user-view.md) | What does the user see: arrival rate, latency budget, energy, the Mac? | after O12 + ENG-05b, before the mid-2027 milestone |
| [O15](tasks/O15-final-run.md) | The final 3-device `PERF-13` run against `B0-R1-065a`, and the evidence for the mid-2027 milestone | after O14, before REL-R2-01 and the mid-2027 milestone |

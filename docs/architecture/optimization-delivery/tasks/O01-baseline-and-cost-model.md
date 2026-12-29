---
id: "O01"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["078a"]
status: Planned
week: "T05, 2027-01-04"
---
# O01. Record `B0-078` and fit the cost model on `floor-mobile`

**Question.** What does one item cost on `floor-mobile` (`iPad Air M3` or
optional `iPhone Air`, ADR-0065) with the stock R1 engine, and how does that
cost split into the state prefill and the question?

**Baseline nomenclature (`B0-078` vs. `B0-R1-065a`):** this card records
**`B0-078`**, the engine-level R1 baseline from card `078` that starts the
R1 optimization trajectory (`O01`..`O11`). It is distinct from
**`B0-R1-065a`** (card
[065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md)),
the frozen 3-device (`floor-mac`, `floor-ipad`, `floor-iphone`) shipped-R1
reference baseline captured after `065` that anchors R2 `PERF-13` and `O15`.

## Read first

- [Section 34.3](../../34-inference-optimization.md#343-the-baseline-b0-and-todays-numbers): B0 and today's feasibility numbers (`M-2026-11-24`, `M-2026-11-27`, and `M-2026-12-09` on `floor-ipad`/`floor-mac`)
- [Section 30.5](../../30-inference-placement.md#305-filters-at-inference) item 10: `item_ms = state_prefill(S) + N × c`
- Card [078](../../r1-delivery/tasks/078-decision-runtime-qualification.md): the qualifying run that produces `B0-078`
- Card [065a](../../r1-delivery/tasks/065a-r1-full-device-performance-baseline-before-r2.md): the later frozen 3-device shipped-R1 baseline (`B0-R1-065a`) for R2 `PERF-13` and `O15`

## Predict

From [M-2026-12-09](../../measurements/2026-12-09-review-measurements/index.md)
(`floor-ipad` / `floor-mac` baselines) and optional
[M-2026-11-27](../../measurements/2026-11-27-floor-iphone/index.md):
on required `floor-ipad`, state prefill of 256 tokens about `967 ms` and `c`
about `192.5 ms`/question (and on optional `floor-iphone`, `c` about 225 to
270 ms, state prefill of 256 tokens about 1,070 to 1,115 ms, `n_ubatch` 128
about 5% faster with one question). Write your own
numbers, and the result that would refute a linear `state_prefill(S)`.

## Deliver

1. From card 078's record, take **`B0-078`**: M1, M2 and M3's reference
   readouts for the stock R1 engine on the required floor devices
   (`floor-mobile` — iPad or iPhone,
   [ADR-0065](../../adr/0065-single-mobile-floor-device.md) — plus
   `floor-mac`).
2. On the required mobile floor device (`floor-mobile`), measure M1 under the
   aligned statistical protocol (`warmup >= 3`, `measured >= 20`,
   [section 29.8](../../29-device-performance.md#298-validation-protocol-and-pass-or-fail)
   and [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   with one question at states of 64, 128, 256 and 512 tokens and at the state
   window, and with 0, 1 and 3 questions at 256 tokens, at `n_ubatch` 64 and
   128, three fresh processes each (`median` latency across processes, `max`
   memory), then `warmup >= 3` + `measured >= 20` warm repetitions of the
   256-token shape.
3. Fit `state_prefill(S)` and `c` per `n_ubatch`, and report where the curve
   departs from a line.
4. Set each metric's noise threshold from the warm repetitions (HIST-01).

## Acceptance

A dated record in the inference repository with `B0-078`, the fitted cost
model, the noise thresholds and the prediction beside the result; the progress
page of `unpolar-performance` lists `B0-078` as the start of the R1 trajectory
(distinct from `B0-R1-065a` for R2 `PERF-13`/`O15`).

---
id: "O10"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["O04", "O07"]
status: Planned
week: "T14, 2027-03-08"
---
# O10. Decide what the freed memory buys

**Question.** With the margin under `124 MiB` (`115 MiB` real-load gate,
[ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md))
that O04 and O07 leave, is it worth more as a larger micro-batch (time) or as a
larger `n_ctx` and state window (longer posts read)?

**Schedule cutoff ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):**
if R2 `ENG-04` has not started by `2027-03-01`, pause any `llama.cpp`-only run
of `O10`. Because `T14` (`2027-03-08`) falls after the cutoff, `O10` is
eligible to run as a Rust-engine experiment after `ENG-04b`/`ENG-05` (sizing
`n_ubatch` and `n_ctx` in the Rust `ExecutionPlan`) and remains a soft optional
input to `O14`.

## Read first

- [Section 34.3](../../34-inference-optimization.md#343-the-baseline-b0-and-todays-numbers): `n_ubatch` 128 buys 5.4% with one question for `8.20 MiB` (historical `8.6 MB`, [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md))
- [M-2026-11-24](../../measurements/2026-11-24-decision-runtime-spike/index.md): `132.47 MiB` (historical `138.9 MB`) at `n_ctx` 2,048 with `n_ubatch` 128
- [Experiment 33.7](../../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits): the state window each `n_ctx` allows

## Predict

M1 and M2 at `n_ubatch` 64 and 128 and at `n_ctx` 1,024 and 1,536 on the
adopted build, and how many more tokens of a Polish post each `n_ctx` reads.

## Deliver

1. The four shapes on `floor-mobile`, three fresh processes each, with
   M1, M2, and M3, keeping at least the margin the
   owner sets for admitted devices below the floor (29.3).
2. A recommendation for the envelope, as a separate reviewed change to
   `contract/profiles.yaml`, with the 33.7 window it allows.

## Acceptance

A record and the owner's choice; a
value written to the contract cites it (BUDGET-03).

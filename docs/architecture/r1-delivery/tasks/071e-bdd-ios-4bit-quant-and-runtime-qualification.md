---
id: "071e-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "071e"
status: Merged
merged_into: "071e"
---
# 071e-bdd. Behavioral spec for 071e: 4-bit `pico-t` quality gates and iOS runtime qualification

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `071e`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-071e`; B1–B3 also carry `@REQ-EFFICIENCY`,
`@REQ-MODEL-CHOICE`, `@REQ-ONE-TRAINING`, and `@REQ-BASAL-MODELS`.

- **B1.** Given a valid `ios-decision` release manifest declaring `Q4_K_M`
  quantization with a valid `pico-t` derivation record (`derived_from` BF16
  `f5984597`), file size `<= 572 MiB`, and matching tokenizer/calibration
  digests, when `ModelAdmission` and `decisions check` validate it, then
  admission succeeds; given an unapproved quantization string or a file
  exceeding `572 MiB`, admission fails closed.
- **B2.** Given a `decisions benchmark-quant` report where `Q4_K_M` passes
  `flip_rate_0_7 <= 0.02` and `delta_ece <= 0.02` alongside passing `078`/`078p`
  device metrics (`peak < 115 MiB` on admitted >= 8 GB mobile floor, `p95 <= 5,000 ms`, 0 Jetsam
  kills), then the selector picks `Q4_K_M`; given `Q4_K_M` breaching any gate
  while `Q5_K_M` passes, it selects `Q5_K_M`; given both breaching, it falls
  back to `Q8_0`.
- **B3.** On physical `floor-mobile` (`@device`), `BasalRuntime` loads
  `pico-t-Q4_K_M` via read-only `mmap` with zero Metal symbols (`PERF-08`),
  passes `MODEL-05` parity (`<= 0.01`) against host CPU reference, and logs
  `phys_footprint` (MiB), `ru_majflt`, prefill `p50`/`p95`, and 3-question
  latency.

## Architecture checks

- **A1.** Zero Metal symbols link into the iOS slice (`PERF-08`), `DecisionContract`
  remains pure (`PURE-01`), and `contract/profiles.yaml` raises `contract/VERSION`
  if any contract field changes (`MODEL-08`).

## Seeded deviations

- Seed a `Q4_K_M` report with `flip_rate_0_7 = 0.025` or `peak_mib = 118.0` on
  the admitted >= 8 GB mobile floor real-load gate: **B2** rejects `Q4_K_M` and falls back.
- Tamper quantization label in manifest to an unregistered type: **B1** fails.

## Acceptance

All `B1`–`B3`, `A1`, and seeded deviations pass under `make check`, and physical
`floor-mobile` + admitted >= 8 GB mobile floor qualification records are committed with owner
sign-off.

---
id: "078p-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "078p"
status: Merged
merged_into: "078p"
---
# 078p-bdd. Behavioral spec for 078p: iOS real-load Jetsam & `mmap` thrashing qualification

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `078p`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-078p` and `@REQ-EFFICIENCY`; B2 also
carries `@REQ-RUNTIME-PROMPTS`.

- **B1.** Given a harness telemetry record from `bench/`, when the report
  serializer runs, then it records `phys_footprint_peak_mib`,
  `cap_headroom_mib`, `jetsam_headroom_mib`, `ru_majflt_delta`,
  `task_pageins_delta`, `prefill_p50_ms`, `prefill_p95_ms`,
  `per_question_p50_ms`, and `per_question_p95_ms` (after
  `llama_memory_seq_cp`) in both JSON and Markdown.
- **B2.** Given a qualification run with `peak_mib = 115.0` or `jetsam_kills = 1`
  or fewer than `20` sequential posts or fewer than `12` Safari tabs declared,
  when the R1 iOS real-load gate validator runs, then it fails naming the
  violated gate criterion.
- **B3.** Given the tightest owned/admitted mobile floor (`>= 8 GB` `floor-ipad`
  `iPad Air M3` or admitted `8 GB` iPhone per
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
  under 12–15 active Safari tabs running 20 sequential posts x 3–5 filters
  through `SafariWebExtensionHandler` (`@device`), when the qualification script
  finishes, then `jetsam_kills == 0`, `phys_footprint_peak_mib < 115.0`, and
  crash-log inspection confirms zero unmatched terminations.

## Architecture checks

- **A1.** All memory assertions use binary MiB (`1 MiB = 1,048,576 B`) with
  explicit headroom formulas (`066m`, `ADR-0072`).
- **A2.** `InferencePort` and `DecisionEngine` contracts remain untouched and
  no `mlock` or weight repacking is enabled (`PERF-08`).

## Seeded deviations

- Allow `phys_footprint_peak_mib = 115.2` to pass the real-load gate: **B2** fails.
- Omit `ru_majflt_delta` from the telemetry record: **B1** fails.

## Acceptance

All `B1`–`B3`, `A1`–`A2`, and seeded deviations pass (`B1`/`B2`/`A1`/`A2` in
host `make check`; `B3` on the tightest admitted `>= 8 GB` mobile floor).

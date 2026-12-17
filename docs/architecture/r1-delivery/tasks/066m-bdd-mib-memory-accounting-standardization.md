---
id: "066m-bdd"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: []
verifies: "066m"
status: Merged
merged_into: "066m"
---
# 066m-bdd. Behavioral spec for 066m: MiB memory accounting standardization

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `066m`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-066m` and `@REQ-EFFICIENCY`.

- **B1.** Given `113,130,906` peak bytes (`107.89 MiB`), `cap_mib = 124.0`, and
  `kernel_limit_mib = 180.0`, when `MemoryBudgetReport` computes headroom, then
  `peak_mib` equals `107.89` (within `0.01`), `cap_headroom_mib` equals
  `16.11` (`cap_mib - peak_mib`), and `jetsam_headroom_mib` equals `72.11`
  (`kernel_limit_mib - peak_mib`).
- **B2.** Given an `ios-decision` artifact of `572 MiB + 1 byte` or a
  `macos-decision` artifact of `858 MiB + 1 byte`, when `ModelAdmission`
  validates the manifest, then it refuses with the typed over-cap reason.
- **B3.** Given a peak `phys_footprint` exceeding `124 MiB` (iOS) or `730 MiB`
  (macOS XPC service), when `MemoryBudgetReport` evaluates budget compliance,
  then `cap_headroom_mib < 0` and compliance fails.

## Architecture checks

- **A1.** `DecisionContract`'s MiB types pass `PURE-01` (zero `Foundation`,
  clock, IO, or `llama` imports).
- **A2.** `contract/profiles.yaml` and `bench/` report schemas emit `*_mib`
  fields exclusively with zero mixed `MB`/`MiB` headroom arithmetic.

## Seeded deviations

- Divide bytes by `1_000_000` instead of `1_048_576`: **B1** fails.
- Report `jetsam_headroom_mib` (`72.11`) as `cap_headroom_mib`: **B1** fails.

## Acceptance

All `B1`–`B3`, `A1`–`A2`, and seeded deviations pass under `make check`.

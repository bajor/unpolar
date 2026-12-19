---
id: "066m"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["066"]
status: Done
completed_at: 2026-12-18
completed_commit: "837ad3ed73e1bfc2b3c20473ff9a65f716bab7ba"
completed_ref: "https://entire.com/gh/bajor/-/trails/111/changes/unpolar-inference/18"
---
# 066m. Standardize MiB (`phys_footprint`) memory accounting and headroom formulas in DecisionKit

**[design choice]** Eliminate binary MiB vs. decimal MB discrepancies by
standardizing every memory metric, cap, ledger check, and benchmark output in
`DecisionKit` on binary **MiB** (`1 MiB = 1,048,576 bytes`) with explicit
headroom formulas ([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [Budgets and hard caps](../../29-device-performance.md#293-budgets-and-hard-caps)
- [Decision profiles example](../../specs/decision-profiles.example.yaml)
- [Memory ledger example](../../specs/memory-ledger.example.yaml)

## Deliver

1. In `DecisionContract` (pure core, `PURE-01`), add typed binary-MiB memory
   accounting value types (`MiB`, `MemoryBudgetReport`) converting exact kernel
   `phys_footprint` / `ledger_phys_footprint_peak` byte counts via
   `Double(bytes) / 1_048_576.0` and computing explicit headroom fields:
   - `cap_headroom_mib = cap_mib - peak_mib`
   - `jetsam_headroom_mib = kernel_limit_mib - peak_mib`
2. Standardize `contract/profiles.yaml` keys, `ModelAdmission` cap validation,
   `decisions check`, and `bench/` JSON/Markdown reporting strictly on MiB:
   - `ios-decision`: `peak_handler_footprint_mib: 124` (`130,023,424` B),
     `kernel_limit_mib: 180.0`, `real_load_qualification_peak_max_mib: 115`,
     `model_artifact_mib: 572` (`599,785,472` B).
   - `macos-decision`: `peak_service_footprint_mib: 730` (`765,460,480` B,
     enforced on the persistent XPC service), `kernel_limit_mib: 1000.0`,
     `model_artifact_mib: 858` (`899,678,208` B).
   - Reject any ambiguous decimal `*_mb` memory metric or mixed-unit headroom
     calculation in contract loaders and unit test assertions.
3. Verify the historical `33.4` audit numbers as a deterministic fixture case:
   `peak_mib = 107.89` (`113,130,906` B) against `cap_mib = 124.0` yields
   `cap_headroom_mib = 16.11 MiB` (and `14.11 MiB` with `2.0 MiB` result cache)
   and against `kernel_limit_mib = 180.0` yields
   `jetsam_headroom_mib = 72.11 MiB` (never conflating `72.11 MiB` with the
   product cap).

## Verification and evidence

Run `make check` (`swift test -Xswiftc -warnings-as-errors`, `PURE-01`,
`LINT-01`, `FMT-01`) in `github.com/bajor/unpolar-inference` covering inline
spec [066m-bdd](066m-bdd-mib-memory-accounting-standardization.md) (`@task-066m`,
`@REQ-EFFICIENCY`).

## Stop conditions

Never silently raise the iOS physical byte cap (`124 MiB` = `130,023,424` B) or
import `Foundation`/clocks into `DecisionContract` (`PURE-01`).

## Acceptance

Every memory cap, ledger sum, benchmark record, and test assertion in
`DecisionKit` reports binary MiB with explicit `cap_headroom_mib` and
`jetsam_headroom_mib` formulas and passes `make check`.

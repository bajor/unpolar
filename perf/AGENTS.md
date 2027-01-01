# AGENTS.md: perf

- **Module / owned path:** `perf` (`perf/`, kind `perf`).
- **Purpose:** On-device performance and energy benchmarks, synthetic fixture pages, protected budgets (`perf/budgets.yaml`), memory ledger (`perf/memory-ledger.yaml`), and bundled-model lock (`perf/bundled-models.lock.json`).
- **Layers & dependencies:** May import feature `Composition` and `shared/*` only (`DEP-01`). Never imported by any other module.
- **Architecture:** [section 20.3](../docs/architecture/20-enforcement.md#203-gate-catalog), [section 29](../docs/architecture/29-device-performance.md#29-performance-engineering-budgets-caps-gates-and-devices), [section 29.8](../docs/architecture/29-device-performance.md#298-validation-protocol-and-pass-or-fail).
- **Local red lines:**
  - Apply R1 scope only: inference and bundled-model budgets before R1; no collection/redaction/training/export benchmarks (`ADR-0055`, `ADR-0058`).
  - Run device benchmarks on physical floor hardware (`floor-mobile`: `iPhone Air` first, `iPad Air M3` fallback per `ADR-0099`, plus `floor-mac`); simulator numbers never prove latency, memory, energy, or thermal behavior.
  - `perf/budgets.yaml`, `perf/memory-ledger.yaml`, and `perf/bundled-models.lock.json` are protected; replace estimates only with cited measurement IDs (`BUDGET-03`).
  - Keep `PERF-06` work-count tests deterministic (fixed synthetic fixtures, fake native bridge, zero timing assertions, zero real user content).
  - Never raise a cap/budget or shrink samples/corpus/session length to pass; report regressions.
  - Follow section 29.8 validation: fresh handler per case, kernel `ledger_phys_footprint_peak`, 3 consecutive completions, finite outputs, matched `memorystatus` record on termination, and unplugged battery runs for energy.

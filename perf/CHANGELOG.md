# Changelog: perf

Format: [Component changelogs and versions](../docs/architecture/11-versioning-architecture.md#component-changelogs-and-versions).

## Unreleased

### Added
- [perf-20261230-02] (advanced-settings-and-tuning-stats) Expand `perf/budgets.yaml` `decision_wait` to all 7 `ADR-0097` settings (`timeout_ms` 1–60 s, `late_decision_action`, `window_items` 0–20, `lookahead_items` 0–10, `max_visible_items` 1–16, `classification_cap_per_minute` 10–120 step 5, `cache_entries` 0–10,000 `ui_step: 100`) plus `stats_flush` coalescing cadence (`30 s` / `50` events, task 040a).
- [perf-20261230-01] (bundled-default-models) Lock digest-pinned R1 platform default models and finalized `078` bundle manifests (`macos-decision` stock `basal-omni-pico-Q8_0` <= 858 MiB and `ios-decision` `pico-t-Q8_0` <= 572 MiB) in `perf/bundled-models.lock.json`, add `tools/repo fetch-artifact` (`make fetch-models`) with `SHA-256` / `LIC-01` verification and content-addressed caching, and add `make model-size-built` (`MODEL-02`, task 071a).
- [perf-20261229-01] (bundle-x-and-instagram) Add per-site `PERF-04` `extension_bundle_bytes` caps for bundled `content-x.js` and `content-instagram.js` (`65,536 B` each) in `perf/budgets.yaml` while preserving untouched `background.js`, `popup.js`, and `content.js` caps (task 045a).
- [perf-20261227-01] (prepublication-perf-comparison) Add `tools/device-lock`, `perf/workloads.yaml`, `InertExtensionBridgeBenchmarks` (inert extension load, synthetic bridge roundtrip, and repeated lifecycle transitions exploration), simulator/exploratory/blocked PERF-09 validators, `.githooks/pre-push` `check-pre-push-perf`, GitHub-hosted `ubuntu-latest` `check-r1-performance` CI evidence verification (retiring self-hosted device-lab runners per ADR-0092), and `.agents/skills/device-perf/SKILL.md` (`026a`, `PERF-09`).
- [perf-20261220-01] (typescript-workspace) Reconcile `perf/budgets.yaml` with synced `docs/architecture/specs/budgets.example.yaml` (`026c` locked `capture_profile`, `filter_limits`, `decision_wait`, and `governor`) and add `PERF-04` `extension_bundle_bytes` caps (task 019).
- [perf-20261217-01] (r1-perf-budgets-ledger-gate) Add initial R1 `perf/budgets.yaml` (binary MiB caps, locked distribution settings, and P09 launch/idle bootstrap tolerances), initial `perf/memory-ledger.yaml` with `handler-baseline` entries, native launch/idle smoke benchmarks, and `make check-r1-performance` (`PERF-09`).
- [perf-20261217-02] (r1-device-perf-history) Add warm-launch benchmark coverage, `performance/` append-only device history and sanitized profile storage, two-mode `make check-r1-performance` (live CI and `--check-committed-history`), `tools/repo perf-run` / `perf-sanitize-profile`, and the root `perf-check` verification skill (`P09`, `PERF-09`).

# AGENTS.md: performance

- **Module / owned path:** `performance` (`performance/`, kind `docs`, `device_perf: false`, exempt from `CHG-01`).
- **Purpose:** Append-only physical device measurement records (`performance/measurements/`) and sanitized call-path profiles (`performance/profiles/`).
- **Layers & dependencies:** Evidence documentation only (`languages: []`, `depends_on: []`); zero code imports and never imported by code modules.
- **Architecture:** [section 29.8](../docs/architecture/29-device-performance.md#298-validation-protocol-and-pass-or-fail), [section 5.4](../docs/architecture/05-monorepo.md#54-module-registry).
- **Local red lines:**
  - Never delete or rewrite committed `performance/measurements/` or `performance/profiles/` files (`PERF-09`).
  - Keep every measurement record and profile free of device UDIDs, serial numbers, hostnames, emails, Team IDs, and local filesystem paths (`PERF-09`).
  - Record `cause` for every metric value past threshold in either direction, slower or faster (`PERF-09`).

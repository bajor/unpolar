---
id: "072m-bdd"
trail: I
repository: github.com/bajor/unpolar
depends_on: []
verifies: "072m"
status: Merged
merged_into: "072m"
---
# 072m-bdd. Behavioral spec for 072m: Persistent macOS XPC inference service

**[inline behavioral spec]** Implement the `B*`/`A*` behavioral tests directly
inside card `072m`'s PR under the [inline test protocol](../bdd-follow-ups.md).

## Behavior checks

Every behavioral check carries `@task-072m`; B1 and B3 also carry
`@REQ-LOCAL-INFERENCE` and `@REQ-EFFICIENCY`.

- **B1.** Given a running macOS `SafariWebExtensionHandler` connected to
  `app.unpolar.macos.inference-xpc`, when the `.appex` handler process is
  recycled between two sequential requests (`@device` on `floor-mac`), then the
  XPC service PID stays alive, Metal pipeline and model weights remain resident
  (zero cold reload), and the second request completes at warm latency.
- **B2.** Given a simulated `NSXPCConnection` interruption or invalidation
  mid-request, when `SafariWebExtensionHandler` handles the failure, then the
  item fails open (`Unavailable`, nothing dimmed), Safari is not blocked, and
  a subsequent request reconnects cleanly.
- **B3.** Given a fake memory reading on the XPC service exceeding `730 MiB`
  (or `.critical` `DispatchSource` pressure), when the service memory guard
  runs, then the XPC service unloads `BasalRuntime` and returns
  `ModelUnavailable(memory)` fail-open.

## Architecture checks

- **A1.** `InferencePort` and `DecisionEngine` public signatures are unchanged
  compared to `072` / `072a`, and `DEP-01` confirms zero `llama.cpp` or
  `DecisionKit` imports outside `model-management` and the macOS XPC service
  entry point.
- **A2.** Built macOS entitlements for both `.appex` and
  `app.unpolar.macos.inference-xpc` set `com.apple.security.app-sandbox = true`
  and contain zero `com.apple.security.network.client` (`SEC-01`).

## Seeded deviations

- Import `BasalRuntime` or `llama.cpp` directly into `content-filtering`: **A1** fails.
- Dim a post on `NSXPCConnection` invalidation: **B2** fails.
- Raise the macOS XPC memory guard cap above `730 MiB`: **B3** fails.

## Acceptance

All `B1`–`B3`, `A1`–`A2`, and seeded deviations pass (`B2`/`B3`/`A1`/`A2` in
host `make check`; `B1` on physical `floor-mac`).

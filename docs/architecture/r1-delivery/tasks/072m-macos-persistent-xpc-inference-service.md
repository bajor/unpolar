---
id: "072m"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["072a"]
status: Planned
---
# 072m. Host macOS `macos-decision` runtime in a persistent XPC service

**[design choice]** Refactor macOS Safari extension integration so
`SafariWebExtensionHandler` communicates over `NSXPCConnection` with a
persistent sandboxed XPC service hosting `BasalRuntime` (`llama.cpp` + Metal),
eliminating Metal shader and KV-cache cold starts when Safari recycles the
`.appex` handler while keeping `DecisionKit` (`InferencePort` and
`DecisionEngine`) unchanged at the contract level
([ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)
- [Component architecture](../../04-component-architecture.md)
- [Module catalog contracts](../../07-module-catalog-contracts.md)
- [macOS profile `macos-decision`](../../30-inference-placement.md#304-macos-profile-macos-decision)
- [Task 018](018-apple-target-skeletons.md) and [Task 072a](072a-pin-engine-and-serve-port.md)

## Deliver

1. Implement the sandboxed macOS XPC service target
   (`app.unpolar.macos.inference-xpc`, scaffolded in `018` under
   `platform/apple/macos/`) hosting `BasalRuntime` (`llama.cpp` + Metal,
   `n_gpu_layers = -1`, mapping `basal-omni-pico-Q8_0` read-only from
   `UnpolarBundledModel.framework`, zero `com.apple.security.network.client`
   entitlement per `SEC-01`, sharing the macOS App Group entitlement for
   read-only `PreparationStamp` verification and Mach service lookup).
2. Implement the macOS `InferencePort` XPC adapter inside `model-management`
   (`platform/apple/macos` composition wires it to `SafariWebExtensionHandler`):
   - **Contract invariance:** `DecisionKit`'s `DecisionEngine` and
     `content-filtering`'s `InferencePort` remain 100% unchanged; XPC wire
     messages carry only `shared/contracts` DTOs (`ModelTuple`, bounded state
     text, `PromptQuestion`, `FilterObservation`, session/activation tokens,
     status) — **zero `llama.cpp` types** ever cross the XPC interface or leak
     into `content-filtering` / `filter-settings` (`DEP-01`).
   - **Authority unchanged:** `SafariWebExtensionHandler` retains sole runtime
     authority over durable App Group revisions (`AgreementState`, filtering
     on/off, site on/off, `EffectiveStateRevision`) before and after XPC calls.
   - **Recycling resilience:** When macOS recycles `SafariWebExtensionHandler`
     (new `.appex` PID), the next request reconnects to the live XPC service
     with the Metal pipeline, mapped weights, and warm prefix session already
     resident (zero `4.67 s` shader recompile or model reload).
   - **Fail-open recovery:** `NSXPCConnection` interruption or invalidation
     cancels in-flight requests cleanly, returns `Unavailable` (never dims,
     never blocks Safari), and reconnects on the next activation/request.
3. Enforce the **`730 MiB`** (`765,460,480` B) `phys_footprint` memory budget,
   wired-page monitoring (`host_statistics64`), load guard,
   `DispatchSource.makeMemoryPressureSource` (`.warning`/`.critical`), and
   atomic crash/in-flight marker directly on the **XPC service process**
   (`perf/memory-ledger.yaml` `macos-decision`, `PERF-01`, `PERF-03`).

## Verification and evidence

- Host unit/behavioral tests (`make check`): inline spec
  [072m-bdd](072m-bdd-macos-persistent-xpc-inference-service.md) verifying
  `InferencePort` contract invariance, `DEP-01` isolation, `730 MiB` budget
  enforcement on the XPC service, and fail-open behavior on XPC
  interruption/invalidation.
- Physical `floor-mac` verification (`@device`): recycle
  `SafariWebExtensionHandler` PID between sequential Safari requests and verify
  XPC service PID persists, Metal shader/model cold start does not repeat, and
  peak XPC service `phys_footprint <= 730 MiB`.

## Stop conditions

Never modify `DecisionEngine` or `InferencePort` signatures, never leak
`llama.cpp` headers/types across the XPC protocol or out of `model-management`
(`DEP-01`), never add network entitlements (`SEC-01`), and never raise the
`730 MiB` cap.

## Acceptance

macOS `SafariWebExtensionHandler` delegates inference over `NSXPCConnection` to
the persistent `app.unpolar.macos.inference-xpc` service hosting `BasalRuntime`
+ Metal behind unchanged `InferencePort` / `DecisionEngine`, survives `.appex`
recycling without cold starts, fails open on XPC interruption, and enforces the
`730 MiB` memory budget on the XPC service.

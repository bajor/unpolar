---
type: Issue
id: "ENG-05b"
trail: ENG
repository: github.com/bajor/unpolar
depends_on: ["ENG-05", "ENG-06"]
owner_gate: true
status: Deferred
release: R2
---
# ENG-05b. Product cutover in `unpolar`: MAJOR `DecisionKit` bump, `BasalRuntime` removal, macOS XPC & `.uvocab` v1 provisioning

**[user requirement, 2026-12-24 UTC, [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**
Completes the R2 Rust engine cutover in `github.com/bajor/unpolar` after
[ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md) removes
`BasalRuntime`/`LlamaRuntime` and publishes a MAJOR `DecisionKit` release
(`MODEL-08`, `REL-02`). Without this card, `unpolar`'s `pin-bump.yml` refuses
the MAJOR pin bump (`PIN-01`), `model-management` fails to compile on removed
`import BasalRuntime`, and `.appex` lacks pre-compiled `.uvocab` v1 files.

## Read first

- [ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md) and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md) and
  [ENG-06](ENG-06-r2-release-holds-no-llama-cpp.md)
- [071a Bundled defaults](../../r1-delivery/tasks/071a-fetch-and-bundle-default-models.md),
  [072m macOS XPC service](../../r1-delivery/tasks/072m-macos-persistent-xpc-inference-service.md), and
  [078p Real-load Safari tab pressure](../../r1-delivery/tasks/078p-ios-real-load-jetsam-mmap-qualification.md)
- `REL-01`, `PIN-01`, `DEP-01`, `PERF-01`, and `PERF-09` in [section 20.3](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **MAJOR `DecisionKit` pin bump (`POL-01`):** update `Package.swift` and
   `Package.resolved` in `github.com/bajor/unpolar` to the `ENG-05` MAJOR
   `DecisionKit` release tag (`PIN-01`).
2. **Remove `BasalRuntime` references and update `DEP-01`:** replace all
   `import BasalRuntime` in `features/model-management/{Adapters,Composition}`
   with the R2 `DecisionKit` Rust runtime facade (`UnpolarEngine` /
   `RustDecisionExecutor`), keeping `InferencePort` and `DecisionEngine`
   contracts unchanged (`DEP-01`, `PURE-01`), and update `tools/repo check-graph`
   / `modules.yaml` (`target_release: R2`, omitting R3 `REQ-USER-MODELS` and
   `REQ-IMPORTED-SITES` per `REL-01`).
3. **Provision `.uvocab` v1 for bundled defaults (`TOK-02`):** update
   `UnpolarBundledModel.framework` (`071a`) / `ModelPreparation` +
   `PreparationStamp` so `pico-t` (iOS/iPadOS) and `basal-omni-pico` (macOS)
   ship pre-compiled read-only `.uvocab` v1 files mapped via `mmap` in
   `SafariWebExtensionHandler` and the macOS XPC service (`.appex` never
   compiles `.uvocab` at runtime).
4. **Cut over macOS XPC service (`072m`) & verify zero `llama.cpp` (`ENG-06`):**
   link the macOS persistent XPC service against the new `DecisionKit` Rust
   engine (`Metal` embedded via `GGML_METAL_EMBED_LIBRARY=ON`), confirm
   `otool -L` / `nm` finds zero `LlamaRuntime`/`libllama`/`_llama_model_` in
   built `.app`, `.appex`, and XPC binaries, and pass live `REL-01` (`ENG-06`).
5. **Re-qualify product app & extension on physical floor devices:** run
   `PERF-09` (blocking, `floor-mobile` + `floor-mac`), `SMK-01`, local
   `SMK-02` (`npx e2e`), and the `078p` real-load Safari tab-pressure check
   (`12–15` active tabs, `20` sequential posts × `3–5` filters, `< 115 MiB`
   peak, `0` Jetsam kills, bounded `ru_majflt`) on the tightest admitted
   `>= 8 GB` mobile floor (`iPad Air M3`).

## Verification and acceptance

- `make check`, `REL-01` (live R2 closure with zero `LlamaRuntime`/
  `LlamaReference`/`BasalRuntime`), `DEP-01`, `SMK-01`, local `SMK-02`,
  `PERF-09` (blocking on `floor-mobile` + `floor-mac`), and `078p` real-load
  Safari pressure all pass with zero errors.
- No source file, `Package.swift`, or built archive in `github.com/bajor/unpolar`
  references `BasalRuntime`, `LlamaRuntime`, or `LlamaReference`.
- Owner approves the R2 product cutover before `O14` and R2 release.

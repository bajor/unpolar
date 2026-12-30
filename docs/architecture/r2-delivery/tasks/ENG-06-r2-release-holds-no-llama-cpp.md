---
type: Issue
id: "ENG-06"
trail: ENG
repository: github.com/bajor/unpolar
depends_on: ["065a"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-06. An R2 release cannot hold llama.cpp (REL-01 fixture)

**[design choice, 2026-12-18 UTC]** ADR-0075 decision 4 says R2 is not
released before card ENG-05 removes llama.cpp. This card gives that rule its
gate where releases are checked, in `github.com/bajor/unpolar`, at the start
of R2 ([ADR-0075](../../adr/0075-r2-rust-engine.md)).

## Read first

- [ADR-0075](../../adr/0075-r2-rust-engine.md) and
  [ENG-05](ENG-05-replace-llama-cpp-with-the-rust-engine.md)
- [Declarative build config example](../../specs/engine-build-config.example.yaml)
- `REL-01`, `BUILD-01`, and `CFG-01` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Update `tools/repo/ownership.py` (`VALID_RELEASES = {R1..R7}`),
   `tools/repo/release_cut.py` (`RELEASE_ORDER = {R1..R7}`),
   `tools/repo/release_scope.py` (making CloudKit / iCloud / `<all_urls>`
   always-forbidden across **every** release, keeping `NLTagger` forbidden in
   both `R1` and `R2`, and preserving R1's exact `"optional_host_permissions":
   ["https://*/*"]` for imported site documents per
   [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md),
   aligned with [`r2-delivery-contract.yaml`](../../specs/r2-delivery-contract.yaml)),
   and `tools/repo/apple_verify.py` / `tools/repo/apple_audit_policy.py`
   (scanning both defined and undefined symbols via `nm -g` / `nm -j` with
   leading-`_` normalization in addition to `nm -u`, so statically linked
   `llama_*` symbols cannot bypass audit, and forbidding `Metal`/`MetalKit`/
   `MetalPerformanceShaders` framework linkage in iOS `.appex` binaries).
2. Add a `REL-01` fixture in `tools/repo check-release`: a release closure for
   R2 that holds `LlamaRuntime`, `LlamaReference`, or `BasalRuntime`, or any
   pinned `DecisionKit` artifact (`UnpolarEngine.xcframework` **or**
   `UnpolarReference.xcframework`) matching `BUILD-01`
   `forbidden_links: [LlamaRuntime, libllama]` or
   `forbidden_symbols: [llama_model_, llama_init_, llama_decode, llama_vocab_]`
   (normalized across Mach-O leading `_` per
   [`engine-build-config.example.yaml`](../../specs/engine-build-config.example.yaml),
   never matching bare `"llama"` so Rust `LlamaBpe` does not false-positive),
   fails. Also verify `CFG-01` (zero CloudKit/iCloud) and R2 scope guards
   remain clean across the release closure.
3. The R1 release closure, which holds llama.cpp `b12110` by design, still
   passes.
4. `make check` runs the seeded fixtures only; the check of the live R2
   release closure runs in the R2 release pipeline, so pull requests stay
   green while ENG-05 is open.

## Verification and acceptance

- A seeded R2 closure holding `LlamaRuntime`, `libllama`, or a seeded
  `llama_decode` symbol in either `UnpolarEngine.xcframework` or
  `UnpolarReference.xcframework` fails `check-release`; a seeded R2 closure
  with a clean `UnpolarEngine.xcframework` + `UnpolarReference.xcframework`
  (including a benign `LlamaBpe` symbol) and valid `CFG-01` passes; R1's
  closure passes.
- Until ENG-05 merges and DecisionKit is re-pinned, every R2 release
  candidate fails REL-01.

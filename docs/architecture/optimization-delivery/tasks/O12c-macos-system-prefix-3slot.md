---
id: "O12c"
trail: O
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-05", "OPT-GUARD-R2-01"]
status: Planned
week: "after ENG-05, before O12 closure and the mid-2027 milestone (ADR-0075)"
---
# O12c. 37-token static system prefix reuse (`SystemPrefix3Slot`) on `macos-decision` only

**[design choice, 2026-12-29 UTC]** Activates and qualifies
`PrefixReuseStrategy::SystemPrefix3Slot` for the immutable 37-token system
prefix (template + system message + `State:` header) strictly on
`macos-decision` (`allow_system_prefix_slot: true`, `505 MiB` headroom under
the `730 MiB` XPC cap) while keeping `ios-decision` and `macos-cpu-ref`
hard-rejected fail-closed (`PlanReject::SystemPrefixSlotNotAllowed`, preventing
the `+19.27 MiB` 3rd GDN slot from breaching iOS's `< 115 MiB` `078p` gate).

## Read first

- [Section 34.5 Lead 7](../../34-inference-optimization.md#345-leads)
- [ENG-04b](../../r2-delivery/tasks/ENG-04b-qwen35-hybrid-graph-and-sliced-lm-head.md)
  (`HybridStateSlots` and `PrefixReuseStrategy::SystemPrefix3Slot`)
- [Unpolar FFI ABI specification §3 & §5](../../specs/unpolar-ffi-abi.md)
  (`unpolar_session_prefill`, `unpolar_session_reset_or_cancel`, `gdn_slot_count = 3`)
- OSIE catalog anchors: `CTranslate2 T17`, `candle-vllm T18`, `llama.cpp T34`,
  `uzu T24`, `MLC LLM T60`

## Deliver

1. **Enable and verify `SystemPrefix3Slot` on `macos-decision` (`prefix_reuse_strategy = 1`):**
   - On `macos-decision` (Metal, `allow_system_prefix_slot: true`), populate
     `seq_sys` + KV `[0..S)` once per language (`S` derived dynamically from
     the rendered template, `~37` tokens), verify on every subsequent
     `unpolar_session_prefill` that `lang_id == sys_lang` **and** exact byte/ID
     equality `token_ids[0..S] == cached_sys_prefix_tokens`, copy
     `seq_sys -> seq0` (with Metal `ggml_backend_synchronize` /
     `ggml_backend_tensor_copy_async` ordering), and prefill only `[S..P)`.
   - On `unpolar_session_reset_or_cancel` (or `unpolar_session_destroy`), clear
     post slots `seq0` + `seq1` + KV `[S..n_ctx)` while preserving valid
     `seq_sys` + KV `[0..S)` across items; on `lang_id` switch
     (`LangSwitchReprefill`), prefix mismatch, or `unpolar_engine_warmup`,
     invalidate and rebuild `seq_sys` cleanly.
   - Verify `unpolar_admission::verify_profile_policy` rejects
     `prefix_reuse_strategy = 1` fail-closed (`PlanReject::SystemPrefixSlotNotAllowed`)
     on `ios-decision` and `macos-cpu-ref` (negative unit test + `Kani` proof).
2. **State-isolation, parity, and Metal memory measurement (`floor-mac`):**
   - Verify `EngineSessionIsolation.tla` (`FORM-01`) covers `seq_sys`
     invalidation on `Dirty`, cancel, warmup, and `EN <-> PL` language switch
     with zero cross-item leakage.
   - Run an isolated `opt/<trial-id>` trial via `cargo xtask opt-trial`
     (`OPT-GUARD-01` + `CLASS-01 --mode full-models --device floor-mac`
     including sequential order-invariance and EN↔PL switches + dev-only
     `--features dev-telemetry` `PhaseTimingsUs` comparing `prefill_compute_us`
     and `state_copy_us` vs `DualSlotCopy`), confirming `MODEL-05 <= 0.01`,
     `wired_memory_delta_mib` within budget, and `<= 730 MiB` XPC cap.
3. **Evidence & records:** commit pre-run prediction manifest, `PERF-13` +
   `CLASS-01` records, and adopted/rejected decision under `docs/measurements/`.

## Verification and acceptance

- `macos-decision` (`1`, `3`, and `9` questions, EN and PL) improves prefill /
  item latency beyond noise threshold with `MODEL-05 <= 0.01`, `0` `CLASS-01`
  outside-band flips (including EN↔PL switches and shuffled order invariance),
  `0 B` Rust hot-path alloc, green `FORM-01` / `FORM-02` / `TCB-01`, and
  unchanged `ios-decision` fail-closed rejection of `SystemPrefix3Slot`.
- Release XCFrameworks pass `BUILD-01` with zero `dev-telemetry` / `debug-tap`
  symbols.

## Stop conditions

Do not start before `ENG-05` and `OPT-GUARD-R2-01` are `Done`. Never enable
`allow_system_prefix_slot: true` on `ios-decision` in R2.

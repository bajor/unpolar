# `unpolar-ffi` C ABI, Lifecycle, Arena Sizing, and Packaging Specification

**[design choice, 2026-12-26 UTC; normative for R2 `ENG-02`, `ENG-02a`,
`ENG-04`, `ENG-04b`, `ENG-05`, `ENG-05b`, `FV-02`, `BUILD-01`, `MOD-01`,
`PERF-08`,
[ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
[ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**

`crates/unpolar-ffi` exposes a flat, versioned, backend-agnostic `extern "C"`
ABI (`unpolar_ffi.h`, verified by `cargo xtask check-ffi-header`). It contains
zero Apple/Safari/XPC/App-Group concepts and zero direct `ggml-sys` calls
(enforced by `MOD-01`).

## 1. ABI handshake, status codes, and crash-safety boundary

- **ABI version:** `#define UNPOLAR_FFI_ABI_VERSION 1u` returned by
  `uint32_t unpolar_abi_version(void)`. Callers verify
  `unpolar_abi_version() == UNPOLAR_FFI_ABI_VERSION` before creating any
  handle.
- **`struct_size` extensibility:** Every config, input-descriptor, and output
  struct (including `UnpolarByteSource`) begins with `uint32_t struct_size;`
  initialized by the caller to `sizeof(Struct)`. Rust rejects
  `struct_size < BASE_SIZE` with `UNPOLAR_STATUS_ABI_MISMATCH` and ignores
  trailing zero-initialized bytes when `struct_size > BASE_SIZE`.
- **Enum safety:** No raw `#[repr(C)] enum` crosses FFI. All enum parameters
  and return codes cross as `uint32_t` validated via `TryFrom<u32>`.
- **Error buffer:** Every fallible function accepts caller-owned
  `(char* err_buf, size_t err_buf_len)`. When `err_buf != NULL && err_buf_len > 0`,
  Rust formats diagnostics directly into the caller buffer via stack-only
  `core::fmt::Write` (zero heap allocation, zero `format!`/`CString`), writing
  a NUL-terminated UTF-8 string on failure. Shared static error buffers are
  forbidden.
- **Compile-time layout & crash-safety boundary:** Rust
  `const { assert!(size_of / align_of / offset_of) }` + C `_Static_assert` +
  `cargo xtask check-ffi-header` diff gate (`BUILD-01`).
  - **Rust OOM safety under stable `MSRV 1.82.0` + `[profile.release] panic = "abort"`:**
    because `catch_unwind` cannot intercept Rust OOM (`handle_alloc_error ->
    abort`), `unpolar-ffi` forbids infallible heap allocations (`Box::new`,
    `String::from`, `format!`, `Vec::push` without prior `try_reserve`) on
    FFI entry paths via `clippy::disallowed_methods`; handle allocation in
    `*_create` uses fallible `Vec::try_reserve_exact(1)` (or
    `alloc::alloc::alloc` checked for null + `ptr::write`), returning
    `UNPOLAR_STATUS_OOM` on failure.
  - **C++ and Objective-C exceptions:** C++ `extern "C"` shims catch all C++
    exceptions (`try/catch`), and `backend-ggml-metal` wraps Metal calls in an
    Objective-C++ `.mm` shim with `@try { ... } @catch (NSException *e)` so
    neither C++ exceptions nor `NSException` unwind across `extern "C"`.
  - **`GGML_ABORT` TCB boundary:** upstream `ggml@b12110` `GGML_ABORT` invokes
    C `abort()` rather than C++ `throw`. Unless overridden by an explicit
    `POL-01`-approved `ggml.patches[]` entry, `GGML_ABORT` is part of the
    upstream `ggml` TCB and is prevented structurally by `unpolar-admission`,
    `verify_plan`, `QuantFormat::checked_tensor_bytes`, `Kani`, and `cargo-fuzz`.

### Canonical `UnpolarStatus` (`uint32_t`)

Legacy `UNPOLAR_ERR_*` names are **strictly forbidden** in headers, Rust code,
and Swift wrappers.

| Constant | Value | Meaning |
| --- | ---: | --- |
| `UNPOLAR_STATUS_OK` | `0` | Operation succeeded |
| `UNPOLAR_STATUS_INVALID_ARG` | `1` | Null pointer, zero/overflow length, invalid `uint32_t` tag, `id > i32::MAX`, or bad UTF-8 |
| `UNPOLAR_STATUS_OOM` | `2` | Fallible allocation (`try_reserve`) or arena slab allocation failed |
| `UNPOLAR_STATUS_BACKEND` | `3` | Underlying `ggml`/Metal/BLAS backend execution failure |
| `UNPOLAR_STATUS_CANCELLED` | `4` | Cooperative `cancel_flag` observed; session transitioned to `Dirty` |
| `UNPOLAR_STATUS_DIRTY_SESSION` | `5` | Operation attempted on a `Dirty` session before `reset_or_cancel` |
| `UNPOLAR_STATUS_ABI_MISMATCH` | `6` | `struct_size < BASE_SIZE` or incompatible ABI version |
| `UNPOLAR_STATUS_PROMPT_TOO_LONG` | `7` | Token count exceeds `n_ctx` or profile `PromptFit` allowance |
| `UNPOLAR_STATUS_ADMISSION_REJECTED` | `8` | `unpolar-admission` / `verify_plan` rejected model or arena budget |
| `UNPOLAR_STATUS_VOCAB_MISMATCH` | `9` | Tokenizer `canonical_vocab_sha256` does not match admitted model |
| `UNPOLAR_STATUS_BUSY` | `10` | Engine already has a live session leased, is destroying, or session re-entered |
| `UNPOLAR_STATUS_BUFFER_TOO_SMALL` | `11` | Output buffer `out_cap` smaller than required `*out_len` (writes required len) |
| `UNPOLAR_STATUS_UNKNOWN` | `255` | Catch-all for unmapped internal/C++/ObjC exception |

## 2. Opaque handles, byte sources, and concurrency rules

Handles are distinct incomplete C structs (never `void*`):

- `typedef struct UnpolarTokenizer UnpolarTokenizer;` — read-only, thread-safe
  (`Sync`), independent of model weights; shared between `PromptFitPort` and
  engine evaluation (`Single Vocab Ownership`, `TOK-02`).
- `typedef struct UnpolarTokenizerScratch UnpolarTokenizerScratch;` —
  caller-owned, reusable, `!Sync` scratch buffer allocated once per worker
  thread outside `eval_item` (sized for `>= 7,200 B` post-NFC ordinary text,
  `>= 8,192 B` template prompt, and bounded BPE heap per
  [`uvocab-v1-format.md`](uvocab-v1-format.md)), avoiding iOS `512 KiB` thread
  stack overflow and preserving `0 B` hot-path allocation without breaking
  `UnpolarTokenizer: Sync`.
- `typedef struct UnpolarEngine UnpolarEngine;` — owns `mmap`ped GGUF weights,
  verified two-domain Static Arena (`SteadyStateArena` + frozen
  `ggml_backend_sched` compute scratch), and per-engine `ggml_threadpool_t`.
- `typedef struct UnpolarSession UnpolarSession;` — exclusive, `!Sync`
  execution lease over one `UnpolarEngine*` carrying runtime FSM state
  (`Idle | Prefilled | Dirty`), `active_lang`, and monotonic `generation_id`.
  Concurrent calls on the same `UnpolarSession*` are guarded by an `AtomicBool`
  `in_flight` flag (`CAS(false -> true)` returning `UNPOLAR_STATUS_BUSY` on
  concurrent re-entry, except reading the independent `cancel_flag` pointer).

### TOCTOU-free 3-state session lease (`AtomicU8`)

An `UnpolarEngine*` permits **at most 1 live `UnpolarSession*`** at any time,
guarded by a 3-state `AtomicU8` lease state (`FREE = 0`, `LEASED = 1`,
`DESTROYING = 2`) — a 2-state `AtomicBool` is **forbidden** because it permits
a TOCTOU use-after-free between `session_create` and `engine_destroy`:

- `unpolar_session_create` performs `compare_exchange(FREE, LEASED, AcqRel,
  Acquire)`. If the state is `LEASED` or `DESTROYING`, it returns
  `UNPOLAR_STATUS_BUSY` without mutating state.
- `unpolar_session_destroy` resets/clears post slots (`seq0`+`seq1`+KV under
  `DualSlotCopy`; or `seq0`+`seq1`+KV `[S..n_ctx)` while preserving valid
  `seq_sys`+KV `[0..S)` on the engine under `SystemPrefix3Slot`) if
  dirty and releases the lease (`store(FREE, Release)`).
- `unpolar_engine_destroy` performs `compare_exchange(FREE, DESTROYING,
  AcqRel, Acquire)`. Only the caller that transitions `FREE -> DESTROYING`
  frees the engine; if the state is `LEASED` or already `DESTROYING`, it
  returns `UNPOLAR_STATUS_BUSY` without freeing the engine (and aborts in
  debug/sanitizer builds to surface caller lifecycle bugs immediately).
- `unpolar_engine_warmup` participates in the exact same 3-state `AtomicU8`
  lease: it atomically acquires `compare_exchange(FREE, LEASED, AcqRel,
  Acquire)` on entry (returning `UNPOLAR_STATUS_BUSY` if `LEASED` or
  `DESTROYING`) and unconditionally restores `store(FREE, Release)` via a
  scope guard on exit (never merely reading `FREE`, which would reintroduce
  TOCTOU use-after-free). Any warm-up decode (`O13`) clears all arena slots
  (including any cached `seq_sys`) to `ArenaState::Clean` before releasing the
  lease; if the backend reset fails during warmup, the engine records
  `engine_arena_state = Dirty`, releases `FREE`, and returns
  `UNPOLAR_STATUS_BACKEND`, so any subsequent `unpolar_session_create` starts
  in `Dirty` (requiring `unpolar_session_reset_or_cancel` before `prefill`, or
  `unpolar_engine_destroy`).
- Read-only inspection functions (`unpolar_engine_runtime_info`,
  `unpolar_engine_diagnostics`) require a live `const UnpolarEngine*` handle
  and MUST NOT be called concurrently with `unpolar_engine_destroy` (caller
  synchronizes destruction; enforced in Swift by `~Copyable` ownership inside
  `actor RustDecisionExecutor`).

### Normative `#[repr(C)]` config, source, and output structs

All structs use explicit padding so no uninitialized padding bytes exist:

```text
#[repr(C)] struct UnpolarByteSource {
    uint32_t struct_size; // sizeof(UnpolarByteSource)
    uint32_t kind;        // 1=PathUtf8, 2=PosixFd, 3=Win32Handle, 4=MappedSlice
    union {
        struct { const char* path; size_t path_len; } path_utf8;
        struct {
            int32_t fd; uint32_t _pad;
            uint64_t offset; uint64_t len;
        } posix_fd;
        struct {
            uintptr_t handle; uint64_t offset; uint64_t len;
        } win32_handle;
        struct {
            const uint8_t* ptr;
            size_t len;
            void (*release_cb)(void* ctx); // optional (may be NULL)
            void* release_ctx;
        } mapped_slice;
    } data;
};

#[repr(C)] struct UnpolarCapabilities {
    uint32_t struct_size;     // sizeof(UnpolarCapabilities)
    uint32_t abi_version;     // UNPOLAR_FFI_ABI_VERSION
    uint32_t backends_mask;   // bit0=cpu, bit1=accel, bit2=metal, bit3=cuda
    uint32_t tokenizers_mask; // bit0=tok-bpe-bytelevel
    uint32_t isa_flags;       // bit0=dotprod, bit1=i8mm, bit2=sme
    uint32_t max_options;     // 5
};

#[repr(C)] struct UnpolarTokenizerConfig {
    uint32_t struct_size;       // sizeof(UnpolarTokenizerConfig)
    uint32_t validation_mode;   // 0=header_only (.appex), 1=verify_full (prep)
    uint32_t expected_algo_id;  // 0=any listed, 1=tok-bpe-bytelevel
    uint32_t _pad;              // must be 0
};

#[repr(C)] struct UnpolarEngineConfig {
    uint32_t struct_size;        // sizeof(UnpolarEngineConfig)
    uint32_t profile_id;         // 1=ios-decision, 2=macos-decision, 3=cpu-ref
    uint32_t n_ctx;              // e.g. 1024 (iOS) / 2048 (macOS)
    uint32_t n_batch;            // e.g. 512
    uint32_t n_ubatch;           // e.g. 64 (iOS) / 512 (macOS)
    uint32_t n_threads;          // from contract/profiles.yaml
    uint32_t threadpool_poll;    // explicit poll cycles (never ggml default 50)
    uint32_t threadpool_qos;     // 1=user_initiated
    uint32_t kv_cache_dtype;     // 0=F32, 1=F16, 8=Q8_0
    uint32_t gdn_state_dtype;    // 0=F32 (locked in R2)
    uint32_t flags;              // bit0=verify_expected_vocab_sha256
    uint32_t prefix_reuse_strategy; // 0=DualSlotCopy, 1=SystemPrefix3Slot
    uint64_t profile_cap_bytes;  // integer Bytes(u64) floor cap
    uint64_t real_load_gate_bytes; // 115 MiB on iOS (0 if unused)
    uint64_t tcb_total_bytes;    // integer Bytes(u64) ceil TCB sum
    uint64_t product_reserve_bytes; // e.g. 2 MiB result-cache reserve
    uint64_t product_overhead_bytes; // fixed app overhead (hardware-tcb.yaml)
    uint8_t  expected_canonical_vocab_sha256[32];
};

#[repr(C)] struct UnpolarRuntimeInfo {
    uint32_t struct_size;
    uint32_t actual_backend_id;
    uint32_t n_ctx;
    uint32_t n_ubatch;
    uint32_t n_threads;
    uint32_t threadpool_poll;
    uint32_t threadpool_qos;
    uint8_t  mmap_enabled;
    uint8_t  repack_enabled;               // always 0 (false)
    uint8_t  metal_gpu_execution_verified; // 1 on verified MTL0 run
    uint8_t  _pad[1];                // aligns u64 at 32 (48 B, 0 hidden pad)
    uint64_t steady_arena_bytes;
    uint64_t compute_arena_bytes;
};

#[repr(C)] struct UnpolarEngineDiagnostics {
    uint32_t struct_size;                // sizeof(...) = 40
    uint32_t _pad;                       // must be 0
    uint64_t hot_path_violations_total;  // process-wide atomic counter
    uint64_t hot_path_violations_thread; // calling thread TLS counter
    uint64_t vbuffer_realloc_count;      // per-engine; 0 after reserve
    uint64_t warmup_runs_completed;      // per-engine warmup counter
};

#[repr(C)] struct UnpolarPhaseTimingsUs {
    uint32_t struct_size;
    uint32_t _pad;                  // must be 0
    uint64_t tokenize_us;           // 0 inside UnpolarSession; set by harness
    uint64_t graph_bind_us;
    uint64_t prefill_compute_us;
    uint64_t state_copy_us;
    uint64_t question_compute_us;
    uint64_t readout_us;
    uint64_t sync_us;
    uint64_t peak_arena_bytes;
    uint64_t peak_phys_footprint_bytes; // Darwin task_vm_info; Linux VmHWM/0
};
```

- `PosixFd`: borrowed synchronously **only** during `unpolar_*_create` (`mmap`
  completes before `create` returns). Caller retains `fd` ownership and closes
  `fd` after `create` returns. For GGUF weight files on Metal, callers map from
  `offset == 0` (or guarantee `offset % slab_align == 0` with `slab_align =
  16 KiB` on Apple Silicon) because `ggml_metal_buffer_map` rounds `ptr` down
  to a page boundary (`ggml-metal-device.m:2232-2242`).
- `MappedSlice`: caller guarantees backing memory remains immutable and valid
  until handle destruction (and `ptr % slab_align == 0` on Metal weights).
  `release_cb(release_ctx)` is invoked **ONLY** by `unpolar_*_destroy` on a
  successfully created handle and **NEVER** on a failed `create`.

## 3. Complete `extern "C"` function table

| Function | Signature summary | Notes |
| --- | --- | --- |
| `unpolar_abi_version` | `() -> uint32_t` | Returns `UNPOLAR_FFI_ABI_VERSION` (`1`) |
| `unpolar_capabilities` | `(UnpolarCapabilities* out, char* err, size_t err_len) -> UnpolarStatus` | Reports compiled backends, tokenizers, ISA |
| `unpolar_tokenizer_create` | `(const UnpolarByteSource* src, const UnpolarTokenizerConfig* cfg, UnpolarTokenizer** out, char* err, size_t err_len) -> UnpolarStatus` | Maps `.uvocab` v1 read-only; zero heap DOM |
| `unpolar_tokenizer_destroy` | `(UnpolarTokenizer* tok) -> void` | Idempotent on `NULL`; invokes `release_cb` if `MappedSlice` |
| `unpolar_tokenizer_scratch_create` | `(size_t max_input_bytes, UnpolarTokenizerScratch** out, char* err, size_t err_len) -> UnpolarStatus` | Pre-allocates reusable `!Sync` BPE/NFC scratch outside `eval_item` |
| `unpolar_tokenizer_scratch_destroy` | `(UnpolarTokenizerScratch* scratch) -> void` | Idempotent on `NULL` |
| `unpolar_tokenizer_encode_ordinary` | `(const UnpolarTokenizer* tok, UnpolarTokenizerScratch* scratch, const uint8_t* utf8, size_t len, uint32_t* out_ids, size_t out_cap, size_t* out_len, char* err, size_t err_len) -> UnpolarStatus` | `SpecialTokenMode::Forbid`; if `out_ids == NULL` or `out_cap < needed`, writes `*out_len = needed` and returns `BUFFER_TOO_SMALL` |
| `unpolar_tokenizer_encode_template_with_specials` | `(const UnpolarTokenizer* tok, UnpolarTokenizerScratch* scratch, const uint8_t* utf8, size_t len, uint32_t* out_ids, size_t out_cap, size_t* out_len, char* err, size_t err_len) -> UnpolarStatus` | Greedy longest-match special tokens; same `out_ids == NULL` / `BUFFER_TOO_SMALL` convention |
| `unpolar_tokenizer_count_tokens` | `(const UnpolarTokenizer* tok, UnpolarTokenizerScratch* scratch, const uint8_t* utf8, size_t len, uint32_t mode, size_t* out_count, char* err, size_t err_len) -> UnpolarStatus` | `PromptFitPort` counting (`mode`: `0 = ordinary`, `1 = template_with_specials`) |
| `unpolar_engine_create` | `(const UnpolarByteSource* model_src, const UnpolarEngineConfig* cfg, UnpolarEngine** out, char* err, size_t err_len) -> UnpolarStatus` | Runs 4-phase init pipeline (below) |
| `unpolar_engine_destroy` | `(UnpolarEngine* eng, char* err, size_t err_len) -> UnpolarStatus` | `CAS(FREE -> DESTROYING)`; returns `BUSY` if leased; safe on `NULL` (`OK`) |
| `unpolar_engine_runtime_info` | `(const UnpolarEngine* eng, UnpolarRuntimeInfo* out, char* err, size_t err_len) -> UnpolarStatus` | Populates `PERF-08` proof fields |
| `unpolar_engine_diagnostics` | `(const UnpolarEngine* eng, UnpolarEngineDiagnostics* out, char* err, size_t err_len) -> UnpolarStatus` | Reads process-wide `hot_path_violations_total`, calling-thread TLS `hot_path_violations_thread` (call from eval thread or inspect `_total` from Swift), and per-engine `vbuffer_realloc_count` / `warmup_runs_completed` (`0 B` alloc; caller must not race with `destroy`) |
| `unpolar_engine_warmup` | `(UnpolarEngine* eng, uint32_t flags, char* err, size_t err_len) -> UnpolarStatus` | Acquires atomic `CAS(FREE -> LEASED)` and releases `FREE` on exit (`BUSY` if leased/destroying); `bit0=metal_shaders` (`INVALID_ARG` on Metal-free profiles), `bit1=bounded_prefetch` (no whole-file `MADV_WILLNEED` on iOS); unknown `flags` bits return `INVALID_ARG`; leaves arena `Clean` |
| `unpolar_session_create` | `(UnpolarEngine* eng, UnpolarSession** out, char* err, size_t err_len) -> UnpolarStatus` | `CAS(FREE -> LEASED)` (`BUSY` if leased/destroying) |
| `unpolar_session_destroy` | `(UnpolarSession* sess) -> void` | Resets arena if dirty, releases lease (`FREE`); safe on `NULL` |
| `unpolar_session_prefill` | `(UnpolarSession* sess, const uint32_t* token_ids, size_t token_len, uint32_t lang_id, const uint8_t* cancel_flag, UnpolarPhaseTimingsUs* timings_out, char* err, size_t err_len) -> UnpolarStatus` | Under `DualSlotCopy`, populates `seq0` + KV `[0..P)`. Under `SystemPrefix3Slot` (permitted iff profile sets `allow_system_prefix_slot: true`), verifies `lang_id == sys_lang` AND exact equality `token_ids[0..S] == cached_sys_prefix_tokens` (dynamic `S` from template): if matched, copies `seq_sys -> seq0` and prefills `[S..P)`; if uninitialized or mismatched, clears and rebuilds `seq_sys` + KV `[0..S)` first. **Dev-only telemetry rule:** `UnpolarPhaseTimingsUs` is populated ONLY when compiled with non-default `--features dev-telemetry` (local `bench/` / `PERF-13` / `opt-trial`); in production builds (`forbidden_release_features: [debug-tap, dev-telemetry]`), `NoopTelemetry` ZST compiles clock probes out completely and passing `timings_out != NULL` fails closed with `UNPOLAR_STATUS_INVALID_ARG` (`tokenize_us = 0` inside `UnpolarSession`) |
| `unpolar_session_eval_question` | `(UnpolarSession* sess, const uint32_t* q_ids, size_t q_len, const uint32_t* option_ids, size_t option_len, float* out_logits, const uint8_t* cancel_flag, UnpolarPhaseTimingsUs* timings_out, char* err, size_t err_len) -> UnpolarStatus` | Validates every `option_id < vocab_size && option_id <= i32::MAX` (for `ggml_get_rows` `I32`), copies GDN `seq0 -> seq1`, writes `2..5` `F32` logits. Same dev-only `timings_out` rule: production builds require `timings_out == NULL` and fail closed (`UNPOLAR_STATUS_INVALID_ARG`) if non-NULL |
| `unpolar_session_reset_or_cancel` | `(UnpolarSession* sess, char* err, size_t err_len) -> UnpolarStatus` | Clears `seq0`+`seq1`+KV under `DualSlotCopy` (or clears `seq0`+`seq1`+KV `[S..n_ctx)` preserving valid `seq_sys`+KV `[0..S)` under `SystemPrefix3Slot`), increments `generation_id`, transitions `Idle`/`Prefilled`/`Dirty` -> `Idle` |

### Strict 4-phase `unpolar_engine_create` initialization pipeline

1. **Phase 1 — Static Admission (`0` weight `mmap`, `0` arena alloc):** validate
   GGUF v3 header/tensor index in `unpolar-admission` -> `AdmittedModel`.
2. **Phase 2 — No-alloc dry-run scratch sizing:** build dominant dry-run graphs
   (`QuestionGraph` and `PrefillGraph`) in `ggml_context { no_alloc = true }`
   and query `ggml_backend_sched_reserve_size` (zero `vbuffer` or slab alloc).
3. **Phase 3 — Integer `verify_plan`:** verify `steady_arena_bytes +
   compute_arena_bytes + tcb_total_bytes + product_reserve_bytes` against
   `profile_cap_bytes` / `real_load_gate_bytes` -> `PlanAdmission { VerifiedPlan }`.
4. **Phase 4 — Once-only resource bind:** read-only `mmap` GGUF weights from
   offset `0`, allocate `BoundArena::try_alloc_once(VerifiedPlan)`, call
   `ggml_backend_sched_reserve` once, and freeze the scheduler.

## 4. Cooperative cancellation and prompt/language boundary

- **Lock-free `CancelFlag` outside actor isolation:** In Swift `DecisionKit`,
  `CancelFlag` is a `Sendable` atomic `UInt8` box allocated **outside**
  `actor RustDecisionExecutor`. Callers wire `withTaskCancellationHandler` to
  store `1` (`Release`) directly into the box. On CPU backends (`ios-decision`,
  `macos-cpu-ref`), Rust polls `cancel_flag` via `AtomicU8::load(Acquire)`
  both between `n_ubatch` chunks and inside `ggml_abort_callback`; on
  `macos-decision` (Metal), because stock `ggml-metal@b12110` only checks
  `abort_callback` during `.gputrace` capture, Rust polls `cancel_flag` between
  every `n_ubatch` prefill chunk and before every `QuestionGraph` (`~47 ms`
  per question on M4), marks the session `Dirty`, and returns
  `UNPOLAR_STATUS_CANCELLED`.
- **macOS IPC bridge (`072m` / `ENG-05b`):** Across `NSXPCConnection`, the
  extension cancels its per-request `Progress` / XPC cancellation token; the
  service's cancellation handler flips the local `CancelFlag` box without
  waiting on the inference actor.
- **DEC-01-preserving prompt tokenization (`[design choice]` single Rust authority):**
  `BasalFormat2` prompt rendering, `\u{200B}` neutralization on untrusted post
  bytes (`DEC-01`), and `OptionLogits::into_probs` calibration live
  authoritatively in `crates/unpolar-core` (not duplicated in Swift
  `DecisionKit`, so R4's Rust `unpolar-host` reuses the exact same logic).
  Tokenization splits strictly at trusted special-token boundaries
  (`<|im_start|>`, `<|im_end|>`, `<think>`, `</think>` — which never BPE-merge
  across boundaries in Hugging Face `tokenizers`), running NFC + `qwen2` BPE
  continuously across each non-special text span (`"State:\n" +
  neutralized_post + "\nQuestion:..."`) under `SpecialTokenMode::Forbid` so
  whitespace/newline BPE merges match `basal/prompt.py` bit-for-bit.
- **Tokenizer-free `EngineSession` & `LangSwitchReprefill`:** `UnpolarSession`
  receives only `uint32_t` token IDs and `lang_id` (`en`, `pl`, ...); it never
  calls the tokenizer (`timings_out.tokenize_us` is always `0` inside
  `unpolar_session_*` and populated by the harness). On language switch
  (`active_lang != requested_lang`), the caller invokes
  `unpolar_session_reset_or_cancel` followed by
  `unpolar_session_prefill(new_lang_tokens, new_lang)`.

## 5. `SteadyStateArena` sizing formula, alignment, and drop order

All arithmetic uses checked `u64` (`Bytes(u64)`) in `unpolar_core::plan_validator`.
Layer counts are derived dynamically from `AdmittedModel` GGUF metadata
(`block_count` and `full_attention_interval`, requiring
`full_attention_interval >= 2 && block_count >= full_attention_interval &&
block_count % full_attention_interval == 0` and agreeing with optional
`qwen35.attention.recurrent_layers`, so larger Qwen3.5 variants in R5 work
without changing the formula; for R2 `pico`/`pico-t`, `24 / 4 = 6` GQA and
`18` GDN). **Unified KV rule:** GQA prefix KV entries `[0..P)` are strictly
read-only during question evaluation (`QuestionGraph` writes `[P..P+Q)` and
reads `[0..P+Q)` in one unified buffer), so only the recurrent GDN layers need
multiple state slots (`gdn_slot_count = 2` for `PrefixReuseStrategy::DualSlotCopy`
default in R2; `gdn_slot_count = 3` only for
`PrefixReuseStrategy::SystemPrefix3Slot` selected via
`UnpolarEngineConfig.prefix_reuse_strategy = 1`, which `verify_profile_policy`
rejects fail-closed unless the profile declares `allow_system_prefix_slot: true`
— `false` on `ios-decision` and `macos-cpu-ref`, `true` on `macos-decision` and
opt-in R4 desktop profiles), while the GQA layers use **1 unified KV
buffer** (`12.00 MiB` on `ios-decision` at `n_ctx = 1024`, `24.00 MiB` on
`macos-decision` at `n_ctx = 2048`):

```text
align_up(n, a) = checked_mul(checked_add(n, a - 1) / a, a) // a power of 2

gqa_layer_count = block_count / full_attention_interval  // 6 on pico/pico-t
gdn_layer_count = block_count - gqa_layer_count          // 18 on pico/pico-t
// Validated via TryFrom<u32> on UnpolarEngineConfig.prefix_reuse_strategy:
//   0 (DualSlotCopy)      -> 2 (default R2; all profiles)
//   1 (SystemPrefix3Slot) -> 3 (fail-closed: allow_system_prefix_slot: true)
//   any other value       -> UNPOLAR_STATUS_INVALID_ARG
gdn_slot_count  = match PrefixReuseStrategy::try_from(prefix_reuse_strategy)? {
    DualSlotCopy => 2,
    SystemPrefix3Slot => 3,
}

conv_channels = d_inner + 2 * group_count * d_state  // convolved QKV width
gdn_slot_bytes = gdn_layer_count * (
    align_up(conv_channels * (d_conv - 1) * 4, tensor_align) + // conv F32
    align_up(d_state * d_inner * 4, tensor_align)              // s_state F32
)
// 1 unified KV buffer (prefix [0..P) read-only; question writes [P..P+Q)):
kv_elem = QuantFormat::checked_tensor_bytes([d_head_k, n_kv_heads, n_ctx, 1])
kv_unified_bytes = gqa_layer_count * 2 * align_up(kv_elem, tensor_align)
logits_bytes     = align_up(max_options * 4, tensor_align) // max_options = 5

// Domain A (SteadyStateArena):
steady_arena_bytes = align_up(
    gdn_slot_count * gdn_slot_bytes + kv_unified_bytes + logits_bytes,
    slab_align
)

// Domain B (Compute Scratch + K GraphProvider contexts, K=1 in ENG-04b):
graph_meta_bytes = graph_context_slots *
                   align_up(single_graph_ctx_bytes, tensor_align)
compute_arena_bytes = sched_reserve_bytes + graph_meta_bytes
```
*(Domain B unambiguously owns `graph_meta_bytes` inside `compute_arena_bytes`
so `O12` shape-bucketed `GraphCache` (`K` cached `ggml_context` slots) is
accounted identically by `verify_plan` and `TCB-01` without mixing into
`steady_arena_bytes`.)*

- **Verified iOS `pico-t` arithmetic (`n_ctx = 1024`, `F16` KV):**
  `2 * gdn_slot_bytes = 38.53 MiB` + `kv_unified_bytes = 12.00 MiB` +
  `logits_bytes` -> **`steady_arena_bytes = 50.55 MiB`** (with `~9.40 MiB`
  compute scratch + `44.00 MiB` draft TCB + `2.00 MiB` reserve = **`105.95 MiB
  < 115.00 MiB`** `real_load_gate_mib`, never doubling KV to `24.00 MiB`).
- **GGUF/ggml verification (`[verified]` against `ggml-org/llama.cpp@b12110`
  commit `cd959bae99ff4bed22bef2604f45241c09bbb8c8` and real
  `basal-omni-pico-Q8_0.gguf`):** `conv_channels` matches
  `llama_hparams::n_embd_r()`, `d_state * d_inner` matches
  `llama_hparams::n_embd_s()` (`src/llama-hparams.cpp:240`), and all scheduler
  symbols live in `ggml/include/ggml-backend.h`.
- **`slab_align` vs `tensor_align`:** `slab_align` aligns the contiguous slab
  backing allocation (`16,384 B` / `16 KiB` on Apple Silicon `aarch64`;
  `4,096 B` / `4 KiB` on `x86_64`). `tensor_align` equals
  `max(64, ggml_backend_buft_get_alignment(buft))` (`64 B` satisfies both CPU
  `64 B` and Metal's `32 B` `ggml-metal.cpp:339-340`).
- **Strict drop order:** `unpolar_engine_destroy` executes in exact sequence:
  1. `synchronize`: drain Metal command buffers (`ggml_backend_synchronize`) and
     quiesce the per-engine `ggml_threadpool_t`;
  2. `ggml_backend_buffer_free`: release backend buffer descriptors and
     backend-owned Metal/BLAS buffers;
  3. `zero & free slab`: scrub steady-state slab bytes and release the host
     allocation (`free` / `vm_deallocate`) and `mmap` handles.

## 6. XCFramework packaging and coexistence rules (`BUILD-01`)

- **Separate frameworks:**
  - `UnpolarEngine.xcframework`: ships `ios-arm64`, `ios-arm64-simulator`
    (zero Metal), and `macos-arm64` (`GGML_METAL_EMBED_LIBRARY=ON`,
    `GGML_METAL_SHADER_DEBUG=OFF`) as private C module `UnpolarEngineFFI`
    wrapped by the canonical SwiftPM product/module `UnpolarEngine`, with
    `PrivacyInfo.xcprivacy` copied into every `.xcframework/<slice>/` and the
    Swift wrapper target's resources.
  - `UnpolarReference.xcframework`: ships Metal-free `macos-cpu-ref`
    (`macos-arm64`, CPU + Accelerate BLAS only) as a **separate** C module
    (`UnpolarReferenceFFI`) consumed only by `decisions check` and `bench/`.
- **Archive assembly (`static:-bundle`, no `ld -r`):** Rust links `ggml-sys`
  with `static:-bundle`, and `cargo xtask assemble-xcframework` merges
  `libunpolar_ffi.a` + `libggml*.a` per slice via `libtool -static`. Partial
  linking with `ld -r` is **forbidden** because it breaks DWARF/LTO diagnostics,
  fails to isolate Objective-C classes in `ggml-metal`, and obscures pre-strip
  `nm` audits.
- **Disjoint Mach-O targets:** During `ENG-02..ENG-05` coexistence, no single
  Mach-O binary or test target may link both `LlamaRuntime` and `UnpolarEngine`
  (or both `UnpolarEngine` and `UnpolarReference`), preventing duplicate
  `ggml_*` symbols cleanly without `ld -r`.

## Acceptance criteria

- `cargo xtask check-ffi-header` diffs generated `unpolar_ffi.h` cleanly with
  zero `UNPOLAR_ERR_*` symbols and passing Rust `const` + C `_Static_assert`
  layout checks (including zero implicit padding on every struct).
- `Kani` (`unpolar-ffi --no-default-features`), `ASan`/`UBSan`, and `TSan` pass
  null/length/error-buffer validation, `BUFFER_TOO_SMALL` / `out_ids == NULL`
  size queries, TOCTOU-free `AtomicU8` `UNPOLAR_STATUS_BUSY` concurrent
  `session_create` / `engine_warmup` / `engine_destroy` checks (including
  invalid warmup `flags`, `bit0=metal_shaders` rejection on Metal-free
  profiles, and post-warmup `ArenaState::Clean`), `unpolar_engine_diagnostics`
  zero-alloc readback, `MappedSlice` `release_cb` non-invocation on failed
  `create`, and concurrent `CancelFlag` cancellation.
- `BUILD-01` and `MOD-01` confirm `UnpolarEngine.xcframework` and
  `UnpolarReference.xcframework` pass `nm`, `otool -L`, `PrivacyInfo.xcprivacy`,
  and crate modularity checks on every slice.

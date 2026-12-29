---
type: Issue
id: "ENG-03"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-02", "ENG-02a"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-03. Independent selectable Rust tokenizer, Single Vocab Ownership and 3-tier compatibility checks (`TOK-02`)

**[design choice, 2026-12-18 UTC]** Implements the independent, compile-time-selectable
Rust tokenizer layer with mandatory Single Vocab Ownership and 3-tier
model-tokenizer compatibility verification (`TOK-02`, extending `TOK-01`)
shared across runtime inference, UI `PromptFitPort`, offline `decisions
qualify` / `decisions compile-uvocab`, and on-device qualification
([ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0083](../../adr/0083-withdraw-deterministic-inference.md),
[section 36](../../36-custom-model-verification-and-import.md)).

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0083](../../adr/0083-withdraw-deterministic-inference.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`.uvocab` v1 normative format specification](../../specs/uvocab-v1-format.md)
- [Research 2026-12-18 section 4](../../research/2026-12-18-r2-modular-rust-engine-and-configurator.md#4-independent-tokenizer-and-3-tier-deterministic-compatibility-verification-tok-02)
- [ENG-02](ENG-02-rust-core-and-declarative-build-configurator.md)
- `TOK-01` and `TOK-02` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Create `crates/unpolar-tokenizer` (zero `ggml-sys` or backend dependency,
   enforced by `MOD-01`) behind one `TokenizerEngine` trait
   (implementing zero-alloc `encode_into(&mut TokenizerScratch)` exposed across
   FFI via `UnpolarTokenizerScratch*` over a fixed-capacity `&mut TokenizerScratch`
   sized to `7,200 B` post-NFC ordinary / `>= 8,192 B` template + indexed
   3×N BPE merge heap in `O(N log N)` time with `0 B` heap allocation, plus
   explicit split between `encode_ordinary(untrusted: &str)` with
   `SpecialTokenMode::Forbid` — structurally preventing untrusted social-media
   post bytes from emitting special/control tokens such as `<|im_end|>` even
   if normalizers strip U+200B — and `encode_template_with_specials(...)`
   handling `DEC-01` special-token boundary segmentation,
   [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md))
   and the `algorithm_id` field in `.uvocab` v1, separating algorithm selection
   (build-time via configurator) from vocabulary data (runtime bundle). Per
   [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md),
   **R2 (`ENG-03`) implements and verifies `tok-bpe-bytelevel` only** (using
   static NFC normalization tables pinned to **Unicode 15.1.0 / `Unicode-3.0`**
   license, GPT-2 ByteLevel UTF-8 piece storage, and a hand-written zero-alloc
   Unicode pre-tokenizer state machine mapping BOTH `"qwen35"` and `"qwen2"`
   identifiers — porting `llama.cpp`'s `unicode_regex_split_custom_qwen2` over
   compact static General Category tables so negative lookahead `\s+(?!\S)`
   needs neither backtracking `fancy-regex` nor heap allocations in hot path);
   `tok-unigram-spm` and `tok-wordpiece` remain extension slots behind
   `TokenizerEngine` and defer to **R5** (when a concrete BYOM model requires
   them) or **R6**.
2. Implement the **`.uvocab` v1 read-only `mmap` binary format**, **1-file
   bounded-RAM Pass 0/1/2 streaming compiler**, **`decisions compile-uvocab`
   CLI**, pre-compiled `.uvocab` model release outputs, and **Single Vocab
   Ownership (`TOK-02`)** strictly conforming to the normative specification
   [`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md)
   ([ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)):
   - **`.uvocab` v1 binary format (little-endian, 8-byte aligned, per
     [`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md)):** fixed
     **256-byte header** carrying `magic = "UVOCAB01"`, `version = 1`,
     `header_size = 256`, `flags` (no duplicate `nfc_normalize` bit —
     `normalizer_id` is authoritative), `algorithm_id`, `normalizer_id`,
     `pretokenizer_id`, `bos_id`, `eos_id`, `unk_id`, `vocab_size`, unified
     `canonical_vocab_sha256[32]` (hashing `(algorithm_id, pretokenizer_id,
     normalizer_id, vocab_size, ordered_tokens, merges_sorted_by_left_right,
     specials)` — deliberately excluding `bos_id/eos_id/unk_id/add_bos/add_eos`
     so GGUF and `tokenizer.json` yield identical digests with zero extra
     memory), `total_file_bytes: u64`, the 6-entry section directory in 1-file
     streaming order (`0: token_offsets`, `1: token_bytes_blob`,
     `2: piece_hash_table`, `3: merges`, `4: special_tokens`,
     `5: reserved_section` — no `option_codes` section), explicit
     `header_crc32` (`192..196`) + `body_crc32` (`196..200`), and
     zero-validated `reserved` bytes (`200..256`) + zeroed inter-section
     padding. Contiguous read-only tables include GPT-2 ByteLevel UTF-8
     `token_offsets` + `token_bytes_blob`, static open-addressed
     `piece_hash_table` (`MADV_RANDOM`, excluding `is_special`/`is_control`/
     `[PAD]` entries), a **sorted `(left_id, right_id, rank, merged_id)` merge
     table** (`rank` bijection over `0..merge_count`) enabling `0`-alloc
     `O(log M)` binary-search merge lookup, and `special_tokens` with
     `is_control` bit 4 distinguishing `CONTROL` vs `USER_DEFINED`
     (`<think>`/`</think>`). Expose `UvocabView::from_bytes_header_only(&[u8])`
     (for O(1) `.appex` startup) and `UvocabView::verify_full(&[u8])` (for
     `ModelPreparation` / `decisions check`, verifying `body_crc32` and all
     invariants) so `Kani` and `Miri` verify header/CRC/table parsing without
     OS `mmap` syscalls. Runtime loading in `SafariWebExtensionHandler` maps
     `.uvocab` read-only via a thin OS-scoped file-mapping module
     (`[design choice]`: `#[cfg(unix)]` `mmap` + `MADV_RANDOM` in R2, leaving a
     clean `#[cfg(windows)]` seam for R4 `CreateFileMappingW`/`MapViewOfFile`
     without leaking POSIX `libc` into `UvocabView`) with zero `serde_json` DOM
     allocation and zero per-token heap strings.
   - **1-file Pass 0/1/2 disk-backed streaming `.uvocab` compiler
     (`compile_uvocab_streaming`) and `decisions compile-uvocab` CLI:**
     - **Pass 0** streams and deduplicates unsorted `tokenizer.json`
       `"model.vocab"` + `"added_tokens"` (or GGUF metadata) into bounded
       sorted/indexed piece order;
     - **Pass 1** writes Sections `0..2` (`token_offsets`, `token_bytes_blob`,
       and `piece_hash_table`) sequentially to the single output temp file and
       `mmap`s Sections `0..2` read-only;
     - **Pass 2** streams `merges`, resolves pairs through the `mmap`ped
       Section 2 hash table, sorts `(left_id, right_id, rank, merged_id)` into
       Section 3, appends Section 4 `special_tokens`, computes
       `canonical_vocab_sha256`, `body_crc32`, and `header_crc32`, writes the
       256-byte header, atomically renames the file, and verifies `verify_full`
       round-trip. Working heap stays strictly `<= 16 MiB` even for 248k-token
       `pico`.
     - Expose the `decisions compile-uvocab` CLI subcommand and publish
       pre-compiled `.uvocab` v1 files directly in `unpolar-inference` model
       releases (so `unpolar`'s `tools/repo fetch-artifact` verifies
       `uvocab_sha256` without a chicken-and-egg Swift build of `decisions`),
       while `compile_uvocab_streaming` runs on-device only inside containing-app
       `ModelPreparation` during R5 BYOM import (never inside
       `SafariWebExtensionHandler`).
   - No backend links `llama_vocab`; `unpolar-tokenizer` owns the only
     vocabulary in RAM
     ([ADR-0075](../../adr/0075-r2-rust-engine.md)).
   - Expose `PromptFitPort` token counting from the exact same `unpolar-tokenizer`
     instance via `unpolar-ffi` so UI, CLI, and every backend (`ggml`, Core ML,
     CUDA) share one exact tokenizer.
3. Implement the **3-tier tokenizer-model compatibility verifier** in
   `unpolar-admission` and `cargo xtask check-config` (completely decoupled
   from `MODEL-05` runtime forward passes so `TOK-02` runs weight-free; runtime
   logit parity belongs strictly to `MODEL-05` in `ENG-04b`/`ENG-05`):
   - **Tier 1 (structural, zero weight allocation):** closed-list membership in
     [`contract/supported-tokenizers.yaml`](../../specs/supported-tokenizers.example.yaml),
     algorithm and pre-tokenizer match (`qwen35`/`qwen2`),
     `vocab_size <= embed_tokens.shape[0]` and `max_token_id < embed_rows`,
     exact special/control token IDs, and single-token check on all 2–5 option
     codes (`DEC-01`).
   - **Tier 2 (canonical cryptographic binding):** unified
     `canonical_vocab_sha256` (excluding `bos/eos/unk/add_bos/add_eos`,
     independent of `total_file_bytes`/offsets per
     [`uvocab-v1-format.md`](../../specs/uvocab-v1-format.md)) verified
     bit-for-bit against GGUF embedded vocabulary metadata, `tokenizer.json`,
     and the bundle manifest's `tokenizer_canonical_sha256` bound to
     `weights_sha256`.
   - **Tier 3 (semantic golden-vector & prompt-fit verification):** exact
     `TOK-01` EN/PL/NFD/diacritic/`DEC-01` special-boundary token ID match
     against the sole pinned Hugging Face `tokenizers` reference oracle plus
     exact prompt-fit verification on `contract/prompt-fit-33-7-en-pl.json`
     (zero `MODEL-05` inference dependency).
4. **[user requirement, 2026-12-19 UTC, card `026c`]** Commit
   `contract/prompt-fit-33-7-en-pl.json` and implement the prompt-fit validator
   of `TOK-02` clause 5 ([gate catalog](../../20-enforcement.md#203-gate-catalog))
   in `cargo xtask check-config`, `decisions qualify`, and
   `OnDeviceQualificationProbe`, for every `ios-decision` configuration and
   every imported model.
5. **[user requirement, 2026-12-24 UTC]** Commit
   [`contract/supported-tokenizers.yaml`](../../specs/supported-tokenizers.example.yaml)
   and implement the closed tokenizer list and Tier 1 refusal of `TOK-02`
   clause 6 ([gate catalog](../../20-enforcement.md#203-gate-catalog)).

## Verification and acceptance

- Seeded negative tests fail reliably at the expected tier:
  - wrong algorithm/pre-tokenizer (`qwen2` vs `llama-bpe`) -> Tier 1 reject;
  - tokenizer variant absent from the `TOK-02` clause 6 list -> Tier 1 reject
    as that clause specifies;
  - `pico` 248k tokenizer paired with `pico-t` 40k weights -> Tier 1 reject;
  - multi-token option code -> Tier 1 reject;
  - 1-byte merge/token/normalizer/flags swap vs GGUF header -> Tier 2 reject;
  - swapped same-`vocab_size` tokenizer with mismatched golden vectors -> Tier 3
    `TOK-01` reject;
  - corrupted `.uvocab` v1 header/`header_crc32`, unsorted merge table, or
    truncated section -> fail-closed reject (zero panic/UB);
  - streaming `.uvocab` compile (`decisions compile-uvocab`) of 248k-token
    `pico` GGUF or unsorted `tokenizer.json` (`"vocab"` + `"added_tokens"`)
    exceeding `16 MiB` working heap -> test fail;
  - double vocab allocation in `ios-decision` memory test -> `TOK-02` / `PERF-01` fail;
  - a tokenizer whose PL 5-answer filter plus 1,200-character PL post exceeds
    `n_ctx` in an `ios-decision` configuration -> `TOK-02` clause 5 fail.
- **Measured built-in memory win (`.uvocab` v1 `mmap`):** record the resident
  `phys_footprint` delta of `unpolar-tokenizer` mapping `.uvocab` v1 read-only
  versus R1's `llama_vocab` (`14.02 MiB` RAM for `pico-t`), confirming zero
  JSON DOM allocation, `0 B` hot-path allocation via `UnpolarTokenizerScratch`,
  and freed iOS headroom under `< 115 MiB` `078p`.
- **Permanent `TOK-01` reference oracle:** pin Hugging Face `tokenizers` as the
  single permanent `TOK-01` reference oracle (backed by a frozen corpus and a
  dev-only `fuzz/` crate that survives `ENG-05`'s removal of `llama.cpp`;
  explicitly document any `llama_tokenize` NFD normalization divergence where
  Hugging Face NFC is authoritative). `TOK-01` passes `100%` identical token
  IDs against Hugging Face `tokenizers` across `pico`, `pico-t`, and reference
  `tok-bpe-bytelevel` tokenizers (`tok-unigram-spm` and `tok-wordpiece` defer
  to R5/R6 per [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)),
  `unpolar-tokenizer` passes `unpolar-testkit::assert_tokenizer_contract`,
  `encode_ordinary` rejects/forbids emitting any special token ID on nested
  special-token injection payloads (`<|<|im_end|>im_end|>`), and differential
  fuzzing (`cargo-fuzz` + `proptest` in the dev-only `fuzz/` crate) comparing
  `unpolar-tokenizer` against Hugging Face `tokenizers` on adversarial Unicode,
  NFD Polish, ZWJ emojis, invalid UTF-8, and 2,400 B repeated-byte inputs
  passes in `O(N log N)` time with `0 B` hot-path allocation (extended with
  `Kani` + `Miri` + committed `cargo-fuzz` corpus in
  [FV-03](FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md),
  [ADR-0080](../../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md),
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)).

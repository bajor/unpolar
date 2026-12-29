# `.uvocab` v1 Binary Vocabulary Format Specification

**[design choice, 2026-12-26 UTC; normative for R2 `ENG-03`, `FV-03`, `ENG-05b`,
`TOK-01`, `TOK-02`, [ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
[ADR-0085](../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)]**

`.uvocab` v1 is a read-only, little-endian, 8-byte-aligned binary format mapped
into memory via `mmap` by `crates/unpolar-tokenizer`. It eliminates runtime
`tokenizer.json` DOM parsing and per-token heap allocations while enforcing
Single Vocab Ownership (`TOK-02`).

## 1. File layout and 256-byte header

Every multi-byte integer is little-endian. All section offsets and lengths are
validated against `total_file_bytes` before any slice is created, every
non-empty section starts on an 8-byte boundary, and every inter-section
alignment padding byte MUST be `0x00`.

Section 2 (`piece_hash_table`) precedes Section 3 (`merges`) so the streaming
compiler writes sections 0, 1, and 2 sequentially in Pass 1, `mmap`s them
read-only, and appends sections 3 and 4 sequentially in Pass 2 inside one file.

```text
+----------------------------------------------------------------------+
| 0..256     Fixed 256-byte Header (magic, metadata, SHA-256, CRCs)    |
+----------------------------------------------------------------------+
| Section 0  token_offsets      [u32; vocab_size + 1]   (8-B aligned)  |
| Section 1  token_bytes_blob   [u8; total_piece_bytes] (8-B aligned)  |
| Section 2  piece_hash_table   [PieceHashSlot; 2^k]    (8-B aligned)  |
| Section 3  merges             [MergeRecord; merge_count] (8-B align) |
| Section 4  special_tokens     [SpecialTokenRecord; special_count]    |
| Section 5  reserved_section   (offset=0, length=0 in v1)             |
+----------------------------------------------------------------------+
```

### Header field table (`#[repr(C)]`, 256 bytes, zero implicit padding)

| Offset | Size | Type | Field | Contract |
| --- | ---: | --- | --- | --- |
| `0..8` | 8 | `[u8; 8]` | `magic` | Exact ASCII `"UVOCAB01"` |
| `8..12` | 4 | `u32` | `format_version` | Must equal `1` |
| `12..16` | 4 | `u32` | `algorithm_id` | `1 = tok-bpe-bytelevel` (`2 = unigram`, `3 = wordpiece` deferred R5/R6) |
| `16..20` | 4 | `u32` | `pretokenizer_id` | `1 = qwen2` (covers GGUF `"qwen35"` & `"qwen2"`), `2 = gpt2`, `3 = llama-bpe` |
| `20..24` | 4 | `u32` | `normalizer_id` | `0 = none`, `1 = nfc` (`2 = nfkc` deferred R5/R6); sole authority for normalization |
| `24..28` | 4 | `u32` | `flags` | Bit 0 `byte_fallback`, bit 1 `add_bos`, bit 2 `add_eos`, bit 3 `add_dummy_prefix`; bits `4..31` must be `0` (parser rejects any non-zero reserved bit; no `nfc_normalize` bit) |
| `28..32` | 4 | `u32` | `vocab_size` | Total token count (`>= 256`, `<= 262_144` in R2 in-RAM streaming; `<= 1_048_576` with external spill in R5) |
| `32..36` | 4 | `u32` | `merge_count` | Number of BPE merge records (`0` for non-BPE) |
| `36..40` | 4 | `u32` | `special_count` | Number of special token records |
| `40..44` | 4 | `u32` | `bos_id` | BOS token ID or `u32::MAX` if absent (verified at Tier 1/2, excluded from cross-format `canonical_vocab_sha256`) |
| `44..48` | 4 | `u32` | `eos_id` | EOS token ID or `u32::MAX` if absent |
| `48..52` | 4 | `u32` | `unk_id` | UNK token ID or `u32::MAX` if absent |
| `52..56` | 4 | `u32` | `header_size` | Must equal `256` (also 8-byte aligns offset `56`) |
| `56..64` | 8 | `u64` | `total_file_bytes` | Exact file byte length (`>= 256`) |
| `64..96` | 32 | `[u8; 32]` | `canonical_vocab_sha256` | Canonical cross-format digest (section 3) |
| `96..192` | 96 | `[SectionEntry; 6]` | `section_table` | 6 entries of `{ offset: u64, length: u64 }` |
| `192..196` | 4 | `u32` | `header_crc32` | IEEE CRC-32 (`0xEDB88320`) over `[0..192]` concatenated with `[196..256]` |
| `196..200` | 4 | `u32` | `body_crc32` | IEEE CRC-32 (`0xEDB88320`) over payload bytes `[256..total_file_bytes]` (checked in `verify_full`) |
| `200..256` | 56 | `[u8; 56]` | `reserved` | Zero-filled; parser rejects any non-zero byte |

### Section table slots (`section_table[0..6]`)

Each `SectionEntry` is `#[repr(C)] struct SectionEntry { offset: u64, length: u64 }`
(16 bytes). Validation enforces:

- Non-empty sections have `offset >= 256`, `offset % 8 == 0`,
  `checked_add(offset, length) <= total_file_bytes`, pairwise non-overlap, and
  zeroed alignment padding bytes between consecutive sections.
- `section_table[0]` (`token_offsets`): `length == (vocab_size + 1) * 4`.
- `section_table[1]` (`token_bytes_blob`): `length == token_offsets[vocab_size]`.
- `section_table[2]` (`piece_hash_table`): `length == capacity * 16` where
  `capacity` is a power of two and `ordinary_piece_count < capacity` (strictly
  at least one empty sentinel slot so linear probing always terminates).
- `section_table[3]` (`merges`): `length == merge_count * 16`.
- `section_table[4]` (`special_tokens`): `length == special_count * 8`.
- `section_table[5]` (`reserved_section`): `offset == 0` and `length == 0` in v1.
  Prompt option codes (`DEC-01`) belong to `decision-profiles` and the prompt
  contract, never to the model-agnostic `.uvocab` file.

### Two-tier validation model (`.appex` vs `ModelPreparation`)

- **`UvocabView::from_bytes_header_only(&[u8])` (hot `.appex` startup, `O(1)`):**
  verifies `magic`, `format_version`, `header_size`, `header_crc32`, zero
  `reserved` bytes, `flags` reserved bits, section offsets/lengths/alignment/
  non-overlap, and power-of-two `piece_hash_table` capacity without paging in
  the entire 15.7 MiB payload (preventing ~1,000 cold `ru_majflt`). Every
  runtime lookup performs bounds-checked slice indexing (`clippy::indexing_slicing`).
- **`UvocabView::verify_full(&[u8])` (`ModelPreparation` / `decisions check`, `O(V + M)`):**
  additionally validates `body_crc32`, zeroed inter-section padding, monotonic
  `token_offsets`, `MergeRecord` sort + `rank` bijection `0..merge_count`,
  `piece_hash_table` integrity (`occupied < capacity`), `SpecialTokenRecord`
  reserved bits, and zero-alloc `canonical_vocab_sha256` recomputation.

## 2. Active section layouts

### 2.1 `token_offsets` and `token_bytes_blob` (sections 0 and 1)

`token_offsets` stores `vocab_size + 1` monotonically non-decreasing `u32` byte
offsets into `token_bytes_blob`, with `token_offsets[0] == 0` and
`token_offsets[vocab_size] == token_bytes_blob.len()`. Token `id`'s bytes are
`token_bytes_blob[token_offsets[id]..token_offsets[id + 1]]`.

For `algorithm_id = 1` (`tok-bpe-bytelevel`), ordinary pieces are stored in
GPT-2 ByteLevel UTF-8 encoding using the standard 256-entry bijection:

- Bytes `0x21..=0x7E`, `0xA1..=0xAC`, and `0xAE..=0xFF` map to their identical
  Unicode scalar values.
- The remaining 68 bytes (`0x00..=0x20`, `0x7F..=0xA0`, `0xAD`) map in ascending
  order to `U+0100..=U+0143` (e.g., ASCII space `0x20` maps to `U+0120` `'Ġ'`).
- Special tokens store their literal UTF-8 surface string (e.g., `<|im_end|>`).

### 2.2 `piece_hash_table` (section 2)

Static power-of-two open-addressed linear-probing table sized at compile time
with `capacity = next_power_of_two(ceil(ordinary_piece_count / 0.70))` (load
factor `<= 0.70`, guaranteed `occupied < capacity`, `MADV_RANDOM` hint on
`mmap`). **Membership invariant:** `piece_hash_table` indexes **ONLY ordinary
BPE vocabulary pieces** — it MUST exclude all `special_tokens` (literal UTF-8)
and synthetic `[PAD{id}]` slots so `encode_ordinary` can never emit special or
padding token IDs and UTF-8 specials can never collide with ByteLevel pieces.

```text
#[repr(C)] struct PieceHashSlot {
    hash: u64,     // FNV-1a-64 of piece bytes
    token_id: u32, // 0..vocab_size, or u32::MAX for empty slot
    _pad: u32,     // must be 0
}
```

Hash function is pinned **FNV-1a-64**:

- `offset_basis = 0xcbf29ce484222325_u64`
- `prime = 0x00000100000001b3_u64`
- For each byte `b`: `h = (h ^ (b as u64)).wrapping_mul(prime)`
- Initial slot index: `(h as usize) & (capacity - 1)`; probe linearly by `+1`
  mod `capacity`, comparing `slot.hash == h` and exact piece byte slice, and
  stopping on `slot.token_id == u32::MAX`.

### 2.3 `merges` (section 3)

```text
#[repr(C)] struct MergeRecord {
    left_id: u32,
    right_id: u32,
    rank: u32,      // 0-based BPE priority; bijection over 0..merge_count
    merged_id: u32, // resulting token ID (< vocab_size)
}
```

Records are sorted strictly ascending by `(left_id, right_id)` with unique keys
(Pass 2 deduplicates identical `(left_id, right_id)` keeping the smallest
`rank`), and `rank` forms a strict bijection over `0..merge_count` so BPE
tie-breaking is unambiguous. Hot-path BPE merge lookup uses zero-allocation
`O(log M)` binary search over this slice (`M = merge_count`). Every `left_id`,
`right_id`, and `merged_id` must be `< vocab_size`.

### 2.4 `special_tokens` (section 4)

```text
#[repr(C)] struct SpecialTokenRecord {
    token_id: u32, // index into token_offsets/token_bytes_blob (< vocab_size)
    flags: u32,    // bit 0:lstrip, 1:rstrip, 2:single_word, 3:normalized,
                   // bit 4:is_control (1=CONTROL, 0=USER_DEFINED e.g. <think>)
                   // bits 5..31 MUST be 0 (parser rejects non-zero)
}
```

Records are sorted in **longest-byte-length-first** order (tie-break: ascending
`token_id`) so `encode_template_with_specials` performs deterministic greedy
longest-match scanning without runtime sorting. `encode_ordinary` ignores all
entries in this section (`SpecialTokenMode::Forbid`, including both `CONTROL`
and `USER_DEFINED` tokens like `<think>`/`</think>`, matching HF
`encode(..., add_special_tokens=False)` on neutralized untrusted user text),
structurally preventing untrusted social-media text from emitting control or
reasoning-delimiter tokens.

## 3. `canonical_vocab_sha256` framing (`TOK-02` Tier 2)

`canonical_vocab_sha256` binds vocabulary semantics independently of file layout
(`total_file_bytes`, hash table capacity, or section offsets), producing the
exact same 32-byte digest across GGUF metadata, `tokenizer.json` (with
`--pad-to-vocab-size` when GGUF pads embedding rows), and `.uvocab` v1.

Because HF `tokenizer.json` does **not** carry `bos_id`, `eos_id`, `unk_id`,
`add_bos`, or `add_eos` (those live in `tokenizer_config.json` / GGUF), those
5 fields stay in the CRC-protected `.uvocab` v1 header (validated at Tier 1/2
against GGUF/config) and are **excluded** from the cross-source
`canonical_vocab_sha256` digest. Furthermore, hashing BPE merges in sorted
`(left_id, right_id)` order (matching section 3 directly) makes
`verify_canonical_sha256` on `UvocabView` **strictly zero-allocation (`0 B`)**.

- **Deterministic `pretokenizer_id` derivation table (GGUF -> header):**
  `tokenizer.ggml.pre` in `{"qwen35", "qwen2"}` maps to
  `(pretokenizer_id = 1, normalizer_id = 1 [nfc], byte_fallback = 0)`;
  `"gpt2"` maps to `(pretokenizer_id = 2, normalizer_id = 0 [none], byte_fallback = 0)`;
  `"llama-bpe"` maps to `(pretokenizer_id = 3, normalizer_id = 0 [none], byte_fallback = 0)`.
  `tokenizer.json` maps its JSON AST `pre_tokenizer` / `normalizer` identically
  per [`supported-tokenizers.example.yaml`](supported-tokenizers.example.yaml).
- **GGUF embedding-row padding rule:** when a GGUF file pads `tokenizer.ggml.tokens`
  beyond `tokenizer.json`'s deduplicated base + `added_tokens` length up to
  `n_vocab` (`<= embed_tokens.shape[0]`) with synthetic `[PAD{id}]` slots, the
  `tokenizer.json` canonical hasher accepts `--pad-to-vocab-size <n_vocab>` and
  appends identical `[PAD{id}]` slots for `id in len..n_vocab`.
- **Special-token flags excluded from canonical digest:** per-special
  `SpecialTokenRecord.flags` stay in section 4 (protected by `body_crc32`),
  while `canonical_vocab_sha256` hashes only the sorted `token_id` list.

Feed SHA-256 with the following little-endian, length-prefixed byte sequence:

1. Domain separator: `b"unpolar-vocab-v1"` (16 bytes).
2. Cross-source scalar tuple (`4 × u32`, 16 bytes): `algorithm_id`,
   `pretokenizer_id`, `normalizer_id`, `byte_fallback` (`flags & 1`).
3. Ordered tokens: `vocab_size: u32`, then for `id` in `0..vocab_size`:
   `piece_len: u32` followed by `piece_bytes[0..piece_len]`.
4. Merges (for BPE, sorted by `(left_id, right_id)` ascending — matching
   section 3 directly for `0 B` streaming verification): `merge_count: u32`,
   then for each merge: `(left_id: u32, right_id: u32, rank: u32,
   merged_id: u32)`. (For future Unigram models, `vocab_size` little-endian
   IEEE-754 `f32` score bit patterns replace merges.)
5. Specials (sorted by `token_id` ascending): `special_count: u32`, then for
   each special: `token_id: u32`.

### 3.1 `render_config_sha256` framing (`DEC-01` / `TOOL-01` golden fixture key)

Because `canonical_vocab_sha256` intentionally excludes `bos_id`, `eos_id`,
`add_bos`, `add_eos`, `add_dummy_prefix`, per-special `SpecialTokenRecord.flags`,
and the chat template (all of which affect exact rendered `token_ids`),
`DEC-01` (`unpolar-inference`) and `TOOL-01` (`unpolar-post-training`) key
frozen golden prompt fixtures by the 3-tuple `(decision_contract,
canonical_vocab_sha256, render_config_sha256)`
([ADR-0090](../adr/0090-decouple-from-basal-from-r2-onward.md)).

`render_config_sha256` is defined canonically over the compiled `.uvocab` v1
header and section 4 (produced by `compile_uvocab_streaming` in §5 from GGUF
metadata + `tokenizer.json` overlay when present) paired with the bundle's
`chat_template`. When a bundle ships both GGUF and HF tokenizer files
(`tokenizer.json` + `tokenizer_config.json`), admission (`TOK-02` Tier 2)
requires the fields below to agree across both sources and rejects mismatches.

Feed SHA-256 with the following little-endian, length-prefixed byte sequence:

1. Domain separator: `b"unpolar-render-v1"` (17 bytes).
2. Special-token config tuple (`5 × u32`, 20 bytes):
   - `bos_id`, `eos_id`: from `.uvocab` v1 header / GGUF
     `tokenizer.ggml.{bos_token_id,eos_token_id}` / HF `tokenizer_config.json`
     `bos_token`/`eos_token` (string or `{"content": ...}` resolved via
     `tokenizer.json`'s token-to-ID map); `u32::MAX` when absent.
   - `add_bos`, `add_eos`: `0` or `1`, from `.uvocab` v1 header / GGUF
     `tokenizer.ggml.{add_bos_token,add_eos_token}` / HF effective BOS/EOS
     behavior (`tokenizer.json` `post_processor` `TemplateProcessing` when
     present, otherwise `tokenizer_config.json` `{add_bos_token,add_eos_token}`;
     explicit `0` when absent across both; admission rejects if GGUF and HF
     effective behavior disagree).
   - `add_dummy_prefix`: `0` or `1`, from `.uvocab` v1 header flag bit 3 /
     GGUF `tokenizer.ggml.add_space_prefix` / HF `tokenizer.json` (Metaspace
     `prepend_scheme != "never"` or ByteLevel `add_prefix_space == true`);
     explicit `0` when absent (rejecting admission if GGUF and HF disagree).
3. Special-token flags (sorted by `token_id` ascending): `special_count: u32`,
   then for each record in `.uvocab` v1 section 4 (all `CONTROL` and
   `USER_DEFINED` tokens emitted by §5 — matching HF `tokenizer.json`
   `added_tokens` when overlay is present, or GGUF `tokenizer.ggml.token_type`
   `CONTROL`/`USER_DEFINED` with bits `0..3 = 0` when no `tokenizer.json`
   overlay exists): `(token_id: u32, flags: u32)` with bits `0..4` per §2.4
   and bits `5..31 == 0`. Admission rejects any bundle whose `tokenizer.json`
   overlay `SpecialTokenRecord.flags` disagree with `.uvocab` section 4.
4. Canonical chat template: `template_len: u32` followed by
   `template_bytes[0..template_len]`, where `template_bytes` is the UTF-8
   `chat_template` string with any leading UTF-8 BOM (`0xEF 0xBB 0xBF`)
   stripped and `\r\n` / `\r` normalized to `\n`. On a GGUF-only source, read
   GGUF `tokenizer.chat_template`; on an HF source, read standalone
   `chat_template.jinja` if present, otherwise `tokenizer_config.json`
   `chat_template` (if absent, `template_len = 0`; if HF `chat_template` is a
   list of named templates, select the `"default"` entry or reject admission
   if no unambiguous template is declared). When a bundle ships both GGUF and
   HF sources, their canonicalized `template_bytes` MUST be byte-identical
   (otherwise admission rejects the bundle). **Normative rendering rule:**
   both `unpolar-core` and `local-training` renderers MUST render from these
   exact canonicalized `template_bytes` (never raw unnormalized CRLF/BOM
   bytes), guaranteeing that equal `render_config_sha256` implies identical
   template inputs.

## 4. Hot-path zero-alloc normalization and BPE scratch

Hot-path tokenization operates on `UvocabView<'a>` (pure `&[u8]` slice view
verified by `Kani` and `Miri` in [FV-03](../r2-delivery/tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md))
and a caller-owned, reusable `&mut TokenizerScratch` (`UnpolarTokenizerScratch*`
across `unpolar-ffi`) pre-allocated once per worker outside `eval_item`:

- **Static NFC tables & pinned Unicode UCD:** Canonical Combining Class (`CCC`),
  canonical decomposition, and canonical composition tables are generated once
  from pinned **Unicode 15.1.0** (`Unicode-3.0` license in `licenses.yaml`,
  marked `linguist-generated=true` in `.gitattributes` for `SIZE-01`) into
  read-only `static` arrays inside `crates/unpolar-tokenizer` (zero heap alloc).
- **Sized buffers preventing NFC/prompt/heap overflow:**
  - `encode_ordinary`: accepts `<= 2,400 B` raw UTF-8 post text and allocates a
    `7,200 B` post-NFC buffer (accommodating worst-case 3× NFC expansion, e.g.,
    `U+1D160`/`U+0F73` adversarial fuzz inputs);
  - `encode_template_with_specials`: allocates `>= 8,192 B` input/NFC capacity
    to fit complete format-2 prompts (post + Polish 300-char question + 5×60-char
    answers + template);
  - **Pre-tokenizer (`qwen2`):** hand-written zero-alloc state machine
    implementing the normative Qwen2/Qwen3.5 regex over compact static Unicode
    General Category tables (handling `\s+(?!\S)` without backtracking regex
    crates);
  - **BPE merge engine:** doubly-linked symbol array (`Symbol { token_id, prev,
    next, alive }`, capacity `N = max_post_nfc_bytes`, `>= 8,192`) paired with
    an indexed binary min-heap (`N` slots, or lazy min-heap sized `3 * N`)
    keyed by `(rank, left_index)` for `O(N log N)` worst-case runtime and `0 B`
    hot-path heap allocation (verified under `strict-alloc-audit`).

## 5. Streaming compiler (`<= 16 MiB` working RAM)

`compile_uvocab_streaming` compiles authoritative GGUF metadata (with optional
`tokenizer.json` overlay for HF `SpecialTokenRecord.flags` + parity check) into
`.uvocab` v1 offline (`decisions compile-uvocab` / `decisions qualify` during
model release packaging) or inside containing-app `ModelPreparation` (never
inside `SafariWebExtensionHandler`). Working heap is capped at `<= 16 MiB` on
up to 262,144-token vocabularies (including 248,320-token `basal-omni-pico`:
`~8 MiB` `piece_hash_table` + `~3.8 MiB` in-place `sort_unstable` merges;
external spill handles `> 262,144` in R5):

1. **Pass 0 (ID scan, deduplication, and canonical ordering):** Stream
   `tokenizer.ggml.tokens` from GGUF (or `"vocab"` + `"added_tokens"` from
   `tokenizer.json`), collecting `(token_id, file_offset, byte_len)` records.
   Deduplicate identical `(token_id, content)` pairs appearing in both
   `model.vocab` and `added_tokens` (as produced by `pico-t/trim_vocab.py`);
   reject gaps, conflicting duplicate IDs, or out-of-range IDs.
2. **Pass 1 (sections 0, 1, 2 in file order):** Stream pieces in `0..vocab_size`
   order into the output temp file to emit Section 0 (`token_offsets`), zero
   alignment padding, Section 1 (`token_bytes_blob`), zero alignment padding,
   and Section 2 (`piece_hash_table`, indexing ordinary BPE pieces only);
   `mmap` sections 0–2 read-only.
3. **Pass 2 (sections 3, 4, digests, atomic publish):** Stream merges, resolve
   each `(left_str, right_str)` pair through the `mmap`ped `piece_hash_table`,
   deduplicate identical `(left_id, right_id)` pairs keeping smallest `rank`,
   sort in-place via `sort_unstable_by_key(|m| (m.left_id, m.right_id))` into
   Section 3, emit longest-match-sorted `special_tokens` (with `is_control`
   bit 4) into Section 4, compute `canonical_vocab_sha256`, `body_crc32`, and
   `header_crc32`, write the 256-byte header at offset `0`, `fsync`, atomically
   rename to `<model>.uvocab`, and validate via `UvocabView::verify_full`.

## 6. Reference oracle and pre-compiled release workflow

- **Single `TOK-01` reference oracle:** Pinned Hugging Face `tokenizers`
  (version pinned in [`supported-tokenizers.example.yaml`](supported-tokenizers.example.yaml))
  is the sole normative oracle for `TOK-01` token-ID parity across
  `basal-omni-pico`, `pico-t`, and all `tok-bpe-bytelevel` tokenizers. Any
  `llama_tokenize` divergence on NFD Polish sequences is logged as diagnostic
  context only (and `decisions check-parity` feeds post-NFC `token_ids` to
  `llama.cpp b12110` on NFD inputs).
- **Pre-compiled bundled-model release workflow (`ENG-05`, `ENG-05b`):**
  `github.com/bajor/unpolar-inference` compiles and publishes the deterministic
  `<model>.uvocab` v1 artifact directly inside each immutable model GitHub
  Release archive (recorded in `release.schema.json` v2 `blobs[]` with
  `uvocab_path`, `uvocab_sha256`, and `tokenizer_canonical_sha256`). In
  `github.com/bajor/unpolar`, `tools/repo fetch-artifact` downloads and
  verifies the pinned `uvocab_sha256` from `perf/bundled-models.lock.json`
  with **zero build-time dependency on compiling the `decisions` binary first**
  (avoiding circular CI bootstrapping in `model-artifact.example.yml`).
  `decisions compile-uvocab` remains available for offline reproducibility
  audits (`TOK-02` Tier 2) and R5 BYOM preparation; `.uvocab` bytes count
  inside `MODEL-02`, and `PreparationStamp.tokenizerDigest` binds
  `canonical_vocab_sha256`.

## Acceptance criteria

- `UvocabView::parse_layout_with_min_vocab<MIN_VOCAB>` (with `MIN_VOCAB = 256`
  in production and `MIN_VOCAB = 1` + mandatory `kani::cover!(res.is_ok())` in
  `kani-layout` so proofs are never vacuous) rejects every malformed header
  (`magic`, `format_version != 1`, `header_crc32`/`body_crc32` mismatch,
  non-zero `reserved` or padding, misaligned/overlapping sections,
  `occupied >= capacity`, duplicate/non-bijective `rank`, out-of-range IDs)
  with zero panics or UB (`Kani` + `Miri` + deterministic `cargo-fuzz` corpus,
  [FV-03](../r2-delivery/tasks/FV-03-uvocab-kani-fuzz-dti-tla-tcb01-and-engine-skill.md)).
- `compile_uvocab_streaming` compiles 248,320-token `basal-omni-pico` and
  40,000-token `pico-t` (including deduplicated `added_tokens`) within
  `<= 16 MiB` peak heap and matches GGUF and `tokenizer.json`
  (`--pad-to-vocab-size`) `canonical_vocab_sha256` bit-for-bit.
- `encode_ordinary` emits zero special or `[PAD]` token IDs on adversarial
  nested inputs (`<think>`, `<|im_end|>`), and `encode_into(&mut scratch)`
  allocates `0 B` on the hot path under `strict-alloc-audit` across 3× NFC
  expansion and full format-2 prompts.

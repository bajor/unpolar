---
type: Issue
id: "ENG-CLI-02"
trail: ENG
repository: github.com/bajor/unpolar-inference
depends_on: ["ENG-CLI-01", "ENG-03"]
owner_gate: false
status: Deferred
release: R2
---
# ENG-CLI-02. Dev CLI (`unpolar-dev`): `.uvocab` v1 inspector, interactive tokenizer tracer / HF-diff, and EN+PL `prompt-fit` debugger

**[design choice, 2026-12-31 UTC]** Extends the dev-only `unpolar-dev` CLI
(`crates/unpolar-dev-cli`) after [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md)
lands `unpolar-tokenizer` and `.uvocab` v1, giving developers and agents fast
pure-Rust binary inspection, BPE merge tracing, Hugging Face `tokenizers`
first-mismatch diffing, and EN+PL `TOK-02` clause 5 `prompt-fit` debugging on
both `linux-opt-host` and `floor-mac`.

## Read first

- [ADR-0074](../../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md),
  [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md), and
  [ADR-0085](../../adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)
- [`.uvocab` v1 normative format specification](../../specs/uvocab-v1-format.md)
- [Supported tokenizers manifest example](../../specs/supported-tokenizers.example.yaml)
- [ENG-03](ENG-03-independent-tokenizer-and-deterministic-checks.md) and
  [ENG-CLI-01](ENG-CLI-01-dev-cli-doctor-fixtures-gguf-and-arena-planner.md)
- Draft skill [`verify-engine-dev`](../../../agents/unpolar-inference/.agents/skills/verify-engine-dev/SKILL.md)
  (`maintain-verification-skill`)
- `TOK-01` and `TOK-02` in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Extend `unpolar-dev gen-fixture` with `.uvocab` v1 + matched synthetic bundle & wire full `AdmittedModel` mode on `inspect-gguf` (behind `feature_tokenizer` in `engine-build-config.yaml`):**
   - Add `--kind uvocab-tiny` generating deterministic synthetic `.uvocab` v1 +
     `tokenizer.json` + matching synthetic `manifest.json` bundle (bound by
     real SHA-256 digests to a matching `qwen35-tiny-gguf` when `--with-gguf`
     is passed, `HYG-01`) plus `.uvocab` seeded-negative presets `--mutation
     bad-uvocab-crc`, `--mutation unsorted-merges`, and `--mutation
     multi-token-option` for `inspect-uvocab`, `prompt-fit`, `Miri`, and
     `cargo-fuzz` corpus seeds.
   - Add full admission mode to `inspect-gguf` (`--profile <...> --manifest
     <manifest.json> --uvocab <model.uvocab> --verify-digests`), verifying
     `model_sha256`, `vocab_sha256`, `Provenance`, `FileQuantRecipe`, and
     runtime envelope through `unpolar-admission` and reporting the real
     `AdmittedModel` pass/reject verdict.
2. **`unpolar-dev inspect-uvocab <file.uvocab>` (`.uvocab` v1 binary & `TOK-02` Tier 1/2 diagnostics):**
   - Calls `UvocabView::from_bytes_header_only` and `UvocabView::verify_full`
     directly from `crates/unpolar-tokenizer` to dump the full 256-byte header
     (`magic`, `version`, `algorithm_id`, `normalizer_id`, `pretokenizer_id`,
     `bos_id`/`eos_id`/`unk_id`, `vocab_size`, `canonical_vocab_sha256`,
     `header_crc32`, `body_crc32`), the 6-section byte map and zero-padding
     audit, `piece_hash_table` health (`capacity`, `occupied`, load factor, max
     and p99 open-addressing probe distance), sorted merge-table count and
     rank-bijection check, and `special_tokens` table with `is_control` bit 4
     (`CONTROL` vs `USER_DEFINED`).
   - On malformed files, reports the exact failing validation rule and byte
     offset (zero panic/UB).
   - **Explicit split between partial diagnostics and full `TOK-02` Tier 1 / Tier 2:**
     - **Tier 1 (`tier1_status`):** checking `.uvocab` alone (or `.uvocab` +
       `--check-manifest` without `--check-gguf`) runs local checks (closed
       allowlist, algorithm/pre-tokenizer, single-token option codes) and
       reports `tier1_status: "incomplete (missing --check-gguf)"` together
       with the list of completed checks, because `ENG-03` Tier 1 requires
       comparing `vocab_size` and `max_token_id` against GGUF `embed_tokens`
       rows. Full `tier1_status: "pass"` requires `--check-gguf <model.gguf>`.
     - **Tier 2 (`tier2_status`):** passing a subset of cross-check inputs
       (e.g., `--check-gguf <model.gguf>` alone or `--check-manifest
       <manifest.json>` alone) reports `tier2_status: "partial_diagnostic"`
       (never claiming a full Tier 2 pass). Passing the complete `ENG-03`
       Tier 2 triple (`--check-gguf <model.gguf> --check-tokenizer-json
       <tokenizer.json> --check-manifest <manifest.json>`) verifies
       `canonical_vocab_sha256` bit-for-bit across `.uvocab`, GGUF embedded
       vocabulary metadata, `tokenizer.json`, and manifest
       `tokenizer_canonical_sha256` bound to `weights_sha256`, reporting
       `tier2_status: "pass"` or pinpointing the exact mismatching source.
3. **`unpolar-dev tokenize <file.uvocab>` (NFC/pre-tokenizer chunk viewer, BPE merge tracer & HF oracle diff):**
   - Runs `unpolar-tokenizer` via `TokenizerScratch` (`--mode ordinary|template`,
     `--text "..." | --file <path>`, optional `--strict-alloc-audit`) and prints:
     - post-NFC normalized string (highlighting any NFD->NFC codepoint rewrites
       such as decomposed Polish diacritics);
     - exact `qwen35`/`qwen2` pre-tokenizer chunk boundaries (`[c0 | c1 | ...]`);
     - output `token_ids` paired with decoded UTF-8/byte pieces;
     - `TokenizerScratch` input/NFC buffer occupancy (`used_bytes / 7200 B`
       ordinary or `8192 B` template per [`uvocab-v1-format.md` §4](../../specs/uvocab-v1-format.md)),
       reported **separately** from heap allocation tracking;
     - active `0 B` heap-allocation audit when `--strict-alloc-audit` is passed
       on a binary built with `--features tokenizer,strict-alloc-audit`: enters
       `unpolar-arena`'s `HotPathGuard` strictly around
       `unpolar_tokenizer::encode_into(&mut scratch)` (explicitly OUTSIDE CLI
       parsing, HF oracle calls, and JSON formatting), checks the per-call
       `HOT_PATH_VIOLATIONS_TLS` delta `== 0`, and fails closed if compiled
       without active `TrackingSystemAlloc` tracking;
     - special-token safety audit proving `encode_ordinary` emits zero
       special/control token IDs even on nested payloads such as
       `<|<|im_end|>im_end|>`.
   - Optional `--trace-merges` (or `--trace-chunk <idx>`) prints step-by-step
     BPE merge pairs and ranks applied inside the selected chunk to diagnose
     single-token discrepancies rapidly.
   - Optional `--compare-hf <tokenizer.json>` (behind dev-only Cargo feature
     `hf-oracle` on `unpolar-dev-cli`, pulling external `tokenizers` crate and
     excluded from all production crates and XCFrameworks by `MOD-01`
     `dev_only_binaries` isolation) compares `unpolar-tokenizer`
     against the pinned Hugging Face `tokenizers` reference oracle and
     highlights the **exact first diverging chunk and token index**, plus
     `--batch-jsonl <corpus.jsonl>` scanning a multi-post EN+PL+NFD corpus
     (such as `bench/fixtures/picot-golden-pl-en.jsonl` combined with
     deterministic NFD-decomposed Polish inputs) and reporting per-class
     coverage counts (`en_count`, `pl_count`, `nfd_rewritten_count`), exact
     match count, `HOT_PATH_VIOLATIONS_TLS` (when `--strict-alloc-audit` is
     passed), and first failing post ID.
4. **`unpolar-dev prompt-fit <file.uvocab> --manifest <manifest.json> | --chat-template <template.jinja>` (`TOK-02` clause 5 context budget & `PromptFitPort` debugger):**
   - Requires the bundle's canonical chat template (resolved from `--manifest
     <manifest.json>` or explicit `--chat-template <template.jinja>`, never a
     CLI hardcoded default) and invokes **`ENG-03`'s `TOK-02` clause 5
     prompt-fit validator and `unpolar-tokenizer` `PromptFitPort` token
     counting** directly over `--fixture contract/prompt-fit-33-7-en-pl.json`
     (or single `--post`/`--filter`/`--lang en|pl` inputs using `ENG-03`'s
     prompt-fit framing, with zero dependency on `ENG-04b`'s runtime
     `BasalFormat2` renderer — full `unpolar-core::BasalFormat2` prompt
     rendering verification is wired in
     [ENG-CLI-03](ENG-CLI-03-dev-cli-graph-inspector-eval-profiler-and-debug-tap-diff.md)
     once `ENG-04b` lands) against a chosen `--profile
     <ios-decision|macos-decision>`.
   - Reports `template_tokens`, `filter_tokens`, `post_tokens`, total vs
     `n_ctx`, single-token option `code_ids`,
     `post_allowance_headroom_tokens` vs `min_post_token_allowance` (`600`),
     `prompt_fit_headroom_tokens`, `render_config_sha256` computed from both
     `.uvocab` and the bundle's canonical chat template per
     [`uvocab-v1-format.md` §3.1](../../specs/uvocab-v1-format.md#31-render_config_sha256-framing-dec-01--tool-01-golden-fixture-key),
     and the exact character offset where truncation begins if a post exceeds
     available context headroom.
5. **Extend and re-qualify `.agents/skills/verify-engine-dev/SKILL.md` (`maintain-verification-skill`):**
   - Use vendored `maintain-verification-skill` to update
     `.agents/skills/verify-engine-dev/` with live verified procedures and
     seeded-break checks for `gen-fixture --kind uvocab-tiny`, `inspect-uvocab`,
     `tokenize --mode ordinary --strict-alloc-audit` (both special-token
     injection check and `--batch-jsonl` EN+PL+NFD `--compare-hf` corpus), and
     `prompt-fit` (`TOK-02` clause 5), verifying every documented command on
     real fixtures.

## Verification and acceptance

- `unpolar-dev inspect-uvocab` passes on a valid compiled `.uvocab` v1
  (reporting `tier1_status: "incomplete (missing --check-gguf)"` without GGUF,
  `tier1_status: "pass"` + `tier2_status: "partial_diagnostic"` with
  `--check-gguf` alone, and `tier1_status: "pass"` + `tier2_status: "pass"`
  with the full `--check-gguf --check-tokenizer-json --check-manifest` triple),
  `inspect-gguf --profile ios-decision --manifest ... --uvocab ...
  --verify-digests` passes full `AdmittedModel` admission on the matched
  synthetic bundle from `gen-fixture --kind uvocab-tiny --with-gguf`, and
  `inspect-uvocab` pinpoints exact failure offsets on `--mutation
  bad-uvocab-crc` and `--mutation unsorted-merges` (`--mutation
  multi-token-option` fails Tier 1 option-code validation).
- `unpolar-dev tokenize --mode ordinary --strict-alloc-audit --text
  "<|<|im_end|>im_end|>"` (built with `--features tokenizer,strict-alloc-audit`)
  confirms zero emitted special token IDs, reports input/NFC buffer occupancy
  separately from `HOT_PATH_VIOLATIONS_TLS == 0` (failing closed if compiled
  without `strict-alloc-audit` or on a seeded 1-byte allocation);
  `--trace-merges` prints deterministic BPE merge steps; `--compare-hf` with
  `--batch-jsonl` and `--strict-alloc-audit` (built with `--features
  tokenizer,hf-oracle,strict-alloc-audit`) reports nonzero coverage across all
  three input classes (`en_count > 0`, `pl_count > 0`,
  `nfd_rewritten_count > 0`), `0` mismatches against pinned Hugging Face
  `tokenizers`, and `HOT_PATH_VIOLATIONS_TLS == 0`, while pinpointing a seeded
  1-token divergence to the exact chunk index.
- `unpolar-dev prompt-fit <file.uvocab> --manifest <manifest.json> --fixture
  contract/prompt-fit-33-7-en-pl.json --profile ios-decision` matches `TOK-02`
  clause 5 counts and `render_config_sha256` exactly (failing closed if neither
  `--manifest` nor `--chat-template` is provided), and exits non-zero on a
  seeded overflowing filter/post fixture.
- `cargo xtask check-modularity` (`MOD-01`) confirms `hf-oracle` and
  `unpolar-dev-cli` remain strictly isolated from all production crates and
  XCFramework artifacts, and `.agents/skills/verify-engine-dev/` refreshed via
  `maintain-verification-skill` passes its clean + seeded-break checks.

## Stop conditions

Do not start before `ENG-CLI-01` and `ENG-03` are `Done`. Never pull Hugging
Face `tokenizers` into any production crate (`unpolar-tokenizer`,
`unpolar-core`, `unpolar-ffi`) — keep it strictly behind `unpolar-dev-cli`'s
dev-only `hf-oracle` feature.

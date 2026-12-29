# Machine-readable design examples

**[design choice, 2026-12-06 UTC; amended 2026-12-21 UTC and 2026-12-24 UTC]**
`modules.example.yaml` is the R5 registry shape, including compliant custom
dense model import and imported site documents
([ADR-0071](../adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)).
No release has a collection, sync, export, billing or Premium module
([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

These files show the shape of product-repository configuration. They are not
deployed. `null` values are filled by the bootstrap PRs in
[section 25](../25-roadmap.md).
The registry shows R5; `ci.example.yml`, `nightly.example.yml` and
`release.example.yml` declare `UNPOLAR_RELEASE: R1` (while `modules.example.yaml`
shows the R5 module closure). REL-01 requires generated steps and imports
to match `target_release` and `target_tier`, and rejects copying full-target
examples unchanged into R1 or R2.

- [Executable R1 delivery contract](r1-delivery-contract.yaml): task `001`
  machine-readable mapping of R1 core and Group I obligations, excluded later
  obligations, bootstrap gate introduction prerequisites, selection policy, and
  R1 UI defaults (companion prose in
  [r1-delivery-contract.md](../r1-delivery/r1-delivery-contract.md)).
- [Executable R2 delivery contract](r2-delivery-contract.yaml): machine-readable
  R2 engine-first release boundary, `065a`->R2 activation checklist, ordered R2
  tracks (`PERF-R2-01`..`REL-R2-01` + `O12`/`O14`/`O15`), gate activation matrix,
  and handoff state contract (companion handoff in
  [docs/r2-delivery/HANDOFF.md](../r2-delivery/HANDOFF.md)).
- [Authoritative consent and site-state freshness contract](state-freshness-contract.yaml):
  task `003` machine-readable reconciliation of authorization/revision ownership,
  lifecycle refresh mechanisms, disablement/withdrawal interleavings, separated
  extraction vs inference/dimming vs durable-write gates, aligned `SITE-01` /
  `LEGAL-01` / `PERF-06` message counts, and unverified task `023` Safari
  assumptions (companion prose in
  [section 6](../06-plugin-architecture.md#activation-on-a-page) and
  [section 7](../07-module-catalog-contracts.md#state-machines-and-side-effect-authority)).
- [Local device-lab and `devicectl` readiness record](device-lab-readiness.yaml):
  task `017a` privacy-safe local floor-device readiness (`floor-mobile`,
  `floor-mac`), shared OS lockfile canary, written Safari/Power Profiler manual
  procedures, and `017b`/`017c` CI runner delegations (companion runbook in
  [device-lab-readiness.md](../r1-delivery/device-lab-readiness.md)).
- [Module registry](modules.example.yaml): section 5.4.
- [Generated GitHub Actions CI workflow](ci.example.yml): section 24; passes
  YAML and `actionlint` validation.
- [Nightly workflow](nightly.example.yml), [release workflow](release.example.yml)
  and [model-artifact workflow](model-artifact.example.yml): section 24.1;
  each passes YAML and `actionlint` validation.
- [Sites repository GitHub Actions workflow](sites-ci.example.yml): section 20.9 and section 24; passes YAML and `actionlint` validation.
- [Inference repository R2 GitHub Actions workflow](inference-ci.example.yml): R2 `unpolar-inference` PR Stage B & Nightly CI pipeline (`plan`, `hygiene`, `policy-gate`/`policy-approval`, `ubuntu-latest` `MOD-01` modularity/clippy/test/trybuild/strict-alloc-audit + split `linux-kani`/`linux-miri`/`linux-fuzz-corpus`/`linux-tla` + target-scoped `ASan+UBSan` and `TSan -Z build-std`; `macos-26` XCFrameworks + CPU-only Swift sanitizers + `DEAD-01` Periphery; split `device-lab` `floor-mobile`/`floor-mac` + `aggregate` `PERF-13`/`TCB-01`; `tag-contract-version`); passes YAML and `actionlint` validation.
- [Site plugin manifest](plugin.example.json) and [generated site catalog](site-catalog.example.json): R1 bundled `plugin.json` (in `github.com/bajor/unpolar-sites`, `plugins/<id>/plugin.json`) and generated `shared/contracts/sites/catalog.json` (in `github.com/bajor/unpolar`, `GEN-01`) shapes, [section 6](../06-plugin-architecture.md#site-plugins).
- [Site document](site-document.example.json): the shape a user pastes to
  import a site in R5+, [section 6](../06-plugin-architecture.md#the-site-document).
  The app decodes it strictly, so a real document carries no other key. In R5+,
  the machine-readable format, validator, engine, `documents/`, and conformance
  fixtures are added to `github.com/bajor/unpolar-sites`
  ([ADR-0038](../adr/0038-site-plugins-repository.md),
  [ADR-0055](../adr/0055-inference-only-until-dss-2027.md),
  [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)).
- [Skills lock](skills.lock.example.json): section 21.
- [Performance budgets and caps](budgets.example.yaml): section 29.3; the
  product's peak handler footprint caps and budgets.
- [Decision profiles](decision-profiles.example.yaml): `contract/profiles.yaml`
  of `github.com/bajor/unpolar-inference`, sections 29.3, 29.4 and 30.2; the model
  artifact caps, runtime envelopes, engine ledger and engine peaks
  ([ADR-0037](../adr/0037-inference-repository.md)).
- [R2 modular engine build configurator](engine-build-config.example.yaml):
  declarative R2 target-profile build manifest (`ios-decision`, `macos-decision`,
  `macos-cpu-ref`, `windows-cuda`, `linux-cuda`) specifying `MOD-01` strict
  crate DAG modularity policy, pluggable backend adapters, selectable tokenizer
  engines, Single Vocab Ownership, iOS embedded Rust profile rules, 3-tier
  tokenizer compatibility checks, and `forbidden_links` verification (`BUILD-01`,
  `MOD-01`, `TOK-02`, [ADR-0074](../adr/0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md); R2 only, not used in R1).
- [R2 supported tokenizers manifest](supported-tokenizers.example.yaml):
  `contract/supported-tokenizers.yaml` of `github.com/bajor/unpolar-inference`,
  defining the closed R2 tokenizer allowlist (`tok-bpe-bytelevel`, `qwen35`/`qwen2`,
  Unicode 15.1.0 NFC), pinned Hugging Face `tokenizers` differential oracle,
  EN/PL/NFD/special-boundary vectors, and Tier 3 `contract/prompt-fit-33-7-en-pl.json`
  semantic prompt-fit checks (`TOK-02`, `ENG-03`; R2 only, not used in R1).
- [R2 engine configuration matrix](engine-perf-matrix.example.yaml): the device
  pool and every supported engine configuration (profile, backend, tokenizer,
  model, device), each measured against its own baseline under
  `perf/perf-matrix-baselines/` (`PERF-13`,
  [ADR-0076](../adr/0076-r2-engine-platforms-and-per-configuration-performance-matrix.md);
  R2 only, not used in R1).
- [R2 hardware TCB residual contract](hardware-tcb.example.yaml):
  `formal/hardware-tcb.yaml` of `github.com/bajor/unpolar-inference` (kept
  under `formal/` with `POL-01` protection so recalibrations never force a
  breaking `contract/VERSION` MAJOR bump), separating deterministic Static Arena
  memory (validated by `verify_plan`) from calibrated OS, driver, and upstream
  `ggml` kernel residuals enforced by blocking gate `TCB-01`
  ([ADR-0080](../adr/0080-r2-static-arena-tcb-accounting-and-pragmatic-formal-verification.md);
  R2 only, not used in R1).
- [R2/R3 formal same-model engine classification parity contract](engine-classification-parity.example.yaml):
  `formal/engine-classification-parity.yaml` of `github.com/bajor/unpolar-inference`
  (kept under `formal/` with `POL-01` protection outside `contract/`), defining
  blocking gate `CLASS-01` (`cargo xtask verify-classification` and local skill
  `verify-engine-classification`, card `CLASS-R2-01`): non-chaining comparison
  of R2/R3/R4 Rust engine builds against frozen `llama.cpp b12110` references
  (`floor-mac`, `floor-mobile`, `linux-x86_64`) on the exact same declared R1
  models (`basal-omni-pico`, `pico-t`), `100%` exact post-NFC `.uvocab` v1
  tokenization, non-degenerate finite sanity + reference-admitted EN/PL probes
  (`bench/fixtures/class-probes-pl-en.jsonl`), per-model and per-language
  (`overall`/`en`/`pl`) `0` `FilterGate.covers` flips outside the `0.01`
  threshold band + ground-truth non-inferiority (`Delta Accuracy`, `Delta F1`,
  `Delta Brier`, `Delta ECE`), 1/3/9-question `seq_copy` and sequential order
  invariance, `DebugTap` fault localization on frozen probes & `DEC-01`
  prompts, `code_tree_hash`-bound append-only reports under
  `docs/measurements/classification-parity/`, and 7 seeded negative proofs
  (`SEED-CLASS-01`..`SEED-CLASS-07`,
  [ADR-0096](../adr/0096-r2-r3-formal-engine-classification-parity-verification.md);
  R2–R4 declared models, not used in R1).
- [R2 Qwen3.5 GGUF and hybrid-graph contract](qwen35-gguf-contract.yaml):
  normative per-tensor `QuantFormat` (`Q6_K`, `BF16`, `Q8_0`, `Q5_K`, `Q4_K`, `F16`, `F32`) vs `FileQuantRecipe`, GGUF metadata (`qwen35.full_attention_interval`, `qwen35.rope.dimension_sections`) & 24-layer tensor catalog (18 GDN + 6 GQA), tied `token_embd.weight` fallback, verified Qwen3.5 operator sequence (unified 1-slot KV + 2-slot GDN, `NEOX` RoPE, pre-transformed `ssm_a`), `GDN dtype = F32` lock, centered-logit parity rule, and Metal `ggml_backend_synchronize` before `ggml_backend_tensor_copy` barrier (`ENG-04`, `ENG-04b`).
- [R2 `.uvocab` v1 binary format specification](uvocab-v1-format.md):
  normative 256-byte header with `header_crc32` + `body_crc32`, 1-file streaming layout (`Section 2 = piece_hash_table`, `Section 3 = merges`), `is_control` flag, unified `canonical_vocab_sha256` framing (excluding `bos/eos/unk/add_bos/add_eos`), pinned Unicode 15.1.0 NFC tables, fixed-capacity `&mut TokenizerScratch` (`7,200 B` / `>= 8,192 B`), pre-compiled `.uvocab` release provisioning, and Pass 0/1/2 streaming compiler (`ENG-03`, `ENG-05b`).
- [R2 `unpolar-ffi` C-ABI specification](unpolar-ffi-abi.md):
  canonical 13-code `UNPOLAR_STATUS_*` enum (including `BUFFER_TOO_SMALL`), full `#[repr(C)]` config/capabilities/runtime layouts, `UnpolarByteSource` with `struct_size`, `UnpolarTokenizerScratch*`, single-session 3-state `AtomicU8` lease, ObjC++ `.mm` `@try/@catch` + `GGML_ABORT` TCB boundary, non-actor `CancelFlag`, `SteadyStateArena` sizing formula (1-slot KV + 2-slot GDN), `UnpolarEngine` Swift wrapper, and `UnpolarReference.xcframework` packaging (`ENG-02`, `ENG-02a`, `ENG-04`, `ENG-04b`, `ENG-05`).
- [R2 autonomous hill-climbing guardrail & R3/R4 Linux host contract](opt-trial-guard.example.yaml):
  `perf/opt-trial-guard.yaml` of `github.com/bajor/unpolar-inference` (`OPT-GUARD-01`,
  `OPT-GUARD-R2-01`, `RULESET-R2-01`, [ADR-0094](../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md),
  [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)),
  defining `opt/*` anti-tamper forbidden paths, pre-run trial manifests, 4-tier
  verification (`bench-lock = 1`, `formal-lock = 2`), Ryzen 5 2600X / RTX 2060
  multi-track concurrency (`N = 4` OSIE analysis, `N = 3`/`N = 2` opt trials),
  `opt/linux-frontier -> main` Apple (`R3-07b`) & multi-OS (`R4-05`) promotion,
  and 3-repo documentation rules.
- [R2 cross-host physical device reachability contract](device-reachability.example.yaml):
  normative `DEV-REACH-01` (`DEV-REACH-R2-01`, [ADR-0095](../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md))
  matrix covering all `(executing_host -> target_device)` combinations
  (`floor-mac`, `linux-opt-host`, `floor-linux`, `floor-windows` ->
  `floor-mobile` `iPad Air M3`, `floor-iphone`, `floor-android`, etc.),
  Mac-vs-Linux `execution_host` dispatch verification, fail-closed status codes
  (`reachable_local`, `reachable_via_bridge:<host>`, `locked_busy`,
  `unreachable_offline`, `wrong_execution_host`, `host_cannot_drive_target`),
  and zero simulator/emulator substitution.
- [R2 `PERF-13` engine matrix record JSON Schema](perf-matrix-record.schema.json):
  normative schema for `PERF-13` / `HIST-01` measurement records (`record_stage: raw | scored`, required `device_model`, profile-conditional non-null TCB fields, split `malloc_zones` / `phys_footprint` stability deltas, 7-phase `PhaseTimingsUs`, and `mtl_current_allocated_mib`) (`PERF-R2-02`).
- [Memory ledger](memory-ledger.example.yaml): section 29.4; the product's
  entries plus the pinned engine's, at most each profile's cap in MiB ([ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
- [`pico-t` quantization and Polish vocabulary benchmark schema](picot-benchmark-golden.schema.json):
  card `071b` bilingual PL/EN golden evaluation record and exported JSON/Markdown
  report contract (`Q8_0` vs `Q5_K_M` vs `Q4_K_M`, [ADR-0072](../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)).
- [License register entries](licenses.example.yaml): section 14; read by LIC-01.
- [Signed release JSON Schema](secure-delivery.schema.json):
  normative version 1 release wire shape; protocol and semantic checks in
  [section 32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust).
  The `release` definition belongs to the model import contract, which the
  inference repository publishes. The dataset, snapshot and export shapes were
  removed with collection
  ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
  `model-artifact.example.yml` above is a pipeline, not an artifact manifest.

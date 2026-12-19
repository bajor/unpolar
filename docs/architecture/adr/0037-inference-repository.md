---
type: ADR
status: Proposed
amends: "0019 (all product code in one monorepo), 0022 and 0032 (where the decision runtime lives and, for the Mac, 0022's CPU backend and 0032's rejection of Metal before measurement) and 0036 (where the model import contract lives and what the training repository pins)"
amended_by: "0052 (what a tag is, how a pin moves and the engine peak as a bound), 0067 (HTTPS XCFramework binary distribution and SwiftPM/entire:// qualification), 0074 (R2 modular Rust core, single crates/ggml-sys, Rust PURE-01 #![no_std]+alloc, UnpolarEngine.xcframework via libtool -static, .uvocab v1 & C-ABI FFI contract)"
---
# ADR-0037: Inference is its own repository, a decision engine the app plugs in

**Amended on 2026-12-04 by [ADR-0052](0052-engine-releases-flow-into-the-app.md):**
every green merge to the inference `main` that changes a shipped path is a
DecisionKit release, a contract raise as a MAJOR; the product and the training
repository move their pins to each MINOR release on their own and to a MAJOR
one after a maintainer; and the declared engine peak is a bound that every push
is measured against on the floor devices. **Amended on 2026-12-10 by
[ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md) and on
2026-12-18 by [ADR-0074](0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md):**
while `DecisionKit` stays pinned by source tag through Swift Package Manager,
its compiled native engine slices (`LlamaRuntime`/`LlamaReference` in R1 per
`ADR-0067`, and `UnpolarEngine.xcframework` merging Rust `staticlib` +
`libggml*.a` + `libc++` via `libtool -static` in R2 per `ADR-0074`) are
distributed as checksum-pinned `.binaryTarget` XCFrameworks rather than source
builds inside the product app, superseding the binary-distribution rejection
below. The text below is kept as decided then.

## Context

[ADR-0032](0032-basal-runtime-prompts.md) put `BasalRuntime`, the Swift
implementation of basal's prompt format 2 over llama.cpp, inside the product's
`model-management` feature, and [ADR-0036](0036-separate-training-repository.md)
put the model import contract beside it in `shared/contracts/model-import/`.
Two costs followed. The training repository had to check out a whole product
commit to build the checker that `check` and `package` run. And a contract
version could be tagged only by the product's release pipeline, which runs
after the backlog tasks that need the tag.

**[user requirement, 2026-11-26]** The product owner asked for three things:

1. Inference for iOS and macOS in its own repository, "designed in a way that
   we just plug these things in".
2. The basal model "that matches size and license".
3. Simple inference to start with, on Apple's native inference libraries if
   any fit, improved over time.

Three facts, checked on 2026-11-26 and recorded in
[section 30.1](../30-inference-placement.md#301-facts-that-decide-it), decide
what that means today:

1. `basal-omni-pico` is still the only published basal model that is
   commercially usable and within the size caps. It is Apache-2.0 and was
   fine-tuned from `Qwen3.5-0.8B-Base`. No smaller basal model exists, the
   basal-1.x and basal-2.0 models descend from Bielik, which the register
   excludes, and the basal-omni mini models are about 6 GB.
2. No Apple-native runtime can run that model inside the Safari extension
   handler today. Its author publishes pico as safetensors and as one Q8_0
   GGUF file, with no Core ML or MLX export. Foundation Models is Apple's own
   model, not basal, it does not support Polish, and Apple rate-limits it for
   background processes on battery, which includes Safari extensions.
3. The Apple-native part that does apply is already used: Apple's Accelerate
   BLAS under llama.cpp on the CPU, which gave 1.9 to 2.8 times the speed on
   the floor iPad
   ([M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)).

Later the same day the owner asked whether `Julia-1`, a 144M-parameter
decision model, should run on iOS inside the extension's own JavaScript on
ONNX Runtime WebGPU. Its facts are in section 30.1 and the evaluation in
[section 30.3](../30-inference-placement.md#303-ios-and-ipados-profile-ios-decision).

**[user requirement, 2026-11-29]** The owner revised decision 2: R1 uses
Metal for inference on supported Macs, which are every Apple silicon Mac the
store admits ([ADR-0026](0026-app-store-device-restriction.md)), and keeps the
iPhone and iPad build Metal-free. The measured speed-up and footprint are
feasibility numbers, and the Mac build must pass real Safari handler checks
within the existing 730 MB Mac and 130 MB mobile footprint caps.

## Decision

**[user requirement, 2026-11-26; design choice where marked]**

1. **The model stays basal pico.** The Mac runs stock `basal-omni-pico` and
   iPhone and iPad run its vocabulary trim `pico-t`
   ([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)).
   REQ-BASAL-MODELS is unchanged.
2. **Simple inference first, with Metal on the Mac [design choice; Metal on
   the Mac: user requirement, 2026-11-29].** R1 runs one engine on both
   platforms: `BasalRuntime` over llama.cpp `b12110`, built from source with
   Accelerate BLAS, one sequence per decode and the item's state read once by
   copying the sequence
   ([section 30.2](../30-inference-placement.md#302-shared-design)). It is
   built once per platform:
   - **macOS:** `GGML_METAL=ON`, and `BasalRuntime` places every layer, the
     KV cache and the graph's operations on the Metal device, so the model
     work runs on the GPU.
   - **iPhone and iPad:** `GGML_METAL=OFF`, on the CPU. The Metal backend
     charges 74 to 76 MB of the 130 MB cap, and the iPad GPU path returned no
     first logits (30.1).

   The case for Metal on the Mac, 1.5 times the speed for 74 to 76 MB more
   footprint, is a feasibility measurement: the prebuilt XCFramework at
   `n_gpu_layers` 0, with only part of the graph on Metal
   ([M-2026-11-24](../measurements/2026-11-24-decision-runtime-spike/index.md)).
   It chooses the build and qualifies nothing. The Mac build qualifies only
   through the Safari handler checks of
   [section 30.4](../30-inference-placement.md#the-metal-build-in-the-safari-handler):
   GPU execution, peak footprint under the 730 MB cap, latency, and
   agreement with a Metal-free CPU reference build of the same source. This
   replaces the 2026-11-26 answer that the Mac takes no Metal in R1. Core ML
   and MLX are not in R1. Each can be added later as another engine behind
   the same interface, once it runs a basal model, passes the same checks and
   has its own device measurement. The first candidate for such an engine is
   Julia-1 on Core ML for iPhone and iPad, which also needs the owner's
   decision on REQ-BASAL-MODELS (30.3).
3. **The repository [design choice].** `et/unpolar/unpolar-inference`, on
   Entire, public, Apache-2.0, in Swift with the pinned llama.cpp source. It
   holds:
   - **`DecisionKit`**, one Swift package. Its pure products are
     `DecisionContract` (typed questions, answer distributions, the model
     tuple, the manifest, the runtime envelope, the preparation stamp and the
     `DecisionEngine` protocol) and `ModelAdmission` (`ArtifactValidation`,
     the release schema and its signature check, and the register of basal
     bases). Its effectful products are `BasalRuntime`, whose format-2 rules
     are pure functions and whose llama.cpp calls are an adapter, and
     `ModelPreparation`, which the containing app runs.
   - **The model import contract** in `contract/`, with its `VERSION`: the
     manifest and release schema, the allowed derivations, the basal register,
     the format-2 conformance fixtures, and `profiles.yaml` with each
     profile's model artifact cap, runtime envelope, engine memory ledger and
     engine peak.
   - **The `decisions` command for macOS:** `serve` exposes the runtime as
     `/v1/systemone` for `basal-selfcheck` (DEC-01), and `check` runs the
     device checks on a release and writes a report bound to its tuple hashes
     and the contract version.
   - **`bench/`:** the decision-runtime harness, with a minimal containing app
     and Safari extension so that it measures the engine in a real extension
     handler process, and the engine's measurement records.
4. **How it plugs in [design choice].**
   - The product depends on DecisionKit through Swift Package Manager, pinned
     to one tag of the inference repository; `Package.resolved` records the
     exact revision and is protected. `content-filtering` keeps its
     `InferencePort`, and `model-management` provides it by calling a
     `DecisionEngine`. No product target links llama.cpp or holds a format-2
     rule.
   - The training repository's `model-import.lock.json` pins a tag of the
     inference repository instead of a product commit, and `check` builds
     `decisions` from that tag. Model checks need no product checkout. The
     product commit that the training repository still needs, for the REQ
     table and from R3 for the redactor and the dataset schema, is pinned in
     its `product.lock.json`
     ([section 20.7](../20-enforcement.md#207-the-training-repository)).
   - A new engine plugs in as a new DecisionKit release: it adds a `runtime`
     value, its envelope and its ledger to the contract. The product takes it
     by moving its pin, and the moved pin runs the device checks of the new
     tag on the bundled defaults.
   - The inference repository tags each contract version itself, when the
     change that raises `VERSION` merges to its `main`, independently of any
     app release.
5. **The app still decides [design choice].** Importing a model needs neither
   repository. The app runs the `ModelAdmission` of the DecisionKit version it
   was built with, on the device (MODEL-03). A contract change reaches devices
   only when the product moves its protected pin and ships an app, so neither
   a producer nor a fork can widen what a device accepts.
6. **Who owns which performance fact [design choice].** The inference
   repository owns the model artifact caps, the runtime envelope, the engine's
   memory ledger, its measured engine peak and the measurements behind them.
   The product owns the handler's peak footprint cap per platform, its own
   ledger entries (handler baseline, result cache, redactor and capture
   tokenizer), the per-item latency budget, `max_active_filters` (gone since
   [ADR-0045](0045-one-filter-per-domain.md): a page asks one filter), and the
   collection, scroll and energy budgets. PERF-03 in the product adds the
   pinned profile's engine peak to its own entries
   ([section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping)).
7. **What stays in the product.** Everything the user sees or that belongs to
   the app's state: import through `ModelArtifactSource`, trust and key
   enrollment
   ([section 32.4](../32-secure-training-model-delivery.md#324-signed-release-and-trust)),
   installation and activation (32.5), choice and rollback per platform,
   provenance screens, the memory guard and the governor, the serial executor
   in the handler, the probability cache, the filter gates and presentation.
8. **One trail may span the repositories**, with one change per repository
   ([section 17](../17-entire-architecture.md)). R1 depends on this
   repository, because the engine ships in R1.

Rejected:

- **Keeping inference in the monorepo.** The owner asked for the split, and it
  removes the training repository's need for a product checkout.
- **Moving the engine and leaving the contract in the product.** The
  contract's checks are the engine's code: `ArtifactValidation` decides what
  the engine can load, and DEC-01 runs the engine. Splitting them would put a
  dependency cycle between two repositories.
- **Putting the contract in the training repository.** Rejected in ADR-0036
  for the same reason as before: the producer would define what the app
  accepts.
- **An Apple-native engine in R1.** No basal model has a Core ML or MLX
  export, no conversion of pico's Gated DeltaNet layers to Core ML has been
  built or measured, Foundation Models is not basal and has no Polish, and
  MLX was already rejected for the Mac because it wires weights that cannot
  be swapped ([section 30.4](../30-inference-placement.md#304-macos-profile-macos-decision)).
  Decision 4 is how one arrives later.
- **Inference in the extension's JavaScript, for example Julia-1 on ONNX
  Runtime WebGPU.** The iOS background is non-persistent and a JavaScript
  engine keeps its whole model in its own memory, WebGPU in a Safari extension
  context is unverified, the GPU paths were slower than the CPU on the floor
  iPad, and the memory guard, governor and recovery live in the native handler
  (30.3). Julia-1 itself stays a candidate, on Core ML in the handler.
- **A Metal-free Mac in R1**, the 2026-11-26 version of decision 2. One build
  for both platforms was simpler, but the owner chose Metal on the Mac on
  2026-11-29, and the 730 MB Mac cap holds the 74 to 76 MB the backend
  charges. The Metal-free Mac build stays as the CPU reference that the Metal
  build must agree with.
- **Metal on iPhone and iPad.** Its fixed charge alone is 74 to 76 MB of the
  130 MB cap, and on the floor iPad the GPU path returned no first logits
  (30.1).
- **Publishing DecisionKit as a signed binary.** *(Superseded for native engine
  slices by [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md)
  in R1 and [ADR-0074](0074-r2-modular-rust-engine-pluggable-backends-and-tokenizer.md)
  in R2: `DecisionKit` stays a source-pinned Swift package, while its compiled
  C++/Rust engine libraries ship as checksum-pinned `.binaryTarget`
  XCFrameworks.)* New signing and distribution
  work for one package, when a source pin works for Swift Package Manager in
  the product and for `swift build` in the training repository.

## Consequences

- [ADR-0019](0019-product-monorepo.md) keeps the monorepo for the app. Its
  reason, message contracts that cross Swift and TypeScript, does not apply
  to this boundary, which is Swift only.
- ADR-0036 decisions 3 and 4 change: the import contract is published by the
  inference repository and pinned by the product and by the training
  repository, and MODEL-08 is rewritten for that. Its decision 5, that the
  app's refusal is the only gate that matters, stands.
- The gate catalog gains stage `I` and
  [section 20.8](../20-enforcement.md#208-the-inference-repository). DEC-01,
  TOK-01, PERF-08 and the contract cases of MODEL-01, MODEL-03, MODEL-04,
  MODEL-05, DEC-02 and BUDGET-03 run in the inference repository. The product
  keeps MODEL-02, the device cases of MODEL-03, MODEL-06, MODEL-07, PERF-01 in
  its own handler, PERF-03 and DEC-02's activation case, and reruns the
  pinned `decisions check` on its bundled defaults whenever the pin moves.
- The memory ledger is split in two, and the product's `perf/budgets.yaml`
  no longer holds the envelope or the model caps (section 29).
- The inference repository builds three runtimes from the one source pin and
  records each binary's digest in the contract: the Mac Metal build and the
  iOS Metal-free build, which ship, and a Metal-free Mac build that only
  `decisions check` runs as the CPU reference (30.2). The Mac engine ledger
  gains the Metal backend and the first use of the weight mapping by the GPU
  (29.4).
- The pinned Metal backend keeps the mapped weights in a residency set after
  each decode, and whether that wires them, which is why MLX was rejected, is
  unmeasured (30.2). The wired-memory row of the 30.4 checks decides it.
- A requirement portion delivered by the inference repository is covered by
  its tagged tests. The product's TRACE-01 reads those tags at the revision
  `Package.resolved` pins and checks them against its own REQ table, so the
  inference repository needs no product pin.
- Building the app fetches two repositories through Swift Package Manager.
  Buildkite agents fetch the pinned tag with the same Entire credentials they
  use for the product.
- The decision-runtime harness gets a versioned home and an owner, and the
  engine's qualifying tier no longer waits for the product's filter and import
  work, because it runs in the inference repository's own harness.

## Verification

Gates MODEL-08 (rewritten), MODEL-01, MODEL-03, MODEL-05, DEC-01, DEC-02,
TOK-01, PERF-01, PERF-03, PERF-08, BUDGET-03, TRACE-01, LIC-01 and OSS-01 in
[section 20](../20-enforcement.md#203-gate-catalog). Specification:
[section 5.1](../05-monorepo.md#51-repository-set),
[section 30.2](../30-inference-placement.md#302-shared-design) and
[section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping).
Delivery: group I of the [R1 backlog](../r1-delivery/README.md).

---
type: Architecture View
status: Proposed
---
# 30. Inference profiles: which model runs where

**[user requirement, 2026-11-20; design choice, partly measured]** Inference runs inside the Safari native extension handler on iOS/iPadOS and inside a persistent macOS XPC service (`app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) on macOS, through one shared interface and one runtime of basal's prompt format 2, with two platform profiles of the same basal model family: stock `basal-omni-pico` on Mac (30.4) and a model derived from it with the same architecture on iPhone and iPad (30.3). The app asks the model the user's own filters at run time ([ADR-0033](adr/0033-user-filters-with-gates.md)): no question is baked
into a model, and the item text is not shortened for speed
(REQ-RUNTIME-PROMPTS, REQ-BASAL-MODELS, [ADR-0032](adr/0032-basal-runtime-prompts.md)).
Only the Mac model is trained; the iPhone and iPad model is derived from it
([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)).
**[user requirement, 2026-11-26; design choice]** The runtime and the model
import contract live in their own repository, `github.com/bajor/unpolar-inference`,
as the `DecisionKit` package that the app and the training repository pin by
tag; R1 starts with the simplest engine that runs the chosen model, and other
engines plug in later behind the same interface
([ADR-0037](adr/0037-inference-repository.md)).

**Evidence.** [M-2026-11-11](measurements/2026-11-11-extension-model-load/index.md)
loaded pico on all three floor devices inside the handler, with synthetic
inputs: it ran on the Mac and did not fit iPhone or iPad. The evaluation of
the basal engine and models is
[research 2026-11-20](research/2026-11-20-basal-on-apple-devices.md).
Format-2 requests have since run on all three floor devices, in app
processes ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md),
[M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)), and `33.4`
passed feasibility inside the real `SafariWebExtensionHandler` on the required
mobile floor (`iPad Air M3`,
[M-2026-12-09](measurements/2026-12-09-review-measurements/index.md));
the production Swift `BasalRuntime` qualification on `floor-mobile` + `floor-mac`
waits for card `078` in 30.10.
Only the floor devices are measured
([section 29.5](29-device-performance.md#295-device-coverage)).

**Related.** Caps and validation: [section 29](29-device-performance.md).
Earlier research: [2026-11-11](research/2026-11-11-local-inference-profiles.md).
Decision records: [ADR-0022](adr/0022-inference-placement.md),
[ADR-0023](adr/0023-device-coverage-and-model-caps.md),
[ADR-0025](adr/0025-one-training-derived-ios-model.md),
[ADR-0026](adr/0026-app-store-device-restriction.md),
[ADR-0032](adr/0032-basal-runtime-prompts.md),
[ADR-0033](adr/0033-user-filters-with-gates.md),
[ADR-0037](adr/0037-inference-repository.md).

## 30.1 Facts that decide it

| Fact | Evidence | Consequence |
|---|---|---|
| The mobile handler limit is 180.00 MiB (188,743,680 B), enforced by `per-process-limit` kills; the Mac kernel reports 1,000.00 MiB but did not kill at 2,052 MiB | **[measured]** [M-2026-11-11](measurements/2026-11-11-extension-model-load/index.md), [M-2026-11-10](measurements/2026-11-10-extension-memory-probe/index.md) | Caps in section 29.3 (binary MiB, ADR-0072): iOS 124 MiB (`< 115 MiB` real-load gate), macOS XPC service 730 MiB |
| Read-only mapped weights charge under 0.5 MB, even for the 812 MB pico file; copied weights charge their full size | **[measured]** M-2026-11-11 | Weights are always mapped (29.4); model file size is not the memory problem |
| pico as published does not fit iOS: every iPhone run was killed; iPad runs sat at 137 to 176 MB right after load in every configuration tried (`n_ubatch` 128 to 512, `n_ctx` 1,024 and 2,048), and the one completed run grew to 182 MB in prefill. llama.cpp logged a compute buffer of 497 MiB at `n_ubatch` 512 and 124 MiB at 128, a 24 MiB KV cache at `n_ctx` 2,048 and 19.27 MiB of recurrent state per sequence | **[measured]** M-2026-11-11 | pico as published does not fit iOS |
| The footprint after load is the Metal backend plus the vocabulary, not a logged buffer. Metal charges `70.6–72.5 MiB` even at `n_gpu_layers` 0 and is removable only by building llama.cpp without it; the vocabulary charges ~`0.28 KB` per kept token, so `68.7 MiB` for pico and `14.02 MiB` for `pico-t`. Loading only pico's vocabulary costs `143.4 MiB`, above the `124 MiB` iOS cap by itself | **[measured]** [M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md) | The iOS profile needs both a Metal-free build (30.2) and a smaller vocabulary (30.3); this supersedes the earlier unexplained residue |
| The compute reservation is sized for a whole micro-batch of full-vocabulary logits and is controlled by `n_outputs_max`, which defaults to `n_batch`: 503.0 MiB at `n_ubatch` 512, and 60.0 MiB when it is set to `n_seq_max`. The reservation is virtual, so cutting it did not move the measured peak, and a value below `n_seq_max` aborts the process | **[measured]** M-2026-11-24 | `n_outputs_max` is part of the envelope (30.2), and PERF-08 rejects a value below `n_seq_max` |
| GPU paths on iPad: Core ML GPU units reached 124 to 187 MB and ran slower than CPU; llama.cpp Metal selected the GPU but returned no first logits | **[measured]** M-2026-11-11 | GPU is forbidden on iOS (PERF-08) |
| "Safari extensions run in the background" (Apple engineer, about Foundation Models rate limits, which apply while the device is on battery and the process runs in the background) | **[verified]** [Apple Developer Forums](https://developer.apple.com/forums/thread/789788) | Background restrictions may apply to the handler; every request must work after a cold start (30.6). Foundation Models would be rate-limited in the handler on battery |
| On iOS the containing app is usually not running while its extension runs, and the extension cannot call it | **[verified]** [App Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/ExtensionOverview.html) | No app-hosted inference on iOS |
| `basal-omni-pico`: Q8_0 GGUF 811,843,104 bytes, Apache-2.0, base Qwen3.5-0.8B-Base (Apache-2.0), Polish and English; 24 layers (18 Gated DeltaNet, 6 attention), hidden size 1,024, tied embeddings, `"prompt": 2`. basal-2.0 models descend from Bielik v3, whose terms forbid processing personal data ([register](14-licensing-strategy.md#commercial-use-register)); the next basal-omni size, 1.0-mini, is 6,172 MB at Q6_K | **[verified]** [pico at `f5984597`](https://huggingface.co/Remek/basal-omni-pico/tree/f598459767ba6c7a1a911ba839011fe49f10957f), [pico GGUF at `f13a8cd5`](https://huggingface.co/Remek/basal-omni-pico-GGUF/tree/f13a8cd528e446dc705131373371e0755e3ad1cf) | pico is the only commercially usable basal model for the Mac cap, and the parent of the iOS model |
| A basal model answers questions and answer options written in the request, per call, with a probability per option; the state comes before the question, so the prompts of several questions share the state's tokens | **[verified]** [basal README and FORMAT2.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/FORMAT2.md) | The app asks the user's filters at run time and reads the state once per item (30.5) |
| The basal engine is a Python server (PyTorch, MLX or llama-cpp-python); it publishes prompt format 2 as a runtime contract with 43 test requests, and `basal-selfcheck` with a llama.cpp reference for pico Q8_0 | **[verified]** [research, 3](research/2026-11-20-basal-on-apple-devices.md#3-can-the-basal-engine-run-on-the-devices) | The app implements the contract in Swift and is verified against the engine (DEC-01) |
| For pico on llama.cpp, several sequences in one `llama_decode` returned non-finite logits (300 of 300 prompts at 16 per decode, 0 of 300 at one) | **[verified]** basal `engine.py`, `GGUFBackend` | One sequence per `llama_decode` (PERF-08) |
| basal breaks every special token written in request text with a zero-width space, so page text cannot close the user turn | **[verified]** basal WHATS_NEW 2.5.4 and `prompt.py` | The Swift renderer does the same (DEC-01) |
| No published basal model fits the iOS handler; basal announces a 2.0 nano for later | **[verified]** basal README | The iOS model is derived from pico until a basal model fits (30.3) |
| On 2026-11-26 the author publishes 53 basal model repositories, and the smallest is still `basal-omni-pico` at 0.8B parameters; the README plans "the final 2.0 family nano / mini / max / ultra" for later. The basal-1.x and basal-2.0 models are fine-tuned from Bielik, and the basal-omni mini models are about 6 GB | **[verified, 2026-11-26]** [author's model list](https://huggingface.co/models?author=Remek&search=basal) and [basal README](https://github.com/rkinas/basal) at v2.8.1 | pico is still the only basal model that meets both the size caps and the license rule, and the owner chose it on 2026-11-26 ([ADR-0037](adr/0037-inference-repository.md)) |
| pico is published as safetensors and one Q8_0 GGUF file, `basal-omni-pico-Q8_0.gguf`, plus a copy with LM Studio metadata; the author publishes MLX exports only for larger basal models and no Core ML export of any | **[verified, 2026-11-26]** [pico GGUF files at `f13a8cd5`](https://huggingface.co/Remek/basal-omni-pico-GGUF/tree/f13a8cd528e446dc705131373371e0755e3ad1cf), basal README | No Apple-native runtime can load a published pico file; R1 runs llama.cpp with Apple's Accelerate BLAS (30.2) |
| `SupersonicLabs/Julia-1`, published 2026-09-25: a 144.3M-parameter decision model, not a text generator, built on `jhu-clsp/mmBERT-small` (MIT, a ModernBERT encoder of 22 layers, hidden size 384 and a 256,000-token Gemma 2 vocabulary, trained on "over 1800 languages") with a two-layer decision head. It takes a state and typed questions, `noul`, `choice` or `score` with 2 to 20 options of at most 48 tokens, supplied at run time, and returns "full softmax probabilities"; the card states no calibration, names no training data and does not list Polish. Weights Apache-2.0, 577 MB at float32; an ONNX export in a separate repository is said to run on ONNX Runtime WebGPU; no Core ML export; an 8,192-token combined input limit | **[verified, 2026-11-26]** [card at `9c4e0c58`](https://huggingface.co/SupersonicLabs/Julia-1/tree/9c4e0c5870f7841fb74a23033eab723b3fea7bd7), [mmBERT-small card](https://huggingface.co/jhu-clsp/mmBERT-small); its `provenance.json` and the ONNX repository are unread | A Jev-type candidate for a second iPhone and iPad engine on Core ML (30.3); not basal (REQ-BASAL-MODELS) |
| WebGPU shipped in Safari 26 on macOS, iOS, iPadOS and visionOS; no source states that it is available to a Safari web extension's background or service worker on iOS, and ONNX Runtime reports its WebGPU and WebAssembly backends unavailable in a Chrome extension service worker | **[verified]** [WebKit, Safari 26.0](https://webkit.org/blog/17333/webkit-features-in-safari-26-0/), [onnxruntime issue 20876](https://github.com/microsoft/onnxruntime/issues/20876); the Safari extension case is **[assumption]** | Inference in the extension's JavaScript is not an R1 route (30.3) |
| Apple Intelligence, which Foundation Models needs, supports English, Danish, Dutch, French, German, Italian, Norwegian, Portuguese, Spanish, Swedish, Turkish, Vietnamese, Chinese (simplified and traditional), Japanese and Korean, with the device and Siri language set to the same one; Polish is not listed | **[verified, page dated 2026-11-05]** [Apple support](https://support.apple.com/en-us/121115) | Foundation Models cannot answer Polish filters, and it is not a basal model |

## 30.2 Shared design

```text
Legend: --> call or message; [ ] component; { } platform-specific part;
        everything between the two ==== lines comes from the pinned
        DecisionKit tag of github.com/bajor/unpolar-inference (ADR-0037).

[content script of the active tab, page visible]
                          |  items with the activation token
                          v
[background: active-tab scheduler, bounded visible-first queue, at most
 2 messages outstanding per activation, Supersede on every tab switch,
 replies of an earlier activation discarded]
                          |  sendNativeMessage (bounded batch, token)
                          v
     [native handler: InferencePort on one serial model executor;
      cached items answered at once, earlier-activation items skipped]
                          |  model-management calls a DecisionEngine
==========================|=========================================
                          v
     [BasalRuntime: format-2 prompt per asked filter, the state read
      once per item, one sequence per llama_decode]
                          |
            +-------------+--------------+
            v                            v
 {iOS: ios-decision model,      {macOS: macos-decision model,
  llama.cpp CPU, Accelerate}     llama.cpp Metal GPU, Accelerate}
            |                            |
            +-------------+--------------+
==========================|=========================================
                          v
      [FilterObservation per item and filter] --> [pure Swift policy:
                          |                        filter gates, reveal]
                          v
       [generation-bound presentation commands] --> [content script]
```

- **One interface.** `InferencePort` is defined by `content-filtering` and provided by `model-management` over `unpolar-inference`'s policy-free `DecisionEngine.withStateSession(stateText: String, maxStateTokens: Int, modelTuple: ModelTuple) { session in session.ask(question: PromptQuestion) -> FilterObservation }` (keeping `BoundedItem` and `SiteId` out of `unpolar-inference`). `InferencePort` exposes `withPrefilledState(item: BoundedItem, siteId: SiteId, maxStateTokens: Int, modelTuple: ModelTuple)` (adapting to `stateText` with no fixed `language:` parameter), `model-management` keeps `depends_on: [shared-contracts]` (`DEP-01`), and `content-filtering` orchestrates active `DomainFilter` questions, calling `FilterGate.covers` after each `ask(...)` and building `ItemDecision[]` ([section 7](07-module-catalog-contracts.md#important-boundaries)). Policy, presentation, caching, capture and the JavaScript side are identical on both platforms.
- **One runtime [design choice].** `BasalRuntime` implements basal's
  prompt format 2 ([FORMAT2.md at `50ce7997`](https://github.com/rkinas/basal/blob/50ce7997520b336e214d6f916aa3e0e4ed83cdc7/docs/FORMAT2.md))
  over the pinned llama.cpp XCFramework: the model's own chat template (for
  pico, no BOS token and an empty think block after the assistant header)
  and system message, the language rule, the zero-width-space neutralization of special
  tokens, the option codes and their single-token check at load, the float32
  readout of the codes at the last position, the temperatures of the
  calibration file and the `noul`, `choice` and `score` answers. It is the
  same Swift code on both platforms and is verified against the basal
  engine (DEC-01). It is part of DecisionKit in the inference repository:
  the format-2 rules are pure functions and the llama.cpp calls are an
  adapter. `model-management` adapts DecisionKit's `DecisionEngine` to
  `content-filtering`'s `InferencePort`, and composition wires it
  ([section 4](04-component-architecture.md)).
- **Engines plug in [design choice, 2026-11-26].** `DecisionEngine` is the
  only interface the app calls: load a prepared tuple within its envelope,
  decide one item's typed questions, report the footprint, and unload. R1 has
  one engine, `BasalRuntime` on llama.cpp. A model's manifest names its
  `runtime`, and the app refuses a runtime that its pinned DecisionKit does
  not contain (MODEL-03). A later engine, for example Core ML or MLX once a
  basal export or a measured conversion exists, arrives
  as a DecisionKit release with its own envelope, ledger and device
  measurement, and the app takes it by moving its pin
  ([ADR-0037](adr/0037-inference-repository.md)).
- **Profile manifest.** Each model artifact carries a manifest: `profile`
  (`ios-decision` or `macos-decision`), the basal directory files
  (`basal.json` with `"prompt": 2`, tokenizer, chat template, calibration
  file with its option orders), the model GGUF digest, the lineage
  (`basal_base_sha256`, the digest of any adapter fused into the weights, and
  for a derived model `derived_from` and its derivation record digest), artifact bytes and
  digest, the ledger load increment, runtime and the envelope shapes it
  supports. `ArtifactValidation`, in DecisionKit's `ModelAdmission`, rejects
  a manifest whose bytes exceed the
  profile cap (MODEL-03), whose profile does not match the platform, whose
  lineage does not end at a registered basal base, or whose contract fields
  are missing or contradict the files (MODEL-03, MODEL-04, DEC-02).
- **One tokenizer per tuple [design choice].** The tokenizer files named in
  the tuple are the only tokenizer used with that model: in training,
  derivation, benchmarks and on the device, with the same bytes and digest.
  On the device llama.cpp tokenizes; basal's engine uses the Hugging Face
  tokenizer, and TOK-01 proves identical token IDs. For `pico-t` this is the
  trimmed tokenizer that the trim step writes (8.10); a model trained or
  distilled with another tokenizer is a different model.
- **Profile selection** happens at runtime from capability and measurement,
  not from a device list: iOS always uses `ios-decision`; macOS uses
  `macos-decision` when it loads within the memory guard and passes the
  first-run latency self-check, and otherwise ML pauses with a status. There
  is no second model.
- **Preparation (ADR-0064):** `ModelPreparation` in the containing app
  verifies digests, runs self-check (load, option-code check, one fixture
  decision) and writes a tiny **preparation stamp** into App Group. Bundled
  defaults live in one embedded read-only resource framework
  (`UnpolarBundledModel.framework` under `Frameworks/` / `Contents/Frameworks/`),
  resolved by both the containing app (`ModelPreparation`, "Try it") and the
  sandboxed `SafariExtension.appex` via `Bundle(for: BundledModelMarker.self)`
  and mapped directly read-only (`load_mode = MMAP`, zero weight bytes copied
  to App Group; only R5+ user imports live there). On iOS/iPadOS the containing
  app unloads its "Try it" engine on `scenePhase == .background` (and macOS on
  idle timeout) so two processes do not hold duplicate contexts simultaneously.
- **Preparation stamp [design choice, ADR-0064].** Holds artifact digest,
  `ArtifactValidation` version, runtime binary digest, tokenizer digest and
  `n_ubatch` — omitting `OS build` and `app build number` (iPadOS 26.6.2 vs
  iOS 27.2.1 were bit-identical across 114 probabilities,
  [M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)) so routine
  OS/selector updates never pause filtering, while engine/model/`n_ubatch`
  changes revalidate. Mismatch yields `Unavailable(needsPreparation)`: the native
  `SafariWebExtensionHandler` dims nothing and returns the typed error, and the
  `platform/web-extension` background script sets a short Safari toolbar badge
  (`"!"` via `browser.action.setBadgeText({ text: "!" })`) and shows the full
  `Paused(needsPreparation)` prompt to open unpolar in the extension popup;
  handler never prepares itself (cold pico load 4.9 s **[measured]**, 30.6).
- **Concurrency and prefix-session early exit [design choice].** The handler
  owns each loaded model through one serial executor: one load or one item at a
  time, never two loads at once, and one sequence per `llama_decode` (30.1).
  `DecisionEngine` exposes a scoped prefix-session API
  (`withStateSession(stateText: String, maxStateTokens: Int, modelTuple: ModelTuple) { session in ... session.ask(question) }`,
  wrapped by `InferencePort.withPrefilledState(item: BoundedItem, siteId: SiteId, maxStateTokens: Int, modelTuple: ModelTuple)`
  without a fixed `language:` argument; inside the session, format 2 resolves EN/PL per `(stateText, question)` and maintains the active prefix in `seq 0` under `n_seq_max = 2`, re-prefilling `seq 0` on each EN↔PL language transition — at most 1 prefill per contiguous language run; 1 prefill when all questions share a language — while chunking any prefill exceeding `n_batch` (512 tokens) canonically and capping dense non-EN/PL Unicode states **once per item** to `maxStateTokens` — supplied by the caller from `n_ctx - template - maxQuestionTokens` with `min_post_token_allowance` = 600 on iOS/iPadOS and `min_post_token_allowance` = 600 in standalone `contract/profiles.yaml` — before prefilling `seq 0`) so the item state is decoded once, each question continues by
  **copying the sequence** (`llama_memory_seq_cp`, measured within `MODEL-05`'s 0.01
  tolerance: `0.000e+00` on Mac, `3.59e-03` on iPad,
  [ADR-0064](adr/0064-architecture-review-hardening.md)), and `content-filtering`
  evaluates `FilterGate.covers` after each question to exit early on the first
  match while keeping `DecisionKit` policy-free
  ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). Only the foreground
  active Safari tab submits work, through the bounded queue of
  [active-tab scheduling](#active-tab-scheduling).

### Active-tab scheduling

**[design choice, 2026-11-29]** Only the foreground active Safari tab submits
inference work. It may have several native messages outstanding, within the
bounds below, and the handler still decodes one item at a time. A tab that is
not active submits nothing; its items already dimmed stay as they are.

**Which tab is active.** The background owns two values: the focused
window's id, and `ActiveTab`, which is `none` or `(windowId, tabId, token)`.
Safari
supplies the inputs: `tabs.onActivated` gives the tab that became active and
its window, `windows.onFocusChanged` gives the newly focused window or
`windows.WINDOW_ID_NONE` when every Safari window lost focus, and
`sender.tab` gives the tab and window of each content-script message
**[verified]** ([MDN `tabs.onActivated`](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/tabs/onActivated),
[MDN `windows.onFocusChanged`](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/windows/onFocusChanged);
[browser-compat-data](https://github.com/mdn/browser-compat-data/tree/main/webextensions/api)
lists Safari 14 and Safari on iOS 15 for these, and
`MessageSender.windowId` only for Safari Technology Preview, so the
background reads `sender.tab.windowId`).

| Event | Focused window | `ActiveTab` |
|---|---|---|
| Background start, first and after every unload | the last focused window | its active tab from `tabs.query({active: true, lastFocusedWindow: true})` |
| `windows.onFocusChanged(w)`, `w` a Safari window | `w` | the active tab of `w` from `tabs.query({active: true, windowId: w})` |
| `windows.onFocusChanged(WINDOW_ID_NONE)` | none | `none` |
| `tabs.onActivated(tabId, windowId)` in the focused window | unchanged | `(windowId, tabId)` |
| `tabs.onActivated` in another window | unchanged | unchanged |
| `tabs.onRemoved` of the active tab | unchanged | `none` until the next `tabs.onActivated` |

1. Every change of `ActiveTab` makes a new **activation token**, also a
   return to a tab that was active before. The token is the background
   instance's random ID and a counter. The background and the content script
   compare tokens for equality only, so a token from an unloaded background
   never matches.
2. The background sends `Activated(token)` to the content script of the new
   active tab. The content script answers with one bounded message of its
   items in the order of 29.9.1, the visible posts first,
   and every later item message from it carries the token.
3. A content script submits only while its page is visible
   (`document.visibilityState` is `visible`). This covers a background that
   starts while Safari is not in front, which `tabs.query` cannot tell, and
   rests on the `visibilitychange` behavior that
   [section 6](06-plugin-architecture.md#activation-on-a-page) checks.
4. The background accepts an item message only when `sender.tab.id`,
   `sender.tab.windowId` and the token all match `ActiveTab`, and drops any
   other.

So a Safari window gets no new decisions while another app or another Safari
window has focus, on the Mac and on an iPad with several windows, until it is
focused again. **[assumption]** The sources read do not state whether
Safari on iOS and iPadOS reports `WINDOW_ID_NONE` when the user leaves
Safari; rule 3 does not depend on it.

**Queue contract.** All bounds come from `scheduler` and `native_batch` in
`perf/budgets.yaml` ([example](specs/budgets.example.yaml)).

1. **Pending.** The background holds only the active tab's eligible
   sightings (up to `maxVisibleItems` visible and `windowItems` below the
   viewport; `windowItems == 0` sends zero off-screen work). It sends visible
   posts first; then, one at a time and only when no visible work waits or
   runs, the lookahead (`min(lookaheadItems, windowItems)` nearest posts below
   the viewport), and then the other posts below, within `windowItems` and the
   governor's limit ([29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache),
   [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
   Each `ItemBatch` or standalone `Window` piggybacks `prefetchedEnteredViewportDelta`
   (default `0`, zero extra native messages) so the handler can report prefetch
   hit rate in local tuning stats.
2. **Outstanding.** At most `max_outstanding_per_activation` (2) native
   messages of the current token, each of at most `native_batch.max_items`
   (8) items, and at most `max_outstanding_total` (4) messages of any token.
   With two, the next batch is already at the handler when the executor
   finishes the previous one **[assumption: the message round trip is
   unmeasured]**; the total bounds what earlier activations leave behind.
3. **Switch.** On every token change the background drops the pending queue,
   marks every outstanding message stale (it stays counted in the total
   until its reply arrives), sends one `Supersede(token)` native message,
   which carries no items and is answered at once, and sends `Activated` to
   the new tab. A change to `none` does all but the last step.
4. **Reply.** On macOS, the handler answers a message once its items resolve
   (or returns remaining items `deferred` if another decode would make a ready
   result late). On mobile (`ios-decision`), the handler defaults to returning all
   ready cache hits plus **at most one uncached decode** per `ItemBatch` response
   (returning remaining eligible items as `deferred` for immediate re-queueing),
   so a finished visible item `v1` never expires past 5 s while `v2` decodes.
   The background applies a reply only when its token is the current one,
   and turns it into generation-bound presentation commands that carry the
   token. A reply of an earlier token is discarded whole, even when its tab
   is active again: nothing is presented and none of its items is retried
   (30.6).
5. **Presentation.** The content script applies a command only when its
   token equals the last `Activated` token it received, and still names the post's current sighting, or an off-screen sighting as 29.9.1 item 6 allows. It also checks identity and
   generation as defined by
   [section 6](06-plugin-architecture.md#siteplugin-contract).

**Handler rules.**

1. The handler keeps the newest token it received in any message; a token of
   the same background instance with a lower counter does not replace it.
2. Before starting an item, the executor checks the probability cache (skipped
   when `cacheEntries == 0`), the token, the window, the governor's level, the
   sliding-minute uncached-post cap (`classificationCapPerMinute`, returning
   non-retriable `capReached` when exhausted), and the deadline (predictive
   `remainingMs < lastDecodeMs` drop runs under default `keepVisibleCacheOnly`
   and is disabled under `dimWhenReady`, [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   in that order, and returns `deferred` what a further decode would make late
   (29.9.1). None of them decodes or writes an in-flight marker (30.6).
3. In R1, the item running when `Supersede` arrives finishes (`llama_decode` is not interrupted mid-call) and enters the cache; in R2+, cooperative `cancel_flag` triggers `ggml_abort_callback` -> `Dirty` -> `UNPOLAR_STATUS_CANCELLED` ([ADR-0085](adr/0085-r2-modularity-ffi-abi-type-level-formal-and-perf-hardening.md)). The cache key holds the
   canonical `(siteId, itemDigest, contextRevision, normalizationRevision, questionDigest, language, modelTupleHash)`
   and no tab or activation token, so a later request for the same item on the
   same site is a hit.
4. A message whose items are all cached or of an older token on arrival, and control messages (`GetSiteStatus`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen`, `Supersede`), are answered immediately outside the serial inference executor; cached items beside decodes wait for its
   reply. **[verified, task 023 observation, 2026-12-25 UTC]** Both floor devices strictly serialize `sendNativeMessage` (30.9 item 11), so queued control messages and standalone `Window` (29.9.1) wait for the running native reply; the pre-specified **active R1 fallback** therefore applies: (a) JS `background` tracks a local `warmingUp` flag while `Warmup(token)` is in flight and immediately answers popup `GetSiteStatus` with `Paused(warmingUp)` from JS without blocking on a native round-trip; (b) on iOS/iPadOS `Warmup` keeps `NSExtensionContext` open under a ~3 s synchronous cap for `pico-t` so Safari never suspends `.appex` mid-load (30.6), and `ItemBatch` keeps batching per `native_batch.max_items: 8` (`AGENTS.md` / `budgets.example.yaml`) while yielding early (`deferred` for remaining items) after one decode when needed to bound queued control-message delay during `ItemBatch` to at most one decode.
5. Correctness rests on the background's and the content script's token
   checks. The handler's checks only save decodes and latency.

**Trace [design choice, historical `floor-iphone` example, pre-`ADR-0065`].** One Safari window `W` on the optional floor
iPhone, about 2.1 s per item with one question in a sustained session
(29.9.1), the default 5 s timeout. Tab A is active under token t1, with a1
to a4 visible and a5, a6, the only posts below, the lookahead. Tab B was
active earlier; its only posts, b1 and b2, are visible and in the cache.

| s | Event | Background | Handler | Result |
|---|---|---|---|---|
| 0.0 | A active, t1; a1 to a4 on screen, deadlines 5.0 | sends m1 (a1, a2, piggybacked `Window(t1, s1)`) and m2 (a3, a4, piggybacked `Window(t1, s1)`), the per-activation bound; a5, a6 wait for the visible work | starts a1 | |
| 1.0 | `tabs.onActivated(B, W)` | token t2; drops a5, a6; marks m1, m2 stale; sends `Supersede(t2)` and `Activated(t2)` to B | newest token t2; a1 keeps running | |
| 1.1 | B sends b1, b2 with t2 | sends m3 (b1, b2, piggybacked `Window(t2, s2)`) with t2; 3 outstanding in all | b1, b2 cached: m3 answered at once | m3's token is current: B is served while active |
| 2.0 | `tabs.onActivated(A, W)` | token t3; sends `Supersede(t3)` and `Activated(t3)` to A | newest token t3 | A starts a new list: a1 to a4 get deadlines 7.0 |
| 2.1 | a1 of m1 finishes; A sends its list with t3 | sends m4 (a1, a2, piggybacked `Window(t3, s3)`) and m5 (a3, a4, piggybacked `Window(t3, s3)`), 4 outstanding in all | a1 enters the cache; a2 of m1 and a3, a4 of m2 carry t1: `superseded`; m1 and m2 answered; m4: a1 cache hit, a2 starts | m1 and m2 carry t1, not t3: discarded, nothing retried; a1 is decoded once, for t1, and served under t3 |
| 4.2 | a2 finishes | m4 answered: A gets a1's and a2's commands | a3 of m5 starts, ending about 6.3, before its 7.0 | |
| 6.3 | a3 finishes | m5 answered: A gets a3's command; no visible work left, so m6 (a5), the lookahead one post at a time, then m7 (a6) at 8.4 | a4 has 0.7 s left, less than a decode: `expired`; a5 starts, a6 follows | a4 stays undimmed until seen again; a5 and a6 are decided below the viewport by about 10.5 and scroll in already decided |

If Safari delivers no message while one runs (handler rule 4), `Supersede`
and m3 wait for m1 and m2: a2 of m1 is decoded for t1 until 4.2 s and
later serves m4 from the cache, a3 and a4 of m2 then have 0.8 s left and
expire, and m3 is answered at about 4.2 s, after B stopped being active,
and is discarded. A visit shorter than the running item, with nothing
cached, gets no new decision: that is the cost of a decode that is not
interrupted.

### Backend selection

From M-2026-11-11 and basal's own measurement; PERF-08 enforces the
"forbidden" and envelope entries.

| Backend | iOS and iPadOS | macOS | Evidence |
|---|---|---|---|
| llama.cpp CPU, mapped, repacking off, one sequence per decode | **Default** | **Not a profile backend.** The Metal-free Mac build is the CPU reference that `decisions check` and `bench/` run beside the Metal build for comparison only; the app never links it (30.4) | **[measured]** iOS `pico-t` peak 118.3 MB with the 30.3 envelope (M-2026-11-24). On floor Mac (`Mac16,12`), [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md) measured the CPU+BLAS reference at `818.5 ms` (`u512`) / `1,068.3 ms` (`u64`) for 3 filters `s256` with `184.5–226.8 MB` peak (historical Mac pico peaks of 248 MB with one sequence and 414 MB with 8 were taken with Metal linked, 30.4) |
| llama.cpp Metal | **Forbidden, and excluded from the build** | **Default [measured feasibility, M-2026-12-09]:** `GGML_METAL=ON` with `n_gpu_layers = -1` (all 25/25 layers on `MTL0`) and `n_ubatch = 128` is 2.49x–3.12x faster than CPU+BLAS; in-handler qualification (card 078) confirms wired pages and handler peak ([ADR-0037](adr/0037-inference-repository.md) decision 2, 30.4) | **[measured]** iPad: GPU selected, no first logits (M-2026-11-11). **[measured, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]** Floor Mac (`Mac16,12`, M4): Metal `n_gpu_layers = -1` runs 3 filters `s256` in `337.1 ms` (`224.9 MiB` / `235.8 MB` peak at `u128`) and `328.3 ms` (`u512`) vs `818.5 ms` CPU `u512` / `1,068.3 ms` CPU `u64`, passes `MODEL-05` (`0.0017 <= 0.01`, 100% argmax; `0.00` repeated-run diff); Metal linked at `n_gpu_layers = 0` is slower (`1,358.4 ms`, `255.0 MiB`) than CPU-only |
| Accelerate BLAS (`GGML_BLAS` with the Apple vendor) | **On** | **On**, for any operation left on the CPU and in the CPU reference | **[measured]** M-2026-11-24 and [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md): on the floor iPad it costs `25.6 MiB` (`26.8 MB`) steady peak (`113.4` vs `87.8 MiB`) and gives 1.92x–2.39x the speed on Q8_0 (`2,817` vs `5,593 ms` for 10 filters `s256`, `1,116` vs `2,141 ms` for 1 filter), releases cleanly on context/model free (`5.70 MiB` in `33.4`), and passes `33.4` inside the iPad Safari handler at `107.89 MiB` (`113.13 MB`) peak |
| Several sequences in one `llama_decode` | **Forbidden** | **Forbidden** | **[verified]** non-finite logits for pico (30.1) |
| llama.cpp weight repacking, `mlock`, memory mapping off | **Forbidden** | **Forbidden** | **[measured]** repacking replaced 506 MiB of mapped weights with a 761.88 MiB copy in process memory (977 MB after load instead of 177 MB, peak 1,009 to 1,165 MB) and made prefill about 10 times slower |
| Core ML / ANE (`MLState`), any compute unit | **Deferred to R5** ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) | **Deferred to R5** ([ANE-01](r2-delivery/tasks/ANE-01-coreml-ane-mlstate-backend.md)) | No basal model ships a Core ML export; a Core ML / ANE (`MLState`) fallback backend plugs behind `DecisionEngine` / `InferencePort` in R5 ([ADR-0037](adr/0037-inference-repository.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md), [ADR-0084](adr/0084-r2-engine-first-type-design-and-hardening.md)) |
| MLX | Not used | Not used | The author publishes no MLX export of pico (30.1); on the Mac MLX was rejected because it wires weights that cannot be swapped (30.4) |
| Foundation Models | Not used | Not used | Not a basal model, and Polish is not a supported language (30.1) |

### The llama.cpp build is part of the envelope

**[design choice, measured; the Mac build: user requirement, 2026-11-29]**
The settings that decide most of the handler's footprint are chosen when
llama.cpp is built, not when it is configured, so the release tag alone does
not identify the runtime. The inference repository builds **two** static XCFrameworks with distinct Clang
module names (`module LlamaRuntime` and `module LlamaReference`) from the pinned
`b12110` source, all with `GGML_BLAS=ON` (Apple vendor) and
`BUILD_SHARED_LIBS=OFF`, plus conditional `linkerSettings` on `BasalRuntime`
(`.linkedFramework("Accelerate")`, `.linkedLibrary("c++")`, and
`.linkedFramework("Metal", .when(platforms: [.macOS]))`), and its contract
records the SHA-256 of each of the 4 slices beside the tag
([ADR-0037](adr/0037-inference-repository.md) decision 2):

| XCFramework (`module`) | Metal flags | Slices | Linked by | Digest in `contract/profiles.yaml` |
|---|---|---|---|---|
| `LlamaRuntime.xcframework` (`LlamaRuntime`) | iOS `GGML_METAL=OFF`; macOS `GGML_METAL=ON`, `GGML_METAL_EMBED_LIBRARY=ON` | `ios-arm64`, `ios-arm64-simulator`, `macos-arm64` | `DecisionKit` / `BasalRuntime` | `ios-decision` & `macos-decision` `build.binary_sha256` per slice |
| `LlamaReference.xcframework` (`LlamaReference`) | `GGML_METAL=OFF` | `macos-arm64` | `decisions-reference` (also host `ios-decision` `decisions check` and host `TOK-01` `llama_tokenize` on headless `macos-26`) and `bench/` reference handler only, never the app | `macos-decision` `reference_build.binary_sha256` |

**[verified, the pinned `ggml/CMakeLists.txt`]** On Apple platforms
`GGML_METAL` defaults to on, and `GGML_METAL_EMBED_LIBRARY` defaults to the
value of `GGML_METAL`. So a build that omits the flag links Metal, the iOS
build sets it off explicitly, and the linkage check below catches an
omission. The two Mac builds define the same `llama_*` and `ggml_*` symbols,
so no executable links both: `decisions check` runs `macos-decision` reference
checks and headless-host `ios-decision` / `TOK-01` (`llama_tokenize`) checks on
`macos-26` through the Metal-free `decisions-reference` process (`LlamaReference`,
`GGML_METAL=OFF`, because even `vocab_only = true` in a `GGML_METAL=ON` binary
initializes Metal on headless VMs, **[measured, M-2026-11-24]**), and compares the two outputs. Embedding
puts the Metal shader source in the Mac binary, so the
extension bundle carries no separate Metal library file and the digest covers
the shaders (a Plan B precompiled Metal fallback in `078` embeds compiled
Metal bytecode as a C byte array inside `macos-arm64` `LlamaRuntime` rather
than shipping a `.metallib` file, keeping `PERF-08` intact).

**Why iPhone and iPad are Metal-free.** Nothing a running handler can do
removes the Metal charge. A `llama_model_params.devices` list holding only
the CPU device does not **[measured]**, `n_gpu_layers` 0 does not, and an app
extension cannot set the environment variable that would. Leaving Metal
linked spends `70.6–72.5 MiB` of the `124 MiB` iOS cap on a backend this profile
forbids ([section 29.2](29-device-performance.md#292-measured-facts)).

**How the Mac runtime dispatches to the GPU [design choice].** The
`macos-decision` envelope's `gpu_offload` block builds these
`RuntimeSettings`, and nothing else sets them: `llama_model_params.devices`
holds only the Metal device (`[metal, NULL]`, or `devices = NULL` with
`n_gpu_layers = -1` and `cb_eval` placement verification only if probe `069p`
proves Qwen3.5 requires CPU op fallback), `n_gpu_layers` is -1, which the pinned header
defines as all layers, `split_mode` is `LLAMA_SPLIT_MODE_NONE` with
`main_gpu` 0, and the context sets `offload_kqv` and `op_offload` on
**[verified, the pinned `llama.h`]**. `load_mode` stays `MMAP` and
`use_extra_bufts` false, `flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED`,
and `lazy_mode = LLAMA_LAZY_MODE_OFF` (matching all `M-2026-11-24` and `M-2026-12-09`
measurements rather than `llama.cpp`'s default `AUTO`, which alters scratch buffers
and FP reduction order). The pinned Metal backend supports buffers from a
host pointer, so it wraps the mapped file in no-copy Metal buffers instead of
copying the weights **[verified, the pinned `ggml-metal` source]**; that the
footprint then stays as small as on the CPU is **[assumption]** until the
30.4 checks measure it. On macOS 15 and later the same backend adds those
buffers to a Metal residency set and, by its own comment, keeps them "wired"
for 180 s after the last graph computation, changeable only by environment
variables **[verified, the pinned `ggml-metal-device.m`]**. Whether that
wires the 812 MB of file pages, which is why MLX was rejected for admitted
8 GB Macs (30.4), is **[assumption]** until sandboxed `.appex` probe `069p`
(run after `017a` verifies `floor-mac` signing and Safari readiness) and the wired-memory row of the 30.4 checks measure it; if wired delta exceeds
the `272.29 MiB` (`285,514,824 B`) steady ledger budget, `069` applies the deterministic build-time
`ggml-metal-device.m` residency-set opt-out patch/flag. The Metal build still contains the CPU and BLAS
backends, so an empty or missing device list would put every layer on the CPU
inside the shipping build. `BasalRuntime` therefore looks up the Metal device
before the load and refuses to load without it, with the lifecycle row of
30.6. The GPU-execution check of 30.4 catches a CPU run that gets past it.

**Build checks (PERF-08).**

1. **Digests.** Each linked runtime's SHA-256 equals its platform's digest in
   the envelope, and the product's extension links only the pinned
   DecisionKit build.
2. **No Metal on iPhone and iPad.** On each iOS slice of the XCFramework,
   `nm` finds no defined `ggml_backend_metal` symbol and no undefined Metal
   symbol (`_MTLCreateSystemDefaultDevice`, `_OBJC_CLASS_$_MTL*`). On the
   built iOS `.appex` and app, `otool -L` lists no `Metal.framework`,
   `MetalKit.framework` or `MetalPerformanceShaders.framework`, which also
   catches a framework added by the package manifest, and the bundle holds no
   `.metallib` file. At start-up the runtime reports its registered backends,
   and anything other than the CPU and BLAS backends fails. The same symbol
   check run on the Mac slice must fail, which shows the check can see Metal.
3. **GPU execution on the Mac.** A registered Metal backend is necessary but
   proves nothing: the prebuilt framework registered it and still ran most of
   the graph on the CPU (M-2026-11-24). The evidence is the GPU-execution row
   of the [Safari handler checks](#the-metal-build-in-the-safari-handler).

## 30.3 iOS and iPadOS profile: `ios-decision`

| Item | Recommendation and evidence |
|---|---|
| Model | **[design choice]** `pico-t`: the `basal-omni-pico` Q8_0 weights with the vocabulary trimmed by the rule of 8.10 (balanced EN/PL Latin-script and Polish-diacritic quota up to the kept-token cap, closed under parent BPE merges, plus every byte token, the 255 format-2 codes and the chat template's control tokens; no corpus). If `pico-t` misses the required mobile floor (`iPad Air M3`) budgets in the spike (30.10), a smaller student of pico's architecture distilled from the Mac model (8.10). A published basal model that fits replaces both after the same checks |
| Training | None of its own. Derived from the active `macos-decision` model: the vocabulary trim of its weights (stock or fused), or a student that learns its answers (8.10) |
| Contract | The basal decision contract of 30.4, the same on both platforms |
| Tokenizer | pico's tokenizer trimmed by the trim step: text whose tokenization uses only kept merges tokenizes as before, other text falls back to shorter pieces; every code stays a single token (DEC-01, TOK-01) |
| Size | `548.95 MiB` (`575,619,136` bytes) at Q8_0 for 40,000 kept tokens **[measured, M-2026-11-24]**, under the `572 MiB` cap (`23.05 MiB` headroom; `071b` benchmarks `Q8_0`/`Q5_K_M`/`Q4_K_M`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) |
| Runtime | llama.cpp `b12110` built from source with `GGML_METAL=OFF` and `GGML_BLAS=ON` (30.2), CPU, bundled weights mapped read-only from the embedded `UnpolarBundledModel.framework` (`load_mode = MMAP`, zero copy to App Group, [ADR-0064](adr/0064-architecture-review-hardening.md)), `use_extra_bufts = false`, `kv_unified` on, `flash_attn_type = disabled`, `lazy_mode = off`, `n_seq_max` 2 (the state and one question), `n_outputs_max` 2, `n_rs_seq` 0, one sequence per `llama_decode`. Measured shapes: `n_ctx` 1,024 with `n_batch` 512 and `n_ubatch` 64, 4 threads (`n_ubatch` 128 dropped for R1 by ADR-0064) **[measured, M-2026-11-24, M-2026-11-27, M-2026-12-09]**; the qualifying run (`078` + `078p`) sets `contract/profiles.yaml` |
| Memory | Peak **`107.89 MiB`** inside the real `SafariWebExtensionHandler` on the required mobile floor (`iPad Air M3`, `33.4` PASSED; `cap_headroom_mib = 124.00 - 107.89 = 16.11 MiB`; `jetsam_headroom_mib = 180.00 - 107.89 = 72.11 MiB`, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md), [ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)); app-process peaks were `112.82 MiB` (iPad) and `113.37–113.42 MiB` (iPhone). Mandatory R1 admitted >= 8 GB mobile floor real-load gate (ADR-0085) (`078p`): `< 115 MiB` peak, 0 Jetsam kills, `ru_majflt` logged. Vocabulary `14.02 MiB`; two recurrent states `38.54 MiB`. Ledger in 29.4 |
| Latency | Per item, ten real Polish filters with the state read once: **`2,924.2 ms`** inside the real `SafariWebExtensionHandler` on `floor-ipad` (`967.1 ms` prefill + `192.5 ms`/question, so **3 questions ≈ `1,545 ms`** at `s256`, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)). On optional `floor-iphone`, 10 Polish filters took 4,170–4,400 ms fresh (`1,339 ms` for 1 filter warm). Each iOS/iPadOS domain asks up to **3 questions** ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) |
| Fallback inside the profile | None: there is no second model. The governor shrinks the prefetch window, then pauses, and items stay visible (29.9) |

Rejected for iOS: pico as published (every iPhone run killed and iPad runs
over the cap after load **[measured]**; with Metal excluded from the build and
the smallest shapes measured it still peaked at 178.0 MB on the iPad and
163.5 MB on the Mac, so no configuration fits **[measured, M-2026-11-24]**),
the derived multilingual-e5-small
encoder (another architecture with fixed outputs that cannot be asked a new
question; rejected by the owner on 2026-11-20), GPU compute (30.2),
non-basal small decoders such as SmolLM2-135M, Qwen3-0.6B and Gemma 3 270M
(REQ-BASAL-MODELS), Foundation Models (no Polish, not basal, rate-limited
in Safari extensions), JavaScript inference in the extension, including the
owner's 2026-11-26 question about Julia-1 on ONNX Runtime WebGPU (below).

**Inference in the extension's JavaScript [design choice, 2026-11-26].**
Rejected for R1, for four reasons. The iOS background is non-persistent
([section 6](06-plugin-architecture.md#official-platform-constraints)), and a
JavaScript engine holds its weights in its own memory, so every unload means
reading and uploading the whole model again, where the handler maps them
read-only for under 0.5 MB (30.1). WebGPU inside a Safari web extension context
is unverified (30.1). On the floor iPad the GPU paths were slower than the CPU
and cost more memory **[measured, M-2026-11-11]**, and iOS 27 restricts
background accelerator use ([section 29.2](29-device-performance.md#292-measured-facts)).
And it would move inference out of the native handler, where the memory guard,
the governor and recovery live (29.9, 30.6), into TypeScript, which is a thin
adapter here ([section 5.3](05-monorepo.md#53-layout)).

**Julia-1 as a second engine [design choice, 2026-11-26; owner decision
needed].** The model itself fits the decision contract closely on iPhone and
iPad: typed questions asked at run time, a probability per option, a combined
input limit of 8,192 tokens, and an encoder of the width M-2026-11-11
measured in the handler under Core ML (a 29.5 MB compiled encoder peaked at
4.5 to 11.7 MB and took 3.2 to 3.6 ms per 128 tokens on the CPU
**[measured]**; Julia-1 has 22 layers to that encoder's 12). Its one tighter
limit is 48 tokens per option, which a 60-character answer can exceed in
scripts that tokenize badly **[assumption]**, so TOK-01's worst-case fixtures
would decide it. The route that makes sense is Core ML in the handler, as a second DecisionKit
engine behind `DecisionEngine`
([ADR-0037](adr/0037-inference-repository.md) decision 4), not JavaScript.
It is not an R1 default: it is not basal (REQ-BASAL-MODELS) and has another
architecture than the Mac model (REQ-ONE-TRAINING), which only the owner can
change, its conversion to Core ML is unbuilt and unmeasured **[assumption]**,
its probabilities are uncalibrated, its training data and its Polish coverage
are not stated, and the register has no entry for it (LIC-01). `pico-t` stays
the iPhone and iPad default until those are settled; the measurable ones are
30.9 item 10.

## 30.4 macOS profile: `macos-decision`

| Item | Recommendation and evidence |
|---|---|
| Contract | The basal decision contract ([below](#decision-contract-and-user-imported-models)): a format-2 prompt per question, the answer read from the option codes, nothing generated |
| Model | `Remek/basal-omni-pico-GGUF`, file `basal-omni-pico-Q8_0.gguf`, 811,843,104 bytes, SHA-256 `f8ef7349c730fca055c01255cdaa5c7b94848285d634b61996bbde5835437354` **[measured; verified unchanged at revision `f13a8cd5`]**, unchanged: no adapter, head or question is baked into the stock model |
| Role | The primary model: the only model trained or fine-tuned, and the parent of every `ios-decision` artifact (8.10) |
| Why pico | Only commercially usable basal file under the `858 MiB` artifact cap (30.1); Werdykt 0.660 against 0.618 for basal-2.0-mini **[verified, basal README]**; the model basal's fine-tuning guide tested end to end on a Mac. Trade-off: out of domain its calibrated answers are overconfident (ECE 0.138 on Werdykt **[verified, pico card]**); the user's thresholds apply to these probabilities (30.5) |
| Runtime | llama.cpp release `b12110`, built from source and pinned by the binary's SHA-256 through `BasalRuntime` (30.2) ([ADR-0037](adr/0037-inference-repository.md) decision 2). Temperatures from the model's `CALIBRATION.json` (the GGUF repository's `CALIBRATION.gguf.json` holds the same temperatures **[verified]**), one option order as the file states. **[measured feasibility, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]** Metal (`GGML_METAL=ON`, `n_gpu_layers=-1`, `n_ubatch=128`) offloads all 25/25 layers to `MTL0`, runs 2.49x–3.12x faster than CPU+BLAS (`337.1 ms` vs `818.5–1,068.3 ms` for 3 filters `s256`), peaks at `224.9 MiB` (`235.8 MB`), passes `MODEL-05` (`0.0017 <= 0.01`; `0.00` repeated-run diff), and compiles shaders in `4.67 s` on first launch (`155–168 ms` warm); [the handler checks below](#the-metal-build-in-the-safari-handler) qualify it inside the Safari handler and verify wired pages |
| Envelope | `load_mode = MMAP` (read-only from `UnpolarBundledModel.framework`), `use_extra_bufts = false`, `kv_unified` on, `flash_attn_type = disabled`, `lazy_mode = off`, `n_ctx` 2,048, `n_batch` 512, `n_ubatch` 128 (recommended by [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md): `337.1 ms`, `235.8 MB` peak), 4 threads, `n_seq_max` 2, `n_outputs_max` 2, one sequence per `llama_decode`, and `gpu_offload` (`n_gpu_layers = -1`, `offload_kqv = true`, `op_offload = true`). Qualifying tier confirms these values inside the real Safari handler (30.10) |
| Request | One format-2 prompt per asked filter: the template and system message, the item text as the state, the filter's question and options, and the prefill `{"answer": "` (30.5) |
| Memory | 2 sequences full Metal offload (`n_gpu_layers = -1`, `n_ubatch = 128`): **`224.9 MiB` peak** **[measured, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]** (`cap_headroom_mib = 730.0 - 224.9 = 505.1 MiB`); the ledger in 29.4 totals `310.63 MiB` against the **`730 MiB`** cap enforced directly on the persistent XPC service |
| Latency | Floor Mac (`Mac16,12`, M4, Metal `n_gpu_layers = -1`, `n_ubatch = 128`) **[measured, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]**: `337.1 ms` per item for 3 Polish filters (`s256`, `~47 ms`/marginal question), `659.4 ms` for 10 filters, first shader compilation `4.67 s`, warm loads `155–168 ms`. Per item: the state plus each asked question of the domain's active filter (up to 9 on macOS, [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) (30.5) |
| Process | **Persistent sandboxed XPC service (`app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md), card `072m`)** hosting `BasalRuntime` (`llama.cpp` + Metal) behind unchanged `InferencePort` / `DecisionEngine`. `SafariWebExtensionHandler` remains a thin native bridge forwarding inference over `NSXPCConnection` (App Group Mach service, zero network entitlement), eliminating Metal pipeline and KV-cache cold starts when Safari recycles `.appex`. The `730 MiB` budget, load guard, `DispatchSource` pressure handler, and crash marker execute on the XPC service |
| Fallback | None: when pico misses the latency budget or memory is short, the governor shrinks the prefetch window, then pauses; items stay visible (29.9) |

Rejected for Mac: `basal-2.0-mini` and basal 4.5B (Bielik terms forbid
processing personal data; the 4.5B base was also initialized from
Qwen2.5-3B under the Qwen Research License), `basal-omni-1.0-mini` and
`basal-omni-2.0-mini (preview)` (6,172 MB at Q6_K for 1.0-mini, about five
times pico's work on a CPU budget measured for pico), the basal engine as a
helper process (a second engine, PyTorch and transformers in a sandboxed
app), MLX (wires weights that cannot be swapped, which matters on admitted
8 GB Macs), the derived encoder as screen and fallback (removed with the
encoder), general LLMs (not basal, REQ-BASAL-MODELS).

### The Metal build in the Safari handler

**[measured feasibility, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]**
Full Metal GPU offload (`GGML_METAL=ON`, `n_gpu_layers = -1`, all 25/25 layers
on `MTL0`) was benchmarked on the floor Mac (`Mac16,12`, M4) against the
Metal-free CPU+BLAS build across `n_ubatch = 64, 128, 512`. Metal is
**2.49x–3.12x faster** than CPU+BLAS (`337.1 ms` and `224.9 MiB` / `235.8 MB`
peak at `n_ubatch = 128` for 3 filters `s256` vs `818.5 ms` CPU `u512` and
`1,068.3 ms` CPU `u64`; `659.4 ms` vs `1,808.3 ms` for 10 filters), passes
`MODEL-05` (`max_abs_diff = 0.001704 <= 0.01`, 100% argmax agreement) and
`0.00e+00` repeated-run diff, and confirms why `M-2026-11-24` saw a slowdown when
Metal was linked at `n_gpu_layers = 0` (`1,358.4 ms`, `255.0 MiB`). The
qualifying checks below still run inside the real Safari extension handler to
confirm handler peak, cold shader load (`4,665 ms` first run after build,
`155–168 ms` warm), and wired pages (30.10, BUDGET-03).

The Mac build qualifies through these checks. The inference repository's `bench/` runs them through the production `BasalRuntime` in the persistent macOS XPC service (`app.unpolar.macos.inference-xpc`, [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)) on the floor Mac, a MacBook Air M4, under the protocol of [section 29.8](29-device-performance.md#298-validation-protocol-and-pass-or-fail):
a fresh process per case, the kernel `ledger_phys_footprint_peak`, three
consecutive completions, on AC power with the power state recorded. Every
case runs twice, once on the pinned Metal build and once, in its own fresh
process, on the CPU reference build.

The fixtures are those of PERF-01: items asked 1, 3 and 9 Polish fixture
questions ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) at typical
60–80-token filter length (gated under `5,000 ms` with `PERF-10`) plus
diagnostic runs at the longest allowed question and answers, with the state at
the storage window and at the median fixture length, plus the DEC-01 golden
prompts and the MODEL-05 fixture prompts.

| Check | Records | Passes when | Gate |
|---|---|---|---|
| GPU execution | Two signals per item: (1) placement, from a `cb_eval` callback (the pinned context parameter) that `bench/` installs and the production handler does not, giving the buffer type of every tensor computed in the decode, in placement cases of their own, because the callback makes the scheduler stop at every node, so no latency, footprint or agreement number comes from a run with it; (2) the handler process's own GPU time across the item and across an idle second, from `task_info` with `TASK_POWER_INFO_V2` — or, if sandboxed `.appex` probe `069p` shows macOS reports `0` in an extension process, deterministic `MTLCommandBuffer.GPUStartTime`/`GPUEndTime` (> 0 per decode, 0 while idle) as the pre-authorized `PERF-08` fallback | On the Metal build, every weight matrix multiplication of every layer and of the output is computed in an `MTL0` buffer, the Metal device's name in the pinned logs, and the chosen process/Metal GPU-time signal rises during each item and not while idle. On the CPU reference build neither signal appears, which shows the signals can tell the two apart. A missing signal fails | PERF-08 |
| Peak footprint | Kernel peak (`MiB`) per case on the persistent macOS XPC service, footprint by step (Metal device/library, model load, context creation, first decode), and system wired pages (`host_statistics64`) before load, after first item, and 200 s after last item | Peak is at most `730 MiB` on the XPC service in every case (`cap_headroom_mib = 730.0 - peak_mib`), including cold first item. A peak above the 29.4 engine ledger sum (`308.63 MiB`, excluding `2.0 MiB` `result-cache`) adds a ledger entry before `engine_peak_mib` is written (PERF-03). After-load delta stays within steady entries (weights not copied). Wired-page rise minus CPU reference stays within steady entries (`069p`/`069` residency-set verification) | PERF-01, PERF-03 |
| Latency | Per-item p50 and p95 for both builds at 1, 3 and 9 questions ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)) and both state lengths, the first-run shader-compile load (`4,665 ms` in `M-2026-12-09`) and warm fresh-process load (`155–168 ms` in `M-2026-12-09`; macOS caches compiled Metal shaders across processes after the first launch per build) | With 1, 3 and 9 questions, at both state lengths, the Metal build's p95 is lower than the CPU reference's and within the owner's `5,000 ms` `item_latency_p95_max_ms` (PERF-10). Both first-run and warm fresh-process loads stay within `floor-mac`'s `model_load_ms` budget (and first-run shader compile within `load_warmup_timeout_ms`, 15,000 ms); a `null` budget blocks release (29.8) | PERF-01 |
| Numerical agreement | Every option probability of every fixture prompt from both builds, with the state read fresh and by sequence copy | Every readout is finite. Each probability from the Metal build is within 0.01 of the CPU reference's, MODEL-05's tolerance **[design choice]**. The headroom is small: CPU builds already differ by up to 9.675e-03 between macOS and iOS and by 1.781e-03 between two `n_ubatch` values (30.2), and GPU kernels add their own reduction order, so a miss is plausible **[assumption]**; it stops the release like any other miss, and the owner, not the agent, may change the tolerance. Every fixture filter's `FilterGate` decision is the same on both builds, except where the reference's hiding sum is within 0.01 of the threshold, which is reported and does not fail | MODEL-05 |

`decisions serve` runs the Metal build, so DEC-01's `basal-selfcheck` checks
the build that ships. On a host without a Metal device the runtime refuses to
load (30.2), so DEC-01 fails there instead of passing on a CPU run, and its
step runs on an Apple silicon Mac of the `device-lab` (`floor-mac`) queue
([section 24.3](24-github-actions-automation.md#243-runners-and-hardware)).

A failure stops the Mac release. The owner then chooses between a fixed Metal
build and shipping the CPU reference, which these same checks have already
measured; that choice is a contract change (MODEL-08). An agent never
switches the shipped build, lowers a threshold or raises the `730 MiB` cap to
make a check pass.

### Decision contract and user-imported models

**[user requirement, 2026-11-11, changed 2026-11-14, 2026-11-20 and 2026-12-11 by ADR-0071]**
R1 and project-shipped/project-trained defaults use basal Jev-type decision
models asked at run time ([ADR-0032](adr/0032-basal-runtime-prompts.md)).
From R5, after hard R5 pre-implementation design blocker `BYOM-01` closes,
`REQ-USER-MODELS` opens user-imported models beyond `basal` to **any custom
dense model** passing all eight criterion classes of
[section 36](36-custom-model-verification-and-import.md) (handler peak memory,
file size & `mmap`, runtime envelope & App Review safety, context/tokenizer,
declarative decision semantics, latency/governor, integrity/trust, and
dense architecture only;
[ADR-0071](adr/0071-r2-custom-model-import-and-free-local-collection-export.md),
[ADR-0082](adr/0082-dense-models-only-no-moe.md)).

- **The contract (both platforms).** A model is a basal model directory:
  GGUF weights, `basal.json` with `"prompt": 2` and its code readout,
  tokenizer, chat template, a calibration file with `"prompt": 2` and its
  option orders, and the manifest (30.2). An adapter is fused into the
  weights before export; no adapter is loaded at run time, because basal's
  GGUF engines refuse one (8.1).
  The input is one format-2 prompt per question; the output is a calibrated
  probability for each option of that question; nothing is generated. Every
  option code must be a single token of the model's tokenizer, checked at
  validation and at load. A model or manifest with a category head, a fixed
  question list or prompt text of its own is refused (DEC-02).
- **Lineage (REQ-BASAL-MODELS through R5 project bundled defaults; generalized dense admission from R5 for user imports and R6 for project releases/defaults, [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)).**
  For R1–R5 project bundled defaults, the manifest names its basal base by
  digest, and the base must be in the register of bases that the inference
  repository's contract holds, in the version the app was built with
  ([ADR-0037](adr/0037-inference-repository.md)). Each derivation step (a
  fused LoRA adapter, a vocabulary trim, a distillation) names its parent
  digest. A model whose chain does not end at a registered base (for R1–R5
  project defaults; or a valid dense provenance manifest for R5+ user imports
  and R6+ project releases) is refused (MODEL-03).
- **iPhone and iPad.** The same contract; the model is `pico-t` or a
  distilled student (30.3), and a project-tuned model reaches it as the trim
  of its fused weights or as a distilled student (8.10).
- **User models.** The containing app imports them through
  `ModelArtifactSource` (section 2.2) as a model release (8.10 rule 6) with a
  Mac model, an iPhone and iPad model, or both. The user chooses each
  platform's model separately, and the iPhone and iPad model need not be
  derived from the Mac model (8.10 rule 5). `ArtifactValidation` checks
  format, profile, caps, contract and lineage (MODEL-03, DEC-02); the memory
  guard and governor apply as for bundled models. The contract above, its
  conformance fixtures, the profile caps and envelopes and the register of
  basal bases are published as one versioned package by the inference
  repository, `github.com/bajor/unpolar-inference`, and the copy the app was built
  with is the only authority on what a device accepts. The product and the
  training repository pin that package by tag and cannot widen it
  ([ADR-0036](adr/0036-separate-training-repository.md),
  [ADR-0037](adr/0037-inference-repository.md)). Anyone can make models
  with the open-source framework (`local-training train`, `derive`, `measure`,
  `check` and `package`, section 8.11, from R6 — decoupled from `basal` CLI
  tools per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)), or
  optionally with external tools such as `basal`'s own CLI and then
  `package`; either way the app runs the same
  checks as for project releases
  ([section 8.5](08-ml-architecture.md#85-device-checks)), without a training
  CLI or report prerequisite. A user's model and data are theirs: the license
  register governs only what the project ships and runs.
- **[assumption]** A user's model on another basal architecture (the
  Gemma 4 basal-omni models) has unmeasured memory and latency. The `730 MiB`
  peak cap and the runtime guard still apply; a model that exceeds them is
  unloaded and ML pauses with a status.

## 30.5 Filters at inference

**[user requirement, 2026-11-20; design choice where marked]**
(REQ-USER-FILTERS, REQ-RUNTIME-PROMPTS, [ADR-0033](adr/0033-user-filters-with-gates.md),
[ADR-0042](adr/0042-site-filters-with-answer-choices.md),
[ADR-0045](adr/0045-one-filter-per-domain.md)).
This section is the only definition of how filters become requests; filter
definitions are owned by `filter-settings` ([section 7](07-module-catalog-contracts.md)); numerical validity is guarded by `MODEL-05` ([section 20.3](20-enforcement.md#203-gate-catalog)).

1. **The filter.** The filter of the page's domain in the current filter
   revision, when it is on: none or one ([ADR-0045](adr/0045-one-filter-per-domain.md)).
   The domain is the `RegistrableDomain` recorded for the matched site
   pattern. Each question uses the [section 7 contract](07-module-catalog-contracts.md#common-contract-vocabulary).
   Only the question and answer texts, in their order, reach the model;
   hiding answers and thresholds stay in pure policy.
2. **The state.** The item's extracted text, bounded by the model-independent
   storage window in UTF-8 bytes and Unicode characters
   (`capture_profile.item_text_byte_cap` / `storage_char_limit`,
   [ADR-0064](adr/0064-architecture-review-hardening.md)). For EN/PL prose up
   to `storage_char_limit`, the state fits `n_ctx` uncut; only when dense
   non-EN/PL Unicode (such as CJK or emoji sequences) or extreme-diacritic text
   exceeds `maxStateTokens` (computed by the caller from `n_ctx - template - maxQuestionTokens`
   with `min_post_token_allowance` = 600 on iOS/iPadOS and `min_post_token_allowance` = 600
   in standalone `contract/profiles.yaml`), `DecisionKit` deterministically caps the rendered state
   tokens at token boundaries **once per item** before prefilling `seq 0`
   (never dynamically per individual question, because recurrent Gated DeltaNet
   memory refuses partial `seq 0` rollback; and never cutting EN/PL below the
   storage window for speed). Because the storage window is model-independent
   in characters/bytes,
   no standalone capture tokenizer is needed beside the engine (retiring
   experiment 33.5), and a live item cuts identically across devices
   ([capture window](09-data-architecture.md#capture-window)).
   Prefills exceeding `n_batch` (512 tokens — e.g., 588 `pico-t` tokens for a
   1,200-char Polish post in `M-2026-12-09`) are canonically chunked in `<= n_batch`
   batches per `llama_decode` call. Nothing else shortens it.
3. **One prompt per filter.** The runtime renders the format-2 prompt for
   the filter as one `choice` question whose options are the filter's
   answers, in one option order: the order the user set them. Format 2 asks
   one order by default, and stock pico's calibration file was fitted with
   one (`"orders": 1`). Because exactly one order is asked, moving the
   answers changes the prompt, so a reorder is a new question digest
   (item 7). Polish or English is chosen by the format's own rule from the
   state and the question.
4. **The filter is asked [user requirement, 2026-11-20; scoped to the
   page's site on 2026-11-27, ADR-0039; one per domain on 2026-11-29,
   ADR-0045; up to 3 on iOS/iPadOS and up to 9 on macOS on 2026-12-10,
   ADR-0066].** The domain's active filter is asked about every item, up to
   three questions on iPhone and iPad and up to nine on the Mac in the user's
   order (stopping early as soon as one question's gate fires), and each asked
   question's probabilities are cached whether or not its gate fires, so a
   later threshold or hiding-answer change applies from the cache without
   inference.
5. **The state once.** The runtime decodes the template, system message and
   state once per language (`DecisionEngine.withStateSession(stateText, maxStateTokens, modelTuple)`
   in `unpolar-inference`, wrapped by `InferencePort.withPrefilledState(item, siteId, maxStateTokens, modelTuple)`
   without a fixed `language:` parameter; inside the session, format 2 resolves EN/PL per
   `(stateText, question)` and maintains the active prefix in `seq 0` under `n_seq_max = 2`,
   re-prefilling `seq 0` on each EN↔PL language transition — at most 1 prefill
   per contiguous language run, and 1 prefill when all questions share a language) and continues each
   question in turn from that point by copying the sequence (30.2); every
   additional question on iOS/iPadOS (up to 3) and macOS (up to 9) reuses that
   copied state with zero extra memory (`n_seq_max = 2`). The template and
   system message are the same for every item of one language and may be kept
   between items. **[measured, M-2026-11-24; corrected by ADR-0064]** Of the three mechanisms tried, the
   sequence copy stays within MODEL-05's 0.01 tolerance (its probabilities
   matched prompts decoded from their first token to 0.000e+00 on the Mac
   and 3.59e-03 on the iPad — not bit-exact on iPad) and is the cheapest; a
   saved sequence state allocates 25.2 MB,
   which takes the iPad peak to 151.0 MB and over the cap; rolling a sequence
   back by a partial removal is refused by the recurrent memory, and
   `n_rs_seq` does not enable it and doubles the recurrent buffer, so it stays
   0. If a later model supports none of them (`state_reuse: none`), each
   prompt is decoded from its first token instead, as basal's GGUF mode does,
   at the higher cost of item 10.
6. **The filter gate, in pure policy.** `EvaluatePresentation` calls only
   [`FilterGate.covers`](07-module-catalog-contracts.md#common-contract-vocabulary).
7. **Cache.** The cache holds probabilities keyed by `(siteId, itemDigest, contextRevision, normalizationRevision, questionDigest, language, modelTupleHash)`, never the cover decision ([section 9](09-data-architecture.md#cache-identity-and-lifetime)).
   Reuse and invalidation follow [section 7](07-module-catalog-contracts.md#common-contract-vocabulary):
   threshold and hiding-set changes reuse; prompt changes ask again.
8. **Fit [design choice].** The limits of item 9 and `min_post_token_allowance`
   (`600` tokens of the device's active tokenizer in `perf/budgets.yaml` — `pico-t` / `n_ctx = 1,024` on iOS/iPadOS, covering 551-token 1,200-char PL prose; `basal-omni-pico` / `n_ctx = 2,048` on macOS) bound the longest allowed prompt at filter-save time
   (`PromptFitPort` rejects any filter where
   `template + filter + prefill > n_ctx - min_post_token_allowance`), and a
   model whose `n_ctx` cannot hold `min_post_token_allowance` plus the longest
   allowed filter is not activated (DEC-02). Normal EN/PL states up to
   `storage_char_limit` fit uncut; dense non-EN/PL Unicode or extreme-diacritic
   text exceeding remaining `n_ctx` room has its rendered state tokens capped
   at token boundaries per item 2.
9. **Limits.** **[user requirement, 2026-11-29, amended 2026-12-10]** A registrable domain has
   at most one filter, on or off, on every platform, holding up to **three** questions on iPhone and iPad and up to **nine** on the Mac ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), and no filter syncs ([ADR-0056](adr/0056-filters-stay-on-their-device.md)). The limit is the shape
   of the filter revision, a map from domain to one filter, not a budget
   value, and FILTER-02 enforces it
   ([ADR-0045](adr/0045-one-filter-per-domain.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)). What filters cost is
   measured, not assumed: **[measured, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)]** inside the real Safari handler on the floor iPad Air M3 (33.4), 10 Polish filters over a 256-token state took 2,924.2 ms (`967.1 ms` prefill + `192.5 ms` median per question, so 3 questions cost ~1,545 ms), and on the floor Mac Metal build 10 filters took 659–667 ms (`~47 ms` measured marginal per question, `46.46–47.30 ms` at `u64`/`u512`, so 9 questions cost ~620–720 ms); on the optional floor iPhone Air one filter took 1,339 ms warm ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md), ~2.9 s sustained for 3 questions).
   PERF-10 records the per-item p95 with 1 and 3 questions on `floor-mobile` and with 1, 3 and 9 on `floor-mac`,
   and fails a measured value over `item_latency_p95_max_ms`, the owner's 5,000 ms ([ADR-0057](adr/0057-five-seconds-per-post.md)):
   the qualifying run measures it at the English and Polish input lengths
   R1 targets
   ([section 2.0](02-product-business-architecture.md#20-product-intent-and-user-control)).
   The [section 7 filter limits](07-module-catalog-contracts.md#common-contract-vocabulary)
   and window are sized together for Polish (re-measured at 5 answers with real diacritics in [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)).
10. **Cost.** Per item: the state once, plus up to 3 questions on iOS/iPadOS (~193 ms each on floor iPad) and up to 9 on macOS (~47 ms each on floor Mac Metal, [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md); 167 to 179 ms on CPU). **[measured, M-2026-11-24 and M-2026-12-09]** The cost is not proportional to the
    total token count, because a question costs the same whatever the state
    length:

    ```text
    item_ms  =  state_prefill(S)  +  N x c
    Legend: S = state tokens, N = questions asked (0-3 iOS/iPadOS, 0-9 macOS),
            c = per-question ms (~47 Mac Metal, ~193 iPad, ~260 iPhone).
    ```

    Measured sizes: the template, system message and `State:` prefix are 37
    tokens, and one filter's question, options and prefill are 45 to 80 tokens
    in Polish, so ten filters are 605 tokens and not the 400 that
    [research 2026-11-20, 5.2](research/2026-11-20-basal-on-apple-devices.md#52-cost-model)
    assumed. Ten real Polish filters took 2,007 ms on the floor Mac over a
    128-token state and 2,077 ms on the floor iPad, against the 0.7 s and
    1.1 s that research computed, and 2,846 ms on the iPad over a 407-token
    state. Those ten filters mixed `choice` of three, five and seven options
    with `noul` and `score`
    ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/REPORT.md),
    section 2); ADR-0042 no longer allows `noul`, `score` or seven answers,
    so PERF-01's fixture filter is a `choice` filter of five answers.
11. **When it is slow.** The governor (29.9) drops the posts below the
    viewport past the lookahead, then the lookahead, then sends one item
    per native message, then pauses. It never skips the filter, shortens a question or cuts the
    state; an item that is not yet decided stays visible (REQ-LOCAL-INFERENCE).

**Editor token allowance [design choice, 2026-12-07].** For each draft
question, render its Format 2 prompt with an empty state and count it with
the device's active tokenizer. Subtract the overhead from the same input budget used by the runtime
fit check. Display the remaining
post-token allowance, floored at zero, for drafts written in Polish or
English. It estimates the room left for a post. The full runtime render is
the final fit check because token boundaries can change when text is
inserted. Show why Polish often uses more pieces, name the active model
and say that R1 supports only those two languages. Keep the existing
character limits and never claim a token count for a translation the user
has not written. If the tokenizer is unavailable, show that the estimate
is unavailable. This check uses no model decode or network call.

## 30.6 Lifecycle, fallback and recovery

**Lifecycle [design choice, measured where tagged].**

1. The containing app prepares artifacts and their stamps (30.2). Handler
   state (`DecisionEngine`, LRU cache, serial executor, `latestActivationToken`)
   lives in a process-wide `static let shared` singleton. `Activated` triggers a
   `Warmup(token)` message: on iOS/iPadOS its `NSExtensionContext` **must stay
   open** during a cold load (never returning `warming` early before loading finishes,
   because iOS/iPadOS immediately suspends `.appex` via `SIGSTOP` once no
   `NSExtensionContext` remains open; cold `mmap` load of `pico-t` measured
   766.55 ms in `M-2026-12-09`, and because `023` confirmed Safari serializes
   `sendNativeMessage` (30.9 item 11), iOS/iPadOS uses a short ~3 s synchronous `Warmup` cap backed by
   `llama_model_params.progress_callback` checking a monotonic deadline so blocking
   `llama_model_load_from_file` aborts cleanly before `completeRequest` instead of
   risking `SIGSTOP` mid-load), while on macOS one-time load/shader compilation stays bounded
   up to `load_warmup_timeout_ms` (`15,000 ms`, or eliminated via precompiled Plan B
   in `078`). The handler maps weights read-only only if the
   stamp matches its build, and keeps them while the process lives. Control messages
   (`GetSiteStatus`, `SetSiteFiltering`, `SetFiltering`, `MarkSeen`, `Supersede`) run outside
   the serial inference executor (preventing executor-side queueing; under Safari's verified `sendNativeMessage` serialization in 30.9 item 11, popup `GetSiteStatus` reads `Paused(warmingUp)` immediately from JS `background`'s local `warmingUp` flag while queued native control calls wait at most one decode during `ItemBatch` or the active `Warmup`), and once `Warmup`
   finishes, visible items still in the viewport receive a fresh `timeoutMs` decision
   window (`5,000 ms` R1 default; [section 29.9.1](29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0097](adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)).
2. Cost of a cold start **[measured, M-2026-12-09]**: pico 4.9 s for the first load of a
   session (cold page cache) and 0.30 s later on the floor Mac; on `floor-ipad`,
   cold `mmap` load of `pico-t` in the Safari handler measured `766.55 ms`
   (`40.7–48.5 ms` in a warm app process).
3. **[measured]** On iPad, the handler kept a resident model loaded in the
   same process across sequential idle gaps of 1 to 300 s with the page
   visible (the Core ML encoder of M-2026-11-11). This is not a lifetime
   guarantee: hidden, background and locked states and longer gaps are
   unmeasured, so every request must work after a cold start.

**Recovery [design choice].** Memory kills are `per-process-limit` terminations
**[measured]**; the dying process gets no signal. So recovery happens in the
next process:

1. Before each item, the handler writes a non-sensitive atomic in-flight marker
   (PID, kernel start time, `kern.bootsessionuuid`, active phase `load | decode`, profile, step-down level, monotonic timestamp,
   optional `lastAvailableMemoryBytes: UInt64?` from `os_proc_available_memory()` on iOS/iPadOS or `task_vm_info.limit_bytes_remaining` on macOS) with `NSFileProtectionCompleteUntilFirstUserAuthentication`
   to the App Group container and removes it after the reply (so screen-locking
   during a decode never prevents marker cleanup). On macOS, graceful Safari quits
   clean up the active marker via `DispatchSource.makeSignalSource(signal: SIGTERM)`
   (with `signal(SIGTERM, SIG_IGN)`) or async-signal-safe C `unlink(2)` on a
   pre-allocated path (never Foundation `FileManager` inside a raw `signal()`
   handler) so normal quits are never misclassified as OOM/crashes (Jetsam
   `SIGKILL` bypasses signal handlers).
2. A new process that finds a marker from another PID classifies it
   synchronously using explicit numeric heuristics (matching
   `kern.bootsessionuuid`, active `load | decode` phase, and
   `0 <= elapsed <= 120 s` between marker timestamp and recovery start, excluding
   negative post-reboot elapsed values and long screen-lock/idle suspension
   gaps; on iOS/iPadOS `lastAvailableMemoryBytes < 32 MiB` is recorded as a
   corroborating signal rather than a hard prerequisite so cold-load `~177 MiB`
   and post-load `~72 MiB` Jetsam kills are not missed, and on macOS
   `task_vm_info.limit_bytes_remaining` values of `0` or `UINT64_MAX` are ignored
   as "no Jetsam cap"; [ADR-0064](adr/0064-architecture-review-hardening.md)),
   never blocking the `.appex` hot path on asynchronous `MetricKit` delivery
   (which `29.10` keeps solely for containing-app diagnostics).
   Only confirmed inference crashes step down one level (29.9); two within
   60 s pause ML for the page, and the level resets after 10 minutes without
   a termination.
3. The background treats a native request without a reply as undecided,
   fails open and retries that item at most once, at the next level. A
   request of an earlier activation token is never retried
   ([active-tab scheduling](#active-tab-scheduling)).
4. A llama.cpp decode failure or a non-finite readout fails the item open,
   clears the context before the next item, and retries once at the next level.

| Condition | Behavior |
|---|---|
| Model missing, invalid, over the cap, wrong profile or wrong contract | Never loaded; nothing dimmed; status explains why |
| Stamp mismatch (`artifactDigest`, `ArtifactValidation` version, runtime binary digest, tokenizer digest, or `n_ubatch` changed; routine `OS build` and `app build` updates stay `Usable`, [ADR-0064](adr/0064-architecture-review-hardening.md)) | Never mapped; `Unavailable(needsPreparation)`; nothing dimmed; toolbar badge asks the user to open the app |
| Not enough memory before load (29.9) | Skip ML for the request; fail open |
| Mac: no Metal device at load (30.2) | Never loaded on the CPU; nothing dimmed; status explains why; the load is tried again only in a new handler process |
| Memory warning or footprint near the cap | Drop caches, then unload the model |
| Latency over budget | Step down (29.9), then pause |
| Decode failure or non-finite readout | Fail the item open, clear the context, retry once at the next level |
| No active filter | Nothing is asked and nothing is dimmed |
| Handler terminated | Recovery steps above; repeated terminations pause ML until the next page load |

## 30.7 Fitness for the task

- unpolar detects what the user asks about, not truth: propaganda techniques
  "can be judged intrinsically, without the need to retrieve supporting
  information" ([Da San Martino 2020](https://arxiv.org/abs/2009.02696)).
  Questions that need outside knowledge (whether a claim is true, cherry
  picking, quote mining) get answers from the post alone, and basal's card
  says the model does not know facts that are not in the state.
- The user writes the questions. **[design choice, [ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)]**
  The R1 starter library offers three editable EN/PL templates (threshold
  `0.80`; **[user requirement, 2026-12-19 UTC]** the owner confirmed the EN
  and PL wording below unchanged in card `026c`):
  1. *Political outrage / polarization* (EN: *"Does this post use polarizing
     or dehumanizing political rhetoric itself, rather than neutrally reporting
     it?"*; answers: `Yes` [dim], `No`, `Unclear`; PL: *"Czy ten wpis sam
     używa polaryzującej lub dehumanizującej retoryki politycznej, zamiast ją
     neutralnie relacjonować?"*; `Tak` [dim], `Nie`, `Niejasne`).
  2. *Promotional / sponsored push* (EN: *"Is this post primarily a promotional
     pitch, affiliate link, or engagement-bait ad?"*; `Yes` [dim], `No`,
     `Unclear`; PL: *"Czy ten wpis to głównie reklama, link afiliacyjny lub
     treść nastawiona wyłącznie na kliknięcia?"*; `Tak` [dim], `Nie`,
     `Niejasne`).
  3. *Hostile / abusive replies* (EN: *"Does this post attack, insult, or
     harass someone rather than argue a point?"*; `Yes` [dim], `No`,
     `Unclear`; PL: *"Czy ten wpis atakuje, obraża lub nęka osobę zamiast
     odnosić się do argumentu?"*; `Tak` [dim], `Nie`, `Niejasne`).
- The main documented false positives are quotation and counter-speech (for
  example 15.6% and 18.4% correct for a commercial classifier on counter-speech
  tests ([HateCheck](https://aclanthology.org/2021.acl-long.4/))), satire, news
  reports about violence, and identity-term bias. Mitigations: the user can
  word the question to exclude them (for example "Does the post itself use
  dehumanizing language, rather than quote or criticize it?"), "Try it" on
  text they type or paste, reveal (REQ-REVEAL-PRECEDENCE), and choosing
  another model. Only a project-tuned model is measured, from R6, against
  its original on held-out items of public datasets (8.9); the others are
  not (section 18).
- Fine-tuned small encoders beat zero-shot LLMs on such classification tasks
  ([Zhu 2024](https://arxiv.org/abs/2406.08660),
  [Ziems 2023](https://arxiv.org/abs/2305.03514)) **[verified]**. A run-time
  question is zero-shot unless the chosen model is a project model tuned
  for that kind of question (8.8); nothing trains on the user's own
  questions or data
  ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
  and the owner accepts that trade-off for questions the user can write.
- A post can be written to push the model toward "no" (evasion); special
  tokens in page text are neutralized and the answer is read only from the
  option codes, so it cannot make the model act (section 18).

## 30.8 Training, derivation and licenses

The pipeline is defined in
[section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model) and
the license of every input in the
[commercial-use register](14-licensing-strategy.md#commercial-use-register)
(LIC-01). What the profiles add:

- **Mac.** The only training: a LoRA adapter on a `LIC-01`-approved dense
  starting model using `local-training train`'s pinned open-source LoRA,
  adapter-merge, GGUF-export, and temperature-calibration pipeline against
  `unpolar-inference`'s `decisions` CLI (8.8,
  [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)). As an
  order-of-magnitude baseline, `basal` reports about 4 GB of unified memory
  for training pico on a Mac **[verified, FINETUNE.md]**, and its guide
  recommends at least 500 training and 300 held-out decisions per question
  type; the project trains only on approved public datasets and writes no
  release below the framework's minimum (8.8).
  Training is not a shipped in-app feature in any app; the external training
  pipeline is its own public repository and starts in R6
  ([ADR-0036](adr/0036-separate-training-repository.md),
  [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
  except the trim that produces the R1 iOS default.
- **iOS.** No training on labels: the vocabulary trim is a conversion of the
  Mac model's weights, stock or fused, and a student learns only the Mac
  model's answers (8.10).
- **Notices.** pico needs a Qwen attribution that basal's NOTICE does not
  list. `pico-t`, a student and every fused model are derivatives of pico
  under Apache-2.0 and carry its notices and the Qwen attribution
  (section 14).

## 30.9 Measurements and decisions still needed

Answered by M-2026-11-11: the mobile limit and its kill reason, how mapped
and copied weights count, GPU behavior on iPad, pico on all three devices,
and iPad lifetime with a model resident. Answered by M-2026-11-24 on the Mac
and the iPad: where the footprint goes, `pico-t`'s size and fit, state reuse,
the cost model and the tokenizer, all in the feasibility tier of 30.10. The
inference cases below precede
R1's inference scope; item 7 is due before R1's first submission and item 8
belongs to R6 production, not R1 artifact acceptance. The experiments that
answer the measurable items before the backlog builds on them are defined in
[section 33](33-r1-experiments.md):

1. **The decision-runtime spike (30.10)**, before any inference number is
   set. It blocks the release of both profiles.
2. `floor-mobile` (`iPad Air M3`) P1 (up to 300 s tested in `079`; extended lifetime > 300 s deferred to post-R1 `O13` / `33.9`): lifetime with the model resident under iPadOS 26 rules.
3. Mac P1: lifetime with pico resident, and whether macOS enforces its
   1,000 MiB ledger limit under memory pressure.
4. Energy: a battery run with up to three active questions on `floor-mobile` and up to nine on `floor-mac` ([ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), using the platform-appropriate energy protocol of section 29.7 (`Power Profiler` / `powerlog` + saturated `33.8` on `floor-ipad`, `caffeinate -dimsu` + unprivileged `IOPSCopyPowerSourcesInfo` 1% + Power Profiler on `floor-mac`, no `sudo` / `powermetrics`).
5. **Post-R1 `O13` (`33.9`):** hidden-page, background and locked states; handler lifetime beyond 300 s.
6. The increased-memory-limit entitlement on the extension (informational; no design depends on it).
7. A TestFlight install on the floor iPad with `iphone-performance-gaming-tier` before the first submission (29.5).
8. **R6 only:** one project training run (`local-training train` — open LoRA fine-tuning, GGUF export `--outtype q8_0` or recipe quant, and temperature calibration on fixture decisions per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) and, if the spike chose a student, one distillation, each with the device checks of the result.
9. Starter library defaults are specified in section 30.7 ([ADR-0067](adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)); the owner confirmed them unchanged in card `026c` on 2026-12-19 UTC.
10. Julia-1 as a second iPhone and iPad engine (30.3): read its `provenance.json` and enter it in the register or exclude it (LIC-01); convert it to Core ML and match its Python reference within MODEL-05's tolerance; measure the handler footprint, the tokenizer's resident cost, Polish tokens per character and per-item latency with no filter and with one filter on `floor-mobile` (`iPad Air M3`, [ADR-0065](adr/0065-single-mobile-floor-device.md)). Then the owner decides whether a non-basal model may run on iPhone and iPad (REQ-BASAL-MODELS, REQ-ONE-TRAINING); this experiment measures device cost only. Answer quality is measured only by the training pipeline, for the models it trains (8.9). Experiment 33.16.
11. Active-tab scheduling (30.2) **[verified, task 023 observation, 2026-12-25 UTC]**: Safari strictly serializes `browser.runtime.sendNativeMessage` on both `floor-mobile` (`iPad Air M3`, iPadOS `27.2.1`) and `floor-mac` (`MacBook Air M4`, macOS `26.5.2`), activating the section `30.2` fallback (JS `warmingUp` flag, ~3 s synchronous iPadOS `Warmup` cap, single-decode early `deferred` `ItemBatch` replies); iPadOS Safari supports `windows.WINDOW_ID_NONE` (`-1`) on leave and real window IDs on return (`state-freshness-contract.yaml`).
12. The Mac Metal build's checks in the Safari handler (30.4): GPU execution, peak footprint, latency against the CPU reference and numerical agreement, in the qualifying tier on the R1 build. The wired-memory row also answers whether the Metal backend's residency set wires the mapped weights (30.2).

**Acceptance:** each profile's model passes MODEL-01 to MODEL-05, DEC-01, DEC-02, PERF-01 and PERF-08 on the required devices of section 29.5, with 3 consecutive fresh-process completions (29.8), and recovers as in 30.6 in a forced-termination test.

## 30.10 The decision-runtime spike

**[design choice]** No new inference number (`n_ctx`, `n_ubatch`, threads, sequences) is written to the inference contract's `profiles.yaml`, the product's `perf/budgets.yaml`, a manifest or any document before this spike produces it. The Mac envelope values measured in M-2026-11-11 (`n_ctx` 2,048, `n_batch` 512, 4 threads; `n_ubatch: null`, design target `128` from M-2026-12-09) cite those records and are rechecked here with format-2 prompts. Until then values are `null`, release builds fail on `null` (29.8), tests use labeled fixture values that prove logic and not performance (BUDGET-03), and no document claims what a filter costs on a device. The spike runs under the 29.8 protocol on the required floor devices (`floor-mobile` — iPad or iPhone, [ADR-0065](adr/0065-single-mobile-floor-device.md) — plus `floor-mac`) with the real `BasalRuntime`, in the inference repository's `bench/` harness, whose minimal containing app and Safari extension run the engine in a real extension handler process ([ADR-0037](adr/0037-inference-repository.md)), and records device, OS build, runtime, model and tokenizer digests. Device rows run inside Safari under the [physical-device protocol](research/pico-mobile-protocol.md), as updated by ADRs 0042–0067 (two floor devices per ADR-0065, 3/9 question caps per ADR-0066, `1,200`-char / `2,400`-B window per ADR-0067, Metal offload on Mac), which defines the fixtures, watchdog, Mac reference and per-device verdicts.

**Two tiers [design choice, 2026-11-24].** The paragraph above and the protocol are the **qualifying tier**: the production runtime, the extension handler, every floor device, three fresh processes per shape. It alone admits a model or writes a value. A **feasibility tier** is allowed before the production runtime exists, because the choice between `pico-t` and a student had to be made before `BasalRuntime` was written, which is what moved inference into R1 ([ADR-0034](adr/0034-inference-ships-in-r1.md)). A feasibility run may use a harness and an app process, must record both deviations, may set no value in `perf/budgets.yaml` and qualifies nothing; its purpose is to choose between candidates and to size the work.

**What the feasibility run of 2026-11-24 settled** ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md)), on the floor Mac and the floor iPad only:

| Step | Outcome |
|---|---|
| 1 Conformance | Open. `basal-selfcheck` needs the Swift runtime. Prompts and reference token IDs did come from basal's own code at the pinned revision, and llama.cpp reproduced its token IDs exactly for every fixture, on both devices |
| 2 Trim | Done. `pico-t` exists: 40,000 kept tokens, 39,433 merges, 575,619,136 bytes. Fed identical token pieces it matches pico bit for bit; fed the same text it does not, because no realistic prompt tokenizes identically, and the answers move by up to 0.38 (8.10) |
| 3 Memory | Answered in app processes (`M-2026-11-24`, `M-2026-11-27`) and **passed `33.4` inside the real `SafariWebExtensionHandler` on `floor-ipad`** (`107.89 MiB` peak vs `124 MiB` cap [`cap_headroom_mib = 16.11 MiB`] and `180.00 MiB` Jetsam limit [`jetsam_headroom_mib = 72.11 MiB`], [M-2026-12-09](measurements/2026-12-09-review-measurements/index.md), [ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md)); `078p` adds the mandatory admitted >= 8 GB mobile floor real-load gate (ADR-0085) (`< 115 MiB`, `ru_majflt`, 0 Jetsam kills) |
| 4 State reuse | Answered for feasibility: sequence copy is within `MODEL-05` tolerance (`0.000e+00` Mac, `3.59e-03` iPad, [ADR-0064](adr/0064-architecture-review-hardening.md)) and cheapest (30.5 item 5) |
| 5 Latency | Answered for 1 and 10 filters on the Mac and the iPad, with the corrected cost model (30.5 item 10), for 1, 5, 10 and 15 filters on the floor iPhone on 2026-11-27 ([M-2026-11-27](measurements/2026-11-27-floor-iphone/index.md)), and on 2026-12-09/10 for Mac Metal (`n_gpu_layers = -1`) and real iPad handler `33.4` ([M-2026-12-09](measurements/2026-12-09-review-measurements/index.md)). Since [ADR-0066](adr/0066-three-ios-nine-macos-questions.md) a page asks up to 3 questions on iOS/iPadOS and up to 9 on macOS, so the qualifying run measures 0, 1 and 3 on `floor-mobile` and 0, 1, 3 and 9 on `floor-mac` |
| 6 Tokenizer on the host | Answered: the full and the trimmed tokenizer load without weights and give llama.cpp's token IDs |
| 7 Decision | Open. `pico-t` is the candidate to qualify; every value stays `null` until the qualifying tier runs |

1. **Conformance.** `BasalRuntime` on the floor Mac reproduces the DEC-01 golden prompts and passes unmodified `basal-selfcheck` against the shipped pico Q8_0 reference (DEC-01).
2. **Trim & quantization benchmark.** Derive `pico-t` locally (`071`, balanced EN/PL vocabulary trim, `<= 572 MiB`, fast `33.7` filter), then run `071b`'s `decisions benchmark-quant` on the committed Apache-2.0 200–300 post PL+EN set (`bench/fixtures/picot-golden-pl-en.jsonl`): (a) vocab-trim drift (`pico-t Q8_0` vs macOS `pico Q8_0` 248k: hard PL Token Inflation `<= 1.25x` and Byte-Fallback `<= 1.0%`, Flip Rate / `Delta ECE` reported for owner sign-off) and (b) pure quantization drift (`Q5_K_M`/`Q4_K_M` vs `pico-t Q8_0` 40k: hard Flip Rate `<= 2.0%` at `0.7` and `Delta ECE <= 0.02`; `071b` defaults to `pico-t Q8_0` and leaves single-step `BF16 -> Q4_K_M` to `071d`/`071e`), then publish the single winning `pico-t` GitHub Release ([ADR-0072](adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md), amended 2026-12-19 and 2026-12-24).
3. **Memory & real-load qualification.** Step breakdown in **MiB** (`phys_footprint`, `ru_majflt`, `cap_headroom_mib`, `jetsam_headroom_mib`), peak footprint of `pico-t` on `floor-mobile` (`078`) plus mandatory admitted >= 8 GB mobile floor real-load gate (ADR-0085) (`078p`: 12–15 Safari tabs, 20 posts x 3–5 filters, 0 Jetsam kills, `< 115 MiB`), and stock pico in the persistent macOS XPC service (`078`/`072m`, `<= 730 MiB`); fall back to macOS-only R1 release ([ADR-0064](adr/0064-architecture-review-hardening.md)) if `pico-t` fails qualification.
4. **State reuse.** Sequence copy and saved sequence state on pico and `pico-t`: probabilities match full-prompt decode within MODEL-05 tolerance; record cost of each.
5. **Latency.** Per-item p50 and p95 with 0, 1 and 3 questions on `floor-mobile`, and 0, 1, 3 and 9 questions on `floor-mac` ([ADR-0065](adr/0065-single-mobile-floor-device.md), [ADR-0066](adr/0066-three-ios-nine-macos-questions.md)), at storage window and median fixture length, on the two required floor devices with R1 builds (30.2): Metal on Mac (plus CPU reference, 30.4), no Metal on iOS/iPadOS.
6. **Tokenizer on the host.** Full and trimmed tokenizers load without weights on GitHub Actions hosts (TOK-01; HYG-01), and neutralized page text with special-token strings yields only ordinary tokens.
7. **Decision.** Write `n_ctx`, `n_batch`, `n_ubatch`, threads, `n_seq_max`, `state_reuse`, engine peak and `pico-t`/student choice to `contract/profiles.yaml`, and per-item filter costs to the measurement record. Product `item_latency_p95_max_ms` stays 5,000 ms ([ADR-0057](adr/0057-five-seconds-per-post.md)), confirmed with PERF-01 in its handler; one filter per domain is the owner's requirement (30.5 item 9). Every value cites its measurement record.

**Before the qualifying run: four harness defects [verified].** The archived feasibility harness is pinned by digest ([M-2026-11-24](measurements/2026-11-24-decision-runtime-spike/index.md)), so fixes go into `bench/` in `unpolar-inference` ([ADR-0037](adr/0037-inference-repository.md)): (1) missing/unreadable `--fixtures` exits 0 with `no-fixtures` instead of failing loudly; (2) rows with `< 12` fields are silently skipped; (3) reading stops at 64 rows; (4) in persistent handler runs (`M-2026-12-09`), `static int g_fixture_count = 0` was never reset, accumulating duplicate fixtures (`20..61`). The qualifying harness must reset/free fixture buffers between invocations and fail loudly on defects 1–3 before writing any row ([harness limits](measurements/2026-11-24-decision-runtime-spike/source/README.md)).

**Acceptance:** a measurement record in `unpolar-inference` repeatable on 3 consecutive fresh-process runs (29.8), every set value in `contract/profiles.yaml` and `perf/budgets.yaml` `decision_runtime` citing it (BUDGET-03), and a maintainer unblock for protected paths (POL-01).

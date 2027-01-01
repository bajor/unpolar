---
type: Reference
---
# Vocabulary

Each term names the section that defines it. The definition there is
authoritative; this page is a short reminder.

## Product

| Term | Meaning and authoritative section |
|---|---|
| Filter | One or more questions the user writes for the model on one registrable domain (up to three on iPhone and iPad, up to nine on the Mac, [ADR-0066](../adr/0066-three-ios-nine-macos-questions.md)), each with 2 to 5 answers the user edits, hiding answers (one or several, never all) and a threshold; a domain has at most one filter, which a new filter can only replace; it stays on the device it was written on and never syncs. Sections 7, 8.3 and 30.5, [ADR-0033](../adr/0033-user-filters-with-gates.md), [ADR-0042](../adr/0042-site-filters-with-answer-choices.md), [ADR-0045](../adr/0045-one-filter-per-domain.md), [ADR-0056](../adr/0056-filters-stay-on-their-device.md), [ADR-0066](../adr/0066-three-ios-nine-macos-questions.md). |
| Filter gate | A filter's rule for covering an item: the sum of the probabilities of its hiding answers is above its threshold; `FilterGate.covers` is its only implementation. Section 7. |
| Starter library | Example filters the app offers as editable templates, none active by default. Section 8.3. |
| Try it | The filter editor's preview: it runs a filter on typed or pasted text kept only in memory, on the device, and shows each item's probabilities. Section 2.0, 7, and 8.2. |
| State window | The versioned, model-independent maximum item text prefix read in memory for inference, identical across devices; nothing is stored ([ADR-0081](../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). [State window](../09-data-architecture.md#capture-window). |
| Site plugin | How unpolar acts on one website, in one of two kinds, bundled or imported; either way it acts only while the user has that site on. Section 6. |
| Bundled site plugin | The TypeScript, `plugin.json` and fixtures the project writes for one website (X and Instagram in R1, later others) in `github.com/bajor/unpolar-sites` (`plugins/<site>/`, [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)), pinned in `github.com/bajor/unpolar` via `github.com/bajor/unpolar-sites`, listed in the registry's `sites` field and signed with the extension. It supplies DOM knowledge only; the host in `content-filtering` owns every behavior. Section 6, [ADR-0062](../adr/0062-r1-bundles-x-and-instagram.md). |
| Sites repository | `github.com/bajor/unpolar-sites` (active from R1 start, [ADR-0038](../adr/0038-site-plugins-repository.md), [ADR-0068](../adr/0068-sites-repository-in-r1-and-github-releases.md)): holds the `SitePlugin` contract (`packages/contract`, versioned `VERSION`), bundled plugins (`x` and `instagram` in R1), and publishes immutable `vMAJOR.MINOR.0` tarballs to `github.com/bajor/unpolar-sites`; from R5 ([ADR-0084](../adr/0084-r2-engine-first-type-design-and-hardening.md)) also holds the site-document format/validator/engine and published site documents. [Section 5.1](../05-monorepo.md#51-repository-set). |
| Site document | The JSON document an imported plugin is: at most 8,192 bytes declaring a format version, a name, up to 4 `https` match patterns and up to 8 item rules of validated selectors. It is data that bundled code reads, never code. [Section 6](../06-plugin-architecture.md#the-site-document). |
| Imported site | A site the user added by pasting a site document into the app: named by the document, identified by the document's SHA-256, saved on, never fetched or updated, and not renameable. Sections 2.0 and 6, [ADR-0035](../adr/0035-imported-site-plugins.md). |
| Site-document engine | The single bundled content script (R1+ in `github.com/bajor/unpolar-sites`, [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)) that reads every imported site document and implements the SitePlugin contract for it. [Section 6](../06-plugin-architecture.md#the-site-document-engine). |
| Site catalog | `shared/contracts/sites/catalog.json`, generated from the `sites` field and the pinned plugins' `plugin.json` files: each bundled plugin's `SiteId`, name, match patterns with each pattern's registrable domain, and what it reads. Imported sites are not in it. Section 6. |
| Registrable domain | A host's public suffix plus one label under the Public Suffix List snapshot the app pins: `www.example.com` gives `example.com`. It keys the one filter and one active site adapter a domain may hold. Section 7, [ADR-0045](../adr/0045-one-filter-per-domain.md), [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md). |
| Site status | What the popup and the app show for each active site: `Unsupported`, `Paused` (including `warmingUp`), `Off`, `ModelUnavailable`, `NeedsSafariAccess`, `Degraded` or `On`, computed by a pure function in `filter-settings`. Section 6, [ADR-0098](../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md). |

## Models and training

| Term | Meaning and authoritative section |
|---|---|
| Profile | A platform's model, runtime and caps behind the shared `InferencePort`: `ios-decision` or `macos-decision`. Section 30. |
| basal | Typed-decision models and their Python engine (`rkinas/basal`); the only model family unpolar uses (REQ-BASAL-MODELS). Section 30, [research 2026-11-20](../research/2026-11-20-basal-on-apple-devices.md). |
| Jev-type model | A typed-decision model: a state and typed questions (`noul`, `choice`, `score`, `multi`) in, one probability per answer out, nothing generated. basal models are Jev-type; the app asks them the user's filters at run time. Section 30.4. |
| Prompt format 2 | basal's runtime contract: the chat template, `State:`, `Question:`, `Options:` with one code per option, the prefill `{"answer": "`, the code readout and the calibration file. Section 30.2. |
| State | The text a basal question is asked about: the item's text cut to the state window in memory. Section 30.5. |
| Option code | The single token that stands for one answer (`A` to `Z`, then two-character codes, 255 in all); the answer is read from these codes' logits. Section 30.2. |
| Calibration file | `CALIBRATION.json` of a basal model: temperatures per question type and option count; a tuned model carries its own refit file. Sections 8.8 and 30.4. |
| `BasalRuntime` | The Swift implementation of prompt format 2 over llama.cpp, the R1 engine of `DecisionKit` in the inference repository, verified against the basal engine (DEC-01). Section 30.2, [ADR-0037](../adr/0037-inference-repository.md). |
| Inference repository | `github.com/bajor/unpolar-inference`: `DecisionKit`, the model import contract, the `decisions` command and the device harness `bench/`. The app and the training repository pin it by tag. [Section 5.1](../05-monorepo.md#51-repository-set). |
| `DecisionKit` | The inference repository's Swift package: the pure `DecisionContract` and `ModelAdmission`, and the effectful `BasalRuntime` and `ModelPreparation`. Only `model-management` imports it. Sections 5.6 and 30.2. |
| DecisionKit release | A tag `vMAJOR.MINOR.0` of the inference repository, made from a green merge to its `main` that changes a shipped path; MAJOR rises exactly when `contract/VERSION` does. Not a model release. [ADR-0052](../adr/0052-engine-releases-flow-into-the-app.md). |
| Pin bump | A change that moves the product's or the training repository's DecisionKit pin to a newer release. A MINOR bump merges on its own when every gate passes; a MAJOR one waits for a maintainer (PIN-01). [ADR-0052](../adr/0052-engine-releases-flow-into-the-app.md). |
| Decision engine | An implementation of DecisionKit's `DecisionEngine` interface: load a prepared tuple within its envelope, decide one item's typed questions, report the footprint, unload. R1 has one, `BasalRuntime`. Section 30.2. |
| Primary model | The Mac profile model (`macos-decision`): the only model the project's training fine-tunes (R6). Section 8.10. |
| `pico-t` | `basal-omni-pico` with its vocabulary trimmed by a balanced EN+PL Latin-script and Polish-diacritic rule closed under parent BPE merges, keeping all byte tokens, the 255 format-2 codes, and chat-template control tokens; passed feasibility inside the real `SafariWebExtensionHandler` on `iPad Air M3` (`M-2026-12-09`, `107.89 MiB` / `113.13 MB` peak) and awaits production Swift qualification (`078`). Sections 8.10 and 30.3. |
| Derived model | The iPhone and iPad model derived from the primary, keeping its architecture: the trim of its weights (`pico-t`), or a distilled student. Never trained on labels. Section 8.10. |
| Distillation | Training a smaller student model to reproduce a larger model's answer distributions on unlabeled prompts. Section 8.10. |
| Teacher and student | Distillation terms for the primary model (teacher, Mac) and the derived model distilled from it (student, iPhone and iPad). Section 8.10 rule 5. |
| Adapter | A LoRA adapter trained by `local-training train` ([ADR-0090](../adr/0090-decouple-from-basal-from-r2-onward.md)) on declarative decision prompts with the question in the prompt; it is fused into its base's weights and exported to GGUF before any device runs it. Section 8.8. |
| Derivation record | Written by each derivation: teacher tuple hash, recipe digest, trim rule version or answer corpus digest, tokenizer digest and the digest of the calibration file it ships. Section 8.10. |
| Model release | The unit users import: a signed `release.json` listing every file by SHA-256, shipped as one tar file, holding a Mac model, an iPhone and iPad model, or both. Each platform's model is chosen and rolled back separately. Section 8.10 rules 5 and 6. |
| Preparation stamp | A small record the containing app writes into App Group `Sensitive/` for the active model (while R1 bundled weights stay read-only inside `UnpolarBundledModel.framework`, never copied into App Group). Bound to the 5 engine invariants (`artifactDigest`, `ArtifactValidation` version, runtime binary digest, tokenizer digest, `n_ubatch` — not `OS build` or `app build`, `ADR-0064` decision 11); the extension maps the model only when the stamp matches its compiled constants. Section 30.2. |
| Performance record | A model's device cost against the budgets (artifact bytes, load increment, peak footprint, latency), kept with every model and shown with it in the app; no quality numbers. Section 8.7. |
| Original | The starting model a training run trained from, on the same profile: the model a trained model is measured against. For stock basal it is pico on Mac and `pico-t` on iPhone and iPad. Section 8.9. |
| Test items | The items of the public datasets a run sets aside before training, the temperature refit and any distillation, chosen by a hash of each item's source group identifier and a fixed salt, so the same items are test items in every later run. Section 8.9. |
| Hide probability | For one item and one filter, the sum of the calibrated probabilities of the filter's hiding answers; the number the cover decision compares with the threshold. Section 8.9. |
| Retention suite | A public test suite with published labels, which no model is trained on, asked one fixed question to show whether training damaged an ability the original had: English HateCheck and Polish Multilingual HateCheck. Section 8.9. |
| Measurement record | What `measure` writes for a trained model, inside the run report and, for a released model, inside its release: both tuple hashes, the test split and suite digests, the constants, each statistic for the original and the candidate with the difference, its lower bound and the margin, the verdict, and the comparison with each earlier release the run was given. Numbers and digests only. Sections 8.7 and 8.9. |
| Verdict | `noWorse` when every gated statistic's lower bound is at or above minus its margin, otherwise `unproven`; only a `noWorse` model is released, and it is then said to pass the measurement. Section 8.9. |
| Withheld model | A trained model whose verdict was `unproven`, whether it measured lower or higher than its original: it is in no release. A run with too few test items has no verdict and ends as too little data instead. Section 8.9, 8.10 rule 8. |
| Run report | What every training run writes: the measurement record of each model it measured, passed or failed, or the reason it ended as too little data. Section 8.9. |
| Earlier release | A release the project published for the same profile in an earlier run, given to `measure` for comparison. Section 8.9. |
| Comparison label | For one gated statistic, how a new model stands against one earlier release on the same test items and suite: `better` when the 5th percentile of the bootstrap differences is above zero, `worse` when the 95th is below zero, `cannotTell` otherwise. Reported in the measurement record; it decides nothing. Section 8.9. |
| Previous release | The compared earlier release with the latest creation time, for one profile. Section 8.9. |
| Best earlier release | The compared earlier release with the highest separation on the current run's test items, for one profile; the newer one on a tie. Section 8.9. |
| License register | The commercial-use list of approved, conditional (`civil-comments` — CC0-1.0 copyright, pending GDPR Art. 6/9 legal review and DPIA under DATA-01, [ADR-0064](../adr/0064-architecture-review-hardening.md)), and excluded models, tools, datasets and corpora; `LIC-01` checks every run against it. One register per repository, with the rules defined only in section 14. |
| Model import contract | The versioned package the inference repository publishes in `contract/`, which decides which models a device may run: the manifest and release schema, the profile caps, envelopes and engine ledger, the allowed derivations, the register rules and the format-2 conformance fixtures. The product and the training repository pin it and cannot widen it. Sections 8.5 and 30.4, [ADR-0036](../adr/0036-separate-training-repository.md), [ADR-0037](../adr/0037-inference-repository.md). |
| Training repository | `github.com/bajor/unpolar-post-training` (historically `unpolar-training`, [ADR-0077](../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)): activated in late R1 (`071c`/`071d`/`071f`) for weight-preserving vocabulary trimming and quantization, and in R6 hosts the public `local-training` framework the project tunes its models with on openly licensed public datasets, pinned to an inference tag in `model-import.lock.json` and to a product commit in `product.lock.json`. The app never needs it. [Section 5.1](../05-monorepo.md#51-repository-set). |

## Requests and performance

| Term | Meaning and authoritative section |
|---|---|
| State reuse | Reading an item's state once and asking the filter's question from that point, by copying its llama.cpp sequence or restoring a saved sequence state. Section 30.5. |
| Budget | A per-device maximum for latency, memory, energy or responsiveness in `perf/budgets.yaml`. Section 29.3. |
| Model cap | Maximum model artifact bytes and peak handler footprint per profile. Section 29.3. |
| Memory ledger | Every allocation charged to the handler, steady or transient, with its maximum bytes, in two parts: the engine's entries in the inference contract's `profiles.yaml` and the product's in `perf/memory-ledger.yaml`; mapped weight files are recorded but not summed. Section 29.4. |
| Runtime envelope | The measured runtime settings per profile in the inference contract's `profiles.yaml` (backend, build, context, micro-batch, threads, sequences and state reuse of llama.cpp); PERF-08 rejects anything outside it. Sections 30.3 and 30.4. |
| Work-count test | Deterministic test of messages, items, prompts and re-classifications per fixture (PERF-06). Section 29.6. |
| Extension handler | The Safari native app extension process that receives `sendNativeMessage` calls and runs inference. Section 30.2. |
| Activation token | The background's identifier for one period in which one tab is the foreground active Safari tab; a new one on every switch, also back to the same tab. Only the active tab submits inference work, and a reply carrying an older token is discarded. [Active-tab scheduling](../30-inference-placement.md#active-tab-scheduling). |
| App Group container | Storage shared by the containing app and its extensions; holds `PreparationStamp`, preferences, filters, and consent records (in R1, bundled model weights map read-only from `UnpolarBundledModel.framework`; no release stores collected rows). Sections 30.2 and 31.1. |
| Floor devices | Two required physical devices ([ADR-0065](../adr/0065-single-mobile-floor-device.md), [ADR-0099](../adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md)): **one** mobile floor device (routed as `floor-mobile`: physical `iPhone Air` first, falling back to physical `iPad Air M3`; never both simultaneously) plus `MacBook Air M4` (`floor-mac`). The other mobile device is fallback/optional and does not gate CI or release. Section 29.5. |
| Device coverage | The devices the App Store settings admit: Apple silicon Macs and gaming-tier iPhones and iPads. Only the floor devices are tested. Section 29.5. |
| Device lab | The owner's local Apple silicon Mac (`floor-mac`) with paired physical `floor-mobile` (USB or LAN) serialized via `tools/device-lock` and enforced via local verification skills + `.githooks/pre-push` (zero self-hosted GitHub Actions runners, [ADR-0092](../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)). Section 24.3. |

## Repository and enforcement

| Term | Meaning and authoritative section |
|---|---|
| Module | A directory listed in `modules.yaml` with one owner, languages and declared dependencies. Section 5.4. |
| Feature | A module of kind `feature`: one user capability with all its code, tests and fixtures under `features/<id>/`. Section 4. |
| Module registry | `modules.yaml`, the single source for ownership, dependencies and requirement IDs. Section 5.4. |
| Affected closure | Changed modules plus every module that depends on them, transitively. Section 5.5. |
| Root set | Repository-wide files (Makefile, locks, CI and hook configuration) whose change selects every module. Section 5.4. |
| Contract | Validated messages, invariants, errors and compatibility rules at a boundary, with golden fixtures. Section 7. |
| Pure function | Same immutable inputs give the same result, with no side effects. Section 27.1. |
| Effect shell | Adapters that own resources and execute declared effects. Section 27.1. |
| Gate | A required check with a stable ID, a command and a failure rule. Section 20.3. |
| Protected path | A file whose change triggers `policy-approval` on GitHub Environment `protected-paths` until a maintainer approves. Section 20.4. |
| Approval environment | A protected GitHub Environment (`protected-paths`, `release-approval`) that pauses a workflow job until a permitted reviewer approves (release signing stays strictly local in the owner's Keychain per [ADR-0092](../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)). Section 24.4. |
| Affected-closure `plan` job | GitHub Actions `plan` job running `tools/repo affected --format github-outputs` so unselected module jobs are skipped. Section 24.2. |
| Property test | Generated inputs or command sequences checking an invariant, with shrinking and replay. Section 27.3. |
| Mutant | A deliberate small code change; a good test suite fails on it. A compile error is not a kill. Section 27.4. |
| Generic skill | Reusable agent workflow whose source is `github.com/bajor/skills`, copied with a lock. Section 21. |
| Local skill | Application-specific workflow that exists only in the product repository. Section 21.5. |
| Trail and change | Entire project work item and one repository branch in it; provenance, not proof. Section 17. |
| Inline behavioral spec | Companion `<ID>-bdd` spec (or inline behavioral test section) of an active R1 card (`ADR-0064`): defines native Swift Testing (`@Test`), Vitest and XCUITest scenarios implemented inside that card's own PR; [order](../r1-delivery/bdd-follow-ups.md#order-and-execution). [Follow-up protocol](../r1-delivery/bdd-follow-ups.md), BDD-01. |

## Abbreviations and tools

| Term | Meaning and authoritative section |
|---|---|
| BDD | Behavior-driven development: behavior written as `B*`/`A*` scenarios implemented as native Swift Testing (`@Test`), Vitest and XCUITest tests (`ADR-0064`). [Follow-up protocol](../r1-delivery/bdd-follow-ups.md). |
| CI/CD | Continuous integration and continuous delivery: automated checks and authorized release workflows; GitHub Actions. Section 24. |
| IPC | Interprocess communication on the device, such as Safari JavaScript to the native extension; not an upload. Section 3. |
| MCP | Model Context Protocol; Apple's official Xcode access is `xcrun mcpbridge`. Section 22.1. |
| TLA+ | Specification language with a model checker, used for two state machines. Section 23.3. |

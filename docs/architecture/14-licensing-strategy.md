---
type: Architecture View
status: Proposed
---
# 14. Licensing and supply-chain provenance

**[design choice]** All first-party project code and docs use Apache-2.0;
there is no closed repository (REQ-OPEN-SOURCE,
[ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)). Upstream code,
skills, datasets, weights and user content retain their own terms. This does not
claim that every dependency, dataset or generated adapter can be redistributed.
[Apache's license text](https://www.apache.org/licenses/LICENSE-2.0) is the governing
source for that license, not an agent's summary.

## Adoption records

| Material | Required record and treatment |
|---|---|
| First-party implementation | Project LICENSE/NOTICE and contributor/release provenance; no inline lint/type suppression comments (`LINT-01`, superseding `CMT-01` per ADR-0064) |
| Vendored generic skills | Provenance from `bajor/skills/catalog.json` (upstream repository, path, full SHA, hashes); upstream license files copied unchanged. pstack material: SHA 4161d4ef5051574e825ffe70e2f43a2e49e4b3db, MIT. Dimillian material, if adopted: SHA 05ba982bfeb0d77d3c97d4542b0ee15034d05f84, MIT |
| Base model/runtime | Exact artifact/source revision, complete upstream license/NOTICE, transitive base lineage, tokenizer/runtime and distribution constraints |
| Dataset | Immutable source/content revision, actual applicable terms, collection/annotation provenance, permitted uses, attribution and restrictions |
| Produced model/adaptation | Dataset/base lineage, applicable inherited obligations and explicit redistribution approval; no automatic Apache relicensing. A project release is published with its datasheets and model card (REQ-OPEN-TRAINING, [section 8.7](08-ml-architecture.md#87-model-release-record)) |
| Distillation corpus and derived model | A student's corpus terms must permit training use; the vocabulary trim reads no corpus. The derived model card (`pico-t` or a student) lists pico (Apache-2.0, with Qwen attribution) as its parent and initialization, and the corpus terms; Apache-2.0 allows distributing it because the card carries the notices ([review, section 5](research/2026-11-11-commercial-use-legal-review.md#5-derived-ios-weights)) |

**[verified, upstream licenses]** Copied skill notices are MIT:
[pstack](https://github.com/backnotprop/pstack/blob/4161d4ef5051574e825ffe70e2f43a2e49e4b3db/LICENSE)
and [Dimillian](https://github.com/Dimillian/Skills/blob/05ba982bfeb0d77d3c97d4542b0ee15034d05f84/LICENSE).
The skills catalog and the vendored copies preserve them. Linting rules cannot remove
upstream legal protections. [Basal's reviewed NOTICE](https://github.com/rkinas/basal/blob/38b7a954bbc46750e76df0546b2aa056fa48086a/NOTICE)
must be evaluated per selected model family and actual artifact, not generalized
from the Python repository to every weight file.

## Commercial-use register

**[design choice]** The product register lives at root `licenses.yaml` in the
product repository and covers what the app ships: R1 prebuilt model defaults
and the bundled Public Suffix List (no standalone capture tokenizer is
shipped, [ADR-0064](adr/0064-architecture-review-hardening.md)). The training repository keeps its own register in the same
shape for what training, derivation, and (from R7+) local open-weights
`labeling_teacher` / `verification_teacher` attribution and verification read
(explicitly verifying both commercial-use approval and permission to use model
outputs for training and verifying other models); the R8 service repository
(`github.com/bajor/unpolar-premium`, authorized in `R8-01`) keeps no duplicate
teacher register and instead verifies its pinned runner image's teacher digests
against `unpolar-post-training`'s single `licenses.yaml` register and
release-manifest pins (`LIC-01`, [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)). The inference repository keeps one
for what it vendors and builds into DecisionKit (the llama.cpp source, R2
extracted `ggml` subtree, Rust Cargo workspace crates under the `LIC-01`
permissive allowlist, and basal's conformance fixtures), and LIC-01 runs over
each repository's own register
([section 20.7](20-enforcement.md#207-the-training-repository),
[section 20.8](20-enforcement.md#208-the-inference-repository),
[section 20.9](20-enforcement.md#209-the-sites-repository),
[ADR-0036](adr/0036-separate-training-repository.md),
[ADR-0037](adr/0037-inference-repository.md),
[ADR-0038](adr/0038-site-plugins-repository.md),
[ADR-0068](adr/0068-sites-repository-in-r1-and-github-releases.md)); the sites
repository (`github.com/bajor/unpolar-sites`) keeps its own `licenses.yaml` in the
same shape for its TypeScript workspace and bundled plugin fixtures. The status
rules and the approved list below are the same for all repositories and are
defined only here.

**[verified 2026-11-11 UTC]** Every model, tool, dataset and corpus the
architecture names, checked against its license file, model card or dataset
card. Open legal items were reviewed on 2026-11-11
([legal review](research/2026-11-11-commercial-use-legal-review.md)).
Commercial use is the bar because the app and the project's models are
published under Apache-2.0, which lets anyone use them commercially
([section 2.1](02-product-business-architecture.md#21-one-free-product),
REQ-OPEN-SOURCE) **[design choice]**. This register is the only list; other
sections link here. LIC-01 enforces it (section 20), and REQ-COMMERCIAL-USE
states the requirement (section 2). This is an engineering check of published
terms, not legal advice.

**[user requirement, 2026-11-11]** unpolar uses only inputs that are legal
from the start without asking anybody: no legal opinion, no statement from a
rights holder or author, no per-site opt-out checks. Status: **approved** means
the published license, or the input's origin (text we generate with an
approved model or commission with the rights assigned to us), permits
commercial use as it stands; keep the listed notices. **Excluded** means do not
use, including anything whose use would depend on a legal opinion, a third
party's statement or a statutory exception with conditions. **Conditional**
(added for training corpora by [ADR-0064](adr/0064-architecture-review-hardening.md)
decision 15) means copyright terms are open (e.g. CC0-1.0), but GDPR personal-data
processing authority (`DATA-01`) is unresolved: `LIC-01` rejects any build or run
that reads a `conditional` entry until legal review and DPIA clear it to `approved`.

### Models and tools

| Item | Role | License and lineage | Status |
|---|---|---|---|
| [`Remek/basal-omni-pico`](https://huggingface.co/Remek/basal-omni-pico), `-GGUF` | Primary model (Mac), parent of `pico-t` and distillation teacher | Apache-2.0. Full fine-tune of [`Qwen/Qwen3.5-0.8B-Base`](https://huggingface.co/Qwen/Qwen3.5-0.8B-Base) (Apache-2.0); distillation targets from basal-omni-1.0-ultra (Gemma 4 31B, Apache-2.0) | Approved; keep Apache-2.0 notice and Qwen attribution. Its manifest names no original text sources; like Qwen3.5 and Gemma 4, it is used on the strength of its published license ([review, section 2](research/2026-11-11-commercial-use-legal-review.md#2-pico-training-mix)) |
| `pico-t` and its trimmed tokenizer | iOS prebuilt default bundled in R1, made by this project's one-time vocabulary trim | Apache-2.0, inherited from `basal-omni-pico`. The trim is a conversion of published weights that reads no corpus ([section 8.10](08-ml-architecture.md#810-one-training-derived-ios-model)) | Approved; keep the Apache-2.0 notice and Qwen attribution, and carry them in the derived model card ([review, section 5](research/2026-11-11-commercial-use-legal-review.md#5-derived-ios-weights)) |
| [`Remek/basal-omni-1.1-max`](https://huggingface.co/Remek/basal-omni-1.1-max) (12B; [`basal-omni-1.0-max-GGUF`](https://huggingface.co/Remek/basal-omni-1.0-max-GGUF) for llama.cpp, 9,786 MB at Q6_K) | None since 2026-11-20. It was planned to name groups of posts, in a design withdrawn since, and to generate the project's synthetic text, but its card says "Like every basal model it does not write text" **[verified, [card at `7413e576`](https://huggingface.co/Remek/basal-omni-1.1-max/blob/7413e576df591a990770a2c29d97b005378e44a3/README.md)]**, so it can do neither | Apache-2.0; base `google/gemma-4-12B-it`, Apache-2.0 ([Gemma 4 license](https://ai.google.dev/gemma/docs/gemma_4_license)) | Approved. Google's Prohibited Use Policy binds only models under the Gemma Terms of Use, which exclude Gemma 4 ([review, section 1](research/2026-11-11-commercial-use-legal-review.md#1-gemma-4-and-googles-prohibited-use-policy)) |
| [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat) | Bundled in the app; gives each site host its registrable domain, which keys the one filter per domain ([ADR-0045](adr/0045-one-filter-per-domain.md)) | MPL-2.0 **[verified, the list's header at commit `a41d764`, 2026-11-29]**; **[design choice]** the app ships the file unmodified with the license text, so no modified MPL-2.0 file needs publishing. Its test cases are dedicated to the public domain (CC0-1.0) | Approved |
| [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) | Runtime on both platforms in R1, built from source by the inference repository; the vocabulary trim, GGUF export and corpus answers in the post-training repository | MIT | Approved |
| Extracted `ggml` subtree (`crates/ggml-sys`, pinned to `ggml-org/llama.cpp` `ggml/`) | R2 modular Rust engine compute backends (`backend-ggml-cpu`, `backend-ggml-metal`, R6 `backend-ggml-cuda`) after `ENG-05` removes `llama.cpp`'s model layer | MIT | Approved |
| Rust Cargo workspace crates (`unpolar-inference`, R2) | Engine core, `.uvocab` v1 tokenizer, GGUF parser, and FFI dependencies | `LIC-01` permissive allowlist only: `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Unicode-3.0`, `Zlib` (zero GPL, AGPL, SSPL, or non-commercial licenses) | Approved (enforced by `LIC-01`) |
| `Kani`, `Miri`, `cargo-fuzz` | CI/dev-only Rust formal verification, UB checking, and fuzzing (`FORM-02`, not shipped in app or XCFramework) | Apache-2.0 / MIT | Approved (CI/dev-only) |
| Dead-code scanners (`Periphery`, `knip`, `vulture`, `cargo-machete`) | CI/dev-only repository-wide dead-code and unused-dependency analysis (`DEAD-01`, not shipped) | MIT / ISC | Approved (CI/dev-only) |
| `Bombadil` (`antithesishq/bombadil`) | CI/dev-only exploratory Safari web-extension verification (`BMB-R2-01` / `BMB-R5-01`, not shipped) | Apache-2.0 | Approved (CI/dev-only) |
| [basal engine](https://github.com/rkinas/basal/blob/main/LICENSE) | R1 prompt format 2 contract, vendored conformance fixtures, R1 `basal-selfcheck` and `basal-serve` reference checks (`DEC-01`), and R1/optional `basal-fuse-adapter`/`basal-export-gguf` compatibility off the device (decoupled from R2+ engine and R6+ training per [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)) | Apache-2.0 | Approved; keep NOTICE |
| PyTorch, Hugging Face `transformers`, `PEFT`, `TRL` | Training and derivation off the device: R6+ explicit `unpolar-post-training` LoRA fine-tuning, adapter merge, and derivation (not shipped; [ADR-0090](adr/0090-decouple-from-basal-from-r2-onward.md)); **[assumption]** PyTorch/`transformers` are also expected in late-R1 `071c`/`071d`'s Python post-training environment ([ADR-0077](adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md), where `071c`'s initial `licenses.yaml` pins model weights and `llama.cpp` `b12110`) | BSD-3-Clause; Apache-2.0 | Approved |
| `Remek/basal-2.0-mini` and `basal-2.0-max` | Former Mac candidate and labeler | Apache-2.0 cards, but fine-tuned from Bielik v3 (`Bielik-1.5B-v3.0-Instruct`, `Bielik-PL-11B-v3.0-Instruct`). Bielik's [Terms of Use](https://bielik.ai/terms/) cover fine-tuned versions, forbid "processing any personal data" and limit use to people aged 18 or over | Excluded: unpolar processes web comments that contain personal data |
| `Remek/basal-2.0-4.5B` | None | Bielik terms as above, and `Bielik-4.5B-v3` was initialized from `Qwen/Qwen2.5-3B` (Qwen Research License) | Excluded |

### Datasets and corpora

| Item | Use | License and source of the texts | Status |
|---|---|---|---|
| [Civil Comments](https://huggingface.co/datasets/google/civil_comments) | R6 English training; distillation corpus | CC0-1.0; released by the platform's operator | **Conditional (R6 training only, [ADR-0064](adr/0064-architecture-review-hardening.md), [ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)):** copyright is CC0-1.0, but personal-data processing authority under GDPR Articles 6 and 9 ([section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora), [31.9](31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)) is unresolved; do not read until legal review and DPIA clear it under `DATA-01` |
| [HateCheck](https://github.com/paul-rottger/hatecheck-data), English (3,728 cases), and [Multilingual HateCheck](https://github.com/rewire-online/multilingual-hatecheck), Polish (3,815 cases) | Retention suite of the measurement, from R6 ([section 8.9](08-ml-architecture.md#89-measurement-against-the-original), [ADR-0047](adr/0047-measured-training-and-premium-model-history.md)): read by `measure` only, never to train, calibrate or distill. Unused between 2026-11-14 and 2026-11-30 | CC BY 4.0 in each repository's `LICENSE` file, read at commits `3490854f9691` (English) and `a03f2caf2023` (multilingual) **[verified, 2026-11-30]**; test sentences hand-written by the authors and their language experts, with the labels the authors published | Approved; keep the attribution. The English cases are in the first repository, which this row did not name before 2026-11-30, so the owner confirms that half ([section 18](18-risks-and-unknowns.md)); Multilingual HateCheck holds ten other languages and no English |
| unpolar synthetic text | None: it cannot be produced | Was to be generated by `Remek/basal-omni-1.1-max`, which does not write text (row above); only basal models may be used (REQ-BASAL-MODELS) | Not used |
| Annotator-written text | None since 2026-11-14 (no annotators, ADR-0029) | Would be written by contracted annotators who assign their rights to the project | Not used |
| [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2), Polish subset | None | ODC-By 1.0 covers the compilation only; the pages are usable only through the Polish text-and-data-mining exception (art. 26³), which needs per-site opt-out checks, and Common Crawl's terms put third-party rights risk on the user | Excluded ([review, section 3](research/2026-11-11-commercial-use-legal-review.md#3-fineweb-2-polish-subset)) |
| [Measuring Hate Speech](https://huggingface.co/datasets/ucberkeley-dlab/measuring-hate-speech) | None | CC BY 4.0 covers the researchers' annotations; the texts are YouTube, Reddit and Twitter comments that the researchers do not own | Excluded ([review, section 4](research/2026-11-11-commercial-use-legal-review.md#4-measuring-hate-speech-and-social-bias-frames)) |
| [Social Bias Frames](https://huggingface.co/datasets/allenai/social_bias_frames) | None | CC BY 4.0 covers the researchers' annotations; the texts are posts from Twitter, Reddit, Gab and Stormfront that the researchers do not own | Excluded ([review, section 4](research/2026-11-11-commercial-use-legal-review.md#4-measuring-hate-speech-and-social-bias-frames)) |
| Polish Cyberbullying Dataset (PolEval 2019) | None | CC BY 4.0 on Hugging Face, BSD-3-Clause on GitHub, but the [authors](https://github.com/ptaszynski/cyberbullying-Polish) say Twitter's policies stop them releasing tweet text | Excluded |
| POLAR (SemEval 2026) | None | README says CC BY 4.0, but the [LICENSE file](https://github.com/Polar-SemEval/data-public/blob/main/LICENSE.txt) is CC BY-NC-SA 4.0; Polish texts come from BAN-PL | Excluded |
| BAN-PL | None | CC BY 4.0, but the [README](https://github.com/NASK-NLP/BAN-PL) says "strictly for research and study purposes" | Excluded |
| MIPD | None | [CC BY-NC-ND 4.0](https://github.com/ArkadiusDS/MIPD) | Excluded |
| SemEval 2020 Task 11, SemEval 2023 Task 3 | None | Research use only | Excluded |
| ToxiGen | None | MIT repository license, but the [README](https://github.com/microsoft/TOXIGEN) says the data is "intended to be used for research purposes only" | Excluded |
| GoEmotions, Hyperpartisan News, Propaganda_Eval, clickbait and spam sets, Czech propaganda corpora | None | Old-draft leads; emotion labels are not rhetoric labels, the rest are unverified | Not used |

**Consequence.** No commercially usable Polish labeled rhetoric dataset or
Polish web corpus was found. English real-world text is Civil Comments only.
No approved Polish text exists, and the synthetic corpus cannot be produced,
because basal models do not write text. The vocabulary trim needs no corpus
(8.10). A dataset-tuned starting model and the Polish side of a student's
distillation corpus need an approved Polish source, for example text the
project commissions with the rights assigned to it, which the status rule
above admits; none exists yet **[assumption]**. How well that transfers to real
Polish pages is not measured (section 18). A new input is added
to this register, with its source link and status, before any run reads it.

**Personal data.** Copyright approval is not privacy approval. Civil Comments
texts can mention real people. [Section 31.3](31-privacy-consent-and-legal-notices.md#313-project-training-corpora)
owns the scrub and candidate lawful basis. LIC-01 checks the scrub record;
DATA-01 separately checks processing authority under section 31.9.

Before an input is admitted, the trainer's manifest must identify its exact
revision/terms, jurisdictional/content constraints, redistribution status,
training purpose, label mapping, languages, bias and privacy conditions. Ambiguous,
restricted or missing terms block redistribution and may also block private use;
"only a local experiment" does not waive upstream restrictions. Do not publish
raw private user text or licensed corpora in CI fixtures/model cards.

Dependency and artifact checks verify immutable pins, checksums, approved formats,
license records and known vulnerability policy. A signature proves identity only
when the signer is trusted. Unknown dependencies/weights/generators are not
approved merely because an agent can download them. App Store distribution needs
its own current policy/signing/entitlement validation; permissive source licensing
alone does not guarantee approval.

**Acceptance:** every distributed payload has complete provenance and preserved
notices; no unapproved dataset/model enters a public artifact; tampered digest,
missing attribution, restricted material or unknown signer causes a nonpassing
supply-chain gate. No blanket compatibility or legal-rights assurance is claimed.

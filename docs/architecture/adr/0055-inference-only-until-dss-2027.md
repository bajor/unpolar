---
type: ADR
status: Accepted
amends: "section 2.0 (scope until June 2027), section 25.4 (release matrix), ADR-0034 (R1 scope), ADR-0035, ADR-0043, ADR-0051 (deferred), ADR-0036 (the iOS trim moves to the inference repository)"
amended_by: "0058 (Premium collection/training), 0059 (deferred sync scope), 0062 (R1 bundles X and Instagram), 0063 (no iCloud sync in R1), 0064 (storage window in UTF-8 bytes/chars), 0065 (single mobile floor device), 0066 (3 iOS / 9 macOS questions), 0067 (locked 1200/2400 window, live unpolar-architecture, HTTPS artifact hosting), 0068 (et/unpolar/unpolar-sites in R1 via github.com/bajor/unpolar-site-releases), 0069 (R1 ends with TestFlight external beta and website invitations), 0075 (R1 and then R2 ship before the talk; the talk shows the project's own Rust engine), 0077 (late-R1 unpolar-post-training repo for weight-preserving BF16->Q4_K_M quantization, 40k vocab trim on RunPod, and public HF publication of pico-t; fine-tuning remains R2/R3)"
---
# ADR-0055: Until DSS 2027, unpolar is an inference project

**Amended on 2026-12-19 UTC by
[ADR-0077](0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md):**
late R1 activates `github.com/bajor/unpolar-post-training` (cards `071c`–`071g`)
strictly for weight-preserving post-training (single-step BF16 -> `Q4_K_M`/`Q5_K_M`/`Q8_0`
quantization and 40k EN+PL vocabulary trim on `runpod.com`, 4-bit iOS
qualification, and Mac-side public Hugging Face publication of `pico-t`);
fine-tuning (`scrub`, `cluster`, `train`, `measure`) stays deferred to R2/R3.

**Amended on 2026-12-18 UTC by
[ADR-0075](0075-r2-before-the-talk-and-one-rust-engine.md):** R1 and then
R2 (its whole scope, ADR-0071 and ADR-0074) both ship before the talk, and the
talk's subject is the project's own Rust engine on existing kernels, which
replaces llama.cpp in R2. R1 stays inference only; R3 Premium stays later.
Where the text below defers an R2 capability until after the talk,
ADR-0075 moves it before.

**Amended on 2026-12-08–10 by [ADR-0062](0062-r1-bundles-x-and-instagram.md),
[ADR-0063](0063-icloud-syncs-only-collected-data.md),
[ADR-0064](0064-architecture-review-hardening.md),
[ADR-0065](0065-single-mobile-floor-device.md),
[ADR-0066](0066-three-ios-nine-macos-questions.md),
[ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md), and
[ADR-0068](0068-sites-repository-in-r1-and-github-releases.md), and
[ADR-0069](0069-r1-testflight-beta-and-website-invitations.md):** R1 bundles both X and
Instagram (authored in `et/unpolar/unpolar-sites` and pinned from `github.com/bajor/unpolar-site-releases`), has no iCloud sync, uses a locked `1,200`-char / `2,400`-B storage window (`min_post_token_allowance: 600`), qualifies on `floor-mobile` + `floor-mac`, allows `3` iOS / `9` macOS questions, keeps `unpolar-architecture` permanently live, hosts R1 engine/model assets on `github.com/bajor/unpolar-inference-releases`, and ends with a TestFlight external beta release and website invitations rather than App Store submission.

**Amended on 2026-12-06 UTC by [ADR-0058](0058-premium-collection-and-training.md):**
collection and fine-tuning are Premium-only product features in R2 or later.
Earlier free collection/self-hosted product scope and Premium-after-R2 timing
below are historical; other decisions stand.

## Context

**[user requirement, 2026-12-06]** The owner set one goal for the project
until June 2027: develop unpolar deliberately, understand how its inference
engine works, and make that engine faster and leaner on the iPhone, iPad and
Mac, so that the work can be presented at Data Science Summit AI Edition in
Warsaw in June 2027. Fine-tuning a model is not part of that goal for now.
The device limits and objective measurement steer the work.

Until this record, R1 held local collection (minus and undo, OK samples,
redaction, collected-data screens, retention and statistics), imported site
documents, model import, iCloud sync and inference, and R2 held export and
training ([section 25.4](../25-roadmap.md#254-releases-after-bootstrap)).
Collection exists only to feed personal training: a minus collects a marked
item and an OK sample so that the training framework can learn from them
([section 2.0](../02-product-business-architecture.md#20-product-intent-and-user-control)).
The R1 backlog held 256 tasks
([R1 backlog](../r1-delivery/README.md)).

The owner plans to generate R1 with coding agents during a break from
2026-12-21 to 2027-01-04, on the stock engine (llama.cpp `b12110` through
`DecisionKit`), and then to spend about 5 to 6 hours a week on the engine
until the talk: optimizing llama.cpp within the limits, or writing an engine
of their own where the measurements justify it.

## Decision

1. **One goal [user requirement, 2026-12-06].** Until the talk every change
   serves on-device inference: the engine, its measurement, and the product
   path that puts it in front of real posts in Safari.
2. **R1 is inference only [user requirement, 2026-12-06].** R1 ships the
   apps and the Safari extension, the X plugin with the site switches, the
   mandatory agreement, the user's filters with the editor, "Try it" and the
   starter library, dim and reveal, the decision engine with its bundled
   defaults (stock `basal-omni-pico` on the Mac, `pico-t` on iPhone and iPad),
   the memory guard and governor, the performance qualification, the project
   website and the authorized release.
3. **Deferred until after the talk [user requirement, 2026-12-06].** Local
   collection (minus and undo, OK samples, the collection choice, redaction,
   the collected-data screens, retention and statistics), export and training
   (R2, the training repository, the measured release, the comparison with
   earlier releases, the distillation study), Premium, model import, choice
   and rollback, imported site documents and iCloud sync. They are deferred,
   not rejected: their requirements, ADRs, sections and cards stay as the
   recorded intent for the release after the talk, and their REQ IDs stay
   defined in the docs/02 table. Section 25.4 schedules them in R2, the
   release after the talk, before its export and training, and their cards
   have the status `Deferred`.
4. **What changes in the kept scope [design choice].**
   1. The iOS default `pico-t` is produced in the inference repository. The
      vocabulary trim is a conversion of the Mac model's weights, not
      training ([section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)),
      so card 071 moves from the training repository, which R1 no longer
      creates, to `et/unpolar/unpolar-inference`
      ([ADR-0036](0036-separate-training-repository.md) keeps the rest of its
      decision for the release after the talk).
   2. Nothing an item contains is stored. The storage window of
      [section 30.5](../30-inference-placement.md#305-filters-at-inference)
      item 2 is the **state window**: the most of an item's text the model
      reads. `DecisionKit` cuts the state to it with the active model's own
      tokenizer before it renders the prompt, so no capture tokenizer is
      needed beside the engine ([experiment 33.5](../33-r1-experiments.md#335-the-capture-tokenizer-beside-the-engine-retired-by-adr-0064)).
      Card 026c sets `storage_token_limit` and its unit from the 33.7 re-run.
   3. "Try it" runs the filter being edited over text the user types or
      pastes into the editor, kept in memory only and never written.
   4. Onboarding asks no collection question, the extension shows no minus
      control, and the redactor, the capture tokenizer and the collection
      budgets are not built. The product ledger of
      [section 29.4](../29-device-performance.md#294-memory-ledger-and-weight-mapping)
      loses the redactor's 1.0 MB estimate.
   5. A kept card keeps its text, and the steps that build or verify deferred
      behavior are out of its scope; its follow-up card drops the scenarios of
      that behavior. Card 001 reconciles the kept cards with this record
      before feature work starts.
   6. Group P stays whole: the owner generates it with the rest of R1
      during the break.
5. **The optimization program follows R1 [user requirement, 2026-12-06;
   design choice].** After R1, the program of
   [section 34](../34-inference-optimization.md) runs measured experiments
   against a baseline, B0, which is card 078's qualifying run on the stock
   engine. Each experiment changes one thing in the inference repository and
   is measured on the floor iPhone with the protocol of
   [section 29.8](../29-device-performance.md#298-validation-protocol-and-pass-or-fail).
   MODEL-05 also compares any engine change with the stock pinned build on the
   same device, within 0.01. In March a decision gate chooses between a patch
   series on llama.cpp and an engine of the project's own behind
   `DecisionEngine`, which [ADR-0037](0037-inference-repository.md)
   decision 4 already allows.
6. **The plan and the measurements are public [user requirement,
   2026-12-06].** `github.com/bajor/unpolar-performance` publishes the
   owner's weekly learning plan and the measured trajectory from B0, beside
   the limits page and the performance reports.

## Consequences

- R1 drops from 256 to 190 active tasks: 95 implementation cards and their 95
  follow-ups. 33 implementation cards and their follow-ups are `Deferred`:
  002, 004, 026, 027, 028, 029, 033, 034, 035, 036, 043, 046, 047, 048, 049,
  054, 055, 056, 059, 066b, 066e, 066f, 066h, 077, 078d, 080, 080a, 081, 082,
  082a, 083, 084 and 085. Twelve kept cards depend on the nearest kept card
  instead of a deferred one: 003, 005, 026a, 030, 037, 044, 050, 057, 060,
  071, 072a and 079.
- REL-01 rejects in R1 a `device-sync`, `feedback-collection` or
  `training-export` dependency, an imported site document and a model import
  path ([section 20.3](../20-enforcement.md#203-gate-catalog)). Gates that
  only deferred features need stay in the catalog and apply again when their
  release is scheduled.
- Experiments 33.5, 33.14, 33.17, 33.18 and 33.20 belong to deferred scope and
  are not run before R1 ([section 33.2](../33-r1-experiments.md#332-order)).
- The performance reports of PERF-12 come from the product and inference
  repositories only, until the training repository is created.
- The project website at <https://bajor.github.io/unpolar/> describes
  collection in onboarding; its text must follow this record before R1 ships
  (card 061a builds the website from the release's own files).

## Alternatives

- **Keep collection in R1 as data for later training.** Rejected by the
  owner: it builds and verifies redaction, storage and undo that the goal
  does not use, and it delays the first device build.
- **Defer only training (R2).** Rejected by the owner for the same reason.
- **Shorten group P to reach a device build sooner.** Offered and declined:
  the owner generates group P with the rest of R1 during the break.

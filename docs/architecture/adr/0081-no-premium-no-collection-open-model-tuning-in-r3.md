---
type: ADR
status: Accepted
supersedes: "0027, 0051, 0058, 0063"
amends: "0029, 0036, 0046, 0047, 0048, 0049, 0050, 0059, 0064, 0071, 0075, 0080 (withdraws the capture and sync TLA+ model of FV-04)"
amended_by: "0082 (dense models only, including R3 releases; MoE refused at import), 0083 (withdraws deterministic inference and track DTI), 0084 (renumbers open model tuning from R3 to R4 so release identifiers are {R1, R2, R3, R4}), 0087 (opens R5 for opt-in local-only user pair collection, user self-export, strictly local off-app AI pair-to-question labeling, and local personal fine-tuning with local-model evaluation and generalization guard — zero external APIs and zero pipeline uploads), 0088 (opens sketch Release R6 lifting the blanket paid-feature ban strictly for an optional one-time pay-per-run automation of the exact public R5 personalized training pipeline; subscriptions, paywalled core/R1-R5 features, background developer collection, CloudKit sync, and in-app training remain forbidden in every release), 0089 (shifts all releases after R2 by +1 to {R1, R2, R3, R4, R5, R6, R7} and opens new Release R3 for desktop Chrome cross-platform limits research and native builds — Windows/macOS/Linux only, excluding Android, Edge, and Firefox; open model tuning moves to R5, local opt-in pair collection to R6, and sketch paid automation to R7; R1-R6 remain 100% free with zero billing/upload code), 0090 (decouples R2+ engine, R4+ decision contracts, and R5+ open/personal training from basal: R5 open model tuning trains any LIC-01-approved dense starting model with an open-source permissive-OSI LoRA/GGUF/calibration toolchain and measures through unpolar-inference rather than requiring basal-finetune/basal-serve), 0091 (shifts releases after R3 by +1 so open model tuning moves from R5 to R6 and release identifiers become {R1, R2, R3, R4, R5, R6, R7, R8})"
---
# ADR-0081: No Premium and no data collection; R3 tunes models in the open

## Context

**[user requirement, 2026-12-21 UTC]** After reviewing personal fine-tuning
on an iPad review PDF, the owner decided: remove Premium and fine-tuning in
Premium completely, so that unpolar has no Premium features at all; remove
it from R3, from every ticket and from the architecture; remove the user's
data collection completely and everything connected to it. Instead, R3
fine-tunes the models themselves and makes them available to the user, with
the fine-tuning process public and on open datasets, and the user chooses in
the app which model to use.

The owner chose, in the same session:

- **Delivery:** the app downloads no model. The user downloads a published
  release file and imports it (file picker, AirDrop or iCloud Drive file
  picker), then chooses it in the app.
- **Training loops:** the project's training loops move from R2 to R3.
- **BYOM:** importing any compliant external model stays in R2.
- **Linear:** issues of withdrawn cards are cancelled.

Facts that drove the review **[verified, sections 8.8, 8.9 and 18 before
this ADR]**: a personal release needed roughly 375 to 750 complete pairs of
one user's marks before temperatures could be refitted (basal's guide plans
300 or more held-out decisions), and the only retention check asked one
question (HateCheck), so loss of quality on questions a user never marked
was not measured.

## Decision

1. **No Premium, in any release [user requirement].** unpolar has no paid
   tier, no subscription, no StoreKit code, no closed repository and no
   managed cloud service. `github.com/bajor/unpolar-premium` is not created.
   Every feature of every release is free and Apache-2.0 (REQ-FREE,
   REQ-OPEN-SOURCE). Card `P2-01` is withdrawn.
2. **No data collection, in any release [user requirement].** The app keeps
   no content the user browses beyond the decision cache of section 9. There
   is no collection choice, no minus or undo control, no OK sample, no
   capture store, no on-device redaction of captures, no collected-data
   screen, no retention policy, no collection statistics, no iCloud capture
   sync, no self-export, no `TrainingExportSink`, no provider upload and no
   transfer consent. The developer receives no user data (REQ-NO-COLLECTION).
   The cards of track COL and the collection cards deferred from R1 (002,
   004, 026, 027, 028, 029, 033 to 036, 043, 046 to 049, 054 to 056 and 059,
   with their `-bdd` specs) are withdrawn.
3. **No personal training [user requirement].** Nothing trains on a user's
   data: no clustering of marks, no suggested filters, no personal adapter,
   no personal model history and no comparison of a user's releases. Loops
   L3 (the user's loop) and L4 (comparing a user's releases) are withdrawn.
4. **No iCloud sync, in any release [user requirement].** CloudKit is not
   used by any release. Filters, settings and model choices stay on the
   device where they were made (REQ-CONFIG-SYNC). Choosing a file from
   iCloud Drive in the system file picker is not sync. This supersedes
   ADR-0063 and the sync parts of ADR-0059 and ADR-0071.
5. **R3 tunes models in the open [user requirement; design choice for the
   mechanism].** In R3 the project fine-tunes basal starting models on
   openly licensed public datasets with the public Apache-2.0 framework
   `github.com/bajor/unpolar-post-training`, trains the Mac model once and derives
   the iPhone and iPad model from it (REQ-ONE-TRAINING), measures every
   trained model against its original on held-out dataset items and on the
   retention suite (REQ-MEASURED-RELEASE), and publishes every release with
   what is needed to repeat it: the framework tag, the recipe and constants,
   the dataset revisions and digests, the run report, the measurement record,
   a datasheet and a model card (REQ-OPEN-TRAINING). Releases are signed
   release files on the project's public Hugging Face repositories, linked
   from the website (track D).
6. **The user chooses the model in the app [user requirement].** Each device
   offers the bundled default, every imported project release and every
   compliant imported external model (R2 BYOM), activates the chosen one
   atomically and can roll back (REQ-MODEL-CHOICE, REQ-MODEL-ATOMIC,
   REQ-USER-MODELS). The app shows a project release's measurement record and
   model card. It never downloads a model: the release file reaches it only
   through the import of card 077 and BYOM-04 **[user requirement]**.
7. **Release allocation [user requirement].** R1 is unchanged. R2 keeps the
   engine (ENG), BYOM, determinism (DTI, ANE), imported site documents and
   the R2 gates. The project's training loops L0, L1, L2 and L5, the
   training-repository cards deferred from R1 (066b, 066e, 066f, 066h, 066j,
   078d) and track D (D-01, D-02) move to R3. R3 has no Premium scope.
8. **Requirements and gates [design choice].** A withdrawn requirement or
   gate keeps its row in its table, marked Withdrawn with this ADR, so that
   earlier records still resolve; nothing may be tagged with it or cite it as
   current. Withdrawn: REQ-PERSONAL-OPTIN, REQ-MINUS-UNDO,
   REQ-PREMIUM-DATA-TRAINING, REQ-COLLECTION-CHOICE, REQ-SYSTEM-LABELING,
   REQ-TRANSFER-CONSENT, REQ-ENCRYPTED-TRANSIT, REQ-DATA-VISIBILITY,
   REQ-PREMIUM-SAME-TOOLS, REQ-PREMIUM-MODEL-HISTORY; gates PAIR-01, CAT-01,
   VIEW-01, SEC-02 and FREE-01's Premium clause. Amended: REQ-PII-REDACTION
   (project corpora only), REQ-NO-COLLECTION, REQ-SENSITIVE-BY-DEFAULT,
   REQ-CONFIG-SYNC, REQ-INFORMED-CONSENT, REQ-FREE, REQ-OPEN-SOURCE,
   REQ-MODEL-CHOICE, REQ-ONE-TRAINING, REQ-MEASURED-RELEASE,
   REQ-MODEL-COMPARISON (the project's earlier releases), REQ-SITE-CHOICE,
   REQ-IMPORTED-SITES. New: REQ-OPEN-TRAINING with gate OPEN-01.
9. **Corpus redaction stays [design choice].** The project's training
   corpora still pass `local-training scrub` before any run (section 31.3,
   ADR-0046). The training repository owns that redaction configuration; it
   no longer waits for an app redactor.

## Consequences

- **Removed scope.** Section 2.0 is rewritten as the owner's 2026-12-21
  intent. Sections 8.8 (personal training), 9 (capture, sync, retention),
  10 (capture, sync, export, personal training), 31.2 and 31.7 (on-device
  redaction, collected data) and 32.2 and 32.3 (export and provider
  protocol) are removed or reduced to what the project's own training and
  model delivery need.
- **Reading earlier records.** ADRs up to ADR-0079, Done and Merged cards,
  withdrawn cards, measurements and research notes keep their text. Where
  they describe Premium, collection, capture sync, self-export or personal
  training, those features do not exist; this paragraph is how to read them.
- **Trade-off.** A user can no longer teach the model their own taste. A
  question the user writes is answered zero-shot by the chosen model, or by a
  project model tuned on public data for the kind of question it asks
  ([section 30.7](../30-inference-placement.md#307-fitness-for-the-task)).
  The rejected alternative, keeping collection only to evaluate models on the
  user's own marks, lost because the owner chose no stored user data at all.
- **Simpler product.** No consent for transfers, no special-category store
  of marks, no CloudKit entitlement and no billing reach any release, so
  App Privacy answers stay "Data Not Collected" in every release.

## Verification

`verify_architecture.py all` and `next_ticket.py --check` pass with the
withdrawn cards and moved release fields; a search for Premium, collection,
OK sample, self-export, capture sync and personal training in active
documents and active cards finds only statements that these do not exist.
Gate OPEN-01 in [section 20](../20-enforcement.md#203-gate-catalog) enforces
REQ-OPEN-TRAINING.

Acceptance: no active document or card plans a paid feature, a collection
feature, an iCloud sync or a personal training; R3 is the project's open
model tuning and publication; the user chooses among bundled, imported
project and imported external models on each device.

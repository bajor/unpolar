---
type: ADR
status: Accepted
amends: "0081, 0084, 0086"
amended_by: "0088 (opens sketch Release R6 after R5 for optional one-time paid automation of the exact public R5 personalized training pipeline; R1-R5 remain 100% free with zero billing/upload code and Apple App Privacy Data Not Collected), 0089 (shifts all releases after R2 by +1 to {R1, R2, R3, R4, R5, R6, R7}, moving this release from R5 to R6 with cards R6-01..R6-07 and sketch paid automation to R7 with cards R7-01..R7-05; R1-R6 remain 100% free), 0091 (shifts all releases after R3 by +1 to {R1, R2, R3, R4, R5, R6, R7, R8}, moving this release from R6 to R7 with cards R7-01..R7-07 while R1-R7 remain 100% free with zero billing/upload code)"
---
# ADR-0087: Open Release R5 for opt-in local pair collection, AI pair-to-question attribution, self-export, and fine-tuning generalization guard

## Context

**[user requirement, 2026-12-26 UTC]** The product owner decided to open a
fifth release, **R5**, after R4 so users who want to fine-tune their own
personal dense model outside the app can explicitly opt in to **local-only**
data collection visible and exportable **only by the user**:

- **Strict continuity of ADR-0081's core boundaries:** no release has Premium,
  accounts, developer telemetry/data collection, cloud/iCloud sync, or in-app
  training (`REQ-FREE`, `REQ-OPEN-SOURCE`, `REQ-NO-COLLECTION`,
  `REQ-CONFIG-SYNC`, `REL-01`). R1–R4 remain completely unchanged in scope.
- **Addressing the two gaps noted in [ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md):**
  1. Multi-question filters make a single dislike tap ambiguous without knowing
     which active filter question a post violated; R5 therefore snapshots **all
     active filters** alongside every captured pair and defines an explicit,
     auditable **local (off-app)** AI pair-to-question labeling pipeline running
     strictly on local open-weights models (zero external LLM APIs and zero
     sending user data anywhere).
  2. Single-question retention (HateCheck alone) did not detect quality loss on
     unmarked questions; R5 therefore requires a multi-domain, unseen-question
     **generalization and anti-forgetting guard** during fine-tuning.

## Decision

1. **Open Release R5 (`{R1, R2, R3, R4, R5}`) [user requirement].**
   - R1 (inference only), R2 (own Rust engine before DSS June 2027), R3 (BYOM,
     Core ML ANE, imported sites, Sites/Models AI prompt buttons), and R4 (full
     CUDA builds and project open model tuning on public datasets) keep their
     exact scope and order ([ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)).
   - **R5** ships strictly after R4, remains 100% free and open source
     (Apache-2.0), and adds zero developer data collection, zero Premium tier,
     zero iCloud sync, and zero in-app training runtime (`REL-01`).
2. **Opt-in local pair capture with active filter snapshot (`REQ-LOCAL-PAIR-COLLECTION`, `LCOL-01`) [user requirement].**
   - Local collection is controlled by an explicit per-device opt-in toggle
     that starts **OFF** by default and never syncs (`CFG-01`). While OFF, the
     extension shows zero marking icons, maintains zero candidate pool, and
     writes zero pair records.
   - Only when opted in (after accepting the R5 local-collection disclosure in
     the agreement, `LEGAL-01`), active supported sites display a small subtle
     icon on each post to mark disliked posts (with undo).
   - Marking a disliked post saves **one pair** locally on that device:
     1. the disliked post text (bounded by `storage_char_limit` /
        `item_text_byte_cap`),
     2. **one randomly selected earlier post from the same page holding a final
        `show` (non-dimmed) decision at draw time** (excluding `pending`,
        `dimmed`, manually revealed, and previously marked posts so contrast
        labels stay clean even under asynchronous 5 s inference; if no eligible
        earlier post exists yet on the page, the capture is refused with a
        brief non-blocking notice instead of storing an incomplete pair), and
     3. an immutable **snapshot of all active filters** on that device/domain
        at capture time (every question, answer list, hiding answers, and
        threshold).
   - Pairs and `LocalCollectionChoice` live strictly in the App Group
     `Sensitive/` store (`NSFileProtectionComplete`, excluded from backups,
     `PRIV-03`), bounded by a hard cap of **`N` pairs**, visible and deletable
     (single or all) only by the user, and never transmitted to the developer
     (Apple App Privacy stays "Data Not Collected").
3. **Data Collection UI, readiness indicator, user-only self-export, and AI instructions button [user requirement].**
   - The R5 **Data Collection** screen (reachable in Settings only in R5,
     visible only to the user) shows:
     - the current collected pair count (`count` against fine-tuning readiness
       threshold `M_min` and storage cap `N`),
     - a prominent **readiness indicator** that lights up once `count >= M_min`
       (both `N` and `M_min` are sized empirically in
       [R5-01](../r2-delivery/tasks/R7-01-r7-local-collection-attribution-and-generalization-design.md)
       from R4 `L1-04` and basal guidance — never invented),
     - full pair inspection, single-pair delete, and clear-all controls,
     - user-initiated **local self-export** (exact preview + digest + explicit
       confirmation via system file picker / AirDrop / share sheet, zero
       developer upload, `SEC-01`), explicitly warning that the exported file
       leaves app protection, can reveal political or personal views, and
       should stay strictly local on the user's own machine for the offline
       local-only pipeline (never uploading personal data to external cloud AI
       APIs or remote servers), and
     - a local **"Copy AI instructions to fine-tune your own model from
       exported data"** button ([R5-04](../r2-delivery/tasks/R7-04-r7-user-self-export-and-data-ui-copy-ai-instructions.md),
       depending on [R5-07](../r2-delivery/tasks/R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)
       so the tagged R5 guide exists before `URL-01` pins it) extending
       `platform/apple/shared/ai-instructions/urls.json` and `URL-01`
       ([ADR-0086](0086-in-app-ai-authoring-prompts-and-url-freshness.md)); the
       bundled prompt explicitly forbids the AI assistant from opening,
       reading, printing, or ingesting the user's export bundle, attributed
       outputs, or quarantine report into its context/API (the assistant only
       emits parameterized local CLI commands).
4. **Strictly local (off-app) AI pair-to-question labeling / attribution (`REQ-AI-PAIR-ATTRIBUTION`, `ATTR-01`) [user requirement, 2026-12-26 UTC; design choice].**
   - **Amendment note [user requirement, 2026-12-26 UTC]:** withdraws the
     earlier DIY `--allow-cloud-attribution` / cloud-AI option so both R5
     labeling and evaluation run strictly on local open-weights models with
     zero external LLM APIs and zero outbound network calls during user-data
     processing (explicitly separating one-time `local-training
     fetch-artifacts` weight/suite pre-staging — which reads zero user data —
     from offline user-data commands enforced by blocked-socket tests and
     import/lockfile SDK denylists).
   - Lives strictly outside the app in `github.com/bajor/unpolar-post-training`
     ([R5-05](../r2-delivery/tasks/R7-05-r7-ai-pair-to-question-attribution-pipeline.md)),
     running **exclusively** on a pinned **local on-machine open-weights
     `labeling_teacher` model** (a *labeling teacher* approved in `LIC-01`
     including output use for training — distinct from the *distillation
     teacher* primary Mac model in
     [section 8.10](../08-ml-architecture.md#810-one-training-derived-ios-model)),
     recording `attribution_model` and `attribution_model_digest` in the
     report. **Zero external LLM APIs, zero cloud attribution backends, and
     zero outbound data transmission** are planned or supported in R5:
     `local-training attribute` exposes no cloud-API flag and performs zero
     outbound network calls (users may still optionally run `local-training
     scrub` locally for defense-in-depth).
   - Takes the user's locally exported `(disliked_post,
     random_previous_ok_post, active_filters_snapshot)` pairs, runs an
     auditable local labeling step assigning each pair strictly to the matching
     question(s) available at capture time in its `active_filters_snapshot`,
     outputs structured per-question pairs with attribution
     rationale/confidence, and explicitly quarantines or drops
     ambiguous/conflicting pairs instead of guessing silently.
5. **Local fine-tuning, generalization, local teacher verification & anti-forgetting guard (`REQ-GENERALIZATION-GUARD`, `MEAS-04`) and R5 user-run scope [user requirement, design choice].**
   - Lives in `github.com/bajor/unpolar-post-training`
     ([R5-06](../r2-delivery/tasks/R7-06-r7-fine-tuning-generalization-and-anti-forgetting-guard.md),
     [R5-07](../r2-delivery/tasks/R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)).
   - **Separation from R4 project releases and R6 optional paid automation:**
     `OPEN-01`, `DATA-01`, `PRIV-01`, `RUN-01`, and `MEAS-01` continue to
     govern the project's public-dataset releases (`ops/publish-run`). R5
     **personal local user runs** (`local-training attribute`, `local-training
     finetune-user`, `local-training measure-generalization`) operate strictly
     offline on the user's own machine over pre-staged digest-verified
     artifacts and the user's own exported bundle (never uploading personal
     exports to RunPod, external LLM APIs, or any remote server, and never
     entering `ops/` project publication), gated by `ATTR-01`, `MEAS-04`, and
     `decisions qualify` (`TOOL-01`). The **sole** optional, explicitly
     user-consented exception to R5's no-upload boundary is sketch Release **R6**
     ([ADR-0088](0088-r6-optional-paid-one-time-automated-personalized-training.md)),
     where a user who chooses to purchase a one-time automated run signs a
     fresh per-run GDPR Art. 9 transfer consent (`EPH-01`) to execute this
     exact same offline, zero-external-LLM-API pipeline inside an isolated
     ephemeral worker.
   - Every dense model ([ADR-0082](0082-dense-models-only-no-moe.md))
     fine-tuned locally on attributed user pairs is evaluated strictly locally
     against its starting model across:
     1. held-out attributed user pairs (strict zero-leakage group split),
     2. a multi-domain, unseen-question EN+PL generalization & retention suite
        approved in the [commercial-use register](../14-licensing-strategy.md#commercial-use-register)
        (beyond HateCheck alone), checking separation (AUROC), balanced
        decision accuracy, and calibration (ECE/Brier) via paired bootstrap
        lower bounds (`metric_verdict`: `noWorse` vs `degraded`), and
     3. **always-local open-weights verification teacher check** (zero cloud
        backend option; `teacher_verdict`: `pass` vs `failed` with reason codes
        and post-[ADR-0083](0083-withdraw-deterministic-inference.md)
        margin-tolerant protocol locked in `R5-01`), running strictly locally
        on a pinned `LIC-01`-approved **verification teacher** model from a
        distinct model family (a same-family checkpoint is permitted only under
        the explicit `R5-01` `[design choice]` consistency-check fallback
        paired with independent public ground-truth labels) to verify candidate
        decisions on held-out user pairs and sampled unseen-question items
        without sending user data to any external LLM API.
   - Emits a **Generalization & Local-Teacher Verification Report** recording
     both `attribution_model_digest` and `verification_teacher_digest`,
     per-slice metric deltas, `metric_verdict`, `teacher_verdict`, and
     `withholding_reasons[]`, and refuses to package a model unless **both**
     `metric_verdict == noWorse` and `teacher_verdict == pass` (emitting
     structured withholding code `meas04_and_teacher_failed`,
     `meas04_degraded`, or `teacher_verification_failed`). A passing dense
     model is qualified by `decisions qualify` and imported offline into the
     app via `BYOM-04`/`077`.

## Consequences

- `ADR-0081` is amended for R5 only: developer data collection, Premium,
  accounts, iCloud sync, and in-app training remain forbidden in **every**
  release; opt-in local-only user pair collection, user self-export, and
  strictly local (off-app) personal fine-tuning with local-model pair labeling
  and local fine-tuning evaluation/generalization guard (zero external APIs,
  zero pipeline uploads) are restored strictly in **R5** with the new multi-question
  attribution and generalization design.
- `ADR-0086` is amended so that R5's Data Collection UI (`R5-04`) adds the
  user-export fine-tuning AI instructions prompt under the same `URL-01`
  pinned-manifest discipline (while R3 `BYOM-07` and R4 `D-03` stay unchanged
  and strictly open-dataset only).
- New requirements `REQ-LOCAL-PAIR-COLLECTION`, `REQ-AI-PAIR-ATTRIBUTION`, and
  `REQ-GENERALIZATION-GUARD` are defined in
  [section 2](../02-product-business-architecture.md#stable-requirement-references),
  enforced by gates `LCOL-01`, `ATTR-01`, and `MEAS-04` in
  [section 20](../20-enforcement.md#203-gate-catalog), and delivered by cards
  `R5-01`..`R5-07` in [docs/r2-delivery/README.md](../r2-delivery/README.md).

Acceptance: R1–R4 scopes and gates remain untouched; R5 is formally registered
across the roadmap, requirements, enforcement catalog, backlog DAG, and
validators with `verify_architecture.py all` and `next_ticket.py --check`
passing with zero errors.

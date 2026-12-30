---
type: Issue
id: "R7-04"
trail: R7-COL
release: R7
repository: github.com/bajor/unpolar
depends_on: ["R7-03", "R7-07"]
status: Deferred
---
# R7-04. R7 Data Collection UI: user-only local self-export and "Copy AI instructions" button (`URL-01`)

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md), [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Adds user-only local self-export (with exact preview, digest, and explicit
confirmation) and a local **"Copy AI instructions to fine-tune your own model
from exported data"** button directly in the R7 **Data Collection** screen
(`R7-03`), extending `platform/apple/shared/ai-instructions/urls.json` and gate
`URL-01`.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md),
  [Task R7-03](R7-03-r7-local-pair-store-data-ui-counter-and-readiness-indicator.md),
  and [Task R7-07](R7-07-r7-end-to-end-user-finetuning-workflow-and-qualification.md)
  (tagged R7 guide and `unpolar-post-training` release tag pinned by `URL-01`)
- [Task 081](../../r1-delivery/tasks/081-site-import-and-list.md) (`urls.json` & `URL-01` producer, promoted to R1 by [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)),
  [Task BYOM-07](BYOM-07-models-ui-copy-ai-instructions-and-url-check.md),
  and [Task D-03](D-03-models-ui-r6-training-ai-instructions.md)
- [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)
  and [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [LCOL-01, URL-01, SEC-01 and REL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **User-only local self-export (`r6-local-export.schema.json`):**
   - Project only effective complete pairs (excluding undone/deleted pairs and
     filtering out any control post whose export-time text hash matches a
     disliked post, computing hashes at export time only and never persisting
     them).
   - Present an exact preview before export (pair count, domains, filter
     snapshots included, byte size, and SHA-256 digest) plus a plain-language
     warning that exported files leave app protection, can reveal political or
     personal views, and should stay strictly local on the user's own machine
     for the offline local-only `unpolar-post-training` pipeline (never
     uploading personal exports to external cloud AI APIs or remote servers).
   - Export only after explicit user confirmation via system file picker,
     AirDrop, or share sheet — zero developer endpoint, zero automatic network
     upload (`SEC-01`, `REQ-NO-COLLECTION`, `REQ-FREE`).
2. **Data Collection UI "Copy AI instructions" button (`en` and `pl`):**
   - Add an accessible **"Copy AI instructions to fine-tune your own model
     from exported data"** button (localized `en` and `pl` in
     `Localizable.xcstrings`) beside the export control in the R7 Data
     Collection screen, with brief *"Copied"* / *"Skopiowano"* confirmation.
   - Copy the bundled static prompt locally (`UIPasteboard`/`NSPasteboard`)
     with zero network calls (`SEC-01`) and **zero user post text or user
     filters embedded in the prompt** (`REQ-SENSITIVE-BY-DEFAULT`).
   - The prompt includes a mandatory **non-inspection privacy guardrail**
     explicitly forbidding the AI assistant (including cloud coding assistants
     or chat tools) from opening, reading (`cat`), printing, summarizing, or
     ingesting the user's locally exported file (`r6-local-export.schema.json`),
     attributed pair outputs, quarantine report, intermediate
     vocabulary-selection/frequency tables, or trimmed vocabulary dumps into
     its context/API (paired
     with `ATTR-01`/`MEAS-04` content-free CLI stdout/stderr so running
     commands never echoes user post/filter text back into an agentic
     assistant's context): the assistant must **only** emit parameterized local
     shell commands with a file-path placeholder (e.g., `<path-to-export.json>`), leaving quarantine
     review strictly to the user or a local on-machine model, and instructs the
     user/assistant to run the strictly offline local off-app R7 pipeline in
     `github.com/bajor/unpolar-post-training`:
     1. one-time pre-staging (`local-training fetch-artifacts`, zero user data
        read) of pinned starting weights, teacher models, and `MEAS-04` suites,
     2. strictly offline AI pair-to-question labeling (`R7-05`, `ATTR-01`,
        pinned local open-weights `labeling_teacher` model only — zero external
        LLM APIs and zero network access),
     3. local offline dense-only fine-tuning & target-platform derivation —
        including export-tailored offline vocabulary trimming from the training
        split of the user's export (preserving tokens from the user's own
        exported posts and filters, with EN+PL-preserving general base backfill
        and post-trim per-profile temperature calibration refit) whenever
        targeting `ios-decision` or another platform needing a trimmed
        vocabulary ([section 36.2.2](../../36-custom-model-verification-and-import.md#3622-export-tailored-vocabulary-trimming-in-r7r8-personal-fine-tuning),
        `ADR-0082`, `REQ-ONE-TRAINING`),
     4. mandatory offline fine-tuning evaluation: generalization,
        anti-forgetting & pinned local `verification_teacher` guard (`R7-06`,
        `MEAS-04` — zero external LLM APIs and zero network access),
     5. offline qualification via `decisions qualify` (`github.com/bajor/unpolar-inference`),
        and
     6. offline file import back into `unpolar` (`BYOM-04` / `077`).
3. **Extend `urls.json` and `URL-01` (after `R7-07` tags the R7 guide):**
   - Record the `R7-07` `unpolar-post-training` release tag in `unpolar`'s R7
     release manifest and register every new R7 documentation and repository
     URL in `platform/apple/shared/ai-instructions/urls.json` obeying
     `ADR-0086`'s positive structural invariant (bare `repo_root` or
     `immutable_pin` matched against `architecture.lock.json`,
     `Package.resolved`, and the R7 release manifest for
     `unpolar-post-training`), verified offline in `make check-fast` and
     `--live` in Nightly (`N`) and Release (`R`).

## Verification and acceptance

- Inline behavioral tests (`@task-R7-04`, `@REQ-LOCAL-PAIR-COLLECTION`,
  `@REQ-NO-COLLECTION`, `@REQ-FREE`):
  - **B1.** Export preview matches the exact exported bytes and SHA-256 digest,
    validates against `r6-local-export.schema.json`, excludes undone/deleted
    pairs, and deduplicates overlapping control posts.
  - **B2.** Pressing the "Copy AI instructions" button in `en` and `pl` copies
    the localized prompt containing every cataloged R7 URL, the mandatory
    non-inspection clause forbidding the AI assistant from opening, reading, or
    ingesting export/attribution/quarantine files, intermediate
    vocabulary-selection/frequency tables, or trimmed vocabulary dumps into its
    context, and zero user post or filter content; a seeded EN or PL prompt
    fixture omitting the non-inspection clause fails (`LCOL-01`).
  - **B3.** Network observation records zero requests across preview, export,
    and clipboard copy (`SEC-01`), and `REL-01` confirms zero training
    dependencies enter the app.
  - **B4.** `URL-01` offline tests, fake-HTTP negative fixtures, and `--live`
    checks pass for all R7 URLs.

## Stop conditions

Do not upload exported data anywhere, do not embed user posts or filters in
the copied AI prompt, do not bundle training dependencies inside the app
(`REL-01`), and do not hardcode URLs outside
`platform/apple/shared/ai-instructions/urls.json`.

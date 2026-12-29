---
type: Issue
id: "D-03"
trail: D
release: R6
repository: github.com/bajor/unpolar
depends_on: ["BYOM-07", "D-02", "L0-09"]
status: Deferred
---
# D-03. Models UI (R6): extend AI instructions prompt with open model training framework URLs (`URL-01`)

**[user requirement, 2026-12-26 UTC; Deferred to R6; [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)]**
Once R6 ships the full public Apache-2.0 training framework
(`github.com/bajor/unpolar-post-training`, loops `L0`, `L1`, `L2`, and `L5`,
and public model publication in [D-01](D-01-publish-bundled-models.md) and
[D-02](D-02-link-public-models.md)), extend the Models / Custom Model Import
screen's **"Copy AI instructions to create your own model"** prompt
([BYOM-07](BYOM-07-models-ui-copy-ai-instructions-and-url-check.md)) so it
also guides an AI assistant through external open-dataset training, deriving,
measuring, qualifying, and packaging a dense model with
`github.com/bajor/unpolar-post-training`, while keeping every referenced URL
pinned and checked by `URL-01`.

## Read first

- [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)
  and [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)
- [Task BYOM-07](BYOM-07-models-ui-copy-ai-instructions-and-url-check.md)
- [Task D-01](D-01-publish-bundled-models.md) and
  [Task D-02](D-02-link-public-models.md)
- [Open model tuning on public datasets](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
  and [open-source training framework](../../08-ml-architecture.md#811-open-source-training-framework)
- [Commercial-use register](../../14-licensing-strategy.md#commercial-use-register)
- [URL-01, OPEN-01, MODEL-09 and SEC-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Extend the Models UI AI-instructions prompt (EN and PL):**
   - Keep the consistent **"Copy AI instructions to create your own model"**
     button label (`en`/`pl`, [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md))
     and extend the bundled EN/PL prompt templates from `BYOM-07` with concrete
     R6 open-training instructions:
     - Pinned `github.com/bajor/unpolar-post-training` URLs (`immutable_pin`
       matching the `unpolar-post-training` release tag recorded in the `D-02`
       release manifest, plus bare `repo_root`) for the training
       guide, `local-training` commands (`scrub`, `train`, `derive`, `measure`,
       `package`, `check`), protected constants and the open-source
       (`LIC-01`-approved permissive OSI) LoRA fine-tuning / GGUF export /
       temperature-calibration workflow (decoupled from `basal` CLI tools per
       [ADR-0090](../../adr/0090-decouple-from-basal-from-r2-onward.md)),
       plus local vs RunPod execution notes.
     - Pinned `github.com/bajor/unpolar-architecture` URLs (`immutable_pin`
       matching `architecture.lock.json`) for open model tuning
       (`docs/08-ml-architecture.md#88-open-model-tuning-on-public-datasets`),
       the commercial-use dataset/model register
       (`docs/14-licensing-strategy.md#commercial-use-register`), and BYOM
       admission (`docs/36-custom-model-verification-and-import.md`,
       `docs/36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms`,
       `docs/adr/0082-dense-models-only-no-moe.md`), explicitly covering offline
       vocabulary trimming (`local-training derive`) for `ios-decision` and
       optionally other admitted mobile/desktop profiles.
     - Pinned public Hugging Face starting-model / reference-release links
       (`immutable_pin` matching `public_copy` revisions in the `D-02` release
       manifest) and `github.com/bajor/unpolar-inference` (`Package.resolved`
       tag) `decisions qualify` CLI docs.
     - Explicit reminders of the ADR-0081 / ADR-0086 boundaries: training runs
       strictly outside the app (`REL-01`), exclusively on openly licensed
       public datasets (`REQ-COMMERCIAL-USE`, pointing to the project's
       `REQ-OPEN-TRAINING` framework and recipes) and never on unpolar user
       browsing data or filters (`REQ-NO-COLLECTION`), only dense models are
       admitted (`ADR-0082`), and the resulting release bundle is imported
       offline as a file (`REQ-USER-MODELS`, `REQ-MODEL-CHOICE`).
2. **Update single URL manifest and `URL-01` checks:**
   - Add all new `unpolar-post-training`, `unpolar-architecture`, and public
     Hugging Face URLs (bare `ref_kind: "repo_root"` or `"immutable_pin"`
     matched against `architecture.lock.json`, `Package.resolved`, and the
     `D-02` release manifest) to
     `platform/apple/shared/ai-instructions/urls.json`.
   - Verify `tools/repo check-ai-instruction-urls` passes both offline
     (`make check-fast`) and `--live` (Nightly `N` and Release `R`), including
     `HTTP 200` and `#anchor` checks for every new `unpolar-post-training` and
     Hugging Face link.

## Verification and acceptance

- Inline behavioral tests (`@task-D-03`, `@REQ-USER-MODELS`,
  `@REQ-OPEN-TRAINING`, `@REQ-NO-COLLECTION`):
  - **B1.** Pressing the button on the Models / Import screen in `en` and `pl`
    copies the updated R6 training prompt referencing `unpolar-post-training`,
    `unpolar-inference`, `unpolar-architecture`, and public Hugging Face model
    links, with zero network requests (`SEC-01`) and zero user data.
  - **B2.** `URL-01` offline tests and fake-HTTP negative fixtures verify
    every added R6 URL entry and reject stale/404/broken-anchor URLs.
  - **B3.** `tools/repo check-ai-instruction-urls --live` passes against the
    live GitHub and Hugging Face URLs in nightly and release checks.

## Stop conditions

Do not bundle training code or dependencies inside the Apple app (`REL-01`),
do not add any in-app downloader or URL model import (`REQ-MODEL-CHOICE`), and
do not hardcode URLs outside
`platform/apple/shared/ai-instructions/urls.json`.

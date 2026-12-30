---
type: Issue
id: "BYOM-07"
trail: BYOM
release: R5
repository: github.com/bajor/unpolar
depends_on: ["BYOM-04", "BYOM-06", "081"]
status: Deferred
---
# BYOM-07. Models UI: "Copy AI instructions to create your own model" button and URL freshness check (`URL-01`)

**[user requirement, 2026-12-26 UTC; Deferred to R5; [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)]**
On the containing app's **Models / Custom Model Import** screen
([BYOM-04](BYOM-04-custom-model-import-ui-and-rollback.md),
[077](../../r1-delivery/tasks/077-model-import-and-rollback.md)), give users a
one-tap **"Copy AI instructions to create your own model"** button that copies
a self-contained prompt to the clipboard so an AI coding assistant can help
them prepare, convert, quantize, or train externally on openly licensed public
datasets (never on unpolar user browsing data or filters) and qualify a
compatible dense model for unpolar using unpolar's repositories, verified by
the `URL-01` checker introduced in R1 card
[081](../../r1-delivery/tasks/081-site-import-and-list.md) ([ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)).

> **Placement and ADR-0081 boundary ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)):**
> `unpolar` has no data-collection UI and never collects, exports, or trains on
> user browsing data in any release (`REQ-NO-COLLECTION`, `REL-01`). This
> control belongs on the **Models / Custom Model Import** screen (`BYOM-04` /
> `077`). Once R6 ships the full open training framework
> (`github.com/bajor/unpolar-post-training` loops `L0`, `L1`, `L2`, and `L5`,
> and public releases `D-01`/`D-02`),
> [D-03](D-03-models-ui-r6-training-ai-instructions.md) extends
> this same prompt (keeping the same button label) with the live R6
> open-training URLs and commands.

## Read first

- [Task BYOM-04](BYOM-04-custom-model-import-ui-and-rollback.md),
  [Task BYOM-06](BYOM-06-dense-only-admission.md) and
  [Task 077](../../r1-delivery/tasks/077-model-import-and-rollback.md)
- [Section 36: Custom model verification and import](../../36-custom-model-verification-and-import.md)
- [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
  [ADR-0082](../../adr/0082-dense-models-only-no-moe.md) and
  [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)
- [Task 081](../../r1-delivery/tasks/081-site-import-and-list.md)
  (shared `urls.json` manifest and `URL-01` checker, promoted to R1 by [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md))
- [MODEL-03, SEC-01 and URL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Models / Import Model UI button (iOS/iPadOS and macOS):**
   - Add an accessible **"Copy AI instructions to create your own model"**
     button (localized `en` and `pl` in `Localizable.xcstrings`) on the
     Models / Custom Model Import screen (`BYOM-04`), with brief confirmation
     feedback (*"Copied"* / *"Skopiowano"*).
   - Pressing the button copies the bundled prompt to the system clipboard
     (`UIPasteboard` / `NSPasteboard`) purely locally: zero network requests
     (`SEC-01`), zero model downloads (`REQ-MODEL-CHOICE`), zero user filters
     or browsing data (`REQ-NO-COLLECTION`, `REQ-SENSITIVE-BY-DEFAULT`), and no
     payment or account requirement (`REQ-FREE`).
2. **Bundled R5 model-authoring AI prompt and URL catalog entries:**
   - Extend `platform/apple/shared/ai-instructions/urls.json` (created by R1
     [081](../../r1-delivery/tasks/081-site-import-and-list.md))
     with every external URL referenced by the model prompt, using bare
     `ref_kind: "repo_root"` or `ref_kind: "immutable_pin"` matching the app's
     lockfiles (`architecture.lock.json` and `Package.resolved` for
     `DecisionKit`; [ADR-0086](../../adr/0086-in-app-ai-authoring-prompts-and-url-freshness.md)).
   - Author the static EN and PL R5 model-authoring prompt templates reading
     their links from `urls.json`. The prompt instructs an AI assistant to:
     - Read the pinned repository docs in `github.com/bajor/unpolar-inference`
       (`docs/r2-model-requirements.md`, `contract/`, and the
       `decisions qualify` CLI), `github.com/bajor/unpolar-architecture`
       (`docs/36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar`,
       `docs/36-custom-model-verification-and-import.md#3621-vocabulary-size-constraints-and-vocabulary-trimming-ios-and-other-platforms`,
       and `docs/adr/0082-dense-models-only-no-moe.md`), and the stable
       `repo_root` of `github.com/bajor/unpolar-post-training` (pointing to
       the late-R1 `071d` BF16 vocabulary-trim and Q4 quantization reference
       scripts already shipped there; generalized non-basal `local-training
       derive` CLI support is delivered in R6 by
       [`L0-09`](L0-09-first-loop.md) and documented in `D-03`, while in R5
       authors apply the `BYOM-01` offline trimming contract via those
       reference scripts or external tooling and verify with `decisions
       qualify`).
     - Follow every hard admission criterion from the pinned contract (dense
       architectures only — no MoE, `BYOM-06`; read-only `mmap` with no `mlock`
       or `CPU_REPACK`; declarative decision contract without free-text
       generation or executable code; unconditional per-profile `vocab_size`
       and `.uvocab` byte caps, plus offline **vocabulary trimming** when
       targeting `ios-decision` with a large-vocab model — and optionally for
       `android-decision` or desktop profiles to fit artifact caps or cut
       disk/`mmap` footprint — applying one shared old-to-new token-ID map to
       tokenizer metadata, `token_embd.weight`, and untied `output.weight`,
       preserving merge closure, byte/special/option-code tokens, and
       standalone `PromptFitPort`/language checks; offline qualification via
       `decisions qualify`). Derive any
       concrete numeric file, RAM, or context caps directly from the pinned
       contract files or point to the pinned section 36.2 table instead of
       hand-duplicating magic numbers in prose.
     - State clearly that any external model preparation or fine-tuning runs
       outside the app strictly on openly licensed public datasets and never on
       unpolar browsing data or filters, and guide the user to import the
       resulting model bundle offline via the system file picker, AirDrop, or
       the iCloud Drive file picker.
3. **URL freshness verification (`URL-01`):**
   - Extend `tools/repo check-ai-instruction-urls` (from R1 `081`) to cover
     the model-prompt templates and pinned `unpolar-inference` /
     `docs/architecture/` paths in offline mode (`make check-fast`) and in
     `--live` mode (Nightly `N` and Release `R`).

## Verification and acceptance

- Inline behavioral tests (`@task-BYOM-07`, `@REQ-USER-MODELS`,
  `@REQ-NO-COLLECTION`, `@REQ-FREE`):
  - **B1.** Pressing the button on the Models / Import screen in `en` and `pl`
    copies the localized prompt to the clipboard, shows copied confirmation,
    contains every cataloged R5 model URL, and includes zero user-filter or
    browsing data.
  - **B2.** Network observation (`SEC-01`) records zero network requests when
    rendering the screen or pressing the copy button, and no URL import field
    is added (`077-bdd` B6).
  - **B3.** `URL-01` offline tests pass on the shipped manifest and fail on
    seeded regressions (uncataloged URL, legacy `entire.com` URL, unpinned
    `blob/main/` file path, stale lock ref, broken pinned anchor, fake-HTTP
    `404`, fake-HTTP missing `#anchor`).
  - **B4.** `tools/repo check-ai-instruction-urls --live` passes against the
    live GitHub repositories in nightly and release runs.

## Stop conditions

Do not add any data-collection UI, training runtime code or training dependency
inside the app (`REL-01`), do not add a URL download/import field, and do not
hardcode URLs outside `platform/apple/shared/ai-instructions/urls.json`.

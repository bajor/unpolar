---
type: ADR
status: Accepted
amended_by: "0087 (adds R5 Data Collection UI local 'Copy AI instructions' button for user-exported pair fine-tuning in R5-04 under URL-01; R3 BYOM-07 and R4 D-03 stay unchanged), 0089 (shifts releases after R2 by +1 so SITE-R4-01 and BYOM-07 ship in R4, D-03 ships in R5, and Data Collection UI AI instructions R6-04 ship in R6), 0091 (shifts releases after R3 by +1 so SITE-R5-01 and BYOM-07 ship in R5, D-03 ships in R6, and Data Collection UI AI instructions R7-04 ship in R7), and 0098 (promotes Sites UI (i) Copy AI instructions, urls.json, and URL-01 into R1 card 081; SITE-R5-01 folded into 081; BYOM-07 extends 081 in R5)"
---
# ADR-0086: Local AI-authoring prompts in Sites and Models UI and URL freshness gate (`URL-01`)

## Context

**[user requirement, 2026-12-26 UTC]** Users should be able to copy ready-made
AI instructions directly from the containing app so an AI coding assistant can
help them (a) generate a valid custom site document for the Sites UI and
(b) create or train a compatible custom model referencing unpolar's open
repositories, with an automated check ensuring that every URL referenced in
the copied prompts stays current.

Two architectural constraints govern placement and link integrity:

1. **[verified, [ADR-0081](0081-no-premium-no-collection-open-model-tuning-in-r3.md)]** `unpolar` has no data-collection UI, no export of
   browsed/marked data, and no in-app or personal training on user data in any
   release (`REQ-NO-COLLECTION`, `REL-01`).
2. **[verified, [ADR-0071](0071-r2-custom-model-import-and-free-local-collection-export.md), [ADR-0084](0084-r2-engine-first-type-design-and-hardening.md)]** Imported site documents (`080`–`082a`)
   and custom dense model import (`BYOM-01`..`BYOM-06`, `077`) ship in **R3**,
   while the full open model tuning framework
   (`github.com/bajor/unpolar-post-training`, loops `L0`, `L1`, `L2`, and `L5`,
   and public Hugging Face model releases `D-01`/`D-02`) ships in **R4**. R1
   and R2 have neither feature.

## Decision

1. **Release and UI placement [user requirement, design choice].**
   - **R3 — Sites / Import Site UI (`081`):** add a local **"Copy AI
     instructions to create your own site"** button (`en`/`pl`, card
     [SITE-R3-01](../r2-delivery/tasks/SITE-R5-01-sites-ui-copy-ai-instructions-and-url-check.md)).
   - **R3 — Models / Custom Model Import UI (`BYOM-04` / `077`):** add a local
     **"Copy AI instructions to create your own model"** button (`en`/`pl`,
     card [BYOM-07](../r2-delivery/tasks/BYOM-07-models-ui-copy-ai-instructions-and-url-check.md)).
     No data-collection screen exists; the control belongs on the Models /
     Import Model screen.
   - **R4 — Models / Custom Model Import UI (`D-03`):** keep the same
     **"Copy AI instructions to create your own model"** button label and
     extend the bundled prompt with the newly shipped
     `github.com/bajor/unpolar-post-training` open-training guide, commands,
     and public Hugging Face links from `D-01`/`D-02`
     ([D-03](../r2-delivery/tasks/D-03-models-ui-r6-training-ai-instructions.md)).
2. **Compatibility with ADR-0081 (no collection, no personal training) [design choice].**
   - Copying a prompt is purely local (`UIPasteboard` / `NSPasteboard`): zero
     network requests (`SEC-01`), zero user filters or browsing data
     (`REQ-NO-COLLECTION`, `REQ-SENSITIVE-BY-DEFAULT`), and zero in-app
     training code or downloader (`REL-01`, `REQ-MODEL-CHOICE`).
   - The model-authoring prompt explicitly instructs external, offline model
     preparation or open-dataset training outside the app (never on unpolar
     browsing history or user filters), restricted to dense models
     ([ADR-0082](0082-dense-models-only-no-moe.md)), qualified via
     `decisions qualify`, and imported as an offline file (`REQ-USER-MODELS`).
3. **Single producer for manifest and checker [design choice].**
   - [SITE-R3-01](../r2-delivery/tasks/SITE-R5-01-sites-ui-copy-ai-instructions-and-url-check.md)
     is the sole producer of `platform/apple/shared/ai-instructions/urls.json`
     and `tools/repo check-ai-instruction-urls` (`URL-01`).
   - [BYOM-07](../r2-delivery/tasks/BYOM-07-models-ui-copy-ai-instructions-and-url-check.md)
     depends on `SITE-R3-01` (alongside `BYOM-04` and `BYOM-06`) and extends
     the manifest; [D-03](../r2-delivery/tasks/D-03-models-ui-r6-training-ai-instructions.md)
     depends on `BYOM-07` and `D-02` and extends it for R4.
4. **Immutable URL pinning and contract-derived caps (`URL-01`) [design choice].**
   - To prevent link rot inside already-shipped app binaries when files are
     later renamed, every entry in `urls.json` declares `ref_kind` under a
     positive structural invariant:
     - `repo_root`: strictly a bare `https://github.com/bajor/<repo>` landing
       URL with an empty path (no `/blob/`, `/tree/`, `/raw/`, or subpath), or
     - `immutable_pin`: every URL carrying a non-empty path must be pinned to
       an immutable release tag or commit SHA matching its authoritative
       lockfile or release manifest (`architecture.lock.json` for
       `unpolar-architecture`, `pnpm-lock.yaml` for `@unpolar/sites`,
       `Package.resolved` for `DecisionKit`, and in R4 the release manifest
       from `D-02` for the `unpolar-post-training` release tag and Hugging Face
       `public_copy` revisions).
   - `URL-01` rejects any `repo_root` entry carrying a path, any non-pinned
     path (`blob/main/`, `tree/main/`, `raw.githubusercontent.com/.../main`,
     `master`, or stale lock ref), legacy `entire.com` links, and uncataloged
     URLs in rendered EN/PL prompts; verifies pinned paths/anchors locally plus
     fake-HTTP failure fixtures in `make check-fast` (Stages `C`, `P`, `B`);
     and runs `--live` HTTPS `200` + Markdown `#anchor` checks in Nightly (`N`)
     and Release (`R`).
   - Numeric model caps (file size, handler/service RAM, context allowance) are
     either generated from the pinned contract or referenced via the pinned
     [section 36.2](../36-custom-model-verification-and-import.md#362-hard-qualification-criteria-unpolar-performance-unpolar-inference-unpolar)
     and `unpolar-inference` links rather than hand-duplicated in prose.

## Consequences

- R1 and R2 stay completely unchanged (`URL-01` is excluded until R3 in
  [section 20](../20-enforcement.md#203-gate-catalog),
  `r2-delivery-contract.yaml`, and `verify_architecture.py`).
- Every lockfile bump in `github.com/bajor/unpolar` updates the pinned URLs in
  `urls.json` under `URL-01`, so new releases ship current links while older
  shipped binaries keep resolving their immutable permalinks.

Acceptance: `SITE-R3-01`, `BYOM-07`, and `D-03` wire the two UI copy controls
and single `urls.json` manifest cleanly across R3 and R4, `URL-01` rejects
unpinned `blob/main/` file paths, stale lock refs, and live 404/broken anchors,
and zero R1/R2 scope or ADR-0081 boundary is weakened.

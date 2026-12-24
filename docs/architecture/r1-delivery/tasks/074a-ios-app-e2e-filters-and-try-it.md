---
id: "074a"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["074", "041b"]
status: Planned
---
# 074a. Extend local `npx e2e` iOS app E2E suite for filters, starter library, Try it and model preparation

**[user requirement, 2026-12-20 UTC; ADR-0079]** Extend the local `pre-push`
iOS/iPadOS `npx e2e` suite (`041b`, gate `SMK-02`, never in CI) to verify every
Group I user-facing app capability once the filter editor, starter library,
"Try it" preview, and `ModelPreparation` wiring ship in task `074`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0079](../../adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)
- [ADR-0078](../../adr/0078-simulator-fallback-for-functional-device-checks.md)
- [Task 041b](041b-ios-app-e2e-shell-and-pre-push-hook.md)
- [Task 074](074-filter-editor-and-try-it.md)
- [ADR-0060](../../adr/0060-summed-dim-probability-and-threshold-help.md) and [ADR-0066](../../adr/0066-three-ios-nine-macos-questions.md)

## Deliver

1. Extend `tests/e2e/ios/` (executed solely by local `pre-push`
   `make check-e2e-ios` / `make check-e2e`, never in GitHub Actions CI) with
   end-to-end behavioral journeys covering all Group I iOS/iPadOS app
   functionalities from task `074`:
   - **`ModelPreparation` & provenance:** verify first-launch preparation
     progress/ready state, `NeedsPreparation` recovery banner (with "Try it"
     disabled until a valid `PreparationStamp` exists), and the read-only
     **Legal & About** active-model provenance row naming `pico-t`.
   - **Bundled X & Instagram site switches (`045a`):** verify both `x` and
     `instagram` appear in Sites & Settings enabled by default on fresh
     install, toggling either off persists across app relaunch, and global
     filtering disable/re-enable preserves explicit per-site off choices.
   - **Domain filter lifecycle:** create filters for `x.com` and
     `instagram.com`, verify `twitter.com` resolves to `x.com`'s single
     canonical slot (naming the held filter and offering confirmed replace),
     verify unmapped domains appear under "No site covers this domain", and
     verify enable/disable, edit, delete, and persistence across app relaunch.
   - **iOS question, answer, dim-switch & threshold rules:** verify the
     3-question cap on iOS/iPadOS (`ADR-0066`) and its tap info explanation;
     verify 2–5 answers per question (no delete at 2, no add at 5); verify
     per-answer dim switches follow reordered answers, flips are never refused
     individually, and saving with 0 or all answers switched on is refused with
     the rule shown; verify threshold editing (0.05–0.95 step 0.05) and its
     tap ADR-0060 info popover.
   - **EN/PL charset & `PromptFitPort` counters/refusals:** verify live
     character and post-token allowance counters update while typing, verify a
     disallowed non-EN/PL character is refused by naming the offending
     character, and verify an over-token-budget draft keeps the user's draft
     and displays the `PromptFitPort` token count vs allowed count with its
     info popover.
   - **Starter library:** verify all three locked EN/PL starter templates are
     present and inactive by default, and can be added to or replace a domain's
     filter after confirmation.
   - **"Try it" preview:** run on synthetic typed/pasted text, assert answer
     probabilities render, confirm adjusting threshold or flipping a dim switch
     updates the preview without re-running inference, confirm editing the
     question or an answer re-runs inference, confirm empty input prompts for
     text without running inference, and assert via pre/post container snapshot
     that "Try it" creates zero files under the app's App Group `Sensitive/`
     directory (app-originated zero-network guarantees stay verified by `074`'s
     native tests and `057`'s `SEC-01` audit, separate from `npx e2e`'s own
     runner traffic).
2. Refresh synthetic `e2e` replay caches cleanly (zero secrets or real user
   text) and keep local `pre-push` affected-closure selection accurate for
   `filter-settings`, `model-management`, `platform-apple`, and
   `platform-apple-ios`.

## Verification and evidence

Real local `make check-e2e-ios` run on `UnpolarIOS` (iOS Simulator `iPad Air
11-inch (M3)` / `iPhone Air` or paired `iPad Air M3` per `ADR-0078`) plus
targeted tests (`@task-074a`, `@REQ-USER-FILTERS`, `@REQ-MODEL-ATOMIC`,
`@REQ-LOCAL-INFERENCE`, `@REQ-RUNTIME-PROMPTS`, `@REQ-AGENCY`):
- **B1.** Given `UnpolarIOS` with Group I features active, when
  `make check-e2e-ios` executes the full bundled-sites, filter,
  starter-library, `PromptFitPort`, `ModelPreparation`, and "Try it" journeys,
  then every behavioral assertion and the pre/post App Group `Sensitive/`
  zero-write check pass with zero leaked R2 controls.

## Seeded deviations

- Allow saving a question with all answers switched on, or silently allow a
  fourth question on iOS: **B1** fails and blocks local `pre-push`.
- Re-activate a starter template automatically on fresh install: **B1** fails.
- Leave "Try it" enabled while `PreparationStamp` is invalid: **B1** fails.

## Stop conditions

Never add `make check-e2e-ios` to GitHub Actions CI. Never use real user text
or personal social accounts in "Try it" fixtures (`HYG-01`). Never treat iOS
Simulator `npx e2e` inference runs as physical `PERF-01`/`PERF-09` evidence
(`ADR-0078`).

## Acceptance

The local `pre-push` iOS `npx e2e` suite exercises and guards all R1 iOS/iPadOS
app functionalities end-to-end (shell + filters + starter library + "Try it" +
model preparation) without entering CI.

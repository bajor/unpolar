---
id: "040"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["039"]
status: Done
completed_at: 2026-12-29
completed_commit: "79e5340859f3883061159980de1c5431be01e23a"
completed_ref: "https://entire.com/gh/bajor/-/trails/277/changes/unpolar/51"
---
# 040. Implement app-side site settings

**[design choice]** The native app uses the same catalog and transitions as the popup.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Site controls](../../06-plugin-architecture.md#choosing-sites)
- [State freshness](003-authoritative-state-freshness.md)
- [Feature composition](../../04-component-architecture.md#dependency-direction)

## Deliver

1. Compose the existing filter-settings feature into native Settings on all app
   platforms, using the generated site catalog and authoritative stored revisions.
2. Present the same declared read scopes and R1 filtering states as the popup.
   Surface expected-revision conflicts and unsupported/denied Safari access clearly.
3. Persist through the existing adapter; localize all Settings labels and
   accessibility help text in `Localizable.xcstrings` (`en`, `pl`); do not
   create an app-private preference copy or promise immediate app-to-page push
   unsupported by task 023.
4. Add no collection switch in R1: R1–R6 collect nothing, and no release has
   background developer collection
   ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
   [ADR-0088](../../adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
5. **[user requirement, 2026-12-06]** Show this device's `DecisionSettings`
   in Settings: the timeout, the window of posts below the screen and the result
   cache size, each with its default, its range from `perf/budgets.yaml`
   `decision_wait`. These settings stay on the device. Put an accessible
   information button beside each setting.
   Explain the admission timeout and late results, the visible posts that
   go first and the three posts below the screen right after them, idle
   prefetch up to the window,
   and the cache's entry and byte bounds and eviction
   ([section 29.9.1](../../29-device-performance.md#2991-per-post-wait-deadline-window-and-decision-cache), [ADR-0057](../../adr/0057-five-seconds-per-post.md)).

## Verification and evidence

Exercise app and popup adapters against a shared fixture catalog/store, including
relaunch and a conflicting save; verify the committed state agrees. The live app
still has no site until task 045a. Page refresh belongs to task 042, and
active task 075 verifies actual X and Instagram switching
([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md),
[ADR-0064](../../adr/0064-architecture-review-hardening.md)).

## Stop conditions

Do not require the app to remain running while browsing or introduce a helper
daemon. An unclear cross-process update behavior returns to the qualified contract.

## Acceptance

Both app and popup manipulate the same native site switches, while the app
alone edits `DecisionSettings` (`DecisionSettingsTransition` in
`filter-settings`), without duplicated policy, misleading activation claims or a
continuously running companion.

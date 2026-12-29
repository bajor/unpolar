---
id: "023"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["022"]
status: Done
completed_at: 2026-12-25
completed_commit: "9d8ed9bf77f31841e1d233692bcd99eb536b0e16"
completed_ref: "https://github.com/bajor/unpolar/pull/39"
---
# 023. Qualify Safari lifecycle assumptions on devices

**[design choice]** Test platform assumptions before relying on them for privacy.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Safari assumptions](../../06-plugin-architecture.md#activation-on-a-page)
- [Freshness decision](003-authoritative-state-freshness.md)
- [Physical matrix](../../29-device-performance.md#295-device-coverage)

## Deliver

1. Use a narrow fixture-only canary to observe popup access, permission
   reporting (`permissions.contains`), `browser.action.setBadgeText({ text: "!" })`
   visibility on iPadOS Safari (Page Settings sheet vs toolbar icon) and macOS,
   and registration/restart behavior on
   supported platforms (`optional_host_permissions` is forbidden in R1 by
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 12 and
   waits for R2 imported sites).
2. Exercise every refresh mechanism task 003 selected, including macOS side-by-side
   app/Safari, new tabs with a live cached background, mobile return-to-Safari,
   concurrent native message delivery order under Swift + JS (specifically
   measuring whether `ItemBatch` / `Supersede` serialize behind a cold
   `Warmup(token)` in Safari; on iOS/iPadOS **never** return `warming` early and
   close `NSExtensionContext` mid-load because iOS/iPadOS immediately suspends
   `.appex` via `SIGSTOP` — if Safari serializes `sendNativeMessage`, qualify a
   short ~3 s synchronous `Warmup` cap for `766.55 ms` `pico-t` on iPadOS, a
   JS `background` local `warmingUp` flag for immediate `Paused(warmingUp)`
   popup responses, and early-reply (`deferred` for remaining batched items
   after one decode while keeping `ItemBatch` batching per `native_batch.max_items`)
   bounding `PERF-06` control-message delay to at most one decode, plus
   separate shader-compile/Plan B handling on macOS), and iOS
   `windows.WINDOW_ID_NONE` vs real window ID behavior ([section 30.9](../../30-inference-placement.md#309-measurements-and-decisions-still-needed) item 11).
3. Record actual supported APIs/events and negative cases, then update the authoritative
   contract where assumptions failed. Confirm `optional_host_permissions` remains
   absent in R1. Do not add persistent capture or real-user text.

## Verification and evidence

Attach source/destination/tool identities and reproducible event/request traces
from simulator and required physical checks. Verify the containing app need not
run while browsing. Label unobserved matrix rows missing, not implicitly supported.

## Stop conditions

An unreliable event or missing permission API blocks the dependent implementation
until the contract has a qualified replacement or explicit owner-approved amendment.
Never substitute constant polling or a broader host grant silently.

## Acceptance

The R1 activation/freshness design rests on observed supported Safari behavior,
including the previously missed macOS and cached-background cases.

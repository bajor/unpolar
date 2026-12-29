---
id: "042"
trail: E
repository: github.com/bajor/unpolar
depends_on: ["038"]
status: Done
completed_at: 2026-12-29
completed_commit: "7e4c8d3184cb698b1c054a9f16fbc80a646c6158"
completed_ref: "https://entire.com/gh/bajor/-/trails/283/changes/unpolar/52"
---
# 042. Implement inert page activation and state refresh

**[design choice]** Page work starts and stops under the qualified current authority.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Activation rules](../../06-plugin-architecture.md#activation-on-a-page)
- [Freshness decision](003-authoritative-state-freshness.md)
- [Physical qualification](023-safari-lifecycle-qualification.md)

## Deliver

1. Start content scripts inert: perform only the approved JS↔JS
   `GetPageState(siteId, origin)` authorization handshake
   before any DOM reading or observer exists.
2. Apply the qualified popup/app/resume/focus/navigation refresh mechanism. On
   denial or stale generations, stop observation, drop transient state and remove controls.
3. Keep background lifetime irrelevant to correctness. Implement only the bounded
   messages/events approved in SITE-01/PERF-06, not per-item status polling.
4. With no active filter for the page's domain, stay inert after the
   handshake. No release creates a minus control or sample pool ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md);
   [section 6](../../06-plugin-architecture.md#activation-on-a-page) item 7).

## Verification and evidence

Use a fake bridge for deterministic activation/interleaving fixtures and Safari
journeys for the actual refresh path, including macOS side-by-side and new cached
tabs. Count observable reads/messages and assert zero content reads while unauthorized.

## Stop conditions

Do not use unqualified fallback events, timers or app push to hide a failed refresh
contract. Report any mismatch between observed Safari behavior and task 003.

## Acceptance

Unauthorized pages remain inert, and current authorization changes stop
transient page observation without dependence on an always-running process.
Task 075 upgrades the handshake to the combined effective revision once filters
and inference exist (ADR-0064 decision 12).

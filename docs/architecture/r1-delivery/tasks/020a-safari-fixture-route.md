---
id: "020a"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["019", "017a"]
status: Done
completed_at: 2026-12-24
completed_commit: "0cc04ad322a14ccf5f0c107aa850c6308d8f122b"
completed_ref: "https://entire.com/gh/bajor/-/trails/192/changes/unpolar/36"
---
# 020a. Qualify isolated Safari fixture access

**[design choice]** Make real browser canaries possible without widening production hosts.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Safari verification](../../22-apple-verification.md#223-debugging-and-observable-smoke-verification)
- [Site scope](../../06-plugin-architecture.md#site-plugins)
- [SITE-01 and REL-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Qualify a signed test configuration with an in-process `NWListener` fixture
   host embedded in the `XCUITest` runner explicitly bound to a **fixed default
   loopback endpoint** (`127.0.0.1:41973` or configurable deterministic port,
   never an ephemeral random port that breaks `017a`'s one-time Safari site
   permission across runs, and never `0.0.0.0`, which triggers an iPadOS
   **Local Network** permission prompt blocking unattended `device-lab` runs —
   requiring no LAN IP, no custom root CA, and surviving unplugged
   battery runs in `079`), test catalog/manifest (`"manifest_version": 3`,
   `"permissions": ["nativeMessaging", "storage", "tabs"]`, `"background": { "scripts": ["background.js"], "persistent": false }`,
   a Debug/Test-only launch-argument App Group temp-directory override for unsigned macOS XCUITest on hosted
   `macos-26`, and a Debug/Test-only exception
   for `http://127.0.0.1/*` in `SITE-01`, which enforces HTTPS-only in Release)
   and synthetic pages. Verify that Safari's one-time loopback permission
   persists across repeated test runs (`017a`). Reuse native
   build tooling; keep fixture declarations owned as test inputs, not live
   plugin/site entries.
2. Demonstrate an inert test content script on that host using the task-019 bundle.
   Native bridge/capture behavior comes later. Do not invent production consent,
   real-site permissions, a personal-account dependency or a general proxy service.
3. Implement SITE-01/REL-01 checks that reject fixture hosts, test routing and
   resources in Release. Task 037 later qualifies the site generator against this
   established route, rather than replacing it with a second production host list.
4. Record how tasks 021-023, 042, 044, 050, 075 and 079 use the fixture
   route. Assign sealed-release qualification for **both X and Instagram**
   ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md)) to active R1
   tasks **075** (dim/reveal and site switching) and **079** (scroll
   performance qualification), replacing tasks 049/059
   ([ADR-0064](../../adr/0064-architecture-review-hardening.md); both withdrawn
   by [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), before
   release tasks 063/064 consume their evidence.

## Verification and evidence

Run the actual signed extension on the fixture page on supported destinations.
Seed a leaked fixture permission/resource in a Release candidate; the check fails.
Verify the real production catalog remains empty until task 045a and that fixture
traffic contains only synthetic content. Record actual permissions and teardown.

## Stop conditions

Unsupported Safari routing, unavailable signing or unqualified release access is
a blocker, not permission for `<all_urls>`, fake native evidence or host spoofing.

## Acceptance

Real Safari can reach the isolated fixture through a reproducible qualified route,
while production scope and release evidence remain separate and truthful.

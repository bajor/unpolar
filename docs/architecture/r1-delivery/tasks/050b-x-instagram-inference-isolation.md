---
id: "050b"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["075"]
status: Planned
---
# 050b. Harden X and Instagram inference, dimming and global-disablement isolation

**[design choice]** Verify end-to-end cross-site isolation once inference,
filters and dim/reveal are wired (tasks 072a to 075), keeping task 050 strictly
for pre-inference extraction and observation isolation.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 050](050-x-lifecycle-failures.md) and [task 075](075-dim-reveal-and-presentation.md)
- [R1 plugins](../../adr/0062-r1-bundles-x-and-instagram.md)
- [Activation and scheduling](../../30-inference-placement.md#active-tab-scheduling)
- [Reveal precedence](../../02-product-business-architecture.md#stable-requirement-references)

## Deliver

1. Reproduce background/native termination and app-side withdrawal or
   disablement during pending inference across X and Instagram. Assert that a
   stale reply never dims another item, recycled DOM node, site or activation
   session.
2. With both X and Instagram open on isolated fixtures (task 020a) and an
   active filter on each canonical domain (`x.com`, `instagram.com`), prove
   bidirectional isolation: turning off, denying Safari access to, or degrading
   one site stops its work while the other continues to infer and dim when its
   tab is active, and verify that revoking permissions / invalidating the
   extension context (`Extension context invalidated`) synchronously strips
   existing dimming (`fail-open`) on the affected page.
3. Prove that popup global disablement immediately reveals dimmed items on both
   sites, while app-side consent withdrawal immediately refuses native handler
   inference and reveals already-dimmed open pages on Safari
   foreground/focus/visibility refresh (`003`/`023`/`040`), invalidates pending
   presentation, and prevents new inference.
4. Prove identical source-local item IDs on X and Instagram cannot collide in
   the decision cache or dim/reveal state.

## Verification and evidence

Native Swift Testing, Vitest and XCUITest behavioral checks (`@task-050b`,
`@REQ-REVEAL-PRECEDENCE`, `@REQ-SITE-CHOICE`, `@REQ-AGENCY`,
`@REQ-LOCAL-INFERENCE`), SITE-01, SMK-01 and PERF-06 on distinct X and
Instagram fixtures with identical local item IDs:
- **B1.** Given pending inference across X and Instagram, when background/native
  termination or withdrawal occurs mid-flight, then stale replies never dim
  another item, recycled DOM node, site, or session.
- **B2.** Given both sites open with active filters, when one site is turned
  off, denied Safari access, or degraded, then only that site stops and the
  other continues inferring and dimming when active; invalidating the extension
  context synchronously strips dimming (`fail-open`).
- **B3.** Given global disablement from the popup or app-side consent withdrawal,
  when applied, then new inference stops immediately, popup disablement reveals
  open pages at once, and app-side withdrawal reveals already-dimmed open pages
  on Safari foreground/focus/visibility refresh.
- **B4.** Given identical source-local item IDs on X and Instagram, when both
  run, then decision cache and dim/reveal state never collide.

## Architecture checks

- **A1.** Given the X and Instagram plugins pinned from `@unpolar/sites` and
  host adapters under `features/content-filtering/`, when `DEP-01` and static
  isolation checks run, then zero shared mutable state, cross-plugin imports,
  or unkeyed cache paths exist between X and Instagram.

## Seeded deviations

- Allow a stale reply from an earlier activation or site to dim a recycled node: **B1** fails.
- Leave items dimmed after `Extension context invalidated`: **B2** fails.
- Key the decision cache without `siteId` so X and Instagram collide on identical local IDs: **B4** fails.

## Stop conditions

Do not add global retry loops, retain raw page snapshots for diagnostics or
build collection for these cases.

## Acceptance

Pending inference, active filters, dim/reveal and global disablement are
isolated across X, Instagram, recycled nodes and tabs; late or withdrawn work
never crosses items, sites or sessions.

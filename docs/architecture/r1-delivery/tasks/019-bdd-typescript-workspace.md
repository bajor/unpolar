---
id: "019-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "019"
status: Merged
merged_into: "019"
---
# 019-bdd. Behavioral spec for 019: TypeScript workspace

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `019` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `019`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [019](019-typescript-workspace.md) produces a strict browser
workspace and an inert signed bundle with reproducible size output, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 019](019-typescript-workspace.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-019`; B2 also carries `@REQ-SITE-CHOICE`.

- **B1.** Given a fixture TypeScript file with unsafe typing, and another
  with an inline lint suppression, when the TypeScript check entry point
  runs, then each fails naming the file (TYPE-01, LINT-01).
- **B2.** Given an extension built with an empty site catalog, when its
  manifest is read, then it declares no required host permission, no
  content script for a site and no `optional_host_permissions` in R1
  (imported-site `https://*/*` waits for R2+,
  [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 12), and
  the no-site state is explicit.
- **B3.** Given the same source built twice, when the two metafile size
  reports are compared, then they are identical.
- **B4.** Given the built signed extension, when its resources and `manifest.json`
  are listed, then every resource is declared, `icons` / `action.default_icon`
  and `_locales/{en,pl}/messages.json` (`default_locale: "en"`) are present,
  and none is a remote script or a download at run time.
- **B5.** Given a fixture adapter that reads `localStorage`, `sessionStorage`,
  `browser.storage.local`, or `browser.storage.sync`, or accesses
  `browser.storage.session` outside the dedicated trusted-background reveal-LRU
  module, when the TypeScript check runs, then it fails naming the access.

## Architecture checks

- **A1.** Given the workspace dependencies, when they are listed, then each
  is pinned in `pnpm-lock.yaml`, and none is a UI or component framework, a
  scraper or a model client.
- **A2.** Given a diff that edits `pnpm-lock.yaml` or a `tsconfig` file,
  when the protected-path policy check runs on it, then it reports the file
  as protected (POL-01, PKG-01).
- **A3.** Given the size report, when it is read, then it names the byte
  size of each background, popup and content entry point that PERF-04 reads.

## Seeded deviations

On disposable branches:

- Allow an inline `eslint-disable`: B1 fails.
- Reference a remote script from the bundle: B4 fails.
- Add a component framework dependency: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. Beyond B5, that no domain decision
is duplicated in a browser adapter has no mechanical observation point, so
the handoff records the review that checked it.

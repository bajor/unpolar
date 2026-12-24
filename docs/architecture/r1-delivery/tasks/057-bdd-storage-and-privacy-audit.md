---
id: "057-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "057"
status: Merged
merged_into: "057"
---
# 057-bdd. Behavioral spec for 057: Storage and privacy audit

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `057` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `057`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC; amended 2026-12-09 by ADR-0064 and 2026-12-10 by ADR-0067]**
Verify that the R1 storage, diagnostics and traffic [057](057-storage-and-privacy-audit.md)
audits stay inside the protected boundary of the user's device, which no
release leaves through iCloud (`@REQ-CONFIG-SYNC`, [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)),
with zero SQLite WAL files and zero product-originated network requests, under
the [inline test protocol](../bdd-follow-ups.md). Every test uses recognizable
synthetic text.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 057](057-storage-and-privacy-audit.md) and the sources its Read
  first lists
- [Persistence and egress policy](../../09-data-architecture.md#persistence-and-egress-policy)

## Behavior checks

Every behavioral check carries `@task-057`; B1 to B3, B5 and B6 also carry
`@REQ-SENSITIVE-BY-DEFAULT`, B4 `@REQ-NO-COLLECTION`, and B5/B6 `@REQ-CONFIG-SYNC`.

- **B1.** Given a filter written, saved and previewed with "Try it" using
  synthetic text, plus agreement, site switches, and decision settings, when
  every file the app and extension write is listed (including atomic staging
  temp paths, probability cache, in-flight marker, logs and diagnostic
  attachments), then each sensitive atomic file lives under `Sensitive/` in
  the App Group container with backup exclusion, protection `complete` on
  iOS/iPadOS, zero SQLite WAL/SHM/lock files, and the non-sensitive in-flight
  marker (under `RuntimeState/`) has `CompleteUntilFirstUserAuthentication`,
  backup exclusion, and zero user/filter text (`@device`).
- **B2.** Given first-launch preparation and read-only mapping of the bundled
  platform default from `UnpolarBundledModel.framework`, when files are listed,
  then only the small `PreparationStamp` lives in the App Group container
  with B1 protections and zero duplicated GGUF weights exist (`@device`).
- **B3.** Given protected storage that is locked or unavailable, when a filter
  or setting write fails, then nothing is written to a fallback private location,
  and no crash report or error description holds candidate text, a filter
  question or a probability (`@device`).
- **B4.** Given the agreement, site settings, filter editor, "Try it", local
  reset, and Safari browsing on fixture routes, when product-originated traffic
  is observed apart from the website's own loading, then the product sends
  **zero** network requests (`SEC-01`, `@device`).
- **B5.** Given the built R1 app and extension archives, when their entitlements,
  App Group containers, NSUbiquitousKeyValueStore usage, and linked frameworks
  are inspected, then they name zero iCloud container or CloudKit service and
  link no CloudKit framework (`REL-01`, `SEC-01`, `@REQ-CONFIG-SYNC`).
- **B6.** Given fixture R1 usage (filters, site switches, consent, settings),
  when inspected across process restarts on the device, then nothing attempts
  CloudKit/iCloud key-value persistence (`@REQ-CONFIG-SYNC`, `@device`).

## Architecture checks

- **A1.** Given the traces, logs and reports these checks produce, when
  scanned for the synthetic filter/post text, then none holds raw text, so no
  evidence uploaded to CI or Entire leaks test strings.
- **A2.** Given the built app and extension, when archive inspection runs,
  then it finds no App Transport Security exception weakening transport
  security and zero unconsented external endpoints.

## Seeded deviations

On disposable branches:

- Write a temporary filter or probability-cache file to the app's private
  container or open a SQLite WAL in `.appex`: B1 fails.
- Put the filter question in an error description: B3 fails.
- Send any product-originated HTTP request during R1 browsing/editing: B4 fails.
- Add an iCloud container entitlement or link CloudKit: B5 fails.
- Store site switches in `NSUbiquitousKeyValueStore`: B5/B6 fail.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1, A2 and the deviations above. No release syncs or collects anything
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).

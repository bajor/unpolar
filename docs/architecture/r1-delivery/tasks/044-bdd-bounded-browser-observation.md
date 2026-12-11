---
id: "044-bdd"
trail: F
repository: github.com/bajor/unpolar
depends_on: []
verifies: "044"
status: Merged
merged_into: "044"
---
# 044-bdd. Behavioral spec for 044: Bounded observation

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `044` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `044`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that the
merged task [044](044-bounded-browser-observation.md) observes only the items
of an active site, keeps per-page state bounded and leaves nothing behind
when a page stops being active, under the [inline test protocol](../bdd-follow-ups.md). Each scenario runs the host
with a fixture plugin over a synthetic feed and a fake native bridge that
counts messages, so it holds whichever plugins the live catalog bundles.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 044](044-bounded-browser-observation.md) and the sources its Read
  first lists

## Behavior checks

Every behavioral check carries `@task-044`; B1 also carries `@REQ-EFFICIENCY`, and
B6 `@REQ-SITE-CHOICE`.

- **B1.** Given an authorized fixture site whose synthetic 200-item feed
  inserts and recycles nodes repeatedly, when the user scrolls through it,
  then the fake bridge counts no per-item native status call, and the
  retained snapshots and messages stay within the per-page bounds.
- **B2.** Given an item whose text is longer than the byte cap, when it
  enters the viewport, then its snapshot holds at most the cap, and the
  fixture page records no read of the document body as a whole.
- **B3.** Given a snapshot of an item whose node the feed then recycles for
  another item, when the snapshot is read, then it still holds the first
  item's session, revision and text.
- **B4.** Given an active page, when the site is turned off, the page
  navigates, the permission is lost or the page is torn down, each in its own
  run, then every observer detaches and no snapshot or raw text remains.
- **B5.** Given repeated activation and teardown on one page, when each
  teardown ends, then the counts of observers and retained snapshots are back
  to zero, never growing across cycles.
- **B6.** Given a page of a site that is off, when it loads and the user
  scrolls, then the content script reads no item text and keeps no
  candidate.

## Architecture checks

- **A1.** Given the commit under test, when PERF-05 runs over the extension,
  then the observation adapters register no `scroll` listener, start no
  `Timer` and call `sendNativeMessage` only through the batching module.
- **A2.** Given the commit under test, when OWN-01 and DEP-01 run, then the
  observation adapters belong to `content-filtering` and import no storage
  API.
- **A3.** Given B1 to B5 running with the extension's console and error
  output captured, when the output is searched, then it holds no synthetic
  item text.

## Seeded deviations

On disposable branches:

- Send one native status message per observed item: B1 fails.
- Read the whole document body and truncate it: B2 fails.
- Keep the observers registered after navigation: B4 fails.
- Track the viewport with a `scroll` listener: A1 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B6, A1 to A3 and the deviations above.

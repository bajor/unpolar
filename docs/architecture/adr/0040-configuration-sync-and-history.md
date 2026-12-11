---
type: ADR
status: Superseded
superseded_by: "0063"
amended_by: "0042 (the merge works on each site's list and holds filters it cannot place in a conflict), 0043 (ships in R1), 0045 (one filter per domain after a merge, and no filter removed because its domain is uncovered), 0056 (filters leave the configuration), 0059 (deferred sync scope); 0063 (no configuration or setting syncs in any release)"
---
# ADR-0040: Configuration sync with a restorable history

**Amended on 2026-12-09 by [ADR-0063](0063-icloud-syncs-only-collected-data.md):** no configuration or other setting syncs in any release, and R1 has no iCloud sync; from R2 iCloud carries only Premium collected data. The text below is kept as decided then.

**Amended 2026-12-07 by [ADR-0059](0059-r2-capture-sync-and-free-model-import.md).** CloudKit is reserved for Premium collection. Product configuration stays on each device.

**Amended on 2026-11-29 by [ADR-0042](0042-site-filters-with-answer-choices.md):** the merge now merges each site's list and order instead of attachments, and a filter it would add past a site's cap, or one of an imported site the merged revision no longer holds, stays out of the revision in a conflict that keeps its full definition (section 9 rules 4 and 5).

**Amended on 2026-11-29 by [ADR-0043](0043-icloud-sync-ships-in-r1.md):** the configuration sync and its history ship in R1 instead of R3; the design is unchanged.

**Amended on 2026-11-29 by [ADR-0045](0045-one-filter-per-domain.md):** filters are merged per registrable domain, a merge that would leave two on one domain keeps one and holds the other in a conflict, and a filter whose domain no site covers stays in the revision. The text below is kept as decided then.

**Amended on 2026-12-06 by [ADR-0056](0056-filters-stay-on-their-device.md):** filters leave the configuration and its history; each device keeps its own, and the merge, limits and restore lose their filter rules.

## Context

Before 2026-11-29 the architecture said that settings and filters travel in
"user configuration sync" from R3, without saying what that configuration
holds, how two devices that edit it offline converge, or whether a mistake
can be undone once it has synced. Two rules made the gap matter:

1. A filter is sensitive data and is excluded from iCloud Backup
   ([section 31.1](../31-privacy-consent-and-legal-notices.md#sensitive-by-default)),
   so the device backup cannot recover a deleted filter.
2. A site carries at most 10 attached filters
   ([ADR-0039](0039-filters-attach-to-sites.md)). Two offline devices can each
   stay under the cap and exceed it together.

**[user requirement, 2026-11-29]** The owner asked for iCloud sync and a
recoverable backup of the plugin and filter settings, with Safari's
permissions granted on each device, convergence within the cap, and captured
browsing content kept outside the backup (REQ-CONFIG-SYNC).

## Decision

**[design choice]** The rules are in
[section 9](../09-data-architecture.md#configuration-sync-and-restorable-history);
in short:

1. **One configuration revision.** Preferences, imported documents and
   filters sync together as immutable, content-addressed revisions with
   parents, in the private CloudKit database that already carries the
   captures.
2. **A pure, deterministic merge.** Concurrent heads merge per element on
   every device to the same revision and the same record ID. Switches end
   off, a differently edited filter keeps the lower revision ID's value, and
   the cap is applied inside the merge. What the merge could not apply is a
   shown conflict, never a silent loss.
3. **History is the backup.** The 100 most recent revisions stay in the
   private database. Restore commits a new revision with an earlier content;
   it never rewinds.
4. **Per device.** Safari's website access, the consent record and model
   activation stay on each device.

Rejected:

- iCloud Backup or a computer backup: it would copy sensitive data off the
  device without the user acting (31.1 item 2), and it restores a whole
  device, not one configuration on a running one.
- A second store such as the iCloud key-value store: the captures already
  sync through CloudKit, whose encrypted values are the planned protection
  (31.1 item 1); a second store adds a second encryption and account story.
- Last writer wins by time: section 9 lets no wall clock choose a winner, and
  device clocks differ.
- Unresolved conflicts that stay inactive until the user answers, as for
  contradictory feedback events: a configuration in that state would stop a
  filter or a site until the user acts. A configuration must always be
  complete, so the merge decides and shows its decision.
- A restore that moves the head back: devices that already hold newer
  revisions would fork from it, and the overwritten revision would be lost.

## Consequences

- REQ-CONFIG-SYNC is defined in docs/02; the `ConfigurationMerge` and
  `ConfigurationRestore` contracts are in
  [section 7](../07-module-catalog-contracts.md#important-boundaries).
- Removing a filter or site in the editor is an edit that history can undo;
  only the erasure in Settings removes it from the history too
  ([section 9](../09-data-architecture.md#erasure-retention-and-undo)).
- The history uses the user's iCloud storage. Its size at the limits and
  two-device verification are open risks
  ([section 18](../18-risks-and-unknowns.md)).

## Verification

Gate CFG-01, with PRIV-03, SEC-01 and the sync cases of FORM-01, in
[section 20](../20-enforcement.md#203-gate-catalog); the two acceptance
scenarios in
[section 10](../10-critical-data-flows.md#configuration-sync-and-restore).

---
id: "054"
trail: G
repository: github.com/bajor/unpolar
depends_on: ["050-bdd", "COL-01"]
status: Withdrawn
release: R2
---
# 054. Implement the collected-row list

**Withdrawn, 2026-12-21** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)): unpolar has no Premium and collects no data in any release, so this card does not run. The following material records the earlier design.

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): this card waits for R2, which ships after R1 and before the owner's talk in June 2027 ([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and does not run in R1.

**[design choice]** Show retained data exactly as stored through bounded native reads.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Data visibility](../../31-privacy-consent-and-legal-notices.md#317-collected-data-see-remove-and-count)
- [Approved statuses](002-undo-and-removal-semantics.md)
- [Protected store](031-protected-app-group-storage.md)

## Deliver

1. Add the feedback-collection query/UI composition to the containing app, showing
   stored redacted text, mark/sample relationship, site, date and approved R1 statuses.
2. Use indexed/paged reads from the existing authoritative store. Keep incomplete
   and metadata-only rows visible; do not fetch the entire retained history into memory.
3. Render text as data, not active HTML. Explain protected-data/query failure without
   clearing the database or falsely displaying an empty successful list.

## Verification and evidence

Seed small real-store histories with pairs, incomplete rows and pagination boundaries;
verify every retained row remains reachable in the intended order. Exercise relaunch,
concurrent new capture and unavailable storage. Test visible data, not styling values.

## Stop conditions

Do not add a second UI cache/store authority, hidden automatic retention limit,
model categories or export preview to make the screen appear complete.

## Acceptance

The user can reach every retained row and inspect its exact stored representation
without unbounded UI memory, hidden omissions or unshipped feature claims.

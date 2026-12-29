---
id: "070"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["068"]
status: Done
completed_at: 2026-12-27
completed_commit: "8d4809ab251f22fac7dc9950e471a19e28d34d44"
completed_ref: "https://entire.com/gh/bajor/-/trails/255/changes/unpolar-inference/34"
---
# 070. Provide artifact preparation and the stamp

**[design choice]** DecisionKit provides the preparation and the stamp; the containing app runs the first, and the handler maps only what its own build prepared (task 072a wires both).

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release scope](../../25-roadmap.md#254-releases-after-bootstrap) and [ADR-0034](../../adr/0034-inference-ships-in-r1.md)
- [Preparation and the stamp](../../30-inference-placement.md#302-shared-design)
- [Lifecycle and recovery](../../30-inference-placement.md#306-lifecycle-fallback-and-recovery)

## Deliver

1. Implement `ModelPreparation`: verify digests, run the self-check (load,
   the option-code check, one fixture decision) and write the tiny
   preparation stamp atomically (temp-file + POSIX `rename(2)`) into the App
   Group container **only after the self-check succeeds** (an interruption,
   crash, or out-of-space error leaves no partial or valid stamp). Map bundled defaults
   directly read-only from the signed bundle rather than duplicating
   576–812 MB into App Group ([ADR-0064](../../adr/0064-architecture-review-hardening.md)).
2. Make `PreparationStamp` hold the artifact digest, the `ArtifactValidation`
   version, the runtime binary digest, the tokenizer digest and `n_ubatch`
   (intentionally omitting `OS build` and `app build number` so routine OS
   patches and selector updates do not silently pause filtering;
   [section 30.2](../../30-inference-placement.md#302-shared-design)), with
   a pure comparison against the caller's compiled constants that needs no
   model bytes.
3. Return `NeedsPreparation` on any mismatch, so that a caller refuses to
   map the artifact and the native bridge returns `Unavailable(needsPreparation)`
   for the `platform/web-extension` background script to set the Safari
   toolbar badge via `browser.action.setBadgeText(...)`.

## Verification and evidence

MODEL-03's stamp cases in this repository: a stamp differing in any one field yields `NeedsPreparation`, and a stamp-less artifact is never usable. The SMK-01 update journey belongs to task 072a in the product.

## Stop conditions

The handler never prepares an artifact itself: the first load of a session cost 4.9 s **[measured, M-2026-11-11]**.

## Acceptance

Preparation and the stamp exist as tested DecisionKit functions, and a mismatch in any field is detected without reading model bytes.

---
id: "032"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["031", "020"]
status: Done
completed_at: 2026-12-27
completed_commit: "919c2f0fa93f2238d053caf4df5572c44c8305a5"
completed_ref: "https://entire.com/gh/bajor/-/trails/227/changes/unpolar/43"
---
# 032. Implement consent state and its local record

**[design choice]** Consent is a device-local durable authority, not a cached flag.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Agreement rules](../../31-privacy-consent-and-legal-notices.md#315-notices-and-consent-before-first-use)
- [AgreementState](../../07-module-catalog-contracts.md#important-boundaries)
- [Freshness contract](003-authoritative-state-freshness.md)

## Deliver

1. Implement pure missing/current/outdated transitions with explicit document
   versions/digests, monotonic `consentRevision` (incremented on both `Accept`
   and `Withdraw` so withdrawal changes the combined effective state revision),
   and injected time/app version values.
2. Persist acceptance/withdrawal through the protected App Group atomic file
   store (task 031). Keep consent strictly device-local (nothing syncs in any
   release, REQ-CONFIG-SYNC, ADR-0081).
3. Expose current native authorization for callers, including revalidation before
   any reading or filtering runs. Missing or current-version mismatch is
   not consent (`agreementMissing`), whereas `NSFileReadNoPermissionError`
   (`NSCocoaErrorDomain` 257 while screen-locked) propagates as
   `AppGroupStoreError.locked` -> `SiteStatus.Paused(locked)` and corrupt or
   unknown future-schema records propagate as `AppGroupStoreError.corrupt` ->
   `SiteStatus.Paused(storageError)` ([section 6](../../06-plugin-architecture.md#activation-on-a-page),
   tasks `038`/`058`) rather than silently mapping corruption to `agreementMissing`.

## Verification and evidence

Property-test currentness and transitions; integrate concurrent acceptance,
withdrawal and document changes against the store. Seed a stale cached decision
and show no authorized page reading or filtering can result from it.

## Stop conditions

Do not add a second agreement, personal account, automatic acceptance or ambiguous
consent migration. (No collection-deletion semantics exist: unpolar collects
nothing, and task 002 is withdrawn by ADR-0081.)

## Acceptance

Only the current accepted document set authorizes reading and local filtering
on this device, and withdrawal/version change invalidates prior authorization
durably.

---
id: "030"
trail: D
repository: github.com/bajor/unpolar
depends_on: ["017", "017a"]
status: Done
completed_at: 2026-12-26
completed_commit: "1e3f91dc9fb9602022c87de37a1c777dc78e3dc4"
completed_ref: "https://entire.com/gh/bajor/-/trails/218/changes/unpolar/41"
---
# 030. Qualify the R1 atomic App Group file store

**[design choice, amended 2026-12-09 by ADR-0064]** R1 uses small immutable
revisioned files written atomically via temp-file + POSIX `rename(2)` and
read lock-free (`open`/`read`/`close`, zero `NSFileCoordinator` XPC calls on the
`.appex` read hot path) within each `beginRequest` (no SQLite WAL or long-lived
`flock` locks in the R1 extension handler, preventing iOS `0xdead10cc` `SIGKILL`
terminations under `NSFileProtectionComplete`).

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 10)
- [Persistence policy](../../09-data-architecture.md#persistence-and-egress-policy)
- [Version/recovery invariants](../../11-versioning-architecture.md)
- [Persistence choice](../../12-technology-decisions.md)

## Deliver

1. Implement the narrow atomic-rename revisioned file
   store (`open`/`read`/`close` lock-free reads in `.appex`, temp-file +
   POSIX `rename(2)` with `expectedRevision` compare-and-retry on writes,
   wrapping any containing-app `NSFileCoordinator` write call in
   `ProcessInfo.performExpiringActivity`)
   for R1 device-local entities (`ConsentRecord`, `UserPreferences`,
   `FilterRevision`, `DecisionSettings`, `DeviceSiteState` and
   `PreparationStamp`) with zero new dependencies and zero held file
   descriptors or locks between requests.
2. Qualify the adapter across real containing-app and extension processes
   sharing one App Group container: concurrent readers/writers, interrupted
   temp-file writes, restart and locked/unavailable protected storage.
3. Keep each entity store feature-owned with explicit schema versions (for
   task 058 migrations) and monotonic `previousRevision + 1` counters preserved
   via atomic overwrite on local reset (`041a`); do not build a generic
   repository or event framework.

## Verification and evidence

Exercise concurrent app/extension writes and reads, interrupted rename,
restart, screen-lock / unavailable protected storage, and verify zero open file
descriptors or locks persist after each `beginRequest`. A same-process unit
fixture is not cross-process evidence.

## Stop conditions

Do not introduce SQLite WAL, Core Data, SwiftData or long-lived `flock` leases
in the R1 extension handler (`0xdead10cc` risk). Do not assume an in-process
actor serializes another process.

## Acceptance

The atomic POSIX `rename(2)` store (with lock-free `.appex` reads and zero
`NSFileCoordinator` calls on the `.appex` hot path) provides verified atomicity,
crash recovery and zero held locks across real app and extension processes.

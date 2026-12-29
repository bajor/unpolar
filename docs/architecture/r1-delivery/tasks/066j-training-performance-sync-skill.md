---
id: "066j"
trail: I
repository: github.com/bajor/unpolar-post-training
depends_on: ["066b", "P01a"]
status: Deferred
release: R6
---
# 066j. Pre-push performance-sync verification skill (`verify-performance-sync`) for `unpolar-post-training` (R6)

**Moved to R6 (formerly R3 in ADR-0081; renumbered by ADR-0084 and ADR-0089)** ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md), superseding the 2026-12-06 R2 deferral of [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)): the project's open model tuning and the publication of its models ship in R6; this card does not run in R1, R2, R3, R4 or R5.

**[user requirement, 2026-12-10 UTC]** Once `github.com/bajor/unpolar-post-training`
reaches R6 training activation (canonically renamed from `unpolar-training` per
[ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md)), install its own local `verify-performance-sync` verification
skill and mandate running it before every push in root `AGENTS.md`: whenever a
change touches training/derivation performance metrics or limits, check that
`github.com/bajor/unpolar-performance` is in sync and update it before pushing.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Task 066b](066b-training-repository-and-pin.md) and
  [Task 066h](066h-training-performance-report-skill.md)
- [Task P01a](P01a-performance-reports-for-every-repository.md)
- Reference implementation:
  `unpolar-architecture/.agents/skills/verify-performance-sync/`

## Deliver

1. Add `.agents/skills/verify-performance-sync/` inside
   `github.com/bajor/unpolar-post-training` watching `docs/measurements/history/`,
   `model-import.lock.json`, derivation/distillation wall-time & memory scripts,
   and corpus scrub latency records; cross-check against `unpolar-performance`
   and run `make check` there before push.
2. Update root `AGENTS.md` in `github.com/bajor/unpolar-post-training` to mandate running
   `.agents/skills/verify-performance-sync/SKILL.md` before every push whenever
   any performance-related file changed.

## Inline behavioral checks (`@task-066j`)

Implement inside `066j`'s R6 PR with native `pytest` / shell negative-proof
fixtures confirming clean pass and non-zero failure on seeded metric drift.

## Acceptance

- `github.com/bajor/unpolar-post-training` discovers `verify-performance-sync`, enforces it
  in `AGENTS.md` before push, and rejects unsynced performance changes.

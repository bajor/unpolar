---
id: "066j"
trail: I
repository: github.com/bajor/unpolar-training
depends_on: ["066b", "P01a"]
status: Deferred
tier: Free
release: R2
---
# 066j. Pre-push performance-sync verification skill (`verify-performance-sync`) for the training repository

**Deferred, 2026-12-06** ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)):
this card waits for `github.com/bajor/unpolar-training` in R2, which ships
after R1 and before the owner's talk in June 2027
([ADR-0075](../../adr/0075-r2-before-the-talk-and-one-rust-engine.md)), and
does not run in R1.

**[user requirement, 2026-12-10 UTC]** Once `github.com/bajor/unpolar-training` is
created in R2+, install its own local `verify-performance-sync` verification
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
   `github.com/bajor/unpolar-training` watching `docs/measurements/history/`,
   `model-import.lock.json`, derivation/distillation wall-time & memory scripts,
   and corpus scrub latency records; cross-check against `unpolar-performance`
   and run `make check` there before push.
2. Update root `AGENTS.md` in `github.com/bajor/unpolar-training` to mandate running
   `.agents/skills/verify-performance-sync/SKILL.md` before every push whenever
   any performance-related file changed.

## Inline behavioral checks (`@task-066j`)

Implement inside `066j`'s R2+ PR with native `pytest` / shell negative-proof
fixtures confirming clean pass and non-zero failure on seeded metric drift.

## Acceptance

- `github.com/bajor/unpolar-training` discovers `verify-performance-sync`, enforces it
  in `AGENTS.md` before push, and rejects unsynced performance changes.

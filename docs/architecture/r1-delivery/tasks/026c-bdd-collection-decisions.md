---
id: "026c-bdd"
trail: A
repository: github.com/bajor/unpolar-architecture
depends_on: []
verifies: "026c"
status: Merged
merged_into: "026c"
---
# 026c-bdd. Behavioral spec for 026c: R1 storage bounds and EN/PL starter library

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `026c` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16) and updated per [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md). Verify these checks directly with card `026c` in `github.com/bajor/unpolar-architecture`.

**[user requirement, 2026-11-29 UTC; amended 2026-12-10 by ADR-0067]** Verify
that [026c](026c-collection-decisions.md) confirms or tunes the locked
model-independent R1 storage window (`storage_char_limit: 1200`,
`item_text_byte_cap: 2400` citing `M-2026-12-09`) and the 3 EN/PL starter
filter templates in `section 30.7`, keeping R2 redaction budgets and timeouts
explicitly deferred.

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 026c](026c-collection-decisions.md)
- [Starter library defaults](../../30-inference-placement.md#307-fitness-for-the-task)
- [Prompt fit](../../33-r1-experiments.md#337-prompt-fit-for-the-storage-window-and-the-filter-limits)

## Behavior checks

Every check carries `@task-026c`.

- **B1.** Given `docs/specs/budgets.example.yaml` and
  `docs/09-data-architecture.md`, when `storage_char_limit` and
  `item_text_byte_cap` are checked, then they agree (`1200` / `2400`) and cite
  `M-2026-12-09`, and `docs/specs/secure-delivery.schema.json` permits both
  values.
- **B2.** Given [section 30.7](../../30-inference-placement.md#307-fitness-for-the-task),
  when its starter filter templates are read, then all 3 EN/PL templates have
  valid 2–5 answer sets, dim defaults, and thresholds within `0.05..0.95`
  ready for card `074`.
- **B3.** Given `verify-unpolar-architecture` (`r1-walls`), when run after
  updating bounds or starter defaults, then zero schema/spec mismatches or
  R2-only leaks (`storage_token_limit`, redaction budgets in R1) exist.

## Architecture checks

- **A1.** Given the commit under test, when `verify-unpolar-architecture` runs,
  then all links, anchors, specs, and DAG invariants pass cleanly.
- **A2.** Given each recorded R1 bound, when its citation is followed, then it
  resolves to an existing measurement record under
  `docs/measurements/`.

## Seeded deviations

On disposable branches:

- Mismatch `storage_char_limit` between `budgets.example.yaml` and
  `docs/09-data-architecture.md`: B1/B3 fail.
- Leave an uncited number in `budgets.example.yaml`: A2 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B3, A1, A2 and the deviations above.

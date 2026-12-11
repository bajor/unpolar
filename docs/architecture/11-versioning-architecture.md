---
type: Architecture View
status: Proposed
---
# 11. Versions, immutable state and recovery

**[design choice]** Domain values are immutable. Pure transition functions describe
new state and declared effects; adapters commit those transitions transactionally.
Persist causal operations and bounded snapshots only where offline replay,
synchronization or recovery requires them. Do not build a general event-sourcing
framework or use Git/Entire as an application data store.

| Subject | Version/identity | Recovery and compatibility |
|---|---|---|
| Feedback | Immutable operation ID/digest plus observed causal heads | Duplicate delivery is idempotent; undo is explicit; missing predecessor remains pending; conflicts are explicit |
| Settings and filters | Device-local immutable revision; each filter keeps a stable `FilterId` and per-question digests ([ADR-0063](adr/0063-icloud-syncs-only-collected-data.md)) | Pure validation and atomic file replacement per device; never synced or merged; a changed question makes its cached probabilities stale |
| Dataset | Exact snapshot membership/digests and projection revision | Reproduce the same input independently; new/unsynced events do not mutate an in-flight snapshot |
| Model tuple | Weights (stock or fused), tokenizer, chat template, calibration file, runtime/quantization, profile and purpose digests and the basal lineage (base and any fused adapter); derived artifacts add the parent primary digest | Validate as one tuple; preserve previous valid tuple; compatibility rechecked on rollback |
| Activation | Device-local monotonically advancing generation | Compare-and-swap and crash journal; remote metadata never silently selects active weights |
| Contract | Schema + semantic version + golden fixtures per released app version | Tested mixed-version support; additive expand/migrate/remove, because devices update at different times |
| Shared skills and pipelines | Exact source Git SHA + approved release/payload digests | Reviewable update; no floating branch; local drift or independent edit fails |
| Pinned repositories | The live architecture commit in the product's `architecture.lock.json` (`ADR-0067`); the DecisionKit tag and revision in the product's `Package.resolved`; the inference tag, contract `VERSION` and tree hashes in the training repository's `model-import.lock.json`; the product commit in its `product.lock.json` | A pin moves only in its own reviewed change; an untagged revision or a hash mismatch fails MODEL-08; a moved product pin reruns the pinned checks on the bundled defaults ([ADR-0037](adr/0037-inference-repository.md)) |
| Verification result | GitHub Actions run of the exact head commit | A new commit needs a new run; an older green run never carries over |

## Required pure-state properties

1. Replay of the same valid operation set yields the same effective state.
2. Duplicate and reordered delivery converges, including revoke-before-mark.
3. Clock skew cannot change conflict authority or train on a revoked mark.
4. An acknowledged durable transaction survives process restart.
5. Account/erasure generation changes cannot resurrect or reassign old content.
6. Only validated compatible artifact tuples become active; interruption leaves
   one valid active generation or an explicit unavailable state.
7. A stale effect cannot execute after consent or state-generation changes.

[Property and mutation verification](27-functional-core-verification.md) must test
these properties against the actual transition implementation. Formal models in
[section 23](23-feature-maps-and-formal-verification.md) record assumptions and
bounded scope; a diagram alone does not verify convergence or crash behavior.

## Migration protocol

1. The owner specifies supported old/new versions and approved behavior requirements.
2. Add a compatible producer/consumer representation and migration fixtures.
3. Test mixed-version payloads and failure semantics using released bindings.
4. Publish immutable artifacts before external consumers adopt them.
5. Observe supported consumers, then remove old behavior in a later reviewed major
   release. Persisted-data migrations must support recovery from interruption.

Erasure deliberately overrides payload immutability under a separately specified
retention protocol. Keep a minimal tombstone that prevents replay resurrection;
do not retain sensitive text solely to make an append-only claim true.

**Acceptance:** each versioned state has one owner, deterministic migration/recovery
fixtures and a failing seeded defect. A monorepo PR is atomic in source, not in
deployment; persisted data must stay readable by every supported app version.

## Component changelogs and versions

1. Every active module in `modules.yaml` except `docs` modules (`kind: docs`,
   such as `docs`, `website`, and `performance`) keeps a `CHANGELOG.md` in its
   module root (`P07`, `CHG-01`). Every new non-docs component lands with its
   own `CHANGELOG.md`.
2. Each `CHANGELOG.md` starts with an `## Unreleased` section as its first H2
   heading, grouping entries under `### Added`, `### Changed`, `### Fixed`, or
   `### Removed` (each subsection at most once per H2). Each entry uses the
   single-line format `- [<entry-id>] (<capability-id>) <summary>`:
   - `<entry-id>` is `<module>-<YYYYMMDD>-<seq>` (unique across the entire
     repository, where `<module>` matches the owning module ID in `modules.yaml`,
     `<YYYYMMDD>` is a valid calendar date, and `<seq>` is a zero-padded positive
     sequence such as `01`);
   - `<capability-id>` is a non-empty identifier (`[A-Za-z0-9][A-Za-z0-9._-]*`)
     identifying the capability; a capability that changes several components
     records one entry in each changed component's `CHANGELOG.md` with the same
     `<capability-id>` and distinct module-scoped `<entry-id>` values;
   - `<summary>` is a concise non-empty description of the behavioral change.
   Released sections below `## Unreleased` use SemVer headings
   (`## <MAJOR>.<MINOR>.<PATCH> - <YYYY-MM-DD>`) and are immutable once
   released.
3. Against the merge base, `tools/repo check-changelog` (`CHG-01`) requires a
   new `Unreleased` entry for every non-docs module whose owned files changed,
   unless the change declares a no-behavior-change reason in commit trailers
   within `<merge-base>..<head>` using the exact format
   `No-Behavior-Change: <module>: <reason>` (one trailer per declared module,
   with a non-empty reason; never combined with a new changelog entry for the
   same module). A module's own Markdown (`*.md`, including `AGENTS.md` and
   `CHANGELOG.md`), a module's own skills (`.agents/skills/**`, `.claude/skills`),
   and every file owned by a `kind: docs` module (including `docs` and P09's
   `performance` evidence module) need no entry. Root-set edits never exempt
   changed module-owned files.
4. Under `P08` (`BDD-01`, [ADR-0064](adr/0064-architecture-review-hardening.md)),
   every new `Unreleased` changelog entry links to at least one passing native
   behavioral test (`@Test`, Vitest, `pytest` / `unittest`, or XCUITest — no
   third-party Gherkin `.feature` runner in R1). An entry may link several
   tests; internal refactors without behavior change use the
   `No-Behavior-Change: <module>: <reason>` trailer instead of inventing a
   capability entry. This section is the sole authoritative definition of the
   native behavioral-test tagging convention:
   - **Tag tokens:**
     - `@task-<ID>`: active R1 card ID from `docs/r1-delivery/tasks/` (`Planned`
       or `Done`; unknown, `Deferred`, `Withdrawn`, or `Merged` IDs fail
       `BDD-01`).
     - `@entry-<entry-id>` (or `[<entry-id>]`): component `CHANGELOG.md` entry
       ID matching `<module>-<YYYYMMDD>-<seq>`. Every entry tag must name an
       existing entry in a component `CHANGELOG.md`; malformed or unknown tags
       fail.
     - `@REQ-<ID>`: optional requirement ID from
       [section 02](02-product-business-architecture.md#stable-requirement-references)
       when the test observes a requirement portion (`TRACE-01`).
     - Scope tags `@device` (physical floor devices), `@agent` (fresh agent
       session), and `@release` (release artifact/authorization). Ordinary host
       `make check` runs execute only plain behavioral tests (none of
       `@device`, `@agent`, `@release`) and skip none of the plain suite;
       explicit `--mode=release` / `--tag @release` selects `@release` tests.
   - **Per-language native test syntax:**
     - **Python (`pytest` / `unittest`):** `@pytest.mark.task("<ID>")`,
       `@pytest.mark.entry("<entry-id>")`, `@pytest.mark.req("REQ-...")`,
       `@pytest.mark.device`, `@pytest.mark.agent`, `@pytest.mark.release`,
       and/or literal tag tokens in the test function or test class docstring.
     - **Swift (Swift Testing `@Test` & `XCUITest`):** `@Test` / `@Suite`
       display name strings and/or `.tags(...)` traits (`.task<ID>`, `.device`,
       `.agent`, `.release`), or `XCUITest` `func test...()` leading `///` doc
       comments carrying the tag tokens.
     - **TypeScript (`Vitest`):** `describe(...)`, `it(...)`, and `test(...)`
       title strings carrying the tag tokens (nested tests inherit enclosing
       `describe` tags).
   - **Enforcement (`tools/repo check-behavioral-coverage`, `BDD-01`):** runs
     all plain linked tests for new `Unreleased` entries and all plain
     `@task-<ID>` tests in the affected closure, writes structured per-commit
     JSON results under `build/results/` stamped with the exact 40-character
     head commit SHA, fails on any missing linked test, malformed/unknown tag,
     unknown entry or card ID, failed or skipped test, or results copied from
     another commit (`--verify-results --commit <sha>`), and checks pinned
     `unpolar-inference` `@task-<ID>` tags at the pinned revision once
     `Package.resolved` pins it.
5. Component release versions (`P16`) follow Semantic Versioning (`MAJOR.MINOR.PATCH`)
   derived from the module's `Unreleased` sections when cutting a release
   manifest: breaking contract changes bump `MAJOR`, `Added` entries bump
   `MINOR`, and `Changed`/`Fixed`/`Removed` compatibility updates bump `PATCH`.

---
type: ADR
status: Accepted
amends: "0019, 0037, 0050, 0052, 0064 and 0065 (live unpolar-architecture orchestrator, binary/SPM distribution, R1 starter library and storage bounds, split device-lab readiness)"
amended_by: "0068 (restore et/unpolar/unpolar-sites from R1 start via github.com/bajor/unpolar-site-releases), 0069 (R1 ends with TestFlight external beta and website invitations instead of App Store publication), 0077 (late-R1 unpolar-post-training repo publishes qualified pico-t Q4_K_M + trimmed vocab on public Hugging Face from Mac)"
---
# ADR-0067: Live architecture orchestrator, binary/SPM distribution, and pre-R1 hardening

**Amended on 2026-12-19 UTC by [ADR-0077](0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md):**
in late R1 (`071c`–`071g`), `github.com/bajor/unpolar-post-training` publishes
the qualified weight-preserving `pico-t` (`Q4_K_M` + 40k trimmed vocabulary)
on public Hugging Face from the Mac so the R1 iOS app bundles it directly from
an immutable Hugging Face revision (`071g`); fine-tuning remains R2/R3.

**Amended on 2026-12-10 by [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md) and [ADR-0069](0069-r1-testflight-beta-and-website-invitations.md):**
`et/unpolar/unpolar-sites` joins the active R1 implementation repositories (`x` and `instagram` only, releasing immutable tarballs on `github.com/bajor/unpolar-site-releases`), and R1 concludes with an external TestFlight beta release and testing invitations on the project website rather than public App Store publication.

## Context

A final pre-implementation review of the entire R1 architecture, specs, agent
guides, and 264 backlog cards on 2026-12-10 UTC identified remaining execution
walls across repository lifecycle, artifact distribution, unowned defaults, and
critical-path ordering:

1. Archiving `et/unpolar/unpolar-architecture` after `P01` would break
   cross-repository orchestration (`implement-next-r1-ticket`, `HANDOFF.md`,
   Group A cards `001`/`003`/`005`, R2, and optimization backlogs). The owner
   decided on 2026-12-10 UTC to keep `unpolar-architecture` permanently alive as
   the project-wide high-level orchestrator while implementation lives in each
   target repository, and to require a project-local verification skill before
   every push to `unpolar-architecture`.
2. `069`/`078b`/`072a` relied on committing or SwiftPM-resolving compiled
   `llama.cpp` XCFrameworks over `entire://` without specifying an `https://`
   binary host or qualifying Xcode/SwiftPM under `git-remote-entire`, while
   `071a` invoked `decisions check` before `072a` pinned `DecisionKit` and
   before `pico-t` had an immutable HTTPS download host.
3. `026c` left `storage_char_limit` and `item_text_byte_cap` as `null` despite
   completed `M-2026-12-09` measurements, and `30.7`/`074` waited on an
   undecided starter library wording.
4. Self-hosted Buildkite `device-lab` worker provisioning (`017a`), `P00a`
   Apple skill migration, `perf/budgets.yaml` creation (`018`), disjoint Apple
   module paths (`P02`), and serial ordering of `025`/`P03b`/`P06`/`P10`–`P12`/
   `069a`/`073` created avoidable critical-path stalls.

## Decision

1. **Live architecture orchestrator [owner decision, 2026-12-10].**
   - `et/unpolar/unpolar-architecture` is **never archived**. It remains
     permanently active as the project-wide orchestrator holding architecture
     documents (`docs/`), ADRs (`docs/adr/`), the authoritative `REQ-*` table
     (`docs/02`), machine-readable reference specs (`docs/specs/`), agent
     templates (`agents/`), cross-repository backlogs (`docs/r1-delivery/`,
     `docs/r2-delivery/`, `docs/optimization-delivery/`), `HANDOFF.md`, and
     orchestration/verification skills (`.agents/skills/`).
   - Product, engine, website, and performance implementation happens in each
     target repository (`et/unpolar/unpolar`, `et/unpolar/unpolar-inference`,
     `github.com/bajor/*`).
   - Architecture-only delivery cards (`001`, `003`, `005`, `026c`) target
     `repository: et/unpolar/unpolar-architecture`.
   - `et/unpolar/unpolar` pins `et/unpolar/unpolar-architecture` by exact commit
     SHA in a protected `architecture.lock.json` and syncs the read-only
     reference snapshot needed offline by `TRACE-01` and `WEB-01` under
     `docs/architecture/` via `tools/repo sync-architecture` (verified by
     `GEN-01`; never edited directly in `et/unpolar/unpolar`).

2. **Pre-push verification skill gate [owner decision, 2026-12-10].**
   - `unpolar-architecture` ships the project-local verification skill
     `.agents/skills/verify-unpolar-architecture/` (following
     `create-verification-skill`), backed by
     `scripts/verify_architecture.py` and a qualitative diff wall-check.
   - Root `AGENTS.md` mandates running `verify-unpolar-architecture` before
     every push.

3. **Binary XCFramework, SwiftPM, and `pico-t` distribution (`066c`, `069`, `071`, `078b`, `071a`, `072a`) [owner decision, 2026-12-10].**
   - Public GitHub hosting is accepted for engine and artifact releases: compiled
     `llama.cpp` XCFrameworks from `069` (`15–40 MiB`) are never committed to
     git (`HYG-01`); `069` uploads the zipped XCFrameworks with SHA-256 checksums
     to GitHub Releases on `github.com/bajor/unpolar-inference-releases` and pins
     `Package.swift`'s `.binaryTarget(url:, checksum:)`, while `078b` verifies
     those published release assets on release without mutating `Package.swift`.
   - `066c` qualifies `swift package resolve` and
     `xcodebuild -resolvePackageDependencies` against
     `et/unpolar/unpolar-inference` (local and Buildkite `macos` queue). If
     `entire://` fails under Xcode's sanitized `PATH`, `078b` mirrors release
     tags read-only to `github.com/bajor/unpolar-inference-releases` (or
     `tools/repo fetch-engine` clones the pinned tag via `entire` into
     `.deps/` under a protected `decisionkit.lock.json`).
   - Upstream stock models (`Remek/basal-omni-pico-GGUF`) are fetched read-only
     from public Hugging Face. Because R1 trains no project-owned models
     ([ADR-0055](0055-inference-only-until-dss-2027.md)), **no models are
     published to Hugging Face in R1** (Hugging Face publishing starts only in
     R2+ once `unpolar-training` produces trained models, `D-01`/`MODEL-09`).
   - Instead, `071` derives `pico-t` (deterministic vocabulary trim of stock
     `pico`, `~576 MB <= 2 GB`) and publishes `pico-t`, its derivation record,
     and its trimmed tokenizer as a GitHub Release asset on
     `github.com/bajor/unpolar-inference-releases`, and adds `fetch-model` in
     `unpolar-inference` so `078`/`078a`/`071a` fetch stock `pico` read-only
     from upstream Hugging Face and `pico-t` from
     `github.com/bajor/unpolar-inference-releases` by SHA-256.
   - `071a` fetches and verifies SHA-256 and `LIC-01`, packages
     `UnpolarBundledModel.framework` with `Embed & Sign` on `.app` only,
     `Do Not Embed` + `@rpath` (`@executable_path/../../Frameworks` on iOS/iPadOS;
     `@executable_path/../../../../Frameworks` on macOS) on `.appex`, a real
     Mach-O `BundledModelMarker` stub, and an `ITMS-90206` nested-framework
     check in `make model-size-built`. Wiring `decisions check` moves to `072a`
     when `DecisionKit` is pinned.

4. **Locked R1 storage bounds and EN/PL starter library defaults (`026c`, `074`, `30.7`) [design choice from `M-2026-12-09`].**
   - `docs/specs/budgets.example.yaml` locks `storage_char_limit: 1200` and
     `item_text_byte_cap: 2400` (`cites: M-2026-12-09`: 901/1,024 `pico-t`
     tokens on a max Polish 5-answer filter), paired with exact `PromptFitPort`
     validation at filter save (`ADR-0064`).
   - [Section 30.7](../30-inference-placement.md#307-fitness-for-the-task)
     defines 3 editable EN/PL starter templates (Political outrage,
     Promotional/sponsored push, Hostile/abusive replies) with 2–3 answers,
     default dim switches, and threshold `0.80` so `074` never stalls; Group A
     `026c` confirms or tunes them.

5. **Unblocked R1 DAG and critical path [design choice].**
   - Split device-lab and signing readiness into `017a` (local Mac + iPad Air M3
     `devicectl` + shared OS lockfile), `017b` (self-hosted Buildkite
     `device-lab` workers after `P09`, gating `078a`, `079`, and `026a`), and
     `017c` (separate self-hosted `release` signing Mac after `P16`, gating only
     `P17` and `063`).
   - Add Day-1 `P00a` (`github.com/bajor/skills`: migrate the 4 Apple skills
     from `bajor/tools-configs` PRs #86/#91/#92) so `P03` is unblocked.
   - Withdraw `P06` and `P06-bdd` (`status: Withdrawn`), folding concise
     readability checks into `P00` (`simplicity-and-reuse`).
   - Make Apple module roots disjoint in `P02` (`platform/apple/shared/`,
     `platform/apple/ios/`, `platform/apple/macos/`) and assign initial
     `perf/budgets.yaml` and `perf/memory-ledger.yaml` creation to `018`.
   - Move Group A (`001` -> `003` -> `005` -> `026c`) into
     `et/unpolar/unpolar-architecture` off Group P's serial chain; move `P03b`,
     `P10`–`P12`, and nightly `025` off the blocking foundation chain; move
     `069a` after `078`; move PSL/`RegistrableDomain` into `073`.

## Consequences

- `unpolar-architecture` remains the permanent orchestrator across R1,
  optimization (`docs/34`), and R2; `implement-next-r1-ticket` and `HANDOFF.md`
  never lose their canonical tracking home after `P01`.
- Every active R1 requirement (`REQ-CONFIG-SYNC` in `057`/`063`;
  `REQ-MODEL-CHOICE` in `071a`/`072a`/`063`), `30.9` pre-submission check
  (`33.12` in `P17`, `WINDOW_ID_NONE` + concurrent native messaging in `023`,
  `2,100 s` battery run in `079`), and website rebuild after `062`/`063` has an
  explicit card owner.
- Pre-push verification in `unpolar-architecture` catches broken links/anchors,
  stale specs, DAG inversions, and ADR regressions before publication.

# R1 Session Handoff

<!-- handoff-state
state: idle
updated_at_utc: 2026-12-11
active_task: null
active_repo: null
active_branch: null
last_completed: "017a"
-->

## Current Status

- **State:** `idle` — `017a` is complete (`34af495a6228b4252bb63025df6ee63ec127dce8`, Trail `#18`, change `unpolar-architecture/11`). Both local physical floor devices (`floor-mobile` = `iPad Air M3` `iPad15,3` on iPadOS `27.2.1` `24B156`, and `floor-mac` = `MacBook Air M4 16 GB` `Mac16,12` on macOS `26.5.2` `25F84`), `Xcode 26.6 (17F113)` with `iOS 26.5` (`23F77`) + `macosx26.5` SDKs, local development signing, sequential shared OS per-device lockfiles (`/tmp/unpolar-device-locks/<device>.lock`), and written Safari/Power Profiler/wireless-log fallback procedures are qualified for `069p`, `020a`, `030`, `023`, and `P09`.
- **Completed R1 implementation cards:** `13` `Done` (`M01`, `M02`, `M03`, `M04`, `M05`, `M06`, `P00`, `P00a`, `P00b` [historical, superseded by `M02`], `P01a`, `001`, `003`, `017a`), `103` `Planned`, `94` `Merged` (90 inline `-bdd` specs + 4 merged redirects `006`/`014`/`024`/`026b`), `61` `Deferred` for R2+, `16` `Withdrawn`.
- **Immediate priority:** Proceed to `P01` (first ready in README order and longest critical path, `owner_gate: true`), alongside unlocked parallel tracks `005` (`owner_gate: true`), `036a` (`owner_gate: true`), and `066c` (`owner_gate: false`).

## Last Completed Ticket

- **Ticket:** `017a` — *Verify owner-supplied local device-lab and devicectl readiness* ([017a](tasks/017a-device-lab-readiness.md), inline spec [017a-bdd](tasks/017a-bdd-device-lab-readiness.md))
- **Repository:** `github.com/bajor/unpolar-architecture`
- **Completed at:** `2026-12-11`
- **Merged `main` commit (`github.com/bajor/unpolar-architecture`):** `34af495a6228b4252bb63025df6ee63ec127dce8`
- **Trail / Change:** Trail `#18` (<https://entire.com/gh/bajor/-/trails/18>), change <https://entire.com/gh/bajor/-/trails/18/changes/unpolar-architecture/11> (PR <https://github.com/bajor/unpolar-architecture/pull/11>)
- **Verification summary:**
  - Delivered `.agents/skills/verify-unpolar-architecture/scripts/device_lock.py` (unconditional `fcntl.flock` `LOCK_EX` with `pass_fds` child inheritance, no parent `LOCK_UN`, `SIGTERM`/`SIGINT` forwarding, `--non-blocking` busy exit `75`), `.agents/skills/verify-unpolar-architecture/scripts/device_lab_preflight.py` (sequential non-nested per-device lock acquisition, selected-device `xcodebuild -showdestinations` ID matching in memory, `A1` leak scanner, stale-cache CoreDevice reachability check, wireless `systemCrashLogs` fallback), privacy-safe readiness record [device-lab-readiness.yaml](../specs/device-lab-readiness.yaml), and operational runbook [device-lab-readiness.md](device-lab-readiness.md) (linked in [docs/specs/index.md](../specs/index.md)).
  - Verified live connected preflight (`overall_status: ready`, `exit 0`) on `floor-mac` (`Mac16,12`, macOS `26.5.2`, `Xcode 26.6`, `Aqua`, 2 `Apple Development` certs + 2 Mac Development profiles, unprivileged `IOPSCopyPowerSourcesInfo` + `caffeinate -dimsu`, unprivileged `task_info` `ledger_phys_footprint_peak` with unchanged privileges) and `floor-mobile` (`iPad15,3`, iPadOS `27.2.1` `24B156`, `localNetwork` paired, Developer Mode enabled, unlocked, DDI `17F113` usable/compatible, `iOS 26.5` `23F77` installed, minimal `generic/platform=iOS` build exit `0`, 4 iOS profiles, narrow `NOPASSWD` `sudoers` verified for `/usr/bin/log collect --device-udid *` + wireless `devicectl --domain-type systemCrashLogs` [`39` `.ips` logs] + `sysdiagnose` fallback, `appDataContainer` copy `Documents/export/probe.jsonl` = `10,670` B).
  - Verified one-time real disconnected-device preflight (`2026-12-11T14:58:44Z`, iPad Wi-Fi off): exited `1` (`overall_status: blocked`, `floor-mobile: blocked`, zero simulator substitution).
  - Verified native `@task-017a` suite (`.agents/skills/verify-unpolar-architecture/tests/test_device_lab_readiness.py`): plain sandbox-safe `DeviceLabReadinessSpecTests` (`5/5` in `verify_architecture.py specs`) + live `@device` `DeviceLabReadinessDeviceTests` (`7/7` total with `UNPOLAR_RUN_DEVICE_TESTS=1`), `3/3` seeded deviations failing as specified, `ruff` & `pyright` clean, `verify_architecture.py all`, `next_ticket.py --check`, `verify_performance_sync.py all --branch-safe`, GitHub Actions `ci-gate` (`SUCCESS`), and 3-round independent fresh-session Claude review (`APPROVED, 0 open findings`; all 9 prior findings resolved).

## Unfinished Work

- None on active branches.
- **Note for `P01` (`github.com/bajor/unpolar`):** Local `../unpolar` is currently an empty clone provisioned in `M03` (`origin` = `https://github.com/bajor/unpolar.git`, `entire status` = `not set up`). During `P01`'s initial monorepo import, run `entire enable --agent claude-code --project --skip-push-sessions --telemetry=false` and onboard `/gh/bajor/unpolar` in Entire (mirror + Trails + Merge Gates).
- **Note for `066c` (next `unpolar-inference` card):** On `M05` push-to-`main` run `48792934635`, `tag-contract-version` (which has `needs: [ci-gate]` and `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`) was skipped because GitHub Actions' implicit `success()` propagates transitive skips from `policy-approval` even across `ci-gate`'s `if: always()`. In `066c` (before `066d` introduces `contract/VERSION`), update `tag-contract-version`'s `if:` in `github.com/bajor/unpolar-inference/.github/workflows/ci.yml` to `if: ${{ always() && needs.ci-gate.result == 'success' && github.event_name == 'push' && github.ref == 'refs/heads/main' }}` so `tag-contract-version` executes on every green `main` push.

## Blockers

- None (`state: idle`). Three of the four remaining unlocked cards (`P01`, `005`, `036a`) carry `owner_gate: true`; `066c` (`github.com/bajor/unpolar-inference`) has `owner_gate: false`.

## Owner External Prerequisites

| Prerequisite | Needed by | Current verified state / action needed |
|---|---|---|
| `github.com/bajor/unpolar-architecture` | `M01`, `M06`, `005`, `017a` | **Done (`M01`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`), Ruleset `#29269934` requiring `ci-gate`, Entire GitHub App enabled on **All repositories**, Trails + Merge Gates (`checks`, `findings`, `up_to_date`) active |
| `github.com/bajor/github-workflows` | `M02`, `M05`, `P01`, `011`, `036a` | **Done (`M02`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`), Ruleset `#29274493` requiring `ci-gate`, Entire mirror + Trails + Merge Gates active, annotated tag `v1.0.0` (`c8900ca9b264b6e2b0e16f14fa84e06e940b85b1`) published on green `main` |
| `github.com/bajor/unpolar-website` & `github.com/bajor/unpolar` | `M03`, `P01`, `061b`–`061d`, `062`, `065` | **Done (`M03`, 2026-12-11):** website renamed to `github.com/bajor/unpolar-website` (`60bfde1424db35d5e7af08a80db9273b6deeef91`, live HTTP 200 at <https://bajor.github.io/unpolar-website/>, `rebase`-only, Entire mirror + Trails + Merge Gates active, `../unpolar-website` preserving `demo-select-answers-to-see`); empty public product monorepo `github.com/bajor/unpolar` provisioned (`rebase`-only, `delete_branch_on_merge: true`, GitHub Environment `protected-paths` with required reviewer `bajor`, local clone at `../unpolar`) |
| `github.com/bajor/unpolar-performance` | `M04`, `P03c`, `P03d`, `036d`, `066g`, `066i` | **Done (`M04`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`, live HTTP 200 at <https://bajor.github.io/unpolar-performance/>, Entire mirror + Trails + Merge Gates active, `source_commit: dcb3032`, GitHub-only links enforced by `check_site.py` and `verify_performance_sync.py`) |
| `github.com/bajor/unpolar-inference` | `M05`, `066c`–`078b`, `071a`, `072a`, `078c` | **Done (`M05`, 2026-12-11):** public GitHub repo (`rebase`-only, `delete_branch_on_merge: true`, Environment `protected-paths`, Branch Ruleset `#29281093` requiring `ci-gate`, Entire mirror + Trails + Merge Gates active, green `main` CI run `48792934635` on `3a80316425869d0ae7a5dde884deed35fb3600c6`, zero-auth SwiftPM & native `gh release` qualified) |
| Retire Buildkite, `et/unpolar/*`, and `*-releases` mirrors | `M06` | **Done (`M06`, 2026-12-11):** deleted `bajor/unpolar-inference-releases`, `bajor/unpolar-site-releases`, Buildkite pipelines (`bajor/unpolar`, `bajor/unpolar-inference`), `/et/unpolar/*` Entire repos (`unpolar-architecture`, `unpolar`, `unpolar-inference`), and obsolete local clones (`../unpolar-app`, `../unpolar-inference-releases`, `../buildkite-pipelines`) |
| `github.com/bajor/unpolar-sites` | `036a`–`036g`, `045`, `037`, `045a` | **Create in `036a` (`owner_gate: true`):** create public repo (`rebase`-only + `protected-paths` environment + `.github/workflows/ci.yml` publishing native GitHub Releases via `GITHUB_TOKEN`) |
| `github.com/bajor/skills` (`bajor/agents`) | `P00`, `P00a`, `P03`, `036f`, `066l` | **Done for `P00`/`P00a`:** `simplicity-and-reuse` (`f5e4018a...`, PR #11) and generic Apple skills (`5dfc34ff...`, PR #13) merged on `main` |
| Self-hosted GitHub Actions runners (`device-lab`, `release-signing`) | `017b`, `017c`, `P17`, `063`, `078a`, `079` | Provision self-hosted `device-lab` (`floor-mobile`, `floor-mac`) runners in `017b` and isolated `release-signing` Mac (Environment `release-signing`, `main`/tags only) in `017c` |
| Apple Developer Portal & App Store Connect | `017a`, `069p`, `018`, `020a`, `031`, `017c`, `P17`, `062`, `062a`, `065` | `Apple Development` cert + configured `<TeamID>` + paired `iPad Air M3` (USB or LAN) ready; register `app.unpolar.*` App IDs, App Groups, `Apple Distribution` cert, App Store Connect records, and TestFlight External Beta group/invitation link (`065`, [ADR-0069](../adr/0069-r1-testflight-beta-and-website-invitations.md)) before `018`/`P17`/`062`/`065` |
| Owner legal identity & §31.9 signoff | `041`, `062`, `065` | Supply owner legal identity & contact details before `041` and complete signoff on `r1-free-release-assessment.yaml` (§31.9, `LEGAL-01`) before `062` |
| Local `xcodebuild` / toolchain & external volume | `017a`, `066c`, `010`, `017`, `018` | **Ready (`017a`, 2026-12-11):** `apple-dev check` passes on external APFS volume, `Xcode 26.6 (17F113)` with `macosx26.5` + `iOS 26.5 (23F77)` installed (minimal macOS and `generic/platform=iOS` builds exit `0`), `Swift 6.3.3`, `xcrun swift-format 6.3.0`, `swiftlint 0.65.1`, `ruff 0.17.6`, `ninja 1.13.2`, `xcodegen`, `cmake`, `node v25.8.2`, `pnpm 11.9.0`, `uv 0.11.7`, `pyright 1.1.414`, narrow `NOPASSWD` `sudoers` for `/usr/bin/log collect --device-udid *`, and verified wireless `devicectl --domain-type systemCrashLogs` + `appDataContainer` export |

## Next Recommended Ticket(s)

Run `python3 .agents/skills/implement-next-r1-ticket/scripts/next_ticket.py --critical-path --json` for live DAG state.

**Unlocked R1 Backlog (`M01`–`M06` and `017a` complete):**

1. **`P01`** *(first ready in README order & longest critical path, `owner_gate: true`)* — *Create the monorepo, sync architecture and protect the first merge* (`github.com/bajor/unpolar`, card [P01](tasks/P01-monorepo-and-architecture-import.md)).
2. **`005`** *(`owner_gate: true`)* — *Inference contract and architecture approval* (`github.com/bajor/unpolar-architecture`, card [005](tasks/005-capture-contract-approval.md)).
3. **`036a`** *(`owner_gate: true`)* — *Create the sites repository, SitePlugin contract, plugin.json schema, and GitHub Actions CI* (`github.com/bajor/unpolar-sites`, card [036a](tasks/036a-sites-repository.md)).
4. **`066c`** *(`owner_gate: false`)* — *Create the inference repository and its pipeline* (`github.com/bajor/unpolar-inference`, card [066c](tasks/066c-inference-repository.md)).

## Repository & Hardware Notes for Next Session

- **Shared `HYG-01` pin (`M02`):** `github.com/bajor/github-workflows` annotated tag `v1.0.0` resolves to commit `c8900ca9b264b6e2b0e16f14fa84e06e940b85b1` (with `.github/workflows/hygiene.yml` pinning composite actions to `8e98362d5f7ec2ea68831bc3101bb4aba6088f0c`). Downstream workflows in `P01`, `011`, and `036a` should pin `bajor/github-workflows/.github/workflows/hygiene.yml@c8900ca9b264b6e2b0e16f14fa84e06e940b85b1 # v1.0.0`.
- **Entire GitHub onboarding checklist (learned in `M01`–`M05`):** The Entire GitHub App on `bajor` already has **All repositories** access. For any newly populated or created `github.com/bajor/*` repo (`P01` `unpolar`, `036a` `unpolar-sites`), the owner still needs to: (1) onboard the mirror (`entire repo mirror add /gh/bajor/<repo> --cluster aws-eu-central-1.entire.io`), and (2) in the Entire web UI for `gh/bajor/<repo>`, enable **Trails** and **Merge Gates** (`checks`, `findings`, `up_to_date`; leave `approvals` off for single-owner merges) so `entire trail merge --dry-run --json` enforces CI checks and findings.
- **GitHub Actions `actions/checkout` SHA:** Pin `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1` (Node 24 native, zero deprecation warnings) and `env -u GH_TOKEN gh ...` when the ambient `GH_TOKEN` lacks `repo`/`workflow` write scopes.
- **GitHub Actions `macos-26` SwiftPM & env-scrub lessons (learned in `M05`):**
  - Never pass `BASE_SHA` via step `env:` when `Makefile` uses `BASE_SHA ?=` (use `PLAN_BASE_SHA` + explicit `BASE_SHA=` on full runs), and scrub `BASE_SHA`, `MAKEFLAGS`, `MFLAGS`, `MAKELEVEL`, `STAGED`, `GITHUB_EVENT_NAME`, `GITHUB_REF`, `GITHUB_STEP_SUMMARY`, and `GITHUB_OUTPUT` in disposable test fixtures.
  - Nested `swift package dump-package` calls inside `swift test` must pass an isolated temporary `--scratch-path` to avoid deadlocking on `.build/.lock` on `macos-26`.
  - Any post-`ci-gate` job (`tag-contract-version`, `release-publish`) whose upstream `ci-gate` aggregates conditionally skipped jobs (`policy-approval`) must guard with `if: ${{ always() && needs.ci-gate.result == 'success' && ... }}` so GitHub Actions does not propagate transitive skips.
- **Live orchestrator policy (`ADR-0067`, `ADR-0070`):** Never archive `unpolar-architecture`. Group M, Group A (`001`–`005`, `026c`), ADRs, `HANDOFF.md`, and cross-repo orchestration stay here permanently; `github.com/bajor/unpolar` pins commits in `architecture.lock.json` via `tools/repo sync-architecture`.
- **Relative repository discovery:** Always match target repositories by `git remote -v`, not directory name. Active sibling checkouts after `M06`: `../unpolar-architecture`, `../unpolar`, `../unpolar-website`, `../unpolar-inference`, `../unpolar-performance`, `../github-workflows`, and `../skills` (all pointing exclusively to `github.com/bajor/*`).
- **Physical mobile test device policy (`ADR-0065`):** Use **only iPad Air M3 (`iPad15,3`)**, connected **either via USB cable or over the local network** (`devicectl` / Xcode wireless debugging — never require USB-only cabling, except unplugged local-network runs for battery/Power Profiler), for physical iOS/iPadOS verification. Do not run tests on an iPhone.

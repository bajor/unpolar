---
id: "066c"
trail: I
repository: github.com/bajor/unpolar-inference
depends_on: ["M06"]
status: Done
completed_at: 2026-12-17
completed_commit: "26fdb87e1a49835f5a3201255a69d217122d6f1b"
completed_ref: "https://entire.com/gh/bajor/-/trails/73/changes/unpolar-inference/6"
---
# 066c. Create the inference repository and its pipeline

**[design choice]** The decision engine is its own repository with its own gates, so that the app and the training repository pin it instead of reaching into each other.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0037](../../adr/0037-inference-repository.md) and [the repository set](../../05-monorepo.md#51-repository-set)
- [The inference repository's gates](../../20-enforcement.md#208-the-inference-repository)
- [Queues and hardware](../../24-github-actions-automation.md#243-runners-and-hardware)
- Its agent template, `agents/unpolar-inference/AGENTS.md` in the architecture
  repository, which becomes that repository's root `AGENTS.md`

## Deliver

1. Verify and finalize `github.com/bajor/unpolar-inference` (migrated from the
   reviewed foundation commit by `M05`, `visibility: public`, Apache-2.0) with
   its `AGENTS.md` and `CLAUDE.md`, `Package.swift` with the empty `DecisionKit`
   targets (`DecisionContract`, `ModelAdmission`, `BasalRuntime`,
   `ModelPreparation`), the `decisions` executable and empty `bench/` target
   skeleton (ready for `066d`/`066g`/`078`), untracked `.git/hooks/` wrappers
   (`pre-commit` / `pre-push`, chaining Entire cleanly with `core.hooksPath`
   unset), `Makefile` (`skills-sync REF=<commit>` accepting the `bajor/skills`
   -> `bajor/agents` redirect, `check-skills` `SKL-01`, `check-fast`, `check`),
   `licenses.yaml`, and initial `skills.lock.json` locking the generic skills
   already published on `github.com/bajor/skills` `main` (`create-verification-skill`,
   `maintain-verification-skill`, `test-unit-review`, `tdd`; `simplicity-and-reuse`
   and Apple skills are locked in `066l`) plus `SKL-02` / `POL-01` protection
   for `skills.lock.json` and `.agents/skills/**`.
2. Confirm its fail-fast, diff-scoped GitHub Actions workflow
   `.github/workflows/ci.yml` on `github.com/bajor/unpolar-inference` (`plan` +
   Stage 1 `ubuntu-latest` `check-fast-portable` on changed files + `--base`
   `HYG-01` via SHA-pinned `bajor/github-workflows@v1.0.0` + `policy-gate` /
   `policy-approval` on Environment `protected-paths` + `actionlint` gating
   Stage 2 `macos-26` `check-swift` so docs-only/Python-only PRs and Stage 1
   failures never boot `macos-26`, required aggregate `ci-gate`, and
   `tag-contract-version` on `main` via `GITHUB_TOKEN`; `078`/`078a` later wire
   self-hosted `device-lab` runners gated on Stage 2 after `017a`/`017b`).
3. Confirm unauthenticated public HTTPS SwiftPM resolution (`swift package resolve`
   and `xcodebuild -resolvePackageDependencies`) directly against
   `https://github.com/bajor/unpolar-inference.git` (`OSS-01`, `ADR-0070`),
   native `gh release` read/write access on `github.com/bajor/unpolar-inference`,
   and the Required Reason API `PrivacyInfo.xcprivacy` resource manifest
   (`C617.1`, `35F9.1`, `NSPrivacyTracking = false`) in `DecisionKit`.
4. Enforce the source-quality, skill-lock and hygiene gates of section 20.8
   from the first merge (`FMT-01`, `TYPE-01`, `LINT-01` inline suppression bans,
   `SIZE-01`, `HYG-01` via `bajor/github-workflows@v1.0.0` `--staged` / cached
   `gitleaks` from `M02`, `LIC-01`, `SKL-01`, `SKL-02`, native Swift Testing
   `@Test` `BDD-01`), including `PURE-01` on `DecisionContract` and
   `ModelAdmission`, and close all `066c-bdd` scenarios on GitHub Actions.

## Verification and evidence

Seed an inline lint suppression (`LINT-01` per ADR-0064),
a 1,001-line file, a `Date()` call in `DecisionContract` and a committed weight
file; each must fail its gate. Record the first passing build URL and the
observed `swift package resolve` / `xcodebuild -resolvePackageDependencies`
qualification result. State that
the repository depends on neither the product nor the training repository.

## Stop conditions

Verify the existing `github.com/bajor/unpolar-inference` repository and remotes (authorize creation only if missing, unlike R2 `066b`). Do not copy product code or contracts into it, and do not add an engine before task 067.

## Acceptance

The repository exists with a merge-authority build, its stage-I gates run from the first merge, and it can tag a contract version without any app release.

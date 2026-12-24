---
id: "012"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["009", "010", "011", "P15"]
status: Done
completed_at: 2026-12-20
completed_commit: "6035f3c56fe4a5f56db23121f9b9105bd61dcdca"
completed_ref: "https://entire.com/gh/bajor/-/trails/141/changes/unpolar/24"
---
# 012. Generate release-aware GitHub Actions checks

**[design choice]** Generate only current checks while preserving final R1 coverage.

## Read first

- [Agent protocol](../agent-protocol.md#bootstrap-without-false-passes)
- [Pipeline selection](../../24-github-actions-automation.md#242-how-selection-works)
- [Gate scope](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Implement workflow generation (`tools/repo gen-steps` -> `.github/workflows/ci.yml`)
   from the live registry, affected closure (`plan` job running `tools/repo affected --format github-outputs`)
   and approved applicability cases. Job names identify the gates actually executed.
   Extend task P01's already-connected workflow; keep its unconditional validation,
   `policy-gate` + `policy-approval` (`POL-01`/`PKG-01`), `ci-gate`, and task P15's
   evidence jobs active while adding generated module jobs.
2. Enforce 3-stage **fail-fast and diff-scoped PR execution**
   ([section 24.2](../../24-github-actions-automation.md#242-how-selection-works)):
   Stage 1 (`plan`, `make check-fast-portable` on changed files on PRs / full
   on `main` & `root_set`, `hygiene` via `bajor/github-workflows` `--base` on
   PRs) runs on `ubuntu-latest` and gates Stage 2 so fast portable/hygiene
   failures abort in seconds without booting `macos-26`; inside Stage 2,
   `make check-fast-swift` (changed Swift files on PRs, gated on
   `needs.plan.outputs.run_swift_checks == 'true'`) precedes Swift module jobs
   and `xcodebuild` (`apple-test-*`), and unselected modules are skipped while
   `main`/schedule/`root_set` runs full checks. Introduce target jobs
   (`make module-check` uploading `build/results/<module>/**/*` via
   `actions/upload-artifact` on all test-emitting module jobs,
   `tools/repo policy-gate`, fan-in `check-behavioral-evidence` downloading
   module and `build/smoke/**/*` artifacts via `actions/download-artifact` and
   running `tools/repo check-behavioral-coverage --verify-results` on exact
   `GITHUB_SHA`, and host PR `DEC-01`) when real target/check implementations
   exist, and provision the scheduled `.github/workflows/nightly.yml` shell
   that tasks 025 and P11/061b plug `MUT-01`, `FORM-01` and `STYLE-01` into. Do
   not copy R2/R3 deferred jobs (collection, BYOM, or Premium).
3. Fail stale generated files, missing applicable stage-B checks and attempts to
   lower protected scope with `UNPOLAR_RELEASE`. Final release validation must
   reject an incomplete R1 even if missing modules would otherwise select no work.

## Verification and evidence

Validate every changed workflow with `actionlint` and `ruby -ryaml`. Seed stale
generated workflow YAML, missing gate selection and a scope mismatch; compare
local/CI closures. Record a real foundation GitHub Actions run without labeling
it a complete R1 release pass.

## Stop conditions

An empty suite, success stub or disabled required job is not bootstrap staging.
Resolve a selection-policy ambiguity in task 001's authoritative rule first.

## Acceptance

Generated CI and local validation agree, cannot silently omit current checks,
and do not pull future export or training work into R1.

---
id: "011"
trail: B
repository: github.com/bajor/unpolar
depends_on: ["008", "M02"]
status: Done
completed_at: 2026-12-19
completed_commit: "2b63dc4f45f6f0c0b3afb967900800a9cf16fa4b"
completed_ref: "https://entire.com/gh/bajor/-/trails/139/changes/unpolar/23"
---
# 011. Add repository hygiene and licensing checks

**[design choice]** Protect the repository without depending on training code.

## Read first

- [Agent protocol](../agent-protocol.md)
- [License register](../../14-licensing-strategy.md#commercial-use-register)
- [Shared CI code](../../24-github-actions-automation.md#245-shared-and-local-workflow-code)
- [HYG-01 and LIC-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Qualify and pin `github.com/bajor/github-workflows@v1.0.0` (from `M02`)
   whose `repo-hygiene` and `secrets` checks run with `--staged` (and cached
   `gitleaks`) in `make check-fast` (stage `C` pre-commit) and full `HEAD`
   scanning in GitHub Actions stages `P`/`B`, plus `make check-security` (`SEC-01`
   non-network baseline).
2. Establish root `licenses.yaml`, `tools/repo check-licenses` / `make check-licenses`
   (`LIC-01`), provenance/notice handling for adopted tools and bundled
   dependencies, and `tools/repo gen-acknowledgements` (wired into `GEN-01`,
   generating the Acknowledgements artifact from `licenses.yaml` and lockfiles;
   extended by tasks `071a`/`072a` for `pico-t`, stock `pico`, and `DecisionKit`).
   It covers what the app ships; the training repository keeps its own register
   in the same shape
   ([section 14](../../14-licensing-strategy.md#commercial-use-register)).
3. Reject model weights, datasets, credential-shaped fixtures and unapproved inputs.
   Document safe synthetic secret fixtures and artifact-size handling.

## Verification and evidence

Run the same maintained checks against a clean baseline and isolated seeded
violations. Use only fake secrets; prove unknown/excluded input status fails.
Record source revisions and required notices without committing credentials.

## Stop conditions

Missing shared capabilities require an upstream prerequisite PR, not a local fork.
A license field or public URL alone does not establish commercial-use approval.

## Acceptance

R1 hygiene and license checks work without model/training dependencies, and fail
on the intended violations rather than a broken test environment.

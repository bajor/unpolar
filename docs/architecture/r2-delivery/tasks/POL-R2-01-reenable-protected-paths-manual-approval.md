---
id: "POL-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["065a"]
owner_gate: true
status: Deferred
---
# POL-R2-01. Re-enable manual maintainer approval on GitHub Environment `protected-paths` (R2)

**[user requirement, 2026-12-18 UTC; Deferred to start of R2]**
During R1 delivery, the owner cleared `required_reviewers` on GitHub
Environment `protected-paths` in `github.com/bajor/unpolar`,
`github.com/bajor/unpolar-inference`, and `github.com/bajor/unpolar-sites` so
solo-owner R1 automation was not paused for manual GitHub Actions deployment
clicks while `policy-gate`, `policy-approval`, `CODEOWNERS`, and
`protected-paths.yaml` remained active in CI. At the beginning of R2 —
immediately after R1 completes (`065a`) and before the R2 engine track, R3
BYOM tracks, or R4 training tracks begin ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)) — re-enable manual
maintainer approval (`required_reviewers = owner`) on GitHub Environment
`protected-paths` across every active repository.

## Read first

- [R2 delivery README](../README.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) (R2 unblocked from R3 `BYOM-01`)
- [Protected paths](../../20-enforcement.md#204-protected-paths)
- [GitHub Actions automation](../../24-github-actions-automation.md#244-protected-path-gate)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after R1 `065a`)

1. Restore `required_reviewers = owner (bajor)` on GitHub Environment
   `protected-paths` in:
   - `github.com/bajor/unpolar`
   - `github.com/bajor/unpolar-inference`
   - `github.com/bajor/unpolar-sites`
   - `github.com/bajor/unpolar-post-training` (created in late R1 `071c` per
     [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md);
     verify `required_reviewers = owner` is active).
2. Verify via GitHub API (`gh api repos/bajor/<repo>/environments/protected-paths`)
   that `protection_rules` lists `type: "required_reviewers"` with `bajor` on
   each repository above.
3. Verify empirically on at least one repository that a PR touching a listed
   protected path (such as `.github/workflows/ci.yml` or
   `tools/protected-paths.yaml`) holds `policy-approval` in `waiting` and keeps
   `entire trail merge --dry-run --json` unmergeable until the owner approves
   the deployment in GitHub Actions.
4. Record the verified restoration evidence in `docs/r1-delivery/HANDOFF.md`
   (or the active R2 handoff document) and remove the temporary R1 waiver note.

## Stop conditions

Do not start before R1 completes (`065a`). Never
weaken `policy-gate`, `CODEOWNERS`, or `protected-paths.yaml` while
re-enabling `required_reviewers`.

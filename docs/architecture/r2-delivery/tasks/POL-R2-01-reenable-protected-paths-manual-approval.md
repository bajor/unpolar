---
id: "POL-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["BYOM-01"]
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
immediately after `BYOM-01` closes and before R2 engine, BYOM, collection,
determinism, or training implementation tracks begin — re-enable manual
maintainer approval (`required_reviewers = owner`) on GitHub Environment
`protected-paths` across every active repository.

## Read first

- [R2 delivery README](../README.md)
- [BYOM-01](BYOM-01-custom-model-verification-architecture.md) (hard R2 pre-implementation blocker)
- [Protected paths](../../20-enforcement.md#204-protected-paths)
- [GitHub Actions automation](../../24-github-actions-automation.md#244-protected-path-gate)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after `BYOM-01`)

1. Restore `required_reviewers = owner (bajor)` on GitHub Environment
   `protected-paths` in:
   - `github.com/bajor/unpolar`
   - `github.com/bajor/unpolar-inference`
   - `github.com/bajor/unpolar-sites`
   - `github.com/bajor/unpolar-training` (once created, or verify it is created
     with `required_reviewers = owner` from day one).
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

Do not start before R1 completes and owner approval closes `BYOM-01`. Never
weaken `policy-gate`, `CODEOWNERS`, or `protected-paths.yaml` while
re-enabling `required_reviewers`.

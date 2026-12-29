---
type: Issue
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
immediately after R1 completes (`065a`) and before the R2 engine track, R5
BYOM tracks, or R6 training tracks begin ([ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md)) — re-enable manual
maintainer approval (`required_reviewers = owner`) on GitHub Environment
`protected-paths` across every active repository and extend
`unpolar-inference`'s `protected-paths.yaml` with the R2 engine configuration
and formal-verification paths.

## Read first

- [R2 delivery README](../README.md) and [R2 handoff](../HANDOFF.md)
- [ADR-0084](../../adr/0084-r2-engine-first-type-design-and-hardening.md) (R2 unblocked from R5 `BYOM-01`)
- [Protected paths](../../20-enforcement.md#204-protected-paths) and
  [section 20.8](../../20-enforcement.md#208-the-inference-repository)
- [GitHub Actions automation](../../24-github-actions-automation.md#244-protected-path-gate)
- [ADR-0070](../../adr/0070-github-hosting-and-github-actions-cicd.md)

## Deliver (start of R2, after R1 `065a`)

1. Restore `required_reviewers = owner (bajor)` on GitHub Environment
   `protected-paths` in each active repository (in deterministic merge order:
   1. `unpolar-sites`, 2. `unpolar-inference`, 3. `unpolar`, 4. `unpolar-post-training`
   if created, 5. `unpolar-architecture` HANDOFF):
   - `github.com/bajor/unpolar-sites`
   - `github.com/bajor/unpolar-inference`
   - `github.com/bajor/unpolar`
   - `github.com/bajor/unpolar-post-training` (created in late R1 `071c` per
     [ADR-0077](../../adr/0077-r1-post-training-repo-bf16-q4-quantization-and-hf-publication.md);
     **`065a(a)` contingency:** if `071b` passed `Q8_0` and `071c` was skipped
     so `unpolar-post-training` does not exist yet at R2 start, record the
     contingency in [../HANDOFF.md](../HANDOFF.md), complete `POL-R2-01` on
     the 3 existing repositories, and enforce `required_reviewers = owner` in
     `066b` / `071c` when `unpolar-post-training` is created).
2. Ensure `github.com/bajor/unpolar-inference`'s `tools/protected-paths.yaml`
   (note: `tools/protected-paths.yaml`, matching the actual `unpolar-inference`
   path) and `.github/CODEOWNERS` cover the R2 engine-manifest, lock, baseline,
   and formal paths (`DC-11`, `FV-A06`):
   - `engine-build-config.yaml` (including `modularity_policy` and `ggml.patches[]`);
   - `engine-perf-matrix.yaml`, `perf/perf-matrix-baselines/**`,
     `perf/parity-ref-b12110-*.jsonl`, and
     `perf/debug-tap-ref-b12110-*.jsonl` (all kept outside `contract/` so
     refreshes stay `POL-01`-gated without forcing a `MODEL-08` MAJOR bump);
   - `formal/**`, including `formal/hardware-tcb.yaml` (outside `contract/`)
     and `formal/kani/**` (sole legal path for `kani::assume`);
   - `Cargo.lock` and `rust-toolchain.toml`.
   Distinguish card-level `owner_gate: true` (interactive human design/baseline
   sign-off) from GitHub Environment `requires_protected_path_approval` (any PR
   touching a path in `tools/protected-paths.yaml`, even on `owner_gate: false`
   cards such as `DEAD-R2-01` or `FV-02`, pauses in `policy-approval` for one
   maintainer click).
3. Verify via GitHub API (`gh api repos/bajor/<repo>/environments/protected-paths`)
   that `protection_rules` lists `type: "required_reviewers"` with `bajor` on
   each repository above.
4. Verify empirically on at least one repository that a PR touching a listed
   protected path (such as `.github/workflows/ci.yml`,
   `tools/protected-paths.yaml`, `engine-build-config.yaml`, or
   `formal/kani/**`) holds `policy-approval` in `waiting` and keeps
   `entire trail merge --dry-run --json` unmergeable until the owner approves
   the deployment in GitHub Actions.
5. Record the verified restoration evidence in [../HANDOFF.md](../HANDOFF.md)
   and remove the temporary R1 waiver note.

## Verification and acceptance

- `gh api repos/bajor/<repo>/environments/protected-paths` reports
  `required_reviewers` containing `bajor` for every active repository (`unpolar-sites`,
  `unpolar-inference`, `unpolar`, plus `unpolar-post-training` when created, or
  recorded `065a(a)` contingency if not yet created).
- `unpolar-inference`'s `tools/protected-paths.yaml` and `.github/CODEOWNERS`
  list `engine-build-config.yaml`, `engine-perf-matrix.yaml`,
  `perf/perf-matrix-baselines/**`, `perf/parity-ref-b12110-*.jsonl`,
  `perf/debug-tap-ref-b12110-*.jsonl`,
  `formal/**` (`formal/hardware-tcb.yaml`, `formal/kani/**`), `Cargo.lock`, and
  `rust-toolchain.toml`.
- Empirical PR check confirms `policy-approval` pauses in `waiting` until
  manual owner approval and blocks merge beforehand.
- Evidence and waiver removal are recorded in [../HANDOFF.md](../HANDOFF.md).

## Stop conditions

Do not start before R1 completes (`065a`). Never
weaken `policy-gate`, `CODEOWNERS`, or `protected-paths.yaml` while
re-enabling `required_reviewers`.

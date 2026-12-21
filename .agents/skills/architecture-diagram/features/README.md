# Verification features: architecture-diagram (`DIAG-01`)

This directory is the maintained feature map for verifying the monorepo
architecture diagram (`docs/diagrams/architecture.svg`) of
`github.com/bajor/unpolar`. Read this index before driving a check, then follow
the matching feature file.

## Baseline preconditions

- Work from the root of `github.com/bajor/unpolar`.
- `.venv/bin/python` (or `uv`) and `make` are available.
- `verify_architecture_diagram.py doctor` passes with `errors=0`.
- Use disposable temporary copies (e.g. `/tmp/arch-diagram-unpolar-neg-*`) for
  any seeded-drift experiments; never leave dirty test edits in the checkout.

## Driving conventions

- Run generator and check commands through `make gen-arch-diagram`,
  `make check-arch-diagram`, `tools/repo gen-arch-diagram`, or
  `verify_architecture_diagram.py`.
- Never hand-edit `docs/diagrams/architecture.svg`.
- Never modify `tools/repo/arch_diagram.py` to mask a legitimate build-manifest
  difference.
- Retain proof artifacts in `/tmp/architecture-diagram-unpolar-proof` after
  cleanup.

## Proof and skip reporting

- Record exact command, exit code, stdout/stderr, and SHA-256 digests in
  `/tmp/architecture-diagram-unpolar-proof/report.json`.
- Confirm two consecutive renders are byte-identical to the committed SVG.
- Report any blocked or skipped step explicitly; never report a hand-edited SVG
  as a `DIAG-01` pass.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the
observable repository behavior, followed by four H2 sections in order:
`Sub-features`, `How to get to it (user POV)`, `Driving it with <harness>`, and
`Gotchas`.

## Features

- [Regenerate and commit on manifest edits](./regenerate-and-commit.md) covers
  regenerating `docs/diagrams/architecture.svg` after `modules.yaml`,
  `Package.swift`, TypeScript, or Python manifest changes and committing it in
  the same change.
- [Check diagram drift (`DIAG-01`)](./check-drift.md) covers advisory/nightly
  drift detection for added modules, edges, or manifest edits without blocking
  `make check-fast` or `pre-commit`.
- [Cross-manifest determinism and `PURE-01` layers](./manifest-determinism.md)
  covers byte-identical repeat renders (zero timestamps), dynamic extraction
  from build manifests without hand-kept lists, and `PURE-01` layer marking.

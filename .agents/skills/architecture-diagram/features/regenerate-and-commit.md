# Regenerate and commit on manifest edits

Regenerates `docs/diagrams/architecture.svg` from `modules.yaml`,
`Package.swift`, `pnpm-workspace.yaml` / workspace `package.json`, and Python
module manifests whenever modules or declared dependencies change, then
verifies the committed file matches a fresh render.

## Sub-features

- `regen-write` overwrites `docs/diagrams/architecture.svg` with a fresh
  deterministic SVG render from the build manifests.
- `regen-stdout` prints the exact SVG XML to stdout without mutating disk.
- `regen-verify` confirms `make check-arch-diagram` exits `0` immediately after
  regeneration.

## How to get to it (user POV)

- Run `make gen-arch-diagram` followed by `make check-arch-diagram` from the
  repository root.
- Run `.venv/bin/python tools/repo gen-arch-diagram --stdout` to inspect the
  generated SVG without modifying `docs/diagrams/architecture.svg`.

## Driving it with `make` and `tools/repo`

Preconditions:

- `verify_architecture_diagram.py doctor` reports `[doctor] OK (errors=0)`.
- `modules.yaml`, `Package.swift`, and `pnpm-workspace.yaml` are valid.

- **Regenerate diagram.** Run `make gen-arch-diagram`. Exit code `0` and stdout
  prints `DIAG-01: wrote docs/diagrams/architecture.svg`.
- **Confirm freshness.** Run `make check-arch-diagram`. Exit code `0` and
  stdout prints `DIAG-01: OK (docs/diagrams/architecture.svg)`.
- **Inspect diff before committing.** Run `git diff -- docs/diagrams/architecture.svg`
  to confirm only expected module, manifest, or edge changes appear, then stage
  and commit `docs/diagrams/architecture.svg` alongside the manifest change.

## Gotchas

- Never hand-edit `docs/diagrams/architecture.svg`; it is marked
  `linguist-generated` in `.gitattributes` and any manual edit breaks `DIAG-01`.
- `tools/repo gen-arch-diagram` refuses to write if
  `docs/diagrams/architecture.svg` is a symlink.

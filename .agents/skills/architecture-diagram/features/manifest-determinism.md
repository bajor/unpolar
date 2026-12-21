# Cross-manifest determinism and `PURE-01` layers

Proves that rendering the repository manifests twice produces byte-identical
SVG output across macOS and Linux runners, extracts edges directly from build
manifests with no hand-kept list, and marks the `shared` layer as `PURE-01`.

## Sub-features

- `repeat-bytes` compares SHA-256 digests of two consecutive in-memory renders
  and the committed `docs/diagrams/architecture.svg`.
- `manifest-direct` confirms SwiftPM, TypeScript, and Python manifest edges
  enter the SVG without any hand-maintained edge table.
- `pure-layer-tag` confirms the `shared` layer group carries `data-gate="PURE-01"`
  and includes `shared-contracts`.

## How to get to it (user POV)

- Run
  `.venv/bin/python .agents/skills/architecture-diagram/scripts/verify_architecture_diagram.py verify-determinism`
  or `all --evidence-dir /tmp/architecture-diagram-unpolar-proof`.

## Driving it with `verify_architecture_diagram.py`

Preconditions:

- `verify_architecture_diagram.py doctor` reports `[doctor] OK (errors=0)`.

- **Run determinism verification.** Execute
  `verify_architecture_diagram.py all --evidence-dir /tmp/architecture-diagram-unpolar-proof`.
  Exit code `0`, `[verify-determinism] OK (errors=0)`, and `Overall: PASS (total_errors=0)`.
- **Verify proof file.** Inspect
  `/tmp/architecture-diagram-unpolar-proof/report.json` to confirm
  `render_1_sha256 == render_2_sha256 == committed_sha256` and
  `pure_layer_modules` includes `shared-contracts`.

## Gotchas

- Never embed timestamps, hostnames, absolute filesystem paths, or unsorted set
  iteration order into the SVG; `DIAG-01` rejects non-deterministic layout
  engines with zero comparison tolerance.
- `Package.swift` is parsed purely in Python so Linux (`ubuntu-latest`) and
  macOS hosts produce identical SVG bytes without requiring the Swift toolchain.

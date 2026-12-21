# Check diagram drift (`DIAG-01`)

Detects stale or hand-edited `docs/diagrams/architecture.svg` files against
`modules.yaml`, `Package.swift`, TypeScript workspace manifests, and Python
import manifests on demand or in advisory/nightly runs without blocking local
`make check-fast` or `.githooks/pre-commit`.

## Sub-features

- `drift-registry` reports added or removed modules and `depends_on` edges from
  `modules.yaml`.
- `drift-manifests` reports SwiftPM (`Package.swift`), TypeScript
  (`pnpm-workspace.yaml` / `package.json`), and Python manifest/import changes.
- `drift-nonblocking` confirms `make check-arch-diagram` runs as an advisory /
  nightly check (`DIAG-01`, `ADR-0064`) while `make check-fast` remains
  unblocked.

## How to get to it (user POV)

- Run `make check-arch-diagram` (or `tools/repo gen-arch-diagram --check`) from
  the repository root.
- Run `verify_architecture_diagram.py check` for structured output.

## Driving it with `make` and `verify_architecture_diagram.py`

Preconditions:

- Work on a clean checkout or a disposable copy under
  `/tmp/arch-diagram-unpolar-neg-*` for negative drift checks.

- **Check clean tree.** Run `make check-arch-diagram`. Exit code `0` and stdout
  prints `DIAG-01: OK (docs/diagrams/architecture.svg)`.
- **Observe drift on a disposable copy.** Add a module or edge in `modules.yaml`,
  `Package.swift`, or a workspace `package.json` without regenerating, then run
  `tools/repo --root <tmp> gen-arch-diagram --check`. Exit code `1` and stderr
  names `docs/diagrams/architecture.svg` plus the exact added modules, edges, or
  manifest bindings.
- **Recover by regenerating.** Run `tools/repo --root <tmp> gen-arch-diagram`
  followed by `tools/repo --root <tmp> gen-arch-diagram --check`. Exit code `0`.

## Gotchas

- Do not add `check-arch-diagram` to `.githooks/pre-commit` or
  `make check-fast`; `DIAG-01` is advisory/nightly per `ADR-0064`.
- Do not change `tools/repo/arch_diagram.py` to ignore a real manifest change;
  regenerate and commit `docs/diagrams/architecture.svg` instead.

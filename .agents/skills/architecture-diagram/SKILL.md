---
name: architecture-diagram
description: Regenerate and verify docs/diagrams/architecture.svg from modules.yaml, Package.swift, TypeScript workspace manifests, and Python import manifests in github.com/bajor/unpolar (DIAG-01). Use whenever modules, SwiftPM targets, pnpm workspace packages, or declared dependencies change, or when running advisory/nightly make check-arch-diagram.
---

# Architecture diagram (`github.com/bajor/unpolar`, `DIAG-01`)

Repository-level verification skill for keeping the committed module and
manifest dependency diagram
[`docs/diagrams/architecture.svg`](../../../docs/diagrams/architecture.svg)
byte-for-byte equal to a fresh deterministic render of `modules.yaml`,
`Package.swift`, `pnpm-workspace.yaml` / workspace `package.json` manifests,
and Python import manifests (`DIAG-01`, task `P03b`). The surface is the
repository itself (its build manifests, the generator, the diff, and the
committed SVG), not a running app.

Core workflow rule:

1. **Regenerate** `docs/diagrams/architecture.svg` via `make gen-arch-diagram`
   (or `tools/repo gen-arch-diagram`) whenever `modules.yaml`, `Package.swift`,
   TypeScript workspace manifests, or Python module manifests/imports change.
2. **Compare** with `make check-arch-diagram` (or
   `tools/repo gen-arch-diagram --check`) — advisory/nightly `DIAG-01`
   (`ADR-0064`; does not block `make check-fast` or `.githooks/pre-commit`).
3. **Commit** the regenerated `docs/diagrams/architecture.svg` in the same
   change before pushing whenever it differs from the committed file.
4. **Never hand-edit `docs/diagrams/architecture.svg`**, and **never change
   the generator** (`tools/repo/arch_diagram.py`) to make a legitimate manifest
   difference disappear.

## Launch

Run from the root of `github.com/bajor/unpolar`:

```sh
make gen-arch-diagram
make check-arch-diagram
```

Run the scripted verification suite with proof capture (read-only on the
working tree):

```sh
.venv/bin/python .agents/skills/architecture-diagram/scripts/verify_architecture_diagram.py all \
  --evidence-dir /tmp/architecture-diagram-unpolar-proof
```

Underlying single-source CLI commands:

- `tools/repo gen-arch-diagram` — reads `modules.yaml`, `Package.swift`,
  TypeScript workspace manifests, and Python module manifests/imports and
  writes `docs/diagrams/architecture.svg` (`--stdout` prints SVG without
  writing to disk).
- `tools/repo gen-arch-diagram --check` — re-renders in memory and checks
  byte-for-byte equality with `docs/diagrams/architecture.svg`.

## Doctor

Run the read-only health check first whenever anything looks off:

```sh
.venv/bin/python .agents/skills/architecture-diagram/scripts/verify_architecture_diagram.py doctor
```

Expected: `[doctor] OK (errors=0)`. Confirms `modules.yaml`, `Package.swift`,
`pnpm-workspace.yaml`, `Makefile`, `tools/repo/arch_diagram.py`, committed
`docs/diagrams/architecture.svg` (as a regular file, not a symlink), and
`.claude/skills/architecture-diagram/SKILL.md` harness discovery.

## Drive

Follow the feature map under [features/README.md](features/README.md):

1. **Regenerate and commit on manifest edits:**
   [features/regenerate-and-commit.md](features/regenerate-and-commit.md) ->
   `make gen-arch-diagram && make check-arch-diagram`
2. **Advisory drift check (`DIAG-01`):**
   [features/check-drift.md](features/check-drift.md) ->
   `make check-arch-diagram` / `verify_architecture_diagram.py check`
3. **Cross-manifest determinism and `PURE-01` layers:**
   [features/manifest-determinism.md](features/manifest-determinism.md) ->
   `verify_architecture_diagram.py verify-determinism`

## Evidence

Pass `--evidence-dir /tmp/architecture-diagram-unpolar-proof` to
`verify_architecture_diagram.py all` after regenerating and before pushing.
Proof files written:

- `/tmp/architecture-diagram-unpolar-proof/report.json` — command status,
  checked diagram path (`docs/diagrams/architecture.svg`), SHA-256 of two
  independent renders and the committed file, discovered modules, edges,
  `PURE-01` layer members, and total error count (`0` on pass).
- `/tmp/architecture-diagram-unpolar-proof/summary.md` — concise human-readable
  summary.

Expected stdout lines:

- `[doctor] OK (errors=0)`
- `[check] OK (errors=0)`
- `[verify-determinism] OK (errors=0)`
- `Overall: PASS (total_errors=0)`

## Cleanup

`doctor`, `check`, `verify-determinism`, and `all` are strictly read-only on
the repository checkout. If you created disposable negative test directories
(for example under `/tmp/arch-diagram-unpolar-neg-*`), remove only those
temporary directories while preserving `/tmp/architecture-diagram-unpolar-proof`:

```sh
rm -rf /tmp/arch-diagram-unpolar-neg-*
```

## Helpers

- [`scripts/verify_architecture_diagram.py`](scripts/verify_architecture_diagram.py):
  executable verifier delegating to `tools/repo/arch_diagram.py` with
  subcommands `doctor`, `check`, `verify-determinism`, and `all`, plus
  `--repo-root` and `--evidence-dir`.
- [`features/README.md`](features/README.md): index of all `DIAG-01`
  verification features and their entry points.

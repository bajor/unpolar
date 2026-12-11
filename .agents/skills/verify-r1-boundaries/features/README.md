# Verification features: verify-r1-boundaries

Feature map for [`verify-r1-boundaries`](../SKILL.md). Each file documents one
R1 anti-drift boundary or core invariant enforced in `github.com/bajor/unpolar`
before pushing.

## Feature index

| Feature | Command | Covers |
|---|---|---|
| [r1-scope-guard.md](r1-scope-guard.md) | `verify_r1_boundaries.py r1-scope` | Blocks R2/Premium APIs, `.appex` footguns, local `features/content-filtering/sites/` plugins, and `entire://` `@unpolar/sites` pins |
| [architecture-lock.md](architecture-lock.md) | `verify_r1_boundaries.py arch-lock` | Verifies read-only `docs/architecture/` matches `architecture.lock.json` via `tools/repo sync-architecture --check` |
| [core-invariants.md](core-invariants.md) | `verify_r1_boundaries.py guards` | Enforces `FILTER-01`, `DEV-01`, and `LINT-01` across first-party source files |

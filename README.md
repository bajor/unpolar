# unpolar

Privacy-preserving Safari extension and Apple app for local, user-defined content filtering.

[Project website](https://unpolar.app/)

This repository (`github.com/bajor/unpolar`) is the product monorepo. Architecture specifications and cross-repository delivery orchestration stay live in `github.com/bajor/unpolar-architecture` (ADR-0067); this repository pins its exact commit SHA in `architecture.lock.json` and syncs a read-only reference snapshot into `docs/architecture/`.

## Foundation Status (Task P01)

This initial foundation milestone delivers only the repository skeleton, read-only architecture sync, documentation and open-source checks, git hooks, and protected-path CI gates. No product capability, R1 readiness, or later gate is claimed yet.

## Runtime Pins and Approved Dependencies

Authoritative toolchain pins (portable tooling, Apple/Xcode capabilities, and deferred TypeScript versions) and local equivalents for every CI step are documented in [docs/toolchain-and-bootstrap.md](docs/toolchain-and-bootstrap.md) and enforced from [tools/repo/toolchain.json](tools/repo/toolchain.json).

- Python: pinned to `3.12` via `.python-version` (`requires-python = ">=3.12,<3.15"`) and managed via `uv` (`>=0.11.7,<0.12`, `uv.lock` with `--frozen`)
- YAML parser boundary (section 5.3, owner-approved in P01): `PyYAML` (`pyyaml>=6.0.2,<7`, MIT, zero transitive dependencies), invoked strictly via `yaml.safe_load`
- Make: GNU Make `>=3.81` (`Makefile` entry points), qualified by `make bootstrap` and `make preflight`
- GitHub Actions: SHA-pinned `actions/checkout`, `astral-sh/setup-uv` (`version: "0.11.7"`, `python-version: "3.12"`), `bajor/github-workflows/.github/workflows/hygiene.yml@v1.0.0`, and SHA-256-verified `actionlint` (`1.7.12`)

## Entry Points

| Command | Purpose |
|---|---|
| `make bootstrap` | Sync `.venv` from `uv.lock`, run `make preflight`, and install git hooks idempotently |
| `make preflight` | Qualify pinned portable and platform-aware Apple toolchain prerequisites before validation |
| `make check-fast` | Fast local checks (preflight, architecture sync, docs links/anchors/REQs/specs, open-source, tests, HYG-01) |
| `make check` | Full local verification gate (portable checks, changelog, behavioral coverage, HYG-01, workflow YAML validation) |

## License

Apache License, Version 2.0 ([LICENSE](LICENSE)).

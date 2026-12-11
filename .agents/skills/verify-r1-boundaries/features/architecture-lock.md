# Read-only architecture lock parity

## Sub-features

- **Delegated `GEN-01` lock check:** invokes `tools/repo sync-architecture --check`
  (`P01`) to verify every file under `docs/architecture/` matches
  `architecture.lock.json` (`commit`, `target_dir`, `file_count`, `tree_sha256`,
  and per-file SHA-256 digests).
- **Direct hand-edit rejection (`ADR-0067`):** fails immediately on any
  modified, deleted, or extra file inside `docs/architecture/`, preventing drift
  from the live orchestrator `github.com/bajor/unpolar-architecture`.
- **Always active from `P01`:** never reports `not-yet-initialized` because
  `architecture.lock.json` and `docs/architecture/` already exist from `P01`.

## How to get to it (user POV)

Before pushing any change in `github.com/bajor/unpolar`, an agent or maintainer
runs `arch-lock` to prove `docs/architecture/` was not hand-edited and remains
byte-for-byte identical to the commit pinned in `architecture.lock.json`.

## Driving it with `verify_r1_boundaries.py`

```sh
python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py arch-lock
```

Optional flags: `--repo-root <path>`, `--evidence-dir <dir>`.

- When `docs/architecture/` matches `architecture.lock.json`, exits `0` with
  `[arch-lock] OK (errors=0)`.
- When any file under `docs/architecture/` differs, is missing, or is added,
  exits `1` listing each violating path under `ARCH-LOCK`.

## Gotchas

- **Edit upstream first:** never edit `docs/architecture/` directly or hand-edit
  hashes in `architecture.lock.json`. Commit and merge the change in
  `github.com/bajor/unpolar-architecture` first, then run
  `make sync-architecture` (or `tools/repo sync-architecture --source ../unpolar-architecture`).
- **Stdlib fallback on isolated fixtures:** when invoked with a bare system
  `python3` against a disposable fixture lacking `.venv` and `PyYAML`, the
  verifier falls back to the same stdlib SHA-256 lock verification so checks
  still enforce `architecture.lock.json` without third-party dependencies.

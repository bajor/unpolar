---
name: verify-r1-boundaries
description: Verify before pushing github.com/bajor/unpolar that R1 scope boundaries hold (zero R2/Premium constructs, zero local features/content-filtering/sites/ plugins, zero entire:// @unpolar/sites pins), docs/architecture/ matches architecture.lock.json read-only, and FILTER-01, DEV-01, and LINT-01 core invariants pass. Use before every push, PR, or Entire trail change in github.com/bajor/unpolar.
---

# Verify R1 boundaries (`unpolar`)

Mandatory pre-push anti-drift verification skill for `github.com/bajor/unpolar`
(`P03e`, `ADR-0067`, `ADR-0068`). Catches R2/Premium scope leaks, direct hand
edits inside read-only `docs/architecture/`, forbidden local site plugin code,
non-HTTPS `@unpolar/sites` pins, and core invariant violations (`FILTER-01`,
`DEV-01`, `LINT-01`) locally before pushing.

The checker script is stdlib-only Python and runs offline without modifying the
working tree.

## Launch

Run from the root of `github.com/bajor/unpolar`:

```sh
python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py all \
  --evidence-dir /tmp/verify-r1-boundaries-proof
```

Individual checks: `doctor`, `r1-scope`, `arch-lock`, or `guards`.

Override the repository path with `--repo-root <path>` when running against a
worktree or disposable fixture copy.

Before tasks `008` and `018` add `modules.yaml` R1 code targets or `.appex`
targets, clean runs gracefully report `not-yet-initialized` with exit `0` only
for those not-yet-created paths. `arch-lock` always validates `docs/architecture/`
against `architecture.lock.json` (`P01`).

## Doctor

Verify `python3`, `git`, repository root, `architecture.lock.json`,
`docs/architecture/`, `modules.yaml`, and `tools/repo`:

```sh
python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py doctor
```

Expected: `[doctor] OK (errors=0)`. If `doctor` fails, fix the missing
prerequisite or run from the `github.com/bajor/unpolar` checkout root before
proceeding.

## Drive

Follow the feature map under [features/README.md](features/README.md):

1. **Enforce R1-scope boundaries (`r1-scope`):**
   [features/r1-scope-guard.md](features/r1-scope-guard.md) ->
   `verify_r1_boundaries.py r1-scope`
2. **Enforce read-only architecture lock parity (`arch-lock`):**
   [features/architecture-lock.md](features/architecture-lock.md) ->
   `verify_r1_boundaries.py arch-lock`
3. **Enforce core code invariants (`guards`):**
   [features/core-invariants.md](features/core-invariants.md) ->
   `verify_r1_boundaries.py guards`

**If any check fails:**

- **`r1-scope` failure:** remove the R2/Premium construct, forbidden local
  `features/content-filtering/sites/` file, or `entire://` pin from the named
  file. Never move R2 capabilities into R1 targets to make a check pass.
- **`arch-lock` failure:** revert direct edits inside `docs/architecture/`.
  Update `github.com/bajor/unpolar-architecture` first, then refresh via
  `tools/repo sync-architecture`.
- **`guards` failure:** move probability vs. threshold comparisons into
  `FilterGate.covers` (`FILTER-01`), move device model/chip/RAM inspection into
  `perf/` (`DEV-01`), or fix the underlying warning and delete the inline
  suppression (`LINT-01`).

## Evidence

Pass `--evidence-dir /tmp/verify-r1-boundaries-proof` to `all` after your final
edit. Recorded stdout and `<dir>/report.json` must show:

- `[doctor] OK (errors=0)`
- `[r1-scope] OK (errors=0)`
- `[arch-lock] OK (errors=0)`
- `[guards] OK (errors=0)`
- `Overall: PASS (total_errors=0)`

Record the exact command, checked commit SHA, and summary output in the Entire
trail body or PR description.

## Cleanup

This skill performs read-only checks inside `github.com/bajor/unpolar` and
starts no background processes. If you ran disposable negative proof copies
(for example under `/tmp/verify-r1-neg-*`), delete only those temporary copies
while preserving `/tmp/verify-r1-boundaries-proof`:

```sh
rm -rf /tmp/verify-r1-neg-*
```

## Helpers

- [`scripts/verify_r1_boundaries.py`](scripts/verify_r1_boundaries.py):
  executable stdlib-only verifier supporting `doctor`, `r1-scope`, `arch-lock`,
  `guards`, and `all`.
- [`features/README.md`](features/README.md): index of all verified R1
  anti-drift boundaries and core invariants.

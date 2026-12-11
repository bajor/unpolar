# Links and budget parity

## Sub-features

- **GitHub link validation:** scans `unpolar-performance/src/*.html`, rejects
  forbidden legacy `https://entire.com/et/unpolar/` links (`ADR-0070`),
  verifies every `https://github.com/bajor/unpolar/blob/main/<relpath>` target
  exists in `github.com/bajor/unpolar`, and verifies every
  `https://github.com/bajor/unpolar-architecture/blob/main/docs/<subpath>` link
  resolves against synced `docs/architecture/<subpath>` when present.
- **Budget value parity (`perf/budgets.yaml`):** when `perf/budgets.yaml`
  exists, parses it and cross-checks `storage_char_limit`, `item_text_byte_cap`,
  `questions_max_ios`, `questions_max_macos`, mobile/macOS handler peak memory
  caps, and unit-qualified `item_latency_p95_max_ms` against
  `unpolar-performance/src/*.html` and `data/charts.json`, rejecting stale
  storage-window wording (`item_text_byte_cap: 1400`, `1 400 B`,
  `wartość finalna pozostaje null`).
- **Budget citation parity (`perf/budgets.yaml`):** verifies every relative
  path referenced in `cites` or `measurement` fields of `perf/budgets.yaml`
  exists in `github.com/bajor/unpolar`.

## How to get to it (user POV)

An agent verifying a merged `main` commit checks `links` and `parity` to catch
stale caps, broken budget citations, or broken repository links in
`unpolar-performance` before pushing `main`.

## Driving it with `verify_performance_sync.py`

```sh
python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py links
python3 .agents/skills/verify-performance-sync/scripts/verify_performance_sync.py parity
```

Pass `--branch-safe` on feature branches (`HEAD != main`) to defer until
post-merge on `main`.

## Gotchas

- **Pre-`018`/`P09` state:** before `perf/budgets.yaml` is created in `unpolar`,
  `parity` logs `not-yet-initialized` and exits `0` rather than failing on a
  file that does not exist yet.
- **Polish thin spaces (`&#8239;`):** Polish pages format numbers as
  `1&#8239;200`, `2&#8239;400`, and `5&#8239;000`; parity checks accept plain,
  space, comma, and `&#8239;` variants.

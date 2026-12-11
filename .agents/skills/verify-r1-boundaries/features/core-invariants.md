# Core code invariant guards

## Sub-features

- **`FILTER-01` single probability gate:** rejects probability vs. threshold
  comparisons (`>`, `>=`, `<`, `<=`, `==`, `!=`) in first-party non-test source
  files outside `FilterGate.covers`.
- **`DEV-01` no device capability probing:** rejects reading the device model,
  chip name, or physical memory (`ProcessInfo.processInfo.physicalMemory`,
  `os_proc_available_memory`, `sysctl`/`sysctlbyname` for `hw.machine` /
  `hw.model` / `hw.memsize` / `machdep.cpu.brand_string` / `hw.chip` /
  `hw.product`, `utsname`, `UIDevice.current.model`, `navigator.deviceMemory`)
  in first-party code outside `perf/`.
- **`LINT-01` zero inline suppressions:** rejects `swiftlint:disable`,
  `eslint-disable`, `# noqa`, `# type: ignore`, and `# pyright: ignore`
  directives in first-party source comments across Swift, TypeScript,
  JavaScript, and Python files.

## How to get to it (user POV)

Before pushing code changes in `github.com/bajor/unpolar`, an agent or
maintainer runs `guards` to confirm filter gating stays centralized in
`FilterGate.covers`, device inspection stays confined to `perf/`, and no inline
lint or type suppressions were added.

## Driving it with `verify_r1_boundaries.py`

```sh
python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py guards
```

Optional flags: `--repo-root <path>`, `--evidence-dir <dir>`.

- Clean code exits `0` with `[guards] OK (errors=0)`.
- Any violation exits `1` naming the rule (`FILTER-01`, `DEV-01`, or `LINT-01`),
  relative file path, and line number.

## Gotchas

- **Python string literals vs. comments:** `LINT-01` parses Python files with
  stdlib `tokenize` so test fixtures containing suppression strings do not
  trigger false positives, while real `# noqa` / `# type: ignore` /
  `# pyright: ignore` comments anywhere in Python files fail immediately.
- **Exact `FilterGate.covers` scope:** comparisons inside `func covers(...)` of
  `FilterGate.swift` are allowed; comparisons in other functions or files fail
  `FILTER-01`.
- **Line-oriented `FILTER-01` check:** `verify_r1_boundaries.py` matches
  single-line comparisons (excluding Swift `->`, TypeScript `=>` arrows, and
  generic angle-bracket type syntax such as `Array<Float>` /
  `ReadonlyArray<number>`); multi-line comparisons split across lines are
  covered by SwiftLint/ESLint AST rules once product code lands (`010`).
- **No suppression workarounds:** fix the root cause of a lint or type error
  instead of adding an inline suppression or bypassing hooks with `--no-verify`.

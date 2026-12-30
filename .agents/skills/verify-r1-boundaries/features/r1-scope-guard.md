# R1 scope leak guard

## Sub-features

- **R2/Premium API and capability bans:** scans tracked and untracked
  non-ignored first-party code, entitlements, and manifests for forbidden R1
  constructs: `CloudKit`, `CKContainer`, `StoreKit`, `NLTagger` in app code,
  `<all_urls>`, `App-Prefs:` private URLs, and any `optional_host_permissions`
  entry other than ADR-0098's exact `["https://*/*"]` in `platform/web-extension/manifest.json`.
- **`.appex` and extension target footgun bans:** scans `.appex` paths,
  `type: app-extension` target sources declared in `project.yml` (order- and
  indentation-independent, supporting inline list, scalar, and block forms, and
  failing closed if an `app-extension` target has no resolvable `sources`), and
  pre-`018` `platform/apple/*` extension target directories (excluding
  containing-app targets and Swift `Extensions/` folders) for `MetricKit`, while
  rejecting `SQLITE_OPEN_WAL` (`journal_mode=WAL`) across all R1 first-party
  code (`ADR-0064`).
- **Site plugin repository boundary (`ADR-0068`):** rejects any local file,
  symlink, or manifest under `features/content-filtering/sites/` and any
  `entire://` pin in `package.json`, `pnpm-lock.yaml`, `Package.swift`, or
  `Package.resolved`.
- **Module registry R1 scope guard:** validates `modules.yaml` keeps
  `target_tier: Free`, `target_release: R1`, and zero R2 modules
  (`feedback-collection`, `device-sync`, `training-export`) assigned to `R1`.
- **Pre-`008`/`018` graceful reporting:** prints `not-yet-initialized` (exit `0`)
  when `modules.yaml` R1 code targets or `.appex` paths do not exist yet, while
  still failing immediately on any seeded or accidental violation.

## How to get to it (user POV)

Before pushing a branch or opening an Entire trail change in
`github.com/bajor/unpolar`, an agent or maintainer runs `r1-scope` to verify no
R2/Premium capability, local site plugin, or `.appex` footgun leaked into R1.

## Driving it with `verify_r1_boundaries.py`

```sh
python3 .agents/skills/verify-r1-boundaries/scripts/verify_r1_boundaries.py r1-scope
```

Optional flags: `--repo-root <path>`, `--evidence-dir <dir>`.

- Clean R1 trees exit `0` with `[r1-scope] OK (errors=0)` and `Overall: PASS (total_errors=0)`.
- Any violation exits `1` naming the offending file, line number, and rule ID.

## Gotchas

- **Documentation files are excluded from token bans:** `docs/` and Markdown
  instructions (such as `AGENTS.md`) explain what is forbidden in R1 and are not
  flagged as code leaks.
- **Comments in code vs. string literals:** C-style comments in source files are
  stripped before matching, while string literals (such as `"App-Prefs:"`,
  `"<all_urls>"`, and `"optional_host_permissions"`) remain scanned so runtime
  literals and JSON/plist manifests cannot slip through (with `manifest.json`'s
  ADR-0098 exact `optional_host_permissions: ["https://*/*"]` validated separately).
- **Do not silence violations by moving R2 features into R1 targets:** keep R2
  collection, sync, and training code out of `github.com/bajor/unpolar`.

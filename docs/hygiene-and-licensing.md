# Repository Hygiene, Licensing, and Security Baseline (HYG-01, LIC-01, SEC-01)

This document records the R1 hygiene, commercial-use licensing, Acknowledgements
generation, and non-network security baseline rules enforced in
`github.com/bajor/unpolar` without depending on model weights or training code
(task `011`, `REQ-COMMERCIAL-USE`).

## Shared Hygiene Gate (`HYG-01`)

Both local hooks (`make check-fast`, `make check-hygiene`) and GitHub Actions
(`.github/workflows/ci.yml` job `hygiene`) execute the exact same pinned release
of `github.com/bajor/github-workflows`:

- **Tag:** `v1.0.0`
- **Commit SHA:** `c8900ca9b264b6e2b0e16f14fa84e06e940b85b1`
- **Pinned locally in:** `tools/repo/toolchain.json` (`pinned_check_tools.github_workflows`)
  and `tools/repo/governance.py` (`GITHUB_WORKFLOWS_TAG`, `GITHUB_WORKFLOWS_SHA`).
- **Pinned in CI in:** `.github/workflows/ci.yml` (`jobs.hygiene.uses`).
- **Parity enforcement:** `tools/repo check-hooks-and-ci` (`GEN-01`) and
  `tools/repo/governance.py` (`check_hygiene_pin_parity`) fail whenever the local
  tag or commit diverges from `.github/workflows/ci.yml`.

Execution modes:

1. **Pre-commit (`make check-fast STAGED=1`):** runs `checks/repo-hygiene.sh --staged`
   and `checks/secrets.sh --staged` (using cached, SHA-256-verified `gitleaks 8.30.1`).
2. **Local fast check (`make check-fast` / `make check-hygiene`):** scans `HEAD`
   blobs and commit history, and additionally runs `--staged` whenever staged
   changes exist in the git index.
3. **GitHub Actions (`hygiene` job):** runs `--base <base_sha>` on diff-scoped PRs
   and full `HEAD`/history scanning on `main`, `root_set` changes, `perf/**`,
   `bump/**`, and `workflow_dispatch`.

## Safe Synthetic Secret Fixtures

Tests for `HYG-01` must prove secret detection without ever committing real or
literal credential tokens into git history:

- Construct fake credential-shaped strings dynamically at test runtime inside
  disposable temporary directories (`tempfile.TemporaryDirectory`) outside the
  tracked repository (for example, concatenating a prefix and synthetic hex
  chunks in Python rather than writing a literal token in source).
- Never commit real API keys, tokens, signing certificates, or literal
  secret-shaped fixture files anywhere under tracked paths.
- Keep `gitleaks` redaction enabled (`--redact`) so failure output names the
  offending file and rule without echoing secret material into CI logs.

## Artifact-Size Handling and Forbidden Binary Extensions

Model weights, datasets, and large binary blobs must never enter git history
because git retains deleted objects across history:

- **Maximum tracked file size:** `5 MiB` (`5,242,880` bytes), enforced by
  `github-workflows/checks/repo-hygiene.sh`.
- **Rejected model-weight and dataset extensions (case-insensitive):**
  `.safetensors`, `.gguf`, `.ggml`, `.bin`, `.pt`, `.pth`, `.ckpt`, `.onnx`,
  `.h5`, `.keras`, `.pkl`, `.pickle`, `.npy`, `.npz`, `.parquet`, `.arrow`,
  `.tfrecord`.
- **External storage policy:** Prebuilt R1 model defaults (`basal-omni-pico-Q8_0`
  and `pico-t`) are fetched at build time from digest-pinned HTTPS sources via
  `perf/bundled-models.lock.json` (`071a`) and never committed to git.

## Commercial-Use License Register (`LIC-01`) and Acknowledgements (`GEN-01`)

- **Register location:** root [licenses.yaml](../licenses.yaml) (protected by
  `POL-01` in `tools/repo/protected-paths.yaml` and `.github/CODEOWNERS`).
- **Validation command:** `make check-licenses` (`tools/repo check-licenses` +
  `tools/repo gen-acknowledgements --check`), wired into `make check-fast`,
  `make check-fast-portable`, and `make check-fast-staged`.
- **Approval criteria (`REQ-COMMERCIAL-USE`):**
  - Every locked dependency (`uv.lock`, `skills.lock.json`, `Package.resolved`,
    `package.json`, `perf/bundled-models.lock.json`) and adopted check tool
    (`tools/repo/toolchain.json`) must have an `approved` entry in `licenses.yaml`.
  - A `license` field and a public URL alone **never** establish commercial-use
    approval: every `approved` entry must declare `status: approved`, an
    immutable `version`/`tag`/`revision`, a non-empty `commercial_use_review`
    record (`verified_date`, approved `basis`, `source_document`, `notes`), and
    verified `notices` (referencing an existing repo notice file or inline
    `notice_text`).
  - Entries with `excluded`, `conditional`, missing, or unknown status fail
    `LIC-01` immediately when referenced (and unknown statuses always fail).
- **Acknowledgements artifact (`GEN-01`):**
  `make gen-acknowledgements` (`tools/repo gen-acknowledgements`) deterministically
  generates [platform/apple/shared/legal/ACKNOWLEDGEMENTS.md](../platform/apple/shared/legal/ACKNOWLEDGEMENTS.md)
  (marked `linguist-generated` in `.gitattributes`) from `licenses.yaml` and
  preserved notice files (`.agents/LICENSES/*.txt`). Tasks `037`, `071a`, and
  `072a` extend `licenses.yaml` and regenerate this artifact as `@unpolar/sites`,
  bundled models, Public Suffix List, and `DecisionKit` land.

## Non-Network Security Baseline (`SEC-01`)

`make check-security` (`tools/repo check-security`, wired into
`make check-fast-portable` and `make check-fast-staged`) enforces the R1
non-network static baseline:

- Zero iCloud, CloudKit, push (`aps-environment`), or network client/server
  entitlements in `.entitlements` files (`ADR-0063`), and mandatory
  `com.apple.security.app-sandbox = true` on all macOS targets.
- Zero ATS weakening keys (`NSAllowsArbitraryLoads`,
  `NSAllowsArbitraryLoadsInWebContent`, `NSAllowsLocalNetworking`,
  `NSExceptionAllowsInsecureHTTPLoads`) in `Info.plist` files.
- Zero network egress or CloudKit APIs (`URLSession`, `NWConnection`, `CloudKit`,
  `CKContainer`, `XMLHttpRequest`, `WebSocket`, `sendBeacon`) and zero private
  `App-Prefs:` / `prefs:` URL schemes in shipped product source code.
- Zero concrete Apple signing identities, team IDs, or provisioning profiles in
  tracked project configuration.
- Supports `MODE=r1-release PAYLOAD=<dir>` for release-payload auditing in task
  `063`.

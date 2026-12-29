---
type: ADR
status: Accepted
amends: "0052, 0064, 0065, 0067, 0069, 0070, 0072, 0073, 0076, 0084, 0085"
amended_by: "0094 (confirms local Linux optimization server runs local next-ticket-r4 supervisor and serialized bench-lock with zero self-hosted GitHub Actions runners; Apple physical devices remain local-only merge authority for main), 0095 (renames supervisor to next-ticket-r3 in R3 and adds DEV-REACH-01 cross-host physical reachability preflight across local and SSH/Rex-bridged devices with zero self-hosted runners)"
---
# ADR-0092: Local-only physical device testing and release signing (withdraw self-hosted GitHub Actions runners)

## Context

**[user requirement, 2026-12-27 UTC]** All `github.com/bajor/*` repositories are
public GitHub repositories ([ADR-0070](0070-github-hosting-and-github-actions-cicd.md)).
Running self-hosted GitHub Actions runners (`device-lab` in task `017b` and
`release-signing` in task `017c`) on the owner's personal MacBook Air M4
(`Mac16,12`) lets GitHub Actions execute workflow scripts directly on the
owner's primary workstation. Even when restricted to `main`, `perf/*`,
`bump/*`, nightly, or release environments, hosting a runner for public
repositories on a personal development machine introduces an unacceptable
remote-execution blast radius (workflow mistakes, supply-chain dependencies, or
GitHub account compromise).

Facts:

- **[verified, `017a` and `P09`]** Physical floor-device verification
  (`floor-mobile` = iPad Air M3 over USB or LAN, `floor-mac` = MacBook Air M4
  with Metal GPU) and local Apple signing already execute reliably **locally**
  on the owner's Mac under per-device advisory OS locks (`tools/device-lock`).
- **[verified, ADR-0079]** Local-only pre-push verification (`SMK-02` `npx e2e`
  in `.githooks/pre-push` plus mandatory verification skills under `SKL-02` /
  `POL-01`) already provides deterministic enforcement without exposing the
  owner's Mac to remote GitHub Actions execution.
- **[verified, section 24.3]** GitHub-hosted runners (`ubuntu-latest` and
  `macos-26`) remain ideal for portable CI, lint/type/unit/property/formal
  checks, simulator tests, and validating committed measurement/history/manifest
  evidence without holding signing keys or touching physical devices.

## Decision

1. **No self-hosted GitHub Actions runners on any repository [user requirement,
   2026-12-27 UTC].** GitHub Actions workflows across all `github.com/bajor/*`
   repositories run **strictly on GitHub-hosted runners** (`ubuntu-latest` and
   `macos-26`). Zero `runs-on: [self-hosted, ...]` jobs exist in any shipped
   or example workflow (`ci.example.yml`, `nightly.example.yml`,
   `release.example.yml`, `inference-ci.example.yml`,
   `model-artifact.example.yml`).
2. **Withdraw cards `017b` and `017c` [user requirement, 2026-12-27 UTC].**
   - [017b](../r1-delivery/tasks/017b-github-actions-device-lab-runners.md)
     (`device-lab` self-hosted runners) and
     [017c](../r1-delivery/tasks/017c-github-actions-release-signing-runner.md)
     (`release-signing` self-hosted runner) are marked `status: Withdrawn`.
   - Downstream dependencies rewire directly to local readiness (`017a`),
     local baseline (`P09`), and release manifest (`P16`):
     - `026a`: `depends_on: ["023", "P09"]` (replaces `017b`);
     - `078a`: `depends_on: ["069a", "017a"]` (replaces `017b`);
     - `P17`: `depends_on: ["017a", "P16", "019"]` (replaces `017c`).
3. **Mandatory local physical-device verification via verification skills,
   `.githooks/pre-push`, and portable CI evidence validation [design choice]:**
   Every physical-device gate (`PERF-01`, `PERF-02`, `PERF-08`, `PERF-09`,
   `PERF-10`, `PERF-11`, `PERF-13`, `MODEL-05` on device/Metal, `DEC-01` Metal
   `basal-selfcheck`, `HIST-01`, `BDD-01` `@device`, `TCB-01` on device) keeps
   its exact budgets, device floors ([ADR-0065](0065-single-mobile-floor-device.md)),
   and pass/fail rules, enforced through a three-layer local-first mechanism:
   - **Local execution under `tools/device-lock`:** physical runs execute only
     when invoked locally by the owner or local agent on the owner's Mac
     (`make check-device-perf`, `make perf-check`, `make check-conformance`,
     `cargo xtask perf-matrix run`, `make release-local`). Simulators never
     substitute for required physical checks (only functional checks explicitly
     allowed by [ADR-0078](0078-simulator-fallback-for-functional-device-checks.md)).
   - **Mandatory verification skills (`SKL-02` / `POL-01`) and local
     `.githooks/pre-push`:**
     - Project-local verification skills (`device-perf` in `unpolar`,
       `metrics-history` and `verify-inference-contract` in `unpolar-inference`,
       and `release-local` in `P17`/`063`) live under `.agents/skills/` and are
       protected in `tools/repo/protected-paths.yaml` (`verification_skills`).
     - Local `.githooks/pre-push` runs host-safe `make check` on every push, and
       on `perf/*`, `bump/*`, release tags, or commits touching the
       product/engine performance closure enforces fresh local physical-device
       evidence (running `make check-device-perf` / `make perf-check` or failing
       closed if the committed measurement record for the pushed tree is missing,
       stale, or violates a declared limit; docs-only pushes stay fast and never
       require tethered hardware).
   - **Portable GitHub-hosted CI verification (`ubuntu-latest` / `macos-26`):**
     GitHub Actions validates every committed measurement, history, chart, and
     release-manifest record (`HIST-01` schema/commit-tree freshness, `HIST-02`
     SVG chart parity, `PERF-03` memory ledgers, `BUDGET-03` citations,
     `PERF-09`/`PERF-11`/`PERF-13` threshold verification over committed
     evidence JSON) without ever connecting back to the owner's Mac.
4. **Local-only release signing and TestFlight / App Store delivery (`P17`,
   `063`, `065`) [design choice]:**
   - `Apple Distribution`, `Apple Development`, and App Store Connect signing
     credentials remain exclusively in the owner's local macOS Keychain and are
     never uploaded to GitHub Secrets or exposed to a self-hosted runner.
   - `P17` and `063` deliver deterministic local release commands
     (`make release-archive`, `tools/repo release-payload {seal,fetch}`,
     `make release-validate`, `make release-device-verify`,
     `make release-upload`, `make release-beta-publish`) gated by a local
     release verification skill (`release-local`), while GitHub-hosted
     workflows (`release-ios.yml` / `release-macos.yml` / `release.yml` on
     `ubuntu-latest` and `macos-26`) verify manifests, notes, metadata,
     compliance, and committed device-evidence digests without holding signing
     keys.

## Consequences

- **Zero GitHub-to-Mac remote execution:** GitHub Actions can never execute
  untrusted or compromised workflow steps on the owner's personal Mac.
- **Unblocked R1/R2 critical path:** `026a`, `078a`, `P17`, `063`, `065`, and
  `079` proceed directly from local `017a`/`P09`/`P16` readiness without
  requiring a dedicated self-hosted lab host.
- **Unchanged quality and performance rigor:** all MiB caps (`124 MiB` iOS
  `.appex`, `< 115 MiB` real-load gate, `730 MiB` macOS XPC), Metal checks,
  and regression gates remain binding through local `.githooks/pre-push`,
  protected verification skills (`SKL-02`), and GitHub-hosted verification of
  committed evidence.
- **Historical records:** earlier ADRs (`ADR-0052`, `ADR-0064`, `ADR-0065`,
  `ADR-0067`, `ADR-0069`, `ADR-0070`, `ADR-0072`, `ADR-0073`, `ADR-0076`,
  `ADR-0084`, `ADR-0085`), `Done` cards (including `017a`), and `HANDOFF.md`
  historical notes keep their historical text; wherever they reference
  self-hosted `device-lab` or `release-signing` GitHub Actions runners (`017b`
  / `017c`), local-only physical verification and local owner signing per this
  ADR apply instead.

## Verification

`verify_architecture.py all`, `next_ticket.py --check` (`R1`, `R2`, `OPT`),
`actionlint` on `docs/specs/*.example.yml`, and `verify_performance_sync.py all`
pass with zero errors; zero `runs-on: [self-hosted, ...]` entries remain in
`docs/specs/*.yml`; no active card depends on `017b` or `017c`.

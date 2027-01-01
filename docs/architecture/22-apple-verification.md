---
type: Architecture View
status: Proposed
---
# 22. Apple tooling and reproducible native verification

**[design choice]** Every iOS, iPadOS, macOS or Safari-native target uses Apple's
official tooling wherever it supplies the required capability. These are
workflow specifications; none has been executed yet. Related homes: skill
selection and distribution in [section 21](21-skills.md), the gate catalog in
[section 20](20-enforcement.md), budgets, caps and device coverage in
[section 29](29-device-performance.md), and purity, property testing and
mutation testing in [section 27](27-functional-core-verification.md).

## 22.1 Official interactive integration and deterministic CI

**[verified]** Apple documents `xcrun mcpbridge` for external agents, Xcode access
permission in Intelligence settings, and opening the project before prompting.
Its [external-agent documentation](https://developer.apple.com/documentation/xcode/giving-external-agents-access-to-xcode)
provides the Claude and Codex examples below. OpenCode documents analogous
stdio MCP configuration; that establishes syntax, not a working connection. See
[OpenCode MCP documentation](https://opencode.ai/docs/mcp-servers/).
**[assumption]** The Antigravity CLI configures an equivalent stdio MCP
server; qualify it read-only with the other harnesses in task `015` (respecting
`P03`'s stop condition against modifying personal MCP settings) and record any gap.

```sh
claude mcp add --transport stdio xcode -- xcrun mcpbridge
codex mcp add xcode -- xcrun mcpbridge
opencode mcp add xcode -- xcrun mcpbridge
```

**[design choice]** Bootstrap selects the approved harness version and
configuration schema, preserving other MCP settings. These setup examples do
not authorize personal setting changes. Before an interactive workflow:

1. Record the effective server executable, Xcode build, project and
   destination, and the negotiated MCP `tools/list` schemas.
2. Validate actions against those schemas; never translate third-party tool
   names into invented Apple tool calls.
3. Detect same-name server, skill or harness-extension overrides. A configured
   server is not evidence of a successful connection.

**[verified]** [Xcode 26.6](https://developer.apple.com/documentation/xcode-release-notes)
supports simulator launch/install, touch synthesis, screenshots, and MCP
debugger/run-state, scheme/destination and build-setting capabilities (`Xcode 26.6` / `Swift 6.3.3`, deployment target `26.0`). These
release-level statements do not establish every external client's exact tools
or parameters. A pinned Mac capability canary must demonstrate what is available.

**[design choice]** Prefer supported official MCP capabilities for interactive
work. GitHub Actions invokes native CLI commands without an interactive MCP or IDE
dependency. Do not enable the preview unattended MCP service or unsafe
permission mode as a substitute. No redundant Xcode server or general CLI
wrapper is introduced. If official tooling lacks a required action, record the
gap and require a narrow capability and risk decision before selecting a
third-party alternative.

```text
Legend: --> invokes or produces; each run records its source identity.

[feature scenario] --> [interactive: official Xcode MCP] --> [evidence]
       |
       +-------------> [unattended: native Apple CLI] ---> [evidence]
```

## 22.2 Native preflight, builds and result inspection

**[verified]** Apple's [CLI reference](https://developer.apple.com/documentation/xcode/xcode-command-line-tool-reference)
documents `xcodebuild`, `simctl`, `devicectl`, `xcresulttool`, `xctrace` and
`xcdebug`, their help/manual discovery, and the requirement for full Xcode.
[Apple testing documentation](https://developer.apple.com/documentation/xcode/testing)
distinguishes Swift Testing, XCTest and UI testing.

**[design choice]** `apple-build-verify` records source and dirty status, the
approved worker image and `DEVELOPER_DIR`, `xcode-select --print-path`,
`xcodebuild -version`, `xcodebuild -showsdks`, the simulator and runtime
inventory and `xcrun --find` results for required tools. Inspect installed
native help before version-dependent commands; tool presence alone does not
establish functionality. Missing SDKs, destinations or incompatible pins block
the applicable gate.

The following are command recipes requiring Mac qualification. Variables come
from reviewed target/scenario metadata; paths are unique to the run. Build and
test use the same workspace, scheme, configuration and explicit destination:

```sh
xcodebuild -workspace "$APPLE_WORKSPACE" -scheme "$APPLE_SCHEME" \
  -configuration "$APPLE_CONFIGURATION" -destination "$APPLE_DESTINATION" \
  -derivedDataPath "$APPLE_DERIVED_DATA" build
xcodebuild -workspace "$APPLE_WORKSPACE" -scheme "$APPLE_SCHEME" \
  -configuration "$APPLE_CONFIGURATION" -destination "$APPLE_DESTINATION" \
  -testPlan "$APPLE_TEST_PLAN" -derivedDataPath "$APPLE_DERIVED_DATA" \
  -resultBundlePath "$APPLE_RESULT_BUNDLE" test
xcrun xcresulttool help
```

Use `-project` instead of `-workspace` only for the declared project layout.
Preserve command exit statuses and raw output; parse `.xcresult` using installed
help-confirmed subcommands. Require expected test identities/counts, failures and
attachments, including mandatory property/mutation checks from section 27.
An empty/filtered test selection, ignored warnings or a saved bundle alone fails.

## 22.3 Debugging and observable smoke verification

**[design choice]** `apple-debug` records the failing scenario and exact failing
revision before repair. Confirm scheme, bundle identity and a recorded destination:

```sh
xcrun simctl list devices --json
xcrun simctl install "$APPLE_UDID" "$APPLE_APP_BUNDLE"
xcrun simctl launch "$APPLE_UDID" "$APPLE_BUNDLE_ID"
xcrun simctl io "$APPLE_UDID" screenshot "$APPLE_SCREENSHOT"
```

After checking native help:

- Capture scoped OSLog/process output, time-correlated crash reports and
  symbolicated stacks with matched symbols.
- LLDB and `xcdebug` require actual availability and debug permissions;
  inspect help before attach/run operations.
- Use Instruments for hangs, main-thread blocking and allocations; run the
  applicable sanitizer checks for memory and race defects.
- Inspect actor isolation, explicit effect owners and cancellation ordering.
  Blanket `@MainActor`, unproven `@unchecked Sendable` or weakened checks are
  not repairs.
- Reproduce the fixed scenario and affected regressions at the candidate
  revision; retain both runs.

`apple-smoke-test` uses the feature map's independently specified access path,
fixtures and expected behavior. XCUITest journeys run through `xcodebuild`; assert
visible outcomes and relevant persisted transitions, including required denial,
cancellation and relaunch paths. Interactive exploration may use advertised
official MCP UI actions. `simctl` is not a generic tap/accessibility-tree API.
Screenshots and process launch are supporting artifacts, not behavioral assertions.

**[owner decision, 2026-12-20; ADR-0079]** Alongside native `XCUITest`
(`SMK-01`), both apps carry local-only `pre-push` behavioral E2E suites built
with `npx e2e` (gate `SMK-02`, [section 20.3](20-enforcement.md#203-gate-catalog);
scope, targets, host prerequisites, and R1 cards `041b`/`041c`/`074a`/`074b` in
[ADR-0079](adr/0079-local-pre-push-app-e2e-tests-with-npx-e2e.md)).

**[design choice]** Safari smoke scenarios follow the platform constraints in
[section 6](06-plugin-architecture.md#official-platform-constraints): separate
sandboxes, native messages only through the background script, no push from
the containing iOS app, and a nonpersistent background. They verify
enablement and host permissions, turning each site on and off from the popup
and the app (SITE-01), message validation, background unload and restart,
stale replies and the containing app not running. Persist required state; do
not assume a continuously running companion inference process.
Native-extension model-load, memory and execution-lifetime feasibility is a
Phase 0 measurement
([section 30.9](30-inference-placement.md#309-measurements-and-decisions-still-needed)),
not a promise.

**[design choice]** Before the first Safari canary,
[task 020a](r1-delivery/tasks/020a-safari-fixture-route.md) qualifies a signed,
isolated test configuration and controlled fixture host. Its catalog/manifest are
fixture inputs, not the live site catalog. The route uses no personal account or
user text, adds no production consent bypass, and is checked for exclusion from
Release under SITE-01/REL-01. Synthetic DOM journeys use this test route. Sealed release journeys instead
use either owner-supplied dedicated test accounts on the real permitted
**X and Instagram** sites ([ADR-0062](adr/0062-r1-bundles-x-and-instagram.md))
or a signed test-harness build sharing the exact compiled binary and model
payload for repeatable scroll benchmarks plus a live-site smoke check on the
sealed Release archive ([ADR-0064](adr/0064-architecture-review-hardening.md)).
The owner supplies or explicitly authorizes that access; the agent does not
create accounts or publish content implicitly. Active R1 tasks **075 and
079** (replacing deferred tasks 049/059) qualify these journeys for both X
and Instagram. If suitable access is unavailable, their release evidence is
blocked.

## 22.4 Compatibility matrix and performance decisions

**[design choice]** `apple-build-verify` (also covering device/simulator inventory matrix checks) compares explicit repository metadata
with actual targets, entitlements and packages:

- Record simulator devices and runtimes and the help-confirmed `devicectl`
  physical-device inventory. Never substitute the latest OS or a simulator for
  a required physical row in the scheduled and release tiers. During local
  ticket delivery, physical `floor-mobile` tries `iPhone Air` (`iPhone18,4`)
  first and falls back to `iPad Air M3` (`iPad15,3`) on a single device
  ([ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md));
  functional checks fall back to the Mac's iOS Simulator only when neither
  physical device is available, while the checks listed in point 2 of
  [ADR-0078](adr/0078-simulator-fallback-for-functional-device-checks.md) do not.
- PRs run approved fast simulator and Mac scenarios. Under [ADR-0065](adr/0065-single-mobile-floor-device.md) and [ADR-0099](adr/0099-mobile-floor-preference-iphone-air-then-ipad-air-m3.md), scheduled and release tiers split explicitly between required physical rows and simulator rows:
  - **Required physical (`@device`) rows:** current supported OS on one `floor-mobile` device (`iPhone Air` first, `iPad Air M3` fallback, portrait and landscape) and `floor-mac` (`MacBook Air M4`), plus macOS/Safari combinations and hardware accessibility checks. A missing required physical row blocks that tier.
  - **Simulator rows:** minimum supported deployment target OS (`26.0`, where physical downgrade is unavailable) and iPhone compact-screen layout/orientation verification (consistent with `P12`).
- Pairing, Developer Mode, signing and supported host/runtime combinations are
  prerequisites. macOS UI tests need an appropriate GUI session. Serialize
  exclusive devices and isolate fixtures and simulators.

**[design choice]** `apple-performance` is the diagnostic workflow: CPU,
allocations, launch, hitches and main-thread blocking, model load and inference,
captured with Instruments and `xctrace` after reading the installed help:

```sh
xcrun xctrace record --template "$APPLE_TRACE_TEMPLATE" \
  --device "$APPLE_TRACE_DEVICE" --attach "$APPLE_PID" \
  --time-limit "$APPLE_TRACE_DURATION" --output "$APPLE_TRACE_PATH"
```

Budgets, benchmarks, the device matrix, energy measurement and pass/fail rules
are owned by [section 29](29-device-performance.md). Simulators cannot establish
battery, thermal, inference throughput or physical UI performance.
**[verified]** [Apple's simulator guidance](https://developer.apple.com/documentation/metal/developing-metal-apps-that-run-in-simulator)
explains that simulator GPU behavior differs from hardware.

## 22.5 Release, evidence and acceptance

**[design choice]** `apple-build-verify` and `apple-smoke-test` (using official Apple CLI checks) verify the exact Release candidate:

1. **Signing.** Archive and export, bundle IDs, nested signatures, provisioning
   and entitlements against the approved Apple distribution routes (with App
   Sandbox enforced on macOS): **TestFlight** (`internal` in `P17` and
   `external` beta behind the `approve` block in `065` for R1,
   [ADR-0069](adr/0069-r1-testflight-beta-and-website-invitations.md)), and
   App Store (iOS/iPadOS and Mac App Store) for post-R1 public store
   publication. Official `codesign` and App Store Connect validation follow
   installed help. A valid signature alone does not prove correct App Groups or
   Safari permissions.
2. **Device restriction (DEV-01).** The archived `Info.plist` files carry
   exactly the `UIRequiredDeviceCapabilities` keys and deployment targets in
   `distribution`, and the macOS executables are arm64-only
   ([ADR-0026](adr/0026-app-store-device-restriction.md)). The archive is
   checked rather than the source because Xcode has been reported to inject
   the key itself
   ([Apple Developer Forums](https://developer.apple.com/forums/thread/773044)).
3. **Legal (LEGAL-01).** The archive holds the current legal documents, the
   generated Acknowledgements and the privacy manifests
   ([section 31.6](31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)).
4. **Release scope.** REL-01 proves no release has an in-app training,
   CloudKit, iCloud entitlement, subscription billing, or legacy
   `feedback-collection`/`device-sync`/`training-export` dependency, that
   `local-collection` ships only in R7+, and that optional one-time
   `paid-training` ships only in R8
   ([ADR-0081](adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md),
   [ADR-0087](adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md),
   [ADR-0088](adr/0088-r6-optional-paid-one-time-automated-personalized-training.md)).
   R1 also validates its bundled models with MODEL-02 and the applicable model
   gates ([ADR-0034](adr/0034-inference-ships-in-r1.md)).
5. **One payload.** Device measurements, model checks and the upload all use
   one sealed release payload
   ([section 24.1](24-github-actions-automation.md#241-workflows)), so the evidence
   describes the binary that ships.

Release journeys and physical matrix and performance evidence are required;
publishing or signing-configuration changes require their own authorization.

Every run records source/build/policy/skill/scenario identities, device/OS/Xcode,
model/fixture digests, command arguments, test assertions/results, CI run ID and
artifact hashes. Retain `.xcresult`, logs/crashes, screenshots, raw samples,
`.trace` exports and symbols as applicable; redact private inputs/signing data.
Clean only run-owned resources after collection; quarantine failed cleanup.
[GitHub Actions](24-github-actions-automation.md) keeps these as workflow artifacts of the
exact commit. Transcripts and configuration cannot prove tool usage or
correctness; native CI remains required.

**Acceptance:** Mac capability canaries, successful expected native tests,
observable smoke journeys, applicable physical measurements and
deliberate-failure demonstrations: wrong destination, empty tests, crash,
stale screenshot, empty trace export and a seeded performance defect must
produce nonpassing results. None of these has run yet; they are acceptance
work for tasks `017a`, `022`, and `P17` in [the R1 backlog](r1-delivery/README.md).

## 22.6 Mac-only boundary and Rex Linux offload (`ADR-0100`)

**[owner decision, 2026-12-31, [ADR-0100](adr/0100-mac-free-rust-and-rex-linux-offload.md)]**
Reserve `floor-mac` strictly for the Apple-native workflows above (`xcodebuild`,
Apple Swift/iOS/iPadOS/macOS SDK builds and tests, Safari extensions, Metal,
iOS Simulator, physical `floor-mobile` devices, and Apple signing/release).
Keep zero local Rust toolchain (`rustc`, `cargo`, `rustup`, `rust-analyzer`,
`rust-analyzer-mcp`) on `floor-mac`, and offload all Rust workloads and all
Linux-testable checks (Python, Node/TypeScript/pnpm/Vitest/ESLint, static site
builds, architecture/contract validation, and portable repo checks) to
`linux-opt-host` over Rex (`$UNPOLAR_LINUX_HOST`) via
[linux-offload](../.agents/skills/linux-offload/SKILL.md) and each repository's
`tools/rex-offload` / `Makefile` auto-offload targets. Before running
Apple-native builds or tests on `floor-mac`, run `tools/rex-offload
--mac-preflight` (verifying zero local Rust and auto-pruning stale `> 12h`
artifacts/caches whenever free disk space drops below `15 GiB`, failing closed
under `5 GiB`).

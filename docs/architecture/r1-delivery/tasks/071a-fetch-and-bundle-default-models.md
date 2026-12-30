---
id: "071a"
trail: I
repository: github.com/bajor/unpolar
depends_on: ["078", "022"]
status: Done
completed_at: 2026-12-30
completed_commit: "1237f4220a9379f02f91768039ea7a60633534fd"
completed_ref: "https://entire.com/gh/bajor/-/trails/319/changes/unpolar/57"
---
# 071a. Fetch, verify and bundle platform default models (MODEL-02)

**[design choice]** Model weights never enter git (HYG-01) and are never
duplicated between the app, the extension and the App Group container
(ADR-0064 decision 11). One build-time fetch command and one embedded read-only
resource framework supply the exact platform default to both processes.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 11)
- [Shared design and preparation](../../30-inference-placement.md#302-shared-design)
- [MODEL-01, MODEL-02 and HYG-01](../../20-enforcement.md#203-gate-catalog)
- [Artifact fetch in CI](../../24-github-actions-automation.md#246-settings)

## Deliver

1. Record both digest-pinned `https://` sources and SHA-256 digests in
   `perf/bundled-models.lock.json` (protected path under POL-01): stock
   `basal-omni-pico-Q8_0.gguf` + canonical `calibration_path: CALIBRATION.gguf.json`
   from `Remek/basal-omni-pico-GGUF` (`f13a8cd5`) paired with `basal.json`,
   `tokenizer.json`, `chat_template.jinja` from
   `Remek/basal-omni-pico` (`f5984597`), plus the finalized R1 `pico` (`macos-decision`)
   and `pico-t` (`ios-decision`) single-platform `#/$defs/release` bundle manifests
   (`ios-decision.release.json`, `ios-decision.provenance.json`,
   `macos-decision.release.json`, `macos-decision.provenance.json`, and
   `pico-t-derivation-record.json` under immutable tag
   `bundled-manifests-r1-c<ver>-r1` + `picot-<base-rev>-<recipe-short-sha>-r1`,
   `release_kind: "bundled-default"`, `audience: "public"`, `trained_filters: []`,
   per-platform `blobs[]` including GGUF and `provenance_path`, optional `key_id`
   / no R2 `release.sig`), trimmed tokenizer (plus any compact prebuilt binary
   vocab table for `068`'s `PromptFitPort`), and derivation record published
   after `078` on GitHub Releases in `github.com/bajor/unpolar-inference`
   (zero Hugging Face upload in R1 per
   [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)).
2. Implement `tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json`
   (with local developer and GitHub Actions cache reuse; distinct from R2's
   `--release-url` Ed25519 mode in section 32.4) that downloads each pinned
   platform default from its `perf/bundled-models.lock.json` HTTPS source,
   verifies its SHA-256 digest and license register entry (`LIC-01`, noting
   stock `DecisionKit` + bundled platform default choice fulfills
   `@REQ-MODEL-CHOICE` in R1). (`decisions check` wiring moves to task `072a`
   once `DecisionKit` is pinned.)
3. Package the platform's single read-only model inside an embedded
   `UnpolarBundledModel.framework` (`MACH_O_TYPE = mh_dylib`,
   `APPLICATION_EXTENSION_API_ONLY = YES`, native versioned
   macOS bundle `Versions/A/Resources` + symlinks) with a compiled Mach-O `BundledModelMarker`
   binary stub (never a resource-only pseudobundle): configure `Embed & Sign` on
   the containing `.app` **only** (`Frameworks/` on iOS/iPadOS,
   `Contents/Frameworks/` on macOS), and configure `Do Not Embed` on
   `SafariExtension.appex` and on the macOS XPC service
   (`Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc`) with `@rpath`
   (`LD_RUNPATH_SEARCH_PATHS` including `@executable_path/../../Frameworks` on
   iOS/iPadOS and `@executable_path/../../../../Frameworks` on macOS for both
   `.appex` and `.xpc`, preventing Apple submission rejection `ITMS-90206` and
   duplicate weight copies), using cross-volume-safe APFS clonefile
   (`cp -c "$SRC" "$DST" 2>/dev/null || cp "$SRC" "$DST"`, avoiding `EXDEV` on
   external `DerivedData`) with explicit input/output file lists in the bundle
   copy phase (and skipping the 812 MB GGUF weights during `swift test`),
   populated strictly per target at build time:
   - iOS/iPadOS archive carries **only** `pico-t` (`<= 572 MiB` cap, [ADR-0072](../../adr/0072-r1-mib-accounting-picot-quant-gate-ios-load-and-macos-xpc.md));
   - macOS archive carries **only** `basal-omni-pico-Q8_0` (`<= 858 MiB` cap).
   Both the containing app (`ModelPreparation`, "Try it"), the sandboxed iOS/iPadOS
   `SafariExtension.appex`, and the sandboxed macOS persistent XPC service (`app.unpolar.macos.inference-xpc`, `072m`) resolve the single read-only GGUF path via
   `Bundle(for: BundledModelMarker.self)` and `mmap` it without copying weights
   to the App Group container. Run `tools/repo gen-acknowledgements` (from
   task `011`) to include the bundled default model and tokenizer notices in
   the generated packaged Acknowledgements.
4. Implement `make model-size-built` (`MODEL-02`) and add it to the GitHub Actions
   PR steps (while `063` wires/enforces `make model-size-built` in `P17`'s
   `release` pipelines once they exist): inspect the built `.app`, `.appex`,
   and macOS `.xpc` (`Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc`)
   archives, fail if any target embeds the wrong platform's model, duplicates
   weights, nests a framework inside `.appex/Frameworks` or
   `.xpc/Contents/Frameworks` (`ITMS-90206` guard), or exceeds the profile cap
   (`572 MiB` iOS, `858 MiB` macOS).

## Verification and evidence

Native Swift Testing / shell checks (`@task-071a`, `@REQ-MODEL-ATOMIC`,
`@REQ-COMMERCIAL-USE`, `@REQ-DEVICE-FLOOR`, `@REQ-MODEL-CHOICE`, `MODEL-01`,
`MODEL-02`, `HYG-01`):
- **B1.** `tools/repo fetch-artifact` passes on pinned digests and fails on a
  tampered SHA-256 or unapproved model (`LIC-01`).
- **B2.** `make model-size-built` passes on real iOS and macOS builds and fails
  when a seeded second copy, `.appex/Frameworks` nesting (`ITMS-90206`), wrong-platform
  model, or `> 572 MiB` (iOS) / `> 858 MiB` (macOS) file is placed in the bundle.
- **B3.** On physical `floor-mobile` and `floor-mac`, both the containing app
  and the sandboxed `SafariWebExtensionHandler` open and `mmap` the exact same
  read-only GGUF from `UnpolarBundledModel.framework` with zero bytes copied
  into the raw App Group container from task `018`'s entitlement (`@device`).
- **A1.** Packaged Acknowledgements from `tools/repo gen-acknowledgements`
  contain the bundled default model and tokenizer notices.

## Seeded deviations

- Tamper 1 byte of the fetched GGUF or remove its `licenses.yaml` row: **B1** fails.
- Nest `UnpolarBundledModel.framework` inside `.appex/Frameworks` or duplicate GGUF bytes: **B2** fails.

## Stop conditions

Never commit GGUF weights to git (HYG-01). Never bundle both `pico` and
`pico-t` in one platform archive, and never copy bundled weights into the App
Group container.

## Acceptance

Every local and GitHub Actions run fetches digest-verified defaults reproducibly,
packages one read-only copy accessible to both `.app` and `.appex` under the
App Sandbox, and enforces MODEL-02 on built archives.

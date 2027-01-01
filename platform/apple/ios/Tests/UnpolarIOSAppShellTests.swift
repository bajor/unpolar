import Foundation
import Testing

@testable import UnpolarIOS

/// Behavioral and static checks for task `041a` on iOS/iPadOS (`B1`–`B4`, `A1`, and seeded deviations).
/// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY @REQ-SENSITIVE-BY-DEFAULT
/// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
@Suite("iOS App Shell, Safari Setup, Model Prep, and Local Reset @task-041a")
struct UnpolarIOSAppShellTests {
    /// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
    @MainActor
    @Test("B1: Fresh install accept hands off to shell with ModelPreparation progress, error, and retry")
    func freshAcceptHandoffAndModelPreparationStates() async throws {
        let agreementDir = try Self.makeTempDir("b1-agreement")
        let catalog = try Self.makeTwoSiteCatalog()
        do {
            defer { try? FileManager.default.removeItem(at: agreementDir) }
            let agreement = UnpolarAppComposition.makeAgreementController(
                catalog: catalog, selectedLanguage: .english, appGroupOverride: agreementDir
            )
            #expect(agreement.stage == .agreement)
            agreement.hasTickedAcceptance = true
            agreement.acceptAgreement()
            #expect(agreement.stage == .onboardingSites)
            agreement.finishOnboarding()
            #expect(agreement.stage == .complete)
        }

        try Self.assertStaleStampKeepsRecoveryBanner()

        let dir = try Self.makeTempDir("b1-prep")
        defer { try? FileManager.default.removeItem(at: dir) }

        let attemptBox = AttemptCounter()
        let prep = UnpolarAppComposition.makeModelPreparationController(
            readinessProvider: { .needsPreparation },
            runner: { report in
                let callNumber = await attemptBox.next()
                report(0.4, .verifyingBundle)
                if callNumber == 1 {
                    return .failure(.verificationFailed)
                }
                report(0.8, .savingStamp)
                return .success(Void())
            },
            appGroupOverride: dir
        )
        #expect(prep.state == .needsPreparation && prep.needsRecoveryBanner)
        prep.startPreparation()
        try await Self.waitUntil { prep.state == .failed(.verificationFailed) }
        #expect(prep.needsRecoveryBanner)

        prep.startPreparation()
        try await Self.waitUntil { prep.state == .ready }
        #expect(!prep.needsRecoveryBanner)
    }

    /// @task-041a @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
    @MainActor
    @Test("B2: Local reset stays reachable after withdrawal or outdated agreement while extension refuses")
    func localResetReachableWithoutAcceptanceWhileExtensionRefused() throws {
        let dir = try Self.makeTempDir("b2")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let (agreement, settings) = try Self.acceptAndSeedLocalState(
            catalog: catalog, stores: stores, dir: dir
        )

        #expect(agreement.withdrawAgreement())
        #expect(!agreement.isAuthorized && agreement.stage == .agreement)
        settings.refresh(syncDraftInputs: false)

        guard
            case .succeeded(let summary) = settings.confirmDeleteAllLocalData(
                floorTimestampMs: 1_700_000_001_000
            )
        else {
            Issue.record("B2 failed: local reset after withdrawal did not succeed")
            return
        }
        #expect(summary.filterRevision == 2 && summary.preferencesRevision == 2)
        #expect(!agreement.isAuthorized && agreement.stage == .agreement)
        Self.assertExtensionRefuses(
            catalog: catalog, dir: dir, expectedConsentStatus: "missing", consentRevision: 2
        )
        try Self.assertResetWorksUnderOutdatedAgreement(catalog: catalog)
    }

    /// @task-041a @REQ-SENSITIVE-BY-DEFAULT
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
    @MainActor
    @Test("B3: Confirmed local reset restores clean defaults across restart without touching consent")
    func confirmedLocalResetRestoresCleanDefaultsAcrossRestart() throws {
        let dir = try Self.makeTempDir("b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let (_, settings) = try Self.acceptAndSeedLocalState(catalog: catalog, stores: stores, dir: dir)

        guard
            case .succeeded(let summary) = settings.confirmDeleteAllLocalData(
                floorTimestampMs: 1_700_000_002_000
            )
        else {
            Issue.record("B3 failed: expected .succeeded")
            return
        }
        #expect(summary.filterRevision > 1 && summary.preferencesRevision > 1)
        #expect(summary.decisionSettingsRevision > 1 && summary.statsResetGeneration > 0)
        #expect(summary.importedSiteRevision > 0 && summary.deviceSiteStateRevision > 0)

        try Self.assertCleanDefaultsAfterRestart(catalog: catalog, dir: dir, summary: summary)
    }

    /// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
    @Test("B4: Legal & About elements and EN/PL Localizable.xcstrings parity hold")
    func legalAndAboutElementsAndLocalizationParity() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        #expect(!verified.agreementVersion.isEmpty)
        #expect(verified.document(language: .english, kind: .aiNotice) != nil)
        #expect(verified.document(language: .polish, kind: .aiNotice) != nil)
        #expect((R1LegalBundle.loadAcknowledgementsText() ?? "").contains("unpolar"))

        let catalogURL = Self.repoRootURL()
            .appendingPathComponent("platform/apple/shared/Resources/Localizable.xcstrings")
        let root = try #require(
            try JSONSerialization.jsonObject(with: try Data(contentsOf: catalogURL)) as? [String: Any]
        )
        let strings = try #require(root["strings"] as? [String: [String: Any]])
        let shellPrefixes = ["shell.", "safari_setup.", "model_prep.", "local_reset.", "legal_about."]
        let allShellKeys = Array(
            Set(Self.required041aKeys).union(
                strings.keys.filter { key in shellPrefixes.contains { key.hasPrefix($0) } }
            )
        ).sorted()
        let missing = Self.findLocalizationParityViolations(
            requiredKeys: allShellKeys, strings: strings
        )
        #expect(missing.isEmpty, "B4 EN/PL parity violations: \(missing)")

        let plBundlePath = try #require(Bundle.main.path(forResource: "pl", ofType: "lproj"))
        let plBundle = try #require(Bundle(path: plBundlePath))
        #expect(plBundle.localizedString(forKey: "shell.tab.filters", value: nil, table: nil) == "Filtry")
        #expect(
            plBundle.localizedString(forKey: "shell.filters.section_title", value: nil, table: nil)
                == "Twoje filtry"
        )

        var mutated = strings
        mutated["shell.filters.section_title"] = [
            "localizations": ["en": ["stringUnit": ["state": "translated", "value": "Your filters"]]]
        ]
        let seededMissing = Self.findLocalizationParityViolations(
            requiredKeys: allShellKeys, strings: mutated
        )
        #expect(!seededMissing.isEmpty)
    }

    /// @task-041a @REQ-AGENCY
    /// @entry-platform-apple-20270101-02 @entry-platform-apple-ios-20270101-02
    @Test("A1: Zero private URL schemes exist under platform/apple/ source")
    func zeroPrivateURLSchemesInAppleSource() throws {
        let appleDir = Self.repoRootURL().appendingPathComponent("platform/apple", isDirectory: true)
        let violations = try Self.scanForPrivateURLSchemes(in: appleDir)
        #expect(violations.isEmpty, "A1 private URL scheme violations: \(violations)")

        let seededAppPrefs = ["App", "-Prefs:root=SAFARI"].joined()
        let seededPrefsRoot = ["pre", "fs:root=SAFARI"].joined()
        let seededPrefsBare = ["pre", "fs:"].joined()
        #expect(!Self.matchPrivateURLSchemes(in: "URL(string: \"\(seededAppPrefs)\")").isEmpty)
        #expect(!Self.matchPrivateURLSchemes(in: "URL(string: \"\(seededPrefsRoot)\")").isEmpty)
        #expect(!Self.matchPrivateURLSchemes(in: "URL(string: \"\(seededPrefsBare)\")").isEmpty)
        #expect(Self.matchPrivateURLSchemes(in: "let prefs: UserPreferencesRecord").isEmpty)
    }
}

extension UnpolarIOSAppShellTests {
    private static let required041aKeys = [
        "shell.tab.filters", "shell.tab.settings", "shell.tab.legal_about",
        "shell.filters.section_title", "shell.filters.empty_state", "shell.filters.empty_detail",
        "shell.filters.manage_sites_button",
        "safari_setup.section_title", "safari_setup.imported_popup_note", "safari_setup.ios.heading",
        "safari_setup.ios.step1", "safari_setup.ios.step2", "safari_setup.ios.step3_none",
        "safari_setup.ios.step3_sites_format", "safari_setup.macos.status.checking",
        "safari_setup.macos.status.enabled", "safari_setup.macos.status.disabled",
        "safari_setup.macos.status.unavailable", "safari_setup.macos.steps_none",
        "safari_setup.macos.steps_sites_format", "safari_setup.macos.refresh_button",
        "model_prep.section_title", "model_prep.needs_preparation.banner",
        "model_prep.needs_preparation.detail", "model_prep.prepare_button",
        "model_prep.retry_button", "model_prep.ready.status",
        "model_prep.step.verifying", "model_prep.step.self_check", "model_prep.step.saving_stamp",
        "model_prep.error.pending_wiring", "model_prep.error.storage",
        "model_prep.error.verification_failed",
        "local_reset.section_title", "local_reset.button", "local_reset.confirm_title",
        "local_reset.confirm_message", "local_reset.confirm_action", "local_reset.footer",
        "local_reset.status.succeeded", "local_reset.status.no_space_fallback",
        "local_reset.status.failed_locked", "local_reset.status.failed_storage",
        "legal_about.section.agreement", "legal_about.section.model_provenance",
        "legal_about.consent.state_accepted", "legal_about.consent.state_withdrawn",
        "legal_about.consent.state_absent", "legal_about.model_provenance.pending",
        "legal_about.model_provenance.bundled_format", "legal_about.model_provenance.note",
    ]

    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    @MainActor
    private static func assertStaleStampKeepsRecoveryBanner() throws {
        let staleDir = try makeTempDir("b1-stale-stamp")
        defer { try? FileManager.default.removeItem(at: staleDir) }
        let staleStores = UnpolarAppComposition.makeR1Stores(appGroupOverride: staleDir)
        let staleStamp = try UnpolarAppComposition.PreparationStamp(
            stampRevision: 1,
            artifactDigest: try UnpolarAppComposition.Digest(String(repeating: "a", count: 64)),
            artifactValidationVersion: "1.0.0",
            runtimeBinaryDigest: try UnpolarAppComposition.Digest(String(repeating: "b", count: 64)),
            tokenizerDigest: try UnpolarAppComposition.Digest(String(repeating: "c", count: 64)),
            nUbatch: 64
        )
        _ = try staleStores.preparationStamp.write(
            staleStamp, expectedRevision: 0, role: .containingApp
        ).get()
        let stalePrep = UnpolarAppComposition.makeModelPreparationController(
            readinessProvider: { .needsPreparation },
            appGroupOverride: staleDir
        )
        #expect(stalePrep.state == .needsPreparation && stalePrep.needsRecoveryBanner)
    }

    @MainActor
    private static func acceptAndSeedLocalState(
        catalog: UnpolarAppComposition.Catalog,
        stores: UnpolarR1Stores,
        dir: URL
    ) throws -> (AppAgreementController, AppSiteSettingsController) {
        let agreement = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        agreement.hasTickedAcceptance = true
        agreement.acceptAgreement()
        agreement.finishOnboarding()

        let settings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        try seedSensitiveLocalState(settings: settings, stores: stores)
        return (agreement, settings)
    }

    private static func assertExtensionRefuses(
        catalog: UnpolarAppComposition.Catalog,
        dir: URL,
        expectedConsentStatus: String,
        consentRevision: Int64
    ) {
        let bridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            appGroupOverride: dir
        )
        let statusResp = bridge.handleSafariMessageObject(statusReq("req-041a-b2"), sender: sender)
        #expect(statusResp["consentStatus"] as? String == expectedConsentStatus)
        let batchResp = bridge.handleSafariMessageObject(
            itemBatchReq("req-041a-b2-batch", consentRevision: consentRevision), sender: sender
        )
        #expect(batchResp["stateTransition"] as? String == "stopAndReveal")
    }

    @MainActor
    private static func assertResetWorksUnderOutdatedAgreement(
        catalog: UnpolarAppComposition.Catalog
    ) throws {
        let outdatedDir = try makeTempDir("b2-outdated")
        defer { try? FileManager.default.removeItem(at: outdatedDir) }

        let oldDocs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-01-01",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "en-privacy-policy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "c", count: 64))
                )
            ]
        )
        let oldStores = UnpolarAppComposition.makeR1Stores(appGroupOverride: outdatedDir)
        _ = try oldStores.consentAuthority(currentDocuments: oldDocs)
            .accept(recordedAtUtc: "2026-01-01T00:00:00Z", appVersion: "0.1.0").get()
        let oldSettings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: oldDocs, catalog: catalog, appGroupOverride: outdatedDir
        )
        try seedSensitiveLocalState(settings: oldSettings, stores: oldStores)

        let outdatedAgreement = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: outdatedDir
        )
        #expect(outdatedAgreement.isOutdated && !outdatedAgreement.isAuthorized)
        #expect(outdatedAgreement.stage == .agreement)

        let currentSettings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            appGroupOverride: outdatedDir
        )
        guard
            case .succeeded(let outdatedSummary) = currentSettings.confirmDeleteAllLocalData(
                floorTimestampMs: 1_700_000_003_000
            )
        else {
            Issue.record("B2 failed: local reset under genuinely outdated agreement must succeed")
            return
        }
        #expect(outdatedSummary.filterRevision == 2 && outdatedSummary.preferencesRevision == 2)
        outdatedAgreement.refresh()
        #expect(outdatedAgreement.isOutdated && !outdatedAgreement.isAuthorized)
        assertExtensionRefuses(
            catalog: catalog, dir: outdatedDir, expectedConsentStatus: "outdated", consentRevision: 1
        )
    }

    @MainActor
    private static func assertCleanDefaultsAfterRestart(
        catalog: UnpolarAppComposition.Catalog,
        dir: URL,
        summary: UnpolarAppComposition.LocalResetSummary
    ) throws {
        let restartedAgreement = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        #expect(restartedAgreement.isAuthorized, "B3: local reset must preserve accepted consent")

        let restartedSettings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(restartedSettings.snapshot.globalFilteringEnabled)
        #expect(restartedSettings.snapshot.isWaitSettingsDefault)
        #expect(restartedSettings.snapshot.importedSitesCount == 0)
        #expect(
            restartedSettings.snapshot.effectiveRevision.preferencesRevision == summary.preferencesRevision
        )
        #expect(restartedSettings.snapshot.effectiveRevision.filterRevision == summary.filterRevision)

        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        let resp = bridge.handleSafariMessageObject(statusReq("req-041a-b3"), sender: sender)
        #expect(resp["consentStatus"] as? String == "current")
        let effectiveRev = try #require(resp["effectiveRevision"] as? [String: Any])
        #expect(effectiveRev["preferencesRevision"] as? Int == Int(summary.preferencesRevision))
        #expect(effectiveRev["filterRevision"] as? Int == Int(summary.filterRevision))
    }

    private static func repoRootURL() -> URL {
        URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
    }

    private static func findLocalizationParityViolations(
        requiredKeys: [String],
        strings: [String: [String: Any]]
    ) -> [String] {
        var issues: [String] = []
        for key in requiredKeys {
            guard let entry = strings[key],
                let locs = entry["localizations"] as? [String: [String: Any]]
            else {
                issues.append("missing key '\(key)'")
                continue
            }
            for lang in ["en", "pl"] {
                let value = ((locs[lang]?["stringUnit"] as? [String: Any])?["value"] as? String ?? "")
                    .trimmingCharacters(in: .whitespacesAndNewlines)
                if value.isEmpty {
                    issues.append("missing '\(lang)' translation for '\(key)'")
                }
            }
        }
        return issues
    }

    private static func scanForPrivateURLSchemes(in directory: URL) throws -> [String] {
        var findings: [String] = []
        let allowedExts: Set<String> = ["swift", "m", "mm", "h", "plist", "xcstrings"]
        guard let enumerator = FileManager.default.enumerator(at: directory, includingPropertiesForKeys: nil)
        else { return ["failed to enumerate platform/apple"] }
        for case let fileURL as URL in enumerator {
            let path = fileURL.path
            if path.contains("/Tests/") || path.contains("/UITests/") || path.contains("/.agents/") {
                continue
            }
            guard allowedExts.contains(fileURL.pathExtension.lowercased()),
                let text = try? String(contentsOf: fileURL, encoding: .utf8)
            else { continue }
            for hit in matchPrivateURLSchemes(in: text) {
                findings.append("\(fileURL.lastPathComponent): \(hit)")
            }
        }
        return findings
    }

    private static func matchPrivateURLSchemes(in text: String) -> [String] {
        let appPrefsScheme = ["app", "-prefs:"].joined()
        let prefsPrefix = ["pre", "fs:"].joined()
        let patterns = [
            appPrefsScheme,
            #"["']"# + prefsPrefix,
            #"(?<![a-z0-9_])"# + prefsPrefix + #"(?://|root=|[a-z0-9_./-])"#,
        ]
        var hits: [String] = []
        let range = NSRange(text.startIndex..<text.endIndex, in: text)
        for pattern in patterns {
            let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive])
            if regex?.firstMatch(in: text, options: [], range: range) != nil {
                hits.append(pattern)
            }
        }
        return hits
    }

    @MainActor
    private static func waitUntil(
        timeoutNs: UInt64 = 2_000_000_000,
        condition: @MainActor () -> Bool
    ) async throws {
        let stepNs: UInt64 = 20_000_000
        var elapsed: UInt64 = 0
        while elapsed < timeoutNs {
            if condition() { return }
            try await Task.sleep(nanoseconds: stepNs)
            elapsed += stepNs
        }
        Issue.record("Timed out waiting for async preparation transition")
    }

    @MainActor
    private static func seedSensitiveLocalState(
        settings: AppSiteSettingsController,
        stores: UnpolarR1Stores
    ) throws {
        let savedFilter = try UnpolarAppComposition.FilterRecord(
            filterRevision: 1,
            filters: [
                try UnpolarAppComposition.DomainFilter(
                    filterId: try UnpolarAppComposition.FilterIdentifier("flt-alpha"),
                    domain: try UnpolarAppComposition.Domain("alpha.example"),
                    active: true,
                    questionIds: [try UnpolarAppComposition.QuestionIdentifier("q-1")]
                )
            ]
        )
        _ = try stores.filterSettings.filterRevision.write(
            savedFilter, expectedRevision: 0, role: .containingApp
        ).get()
        settings.setSiteFiltering(siteId: try UnpolarAppComposition.SiteIdentifier("alpha"), enabled: false)
        settings.applyDecisionSettings(timeoutSeconds: 9, windowItems: 5, cacheEntries: 1200)
        settings.pastedDocumentInput =
            #"{"format":1,"name":"Custom News","matches":["https://news.example/*"],"#
            + #""items":[{"container":"article","text":["p"]}]}"#
        settings.validatePastedDocument()
        settings.confirmPendingImport()
        _ = try stores.filterSettings.inferenceStats.write(
            .empty(resetGeneration: 0, cacheCapacityEntries: 1200),
            role: .extensionHandler
        ).get()
    }

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041a-ios-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func makeTwoSiteCatalog() throws -> UnpolarAppComposition.Catalog {
        try UnpolarAppComposition.Catalog(sites: [
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("alpha"),
                name: "Alpha",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://alpha.example/*",
                        registrableDomain: try UnpolarAppComposition.Domain("alpha.example"),
                        canonicalDomain: try UnpolarAppComposition.Domain("alpha.example")
                    )
                ],
                reads: ["post text"]
            ),
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("beta"),
                name: "Beta",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://beta.example/*",
                        registrableDomain: try UnpolarAppComposition.Domain("beta.example"),
                        canonicalDomain: try UnpolarAppComposition.Domain("beta.example")
                    )
                ],
                reads: ["post captions"]
            ),
        ])
    }

    private static func statusReq(_ id: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0", "requiredCapabilities": [],
            "requestId": id, "type": "GetSiteStatus",
            "safariAccess": [
                ["siteId": "alpha", "access": "granted"], ["siteId": "beta", "access": "granted"],
            ],
            "pluginHealth": [
                ["siteId": "alpha", "health": ["kind": "ok"]],
                ["siteId": "beta", "health": ["kind": "ok"]],
            ],
        ]
    }

    private static func itemBatchReq(_ id: String, consentRevision: Int64) -> [String: Any] {
        [
            "schemaVersion": "1.0.0", "requiredCapabilities": [],
            "requestId": id, "type": "ItemBatch",
            "token": ["instanceId": "bg-041a", "counter": 1],
            "siteId": "alpha", "domain": "alpha.example",
            "expectedEffectiveRevision": [
                "preferencesRevision": 2, "consentRevision": consentRevision,
                "filterRevision": 2, "decisionSettingsRevision": 2,
                "modelGeneration": 0, "importedSiteRevision": 2,
            ],
            "window": [
                "token": ["instanceId": "bg-041a", "counter": 1],
                "sequence": 1, "visible": ["s-1"], "below": [],
            ],
            "items": [
                [
                    "itemId": "post-1", "sightingId": "s-1", "contentRevision": 1,
                    "domBindingId": "dom-1", "remainingMs": 4500, "isVisible": true,
                    "item": [
                        "stateText": "Synthetic post text",
                        "itemDigest": String(repeating: "a", count: 64),
                        "contextRevision": 1, "normalizationRevision": 1,
                    ],
                ]
            ],
        ]
    }
}

private actor AttemptCounter {
    private var count = 0

    func next() -> Int {
        count += 1
        return count
    }
}

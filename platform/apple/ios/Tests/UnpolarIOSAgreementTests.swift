import Foundation
import Testing

@testable import UnpolarIOS

/// Behavioral and architecture tests for task 041 on iOS/iPadOS (`041-bdd` B1–B6, B8–B10, A1–A3).
/// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
/// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
@Suite("iOS Agreement and Withdrawal UI @task-041")
struct UnpolarIOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B1 B2 B3: Fresh unticked agreement, decline refusal, and exact-digest acceptance")
    func freshDeclineAndExactDigestAcceptance() throws {
        let dir = try Self.makeTempDir("b1-b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english,
            clockUtcProvider: { "2026-12-31T12:00:00Z" }, appVersionProvider: { "0.1.0" },
            appGroupOverride: dir
        )
        let bridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(), catalog: catalog, appGroupOverride: dir
        )

        #expect(controller.stage == .agreement && !controller.hasTickedAcceptance && !controller.canAccept)
        #expect(controller.currentLanguageDocuments.count == 4)
        let b1Status = bridge.handleSafariMessageObject(Self.statusReq("req-041-b1"), sender: Self.sender)
        #expect(b1Status["consentStatus"] as? String == "missing")
        let b1Sites = try #require(b1Status["sites"] as? [[String: Any]])
        #expect(
            b1Sites.allSatisfy {
                ($0["status"] as? [String: Any])?["reason"] as? String == "agreementMissing"
            })

        controller.declineAgreement()
        #expect(controller.declinedNoticeVisible && !controller.isAuthorized)
        let b2Set = bridge.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [], "requestId": "req-041-b2",
                "type": "SetFiltering", "enabled": false, "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(
            b2Set["committed"] as? Bool == false && b2Set["conflictReason"] as? String == "agreementMissing")
        let b2Batch = bridge.handleSafariMessageObject(
            Self.itemBatchReq("req-041-b2-batch", consentRevision: 0), sender: Self.sender
        )
        #expect(b2Batch["stateTransition"] as? String == "stopAndReveal")

        controller.hasTickedAcceptance = true
        #expect(controller.canAccept)
        controller.acceptAgreement()
        #expect(controller.isAuthorized && controller.stage == .onboardingSites)
        let summary = try #require(controller.recordSummary)
        #expect(summary.documentVersion == R1LegalBundle.agreementVersion)
        #expect(summary.documentDigestHex == R1LegalBundle.expectedCompositeDigestHex)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B4: Changed packaged document re-prompts agreement and refuses extension until accepted")
    func outdatedDocumentRePromptsAndRefusesExtension() throws {
        let dir = try Self.makeTempDir("b4")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.isAuthorized)

        let updatedDocs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2027-01-01",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "en-privacy-policy",
                    version: "2.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "f", count: 64))
                )
            ]
        )
        let outdatedController = UnpolarAppComposition.makeAgreementController(
            currentDocuments: updatedDocs, catalog: catalog, appGroupOverride: dir
        )
        let outdatedBridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: updatedDocs,
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(outdatedController.stage == .agreement && outdatedController.isOutdated)
        #expect(!outdatedController.isAuthorized)
        let b4Status = outdatedBridge.handleSafariMessageObject(
            Self.statusReq("req-041-b4"), sender: Self.sender
        )
        #expect(b4Status["consentStatus"] as? String == "outdated")
        let b4Batch = outdatedBridge.handleSafariMessageObject(
            Self.itemBatchReq("req-041-b4-batch", consentRevision: 1), sender: Self.sender
        )
        #expect(b4Batch["stateTransition"] as? String == "stopAndReveal")
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B6 B8: Onboarding starts all on, commits off immediately, and scopes Safari guidance")
    func onboardingCommitsSiteOffAndScopesSafariGuidance() throws {
        let dir = try Self.makeTempDir("b6-b8")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.onboardingSites.count == 2 && controller.onboardingSites.allSatisfy(\.enabled))

        let relaunched = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        #expect(relaunched.stage == .onboardingSites)

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        relaunched.setOnboardingSiteEnabled(siteId: alphaId, enabled: false)
        #expect(relaunched.enabledOnboardingSiteNames == ["Beta"])
        let guidance = UnpolarAgreementLocalization.onboardingSafariEnabledSitesLine(
            relaunched.enabledOnboardingSiteNames
        )
        #expect(guidance.contains("Beta") && !guidance.contains("Alpha"))

        let b8Status = bridge.handleSafariMessageObject(Self.statusReq("req-041-b8"), sender: Self.sender)
        let b8Sites = try #require(b8Status["sites"] as? [[String: Any]])
        #expect(Self.siteKind(in: b8Sites, siteId: "alpha") == "off")
        #expect(Self.siteKind(in: b8Sites, siteId: "beta") == "on")
        relaunched.finishOnboarding()
        #expect(relaunched.stage == .complete)
        #expect(
            UnpolarAppComposition.makeAgreementController(
                catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
            ).stage == .complete
        )
    }

    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B5: Withdrawal refuses native requests immediately with stopAndReveal and preserves filters")
    func withdrawalRefusesNativeRequestsAndPreservesFilters() throws {
        let dir = try Self.makeTempDir("b5")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.setOnboardingSiteEnabled(
            siteId: try UnpolarAppComposition.SiteIdentifier("alpha"), enabled: false
        )
        controller.finishOnboarding()
        try Self.seedBetaFilter(in: stores)

        let withdrawn = controller.withdrawAgreement()
        #expect(withdrawn && controller.stage == .agreement && !controller.isAuthorized)

        let liveExtensionBridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            appGroupOverride: dir
        )
        let b5Status = liveExtensionBridge.handleSafariMessageObject(
            Self.statusReq("req-041-b5"), sender: Self.sender
        )
        #expect(b5Status["consentStatus"] as? String == "missing")
        let b5Rev = try #require(
            (b5Status["effectiveRevision"] as? [String: Any])?["consentRevision"] as? Int
        )
        #expect(b5Rev == 2)
        let b5CurrentRevBatch = liveExtensionBridge.handleSafariMessageObject(
            Self.itemBatchReq(
                "req-041-b5-batch-current", consentRevision: Int64(b5Rev), preferencesRevision: 1,
                filterRevision: 1),
            sender: Self.sender
        )
        #expect(b5CurrentRevBatch["stateTransition"] as? String == "stopAndReveal")

        guard case .present(let filterRec) = try stores.filterSettings.filterRevision.read().get() else {
            Issue.record("B5 violation: local FilterRevision was erased on withdrawal")
            return
        }
        #expect(filterRec.filters.count == 1 && filterRec.filters[0].domain.rawValue == "beta.example")
        guard case .present(let prefRec) = try stores.filterSettings.userPreferences.read().get() else {
            Issue.record("B5 violation: local UserPreferences were erased on withdrawal")
            return
        }
        #expect(prefRec.preferencesRevision == 1)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @Test("B9 B10 A1: Packaged EN/PL legal texts match exact bound digests and R1 declarations")
    func packagedLegalTextsMatchDigestsAndR1Declarations() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        #expect(verified.agreementVersion == R1LegalBundle.agreementVersion && verified.documents.count == 8)
        #expect(verified.documentSet.compositeDigest.rawValue == R1LegalBundle.expectedCompositeDigestHex)

        let manifestURL = try #require(Bundle.main.url(forResource: "legal-manifest", withExtension: "json"))
        let manifestJSON = try #require(
            try JSONSerialization.jsonObject(with: try Data(contentsOf: manifestURL)) as? [String: Any]
        )
        #expect(manifestJSON["agreementVersion"] as? String == R1LegalBundle.agreementVersion)
        #expect(manifestJSON["compositeDigest"] as? String == R1LegalBundle.expectedCompositeDigestHex)
        #expect((R1LegalBundle.loadAcknowledgementsText() ?? "").contains("unpolar"))

        try Self.assertSummaryClauses(verified)
        Self.assertAllDocumentsComplyWithB10(verified.documents)
    }
}

extension UnpolarIOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20270102-01 @entry-platform-apple-ios-20270102-01
    @Test("Rendered EN/PL legal texts format headings bold without raw Markdown")
    func renderedLegalTextsFormatHeadingsBoldWithoutRawMarkdown() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        for doc in verified.documents {
            let rendered = UnpolarLegalMarkdownRenderer.render(doc.bodyMarkdown)
            let plain = String(rendered.characters)
            let lines = plain.components(separatedBy: "\n")
            #expect(!plain.contains("**"), "Raw bold markers in \(doc.descriptor.documentId)")
            #expect(!plain.contains("`"), "Raw code ticks in \(doc.descriptor.documentId)")
            #expect(!plain.contains("<!--"), "Raw HTML comment in \(doc.descriptor.documentId)")
            #expect(
                !lines.contains { $0.hasPrefix("#") || $0.hasPrefix("- ") || $0.hasPrefix(">") },
                "Raw block Markdown prefix in \(doc.descriptor.documentId)"
            )
            #expect(
                lines.contains { $0.hasPrefix("• ") },
                "Expected bullet item in \(doc.descriptor.documentId)"
            )
        }

        let enPrivacy = try #require(verified.document(language: .english, kind: .privacyPolicy))
        let renderedPrivacy = UnpolarLegalMarkdownRenderer.render(enPrivacy.bodyMarkdown)
        let headingRange = try #require(renderedPrivacy.range(of: "1. Developer and Zero Data Collection"))
        #expect(renderedPrivacy[headingRange].inlinePresentationIntent?.contains(.stronglyEmphasized) == true)
        #expect(renderedPrivacy[headingRange].presentationIntent?.components.first?.kind == .header(level: 2))

        let plSummary = try #require(verified.document(language: .polish, kind: .summary))
        let renderedPlSummary = UnpolarLegalMarkdownRenderer.render(plSummary.bodyMarkdown)
        let plTitleRange = try #require(
            renderedPlSummary.range(of: "unpolar R1 — Podsumowanie w prostym języku")
        )
        #expect(
            renderedPlSummary[plTitleRange].inlinePresentationIntent?.contains(.stronglyEmphasized) == true)
        #expect(
            renderedPlSummary[plTitleRange].presentationIntent?.components.first?.kind == .header(level: 1))
    }

    /// @task-041 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20270102-01 @entry-platform-apple-ios-20270102-01
    @Test("Rendered Acknowledgements preserve quote boundaries and line-boundary preview ellipsis")
    func renderedAcknowledgementsQuotesAndPreviewEllipsis() throws {
        let ackRaw = try #require(R1LegalBundle.loadAcknowledgementsText())
        let ackPlain = String(UnpolarLegalMarkdownRenderer.render(ackRaw).characters)
        #expect(!ackPlain.contains("<!--") && !ackPlain.contains("### "))
        #expect(ackPlain.contains("tokenizer_config.json") && ackPlain.contains("pico-t-q8_0"))
        #expect(ackPlain.contains("│ MIT License"))

        let ackPreview = String(
            UnpolarLegalMarkdownRenderer.renderPreview(ackRaw, maxCharacters: 240).characters)
        #expect(ackPreview.hasPrefix("Acknowledgements") && ackPreview.hasSuffix("…"))
        #expect(ackPreview.contains("unpolar") && !ackPreview.contains("# ") && !ackPreview.contains("<!--"))

        #expect(
            String(UnpolarLegalMarkdownRenderer.renderPreview("abc\nnext", maxCharacters: 3).characters)
                == "abc…"
        )
        #expect(
            String(UnpolarLegalMarkdownRenderer.renderPreview("abc", maxCharacters: 3).characters) == "abc"
        )
    }
}

extension UnpolarIOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B5: Unverifiable legal bundle fails closed in app and bridge, failed withdrawal stays retryable")
    func failClosedBundleAndFailedWithdrawal() throws {
        let dir = try Self.makeTempDir("fail-closed")
        let emptyBundleDir = dir.appendingPathComponent("empty.bundle", isDirectory: true)
        try FileManager.default.createDirectory(at: emptyBundleDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()

        let emptyBundle = try #require(Bundle(url: emptyBundleDir))
        let unverifiable = AppAgreementController(
            consentStore: stores.consent,
            consentAuthority: stores.consentAuthority(currentDocuments: R1LegalBundle.currentDocumentSet()),
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            preferencesStore: stores.filterSettings.userPreferences,
            importedSitesStore: stores.filterSettings.importedSites,
            legalBundle: nil,
            selectedLanguage: .english,
            onboardingScopeIdentifier: dir.path
        )
        #expect(!unverifiable.isAuthorized && unverifiable.stage == .agreement)
        #expect(unverifiable.agreementError == .legalBundleUnavailable && !unverifiable.canAccept)

        let bridgeWithMissingBundle = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            bundle: emptyBundle, catalog: catalog, appGroupOverride: dir
        )
        let deniedStatus = bridgeWithMissingBundle.handleSafariMessageObject(
            Self.statusReq("req-041-unverifiable"), sender: Self.sender
        )
        #expect(deniedStatus["consentStatus"] as? String != "current")
        let deniedBatch = bridgeWithMissingBundle.handleSafariMessageObject(
            Self.itemBatchReq("req-041-unverifiable-batch", consentRevision: 1), sender: Self.sender
        )
        #expect(deniedBatch["stateTransition"] as? String == "stopAndReveal")

        let blockedFile = dir.appendingPathComponent("not-a-directory")
        try Data("x".utf8).write(to: blockedFile)
        let brokenController = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: blockedFile
        )
        #expect(!brokenController.withdrawAgreement())
        #expect(brokenController.agreementError == .withdrawFailed)
        #expect(brokenController.withdrawalFailedPendingRetry)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B8: Unreadable site choices and preference conflicts block Continue until refresh resolves them")
    func unreadableSiteChoicesBlockOnboardingContinue() throws {
        let dir = try Self.makeTempDir("corrupt-prefs")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)
        let corruptPrefs = sensitiveDir.appendingPathComponent(
            "user-preferences.v1.r00000000000000000001.json"
        )
        try Data("{corrupt-json".utf8).write(to: corruptPrefs)

        // F3: Corrupt site preferences must not show an onboarding-only error on the Agreement screen.
        controller.refresh()
        #expect(controller.stage == .agreement && controller.agreementError == nil)

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.stage == .onboardingSites)
        #expect(controller.agreementError == .sitePreferencesUnreadable)
        #expect(!controller.withdrawalFailedPendingRetry)
        #expect(!controller.canFinishOnboarding)
        controller.finishOnboarding()
        #expect(controller.stage == .onboardingSites)

        try FileManager.default.removeItem(at: corruptPrefs)
        controller.refresh()
        #expect(controller.canFinishOnboarding && controller.agreementError == nil)

        // F2: Refreshing after a site-preference conflict clears the conflict so Continue re-enables.
        let unknownSite = try UnpolarAppComposition.SiteIdentifier("missing-site")
        controller.setOnboardingSiteEnabled(siteId: unknownSite, enabled: false)
        #expect(controller.agreementError == .sitePreferenceConflict && !controller.canFinishOnboarding)
        controller.loadOnAppear()
        #expect(controller.agreementError == nil && controller.canFinishOnboarding)
        #expect(
            UnpolarAgreementLocalization.errorKey(for: .withdrawFailed)
                != UnpolarAgreementLocalization.errorKey(for: .sitePreferencesUnreadable)
        )
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B6 B8: Reacceptance onboarding uses active inventory and saved per-site switches")
    func reacceptanceOnboardingUsesActiveInventoryAndSavedSwitches() throws {
        let dir = try Self.makeTempDir("inventory")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()

        let settings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        settings.pastedDocumentInput = #"""
            {"format":1,"name":"Custom News","matches":["https://news.example/*"],"items":[{"container":"article.post","text":[".headline"]}]}
            """#
        settings.validatePastedDocument()
        settings.confirmPendingImport()

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        let betaId = try UnpolarAppComposition.SiteIdentifier("beta")
        let alphaRow = try #require(settings.snapshot.sites.first(where: { $0.siteId == alphaId }))
        settings.requestRemoveSite(alphaRow)
        settings.confirmRemoveSite()
        settings.setSiteFiltering(siteId: betaId, enabled: false)
        settings.setGlobalFiltering(enabled: false)

        #expect(controller.withdrawAgreement())
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(!controller.onboardingSites.contains(where: { $0.siteId == alphaId }))
        let betaRow = try #require(controller.onboardingSites.first(where: { $0.siteId == betaId }))
        #expect(!betaRow.enabled)
        let importedRow = try #require(controller.onboardingSites.first(where: { $0.isImported }))
        #expect(importedRow.name == "Custom News" && importedRow.reads.contains("article.post"))
        #expect(
            importedRow.reads.contains(".headline")
                && controller.enabledOnboardingSiteNames == ["Custom News"])
    }
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041-ios-\(suffix)-\(UUID().uuidString)", isDirectory: true)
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

    private static func statusReq(_ id: String, siteIds: [String] = ["alpha", "beta"]) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": siteIds.map { ["siteId": $0, "access": "granted"] },
            "pluginHealth": siteIds.map { ["siteId": $0, "health": ["kind": "ok"]] },
        ]
    }

    private static func itemBatchReq(
        _ id: String,
        consentRevision: Int64,
        preferencesRevision: Int64 = 0,
        filterRevision: Int64 = 0
    ) -> [String: Any] {
        [
            "schemaVersion": "1.0.0", "requiredCapabilities": [],
            "requestId": id, "type": "ItemBatch",
            "token": ["instanceId": "bg-041", "counter": 1],
            "siteId": "alpha", "domain": "alpha.example",
            "expectedEffectiveRevision": [
                "preferencesRevision": preferencesRevision, "consentRevision": consentRevision,
                "filterRevision": filterRevision, "decisionSettingsRevision": 0,
                "modelGeneration": 0, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-041", "counter": 1],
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

    private static func siteKind(in sites: [[String: Any]], siteId: String) -> String? {
        (sites.first { $0["siteId"] as? String == siteId }?["status"] as? [String: Any])?["kind"] as? String
    }

    private static func seedBetaFilter(in stores: UnpolarR1Stores) throws {
        let savedFilter = try UnpolarAppComposition.FilterRecord(
            filterRevision: 1,
            filters: [
                try UnpolarAppComposition.DomainFilter(
                    filterId: try UnpolarAppComposition.FilterIdentifier("flt-beta"),
                    domain: try UnpolarAppComposition.Domain("beta.example"),
                    active: true,
                    questionIds: [try UnpolarAppComposition.QuestionIdentifier("q-1")]
                )
            ]
        )
        _ = try stores.filterSettings.filterRevision.write(
            savedFilter, expectedRevision: 0, role: .containingApp
        ).get()
    }

    private static func assertSummaryClauses(_ verified: R1LegalDocumentBundle) throws {
        let enSummary = try #require(verified.document(language: .english, kind: .summary))
            .bodyMarkdown.lowercased()
        #expect(
            enSummary.contains(
                "every supported site, including one an update adds, is on until you turn it off"))
        #expect(enSummary.contains("a site turned off stays off"))
        #expect(enSummary.contains("political views"))
        #expect(enSummary.contains("probabilities that can be wrong"))

        let plSummary = try #require(verified.document(language: .polish, kind: .summary))
            .bodyMarkdown.lowercased()
        #expect(
            plSummary.contains("każda obsługiwana strona, w tym dodana przez aktualizację, jest włączona"))
        #expect(plSummary.contains("wyłączona strona pozostaje wyłączona"))
        #expect(plSummary.contains("poglądy polityczne"))
        #expect(plSummary.contains("prawdopodobieństwa, które mogą być błędne"))
    }

    private static func assertAllDocumentsComplyWithB10(_ documents: [R1LoadedLegalDocument]) {
        for doc in documents {
            let violations = validateDocumentR1Compliance(
                body: doc.bodyMarkdown,
                language: doc.descriptor.language,
                kind: doc.descriptor.kind
            )
            #expect(
                violations.isEmpty,
                "B10 violations in \(doc.descriptor.documentId): \(violations.joined(separator: "; "))"
            )
        }

        // Seeded deviations: affirmative iCloud, paid/purchase, telemetry, or collection offers
        // in both privacy policies and plain-language summaries must be rejected in EN and PL.
        let enSummary = documents.first { $0.descriptor.documentId == "en-summary" }!.bodyMarkdown
        let plSummary = documents.first { $0.descriptor.documentId == "pl-summary" }!.bodyMarkdown
        for contradiction in [
            "Site choices sync via iCloud.",
            "A one-time purchase unlocks more filters.",
            "Anonymous telemetry helps improve quality.",
            "We collect your posts for analytics.",
        ] {
            #expect(
                !validateDocumentR1Compliance(
                    body: enSummary + "\n" + contradiction,
                    language: .english,
                    kind: .summary
                ).isEmpty,
                "Seeded EN summary contradiction must be rejected: \(contradiction)"
            )
        }
        for contradiction in [
            "Wybory stron synchronizują się przez iCloud.",
            "Jednorazowy zakup odblokowuje więcej filtrów.",
            "Anonimowa telemetria pomaga rozwijać aplikację.",
            "Zbieramy Twoje wpisy do analizy.",
        ] {
            #expect(
                !validateDocumentR1Compliance(
                    body: plSummary + "\n" + contradiction,
                    language: .polish,
                    kind: .summary
                ).isEmpty,
                "Seeded PL summary contradiction must be rejected: \(contradiction)"
            )
        }
    }

    private static func validateDocumentR1Compliance(
        body: String,
        language: R1LegalLanguage,
        kind: R1LegalDocumentKind
    ) -> [String] {
        var violations: [String] = []
        let lower = body.lowercased()
        if !body.contains("Maciej Bajor") || !body.contains("maciekbajor@gmail.com") {
            violations.append("missing owner legal identity")
        }
        let forbiddenTokens = [
            "anonym", "anonim", "premium", "ok sample", "redaction", "personal model",
            "model import", "rollback", "cloudkit", "storekit", "export",
        ]
        violations.append(
            contentsOf: forbiddenTokens.filter { lower.contains($0) }.map { "forbidden '\($0)'" })
        violations.append(contentsOf: findAffirmativeContradictions(in: lower, language: language))
        violations.append(
            contentsOf: validateRequiredLanguageClauses(
                body: body, lower: lower, language: language, kind: kind))
        return violations
    }

    private static func findAffirmativeContradictions(
        in lowerBody: String,
        language: R1LegalLanguage
    ) -> [String] {
        let negations =
            language == .english
            ? ["never ", "no ", "not ", "zero ", "without ", "excluded "]
            : ["nigdy ", "nie ", "brak ", "bez ", "żadn", "wyłączon", "bezpłatn"]
        let sensitiveTopics =
            language == .english
            ? ["icloud", "purchase", "subscri", "paid ", "telemetry", "collect"]
            : ["icloud", "zakup", "subskryp", "płatn", "telemetri", "zbier"]
        var findings: [String] = []
        let clauses = lowerBody.components(separatedBy: CharacterSet(charactersIn: ".\n;"))
        for clause in clauses {
            let trimmed = clause.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, !trimmed.hasPrefix("#") else { continue }
            let hasNegation = negations.contains { trimmed.contains($0) }
            if hasNegation { continue }
            for topic in sensitiveTopics where trimmed.contains(topic) {
                findings.append("affirmative '\(topic)' claim without negation: \(trimmed.prefix(60))")
            }
        }
        return findings
    }

    private static func validateRequiredLanguageClauses(
        body: String,
        lower: String,
        language: R1LegalLanguage,
        kind: R1LegalDocumentKind
    ) -> [String] {
        let requiredBody = language == .english ? ["Poland"] : ["Polska"]
        var requiredLower =
            language == .english
            ? [
                "this r1 release collects no user data",
                "no paid features, account, or subscription",
                "never sync", "icloud",
            ]
            : [
                "to wydanie r1 nie zbiera żadnych danych użytkownika",
                "nie ma płatnych funkcji, konta ani subskrypcji",
                "nigdy nie synchronizuj", "icloud",
            ]
        if kind == .privacyPolicy {
            requiredLower.append(
                contentsOf: language == .english
                    ? ["sites, filters, and every other setting stay on the device"]
                    : ["strony, filtry i wszystkie pozostałe ustawienia pozostają na urządzeniu"]
            )
        }
        let missingBody = requiredBody.filter { !body.contains($0) }.map { "missing '\($0)'" }
        let missingLower = requiredLower.filter { !lower.contains($0) }.map { "missing '\($0)'" }
        return missingBody + missingLower
    }
}

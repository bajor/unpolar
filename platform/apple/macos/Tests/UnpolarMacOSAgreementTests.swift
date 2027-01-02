import Foundation
import Testing

@testable import UnpolarMacOS

/// Behavioral and architecture tests for task 041 on macOS (`041-bdd` B1–B6, B8–B10, A1–A3).
/// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
/// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
@Suite("macOS Agreement and Withdrawal UI @task-041")
struct UnpolarMacOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
    @MainActor
    @Test("B1 B2 B3 B6 B8: macOS fresh agreement, decline, exact-digest accept, and onboarding")
    func macOSAgreementDeclineAcceptAndOnboarding() throws {
        let dir = try Self.makeTempDir("b1-b8")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog,
            selectedLanguage: .english,
            clockUtcProvider: { "2026-12-31T12:10:00Z" },
            appVersionProvider: { "0.1.0" },
            appGroupOverride: dir
        )

        #expect(controller.stage == .agreement && !controller.hasTickedAcceptance && !controller.canAccept)
        controller.declineAgreement()
        #expect(controller.declinedNoticeVisible && !controller.isAuthorized)
        let liveExtensionBridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            appGroupOverride: dir
        )
        let declined = liveExtensionBridge.handleSafariMessageObject(
            Self.statusReq("req-mac-041-b2"), sender: Self.sender
        )
        #expect(declined["consentStatus"] as? String == "missing")
        let declinedBatch = liveExtensionBridge.handleSafariMessageObject(
            Self.itemBatchReq("req-mac-041-b2-batch", consentRevision: 0), sender: Self.sender
        )
        #expect(declinedBatch["stateTransition"] as? String == "stopAndReveal")

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.isAuthorized && controller.stage == .onboardingSites)
        #expect(controller.recordSummary?.documentDigestHex == R1LegalBundle.expectedCompositeDigestHex)

        // Unfinished onboarding resumes on relaunch before Continue.
        let resumed = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        #expect(resumed.stage == .onboardingSites)

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        resumed.setOnboardingSiteEnabled(siteId: alphaId, enabled: false)
        #expect(resumed.enabledOnboardingSiteNames == ["Beta"])
        resumed.finishOnboarding()
        #expect(resumed.stage == .complete)
    }

    /// @task-041 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
    @MainActor
    @Test("B4 B5: macOS outdated document re-prompts and withdrawal preserves local filters")
    func macOSOutdatedAndWithdrawalPreserveFilters() throws {
        let dir = try Self.makeTempDir("b4-b5")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()
        try Self.seedBetaFilter(in: stores)

        let updatedDocs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2027-02-01",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "en-terms-of-use", version: "2.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "e", count: 64))
                )
            ]
        )
        let outdated = UnpolarAppComposition.makeAgreementController(
            currentDocuments: updatedDocs, catalog: catalog, appGroupOverride: dir
        )
        #expect(outdated.isOutdated && outdated.stage == .agreement && !outdated.isAuthorized)

        #expect(controller.withdrawAgreement() && controller.stage == .agreement && !controller.isAuthorized)
        let liveBridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(), catalog: catalog, appGroupOverride: dir
        )
        let afterWithdraw = liveBridge.handleSafariMessageObject(
            Self.statusReq("req-mac-041-b5"), sender: Self.sender
        )
        #expect(afterWithdraw["consentStatus"] as? String == "missing")
        let withdrawnRev = try #require(
            (afterWithdraw["effectiveRevision"] as? [String: Any])?["consentRevision"] as? Int
        )
        let withdrawnBatch = liveBridge.handleSafariMessageObject(
            Self.itemBatchReq("req-mac-041-b5-batch", consentRevision: Int64(withdrawnRev)),
            sender: Self.sender
        )
        #expect(withdrawnBatch["stateTransition"] as? String == "stopAndReveal")
        guard case .present(let filterRec) = try stores.filterSettings.filterRevision.read().get() else {
            Issue.record("B5 violation: local filters erased on macOS withdrawal")
            return
        }
        #expect(filterRec.filters.count == 1)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-macos-20261231-01
    @Test("B9 B10 A1: Packaged macOS EN/PL legal texts match exact bound digests and R1 statements")
    func macOSPackagedLegalTextsMatchDigestsAndR1Declarations() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        #expect(verified.documents.count == 8)
        #expect(verified.documentSet.compositeDigest.rawValue == R1LegalBundle.expectedCompositeDigestHex)
        for doc in verified.documents {
            #expect(doc.bodyMarkdown.contains("Maciej Bajor"))
            #expect(doc.bodyMarkdown.contains("maciekbajor@gmail.com"))
            #expect(doc.bodyMarkdown.lowercased().contains("icloud"))
        }
    }

    /// @task-041 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20270102-01 @entry-platform-apple-macos-20270102-01
    @Test("Rendered macOS EN/PL legal texts and Acknowledgements format headings bold without raw Markdown")
    func macOSRenderedLegalTextsFormatHeadingsBoldWithoutRawMarkdown() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        for doc in verified.documents {
            let rendered = UnpolarLegalMarkdownRenderer.render(doc.bodyMarkdown)
            let plain = String(rendered.characters)
            let lines = plain.components(separatedBy: "\n")
            #expect(!plain.contains("**"), "Raw bold markers in \(doc.descriptor.documentId)")
            #expect(!plain.contains("`"), "Raw code ticks in \(doc.descriptor.documentId)")
            #expect(
                !lines.contains { $0.hasPrefix("#") || $0.hasPrefix("- ") || $0.hasPrefix(">") },
                "Raw block Markdown prefix in \(doc.descriptor.documentId)"
            )
            #expect(
                lines.contains { $0.hasPrefix("• ") },
                "Expected bullet item in \(doc.descriptor.documentId)"
            )
        }

        let plPrivacy = try #require(verified.document(language: .polish, kind: .privacyPolicy))
        let renderedPlPrivacy = UnpolarLegalMarkdownRenderer.render(plPrivacy.bodyMarkdown)
        let headingRange = try #require(renderedPlPrivacy.range(of: "1. Twórca i brak zbierania danych"))
        #expect(
            renderedPlPrivacy[headingRange].inlinePresentationIntent?.contains(.stronglyEmphasized) == true
        )
        #expect(
            renderedPlPrivacy[headingRange].presentationIntent?.components.first?.kind == .header(level: 2)
        )

        let ackRaw = try #require(R1LegalBundle.loadAcknowledgementsText())
        let ackPreview = UnpolarLegalMarkdownRenderer.renderPreview(ackRaw, maxCharacters: 240)
        let ackPreviewPlain = String(ackPreview.characters)
        #expect(ackPreviewPlain.hasPrefix("Acknowledgements") && ackPreviewPlain.hasSuffix("…"))
        #expect(ackPreviewPlain.contains("unpolar") && !ackPreviewPlain.contains("# "))
        #expect(!ackPreviewPlain.contains("<!--"))
        #expect(
            String(UnpolarLegalMarkdownRenderer.renderPreview("abc\nnext", maxCharacters: 3).characters)
                == "abc…"
        )
    }
}

extension UnpolarMacOSAgreementTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041-macos-\(suffix)-\(UUID().uuidString)", isDirectory: true)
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
            "token": ["instanceId": "bg-mac-041", "counter": 1],
            "siteId": "alpha", "domain": "alpha.example",
            "expectedEffectiveRevision": [
                "preferencesRevision": 0, "consentRevision": consentRevision,
                "filterRevision": 0, "decisionSettingsRevision": 0,
                "modelGeneration": 0, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-mac-041", "counter": 1],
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
}

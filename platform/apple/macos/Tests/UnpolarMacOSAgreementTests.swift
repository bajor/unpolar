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
        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        #expect(controller.stage == .agreement && !controller.hasTickedAcceptance && !controller.canAccept)
        controller.declineAgreement()
        #expect(controller.declinedNoticeVisible && !controller.isAuthorized)
        let declined = bridge.handleSafariMessageObject(Self.statusReq("req-mac-041-b2"), sender: Self.sender)
        #expect(declined["consentStatus"] as? String == "missing")

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.isAuthorized && controller.stage == .onboardingSites)
        #expect(controller.recordSummary?.documentDigestHex == R1LegalBundle.expectedCompositeDigestHex)

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        controller.setOnboardingSiteEnabled(siteId: alphaId, enabled: false)
        #expect(controller.enabledOnboardingSiteNames == ["Beta"])
        controller.finishOnboarding()
        #expect(controller.stage == .complete)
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
        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()
        try Self.seedBetaFilter(in: stores)

        let updatedDocs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2027-02-01",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "en-terms-of-use",
                    version: "2.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "e", count: 64))
                )
            ]
        )
        let outdated = UnpolarAppComposition.makeAgreementController(
            currentDocuments: updatedDocs, catalog: catalog, appGroupOverride: dir
        )
        #expect(outdated.isOutdated && outdated.stage == .agreement && !outdated.isAuthorized)

        controller.withdrawAgreement()
        #expect(controller.stage == .agreement && !controller.isAuthorized)
        let afterWithdraw = bridge.handleSafariMessageObject(
            Self.statusReq("req-mac-041-b5"), sender: Self.sender
        )
        #expect(afterWithdraw["consentStatus"] as? String == "missing")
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

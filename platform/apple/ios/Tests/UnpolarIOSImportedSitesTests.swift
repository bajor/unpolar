import Foundation
import Testing

@testable import UnpolarIOS

/// Behavioral and architecture tests for task 081 on iOS/iPadOS (`081-bdd` B1–B11, A1–A3).
/// @task-081 @REQ-IMPORTED-SITES @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT @REQ-USER-FILTERS
/// @entry-platform-apple-20261230-04 @entry-platform-apple-ios-20261230-03
@Suite("iOS Primitive Imported Sites and AI Instructions @task-081")
struct UnpolarIOSImportedSitesTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static let validForumJSON = """
        {
          "format": 1,
          "name": "Example Forum",
          "matches": ["https://forum.example.com/*"],
          "items": [{ "container": "article.post", "text": [".post-body"] }]
        }
        """

    private static let replacementXJSON = """
        {
          "format": 1,
          "name": "Custom X",
          "matches": ["https://x.com/*"],
          "items": [{ "container": "article", "text": ["div[data-testid=\\"tweetText\\"]"] }]
        }
        """

    private struct Harness {
        let dir: URL
        let stores: UnpolarR1Stores
        let controller: AppSiteSettingsController
        let bridge: NativeBridgeHandler
    }

    private static func makeDefaultCatalog() throws -> UnpolarAppComposition.Catalog {
        try UnpolarAppComposition.Catalog(sites: [
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("x"),
                name: "X",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://x.com/*",
                        registrableDomain: try UnpolarAppComposition.Domain("x.com"),
                        canonicalDomain: try UnpolarAppComposition.Domain("x.com")
                    )
                ],
                reads: ["post text"]
            ),
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("instagram"),
                name: "Instagram",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://www.instagram.com/*",
                        registrableDomain: try UnpolarAppComposition.Domain("instagram.com"),
                        canonicalDomain: try UnpolarAppComposition.Domain("instagram.com")
                    )
                ],
                reads: ["post captions"]
            ),
        ])
    }

    @MainActor
    private static func makeHarness(_ suffix: String) throws -> Harness {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-081-ios-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let docs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "c", count: 64))
                )
            ]
        )
        let catalog = try makeDefaultCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2026-12-30T10:00:00Z", appVersion: "0.1.0").get()
        let controller = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs,
            catalog: catalog,
            modelReadinessProvider: { .ready },
            importedSafariAccessProvider: { items in
                items.map { .init(siteId: $0.siteId, access: .notGranted) }
            },
            appGroupOverride: dir
        )
        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        return Harness(dir: dir, stores: stores, controller: controller, bridge: bridge)
    }

    private static func popupStatus(
        bridge: NativeBridgeHandler,
        requestId: String,
        safariAccess: [[String: Any]] = []
    ) -> [String: Any] {
        bridge.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0",
                "requiredCapabilities": [],
                "requestId": requestId,
                "type": "GetSiteStatus",
                "safariAccess": safariAccess,
                "pluginHealth": [],
            ],
            sender: sender
        )
    }

    /// @task-081 @REQ-IMPORTED-SITES @REQ-SITE-CHOICE
    @MainActor
    @Test("B1 B2 B3 A1: Paste refusal, preview before save, confirm On with PRIV-03 backup exclusion")
    func pasteRefusalPreviewAndConfirmWithPriv03() throws {
        let harness = try Self.makeHarness("b1-b3-a1")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        harness.controller.pastedDocumentInput =
            #"{"format":2,"name":"Bad","matches":["https://example.com/*"],"items":[{"container":"div","text":["p"]}]}"#
        harness.controller.validatePastedDocument()
        #expect(harness.controller.pendingImport == nil)
        if case .validation(let field, let limit, _, _, _) = harness.controller.importRefusal {
            #expect(field == "format")
            #expect(limit == "format.exact_value")
        } else {
            Issue.record("Expected format.exact_value refusal")
        }

        harness.controller.pastedDocumentInput = Self.validForumJSON
        harness.controller.validatePastedDocument()
        let preview = try #require(harness.controller.pendingImport)
        #expect(preview.document.name == "Example Forum")
        #expect(preview.document.matches == ["https://forum.example.com/*"])
        #expect(harness.controller.snapshot.importedSitesCount == 0)

        harness.controller.confirmPendingImport()
        let importedRow = try #require(harness.controller.snapshot.sites.first { $0.isImported })
        #expect(importedRow.status == .needsSafariAccess)
        #expect(importedRow.switchPresentation.isChecked == true)

        let sensitiveDir = harness.dir.appendingPathComponent("Sensitive", isDirectory: true)
        let importedFiles = try FileManager.default.contentsOfDirectory(
            at: sensitiveDir, includingPropertiesForKeys: [.isExcludedFromBackupKey]
        ).filter { $0.lastPathComponent.hasPrefix("imported-sites.v1") }
        #expect(!importedFiles.isEmpty)
        for fileURL in importedFiles {
            #expect(
                try fileURL.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        }
    }

    /// @task-081 @REQ-IMPORTED-SITES @REQ-SITE-CHOICE
    @MainActor
    @Test("B4 B7 B8 A3: Toggle Off/On, remove from app and popup, re-import clears stored Off")
    func toggleRemoveAndReimportClearsStoredOff() throws {
        let harness = try Self.makeHarness("b4-b8-a3")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        harness.controller.pastedDocumentInput = Self.validForumJSON
        harness.controller.validatePastedDocument()
        harness.controller.confirmPendingImport()
        let importedRow = try #require(harness.controller.snapshot.sites.first { $0.isImported })

        let popupBefore = Self.popupStatus(
            bridge: harness.bridge,
            requestId: "req-081-b3",
            safariAccess: [["siteId": importedRow.id, "access": "notGranted"]]
        )
        let popupMeta = try #require(popupBefore["importedSites"] as? [[String: Any]])
        #expect(popupMeta.first?["name"] as? String == "Example Forum")

        harness.controller.setSiteFiltering(siteId: importedRow.siteId, enabled: false)
        #expect(harness.controller.snapshot.sites.first { $0.siteId == importedRow.siteId }?.status == .off)
        harness.controller.setSiteFiltering(siteId: importedRow.siteId, enabled: true)
        #expect(
            harness.controller.snapshot.sites.first { $0.siteId == importedRow.siteId }?.status
                == .needsSafariAccess
        )

        harness.controller.setSiteFiltering(siteId: importedRow.siteId, enabled: false)
        let offRow = try #require(harness.controller.snapshot.sites.first { $0.siteId == importedRow.siteId })
        harness.controller.requestRemoveSite(offRow)
        harness.controller.confirmRemoveSite()
        #expect(harness.controller.snapshot.sites.allSatisfy { !$0.isImported })
        let popupAfter = Self.popupStatus(bridge: harness.bridge, requestId: "req-081-b4")
        #expect((popupAfter["importedSites"] as? [[String: Any]])?.isEmpty == true)

        harness.controller.pastedDocumentInput = Self.validForumJSON
        harness.controller.validatePastedDocument()
        harness.controller.confirmPendingImport()
        let reimported = try #require(harness.controller.snapshot.sites.first { $0.isImported })
        #expect(reimported.status == .needsSafariAccess)
    }

    /// @task-081 @REQ-IMPORTED-SITES @REQ-USER-FILTERS
    @MainActor
    @Test("B9 B10: Remove default preserving filters and Restore defaults naming colliding import")
    func removeDefaultAndRestoreDefaultsWithCollisionPreview() throws {
        let harness = try Self.makeHarness("b9-b10")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        let xFilter = try UnpolarAppComposition.DomainFilter(
            filterId: try UnpolarAppComposition.FilterIdentifier("flt-x-1"),
            domain: try UnpolarAppComposition.Domain("x.com"),
            active: true,
            questionIds: [try UnpolarAppComposition.QuestionIdentifier("q-x-1")]
        )
        let filterRecord = try UnpolarAppComposition.FilterRecord(filterRevision: 1, filters: [xFilter])
        _ = try harness.stores.filterSettings.filterRevision.write(
            filterRecord, expectedRevision: 0, role: .containingApp
        ).get()

        harness.controller.pastedDocumentInput = Self.replacementXJSON
        harness.controller.validatePastedDocument()
        #expect(harness.controller.pendingImport == nil)

        let xRow = try #require(harness.controller.snapshot.sites.first { $0.id == "x" })
        harness.controller.requestRemoveSite(xRow)
        harness.controller.confirmRemoveSite()
        #expect(harness.controller.snapshot.sites.allSatisfy { $0.id != "x" })
        #expect(harness.controller.snapshot.canRestoreDefaults == true)

        harness.controller.pastedDocumentInput = Self.replacementXJSON
        harness.controller.validatePastedDocument()
        harness.controller.confirmPendingImport()
        harness.controller.pastedDocumentInput = Self.validForumJSON
        harness.controller.validatePastedDocument()
        harness.controller.confirmPendingImport()

        harness.controller.prepareRestoreDefaults()
        let plan = try #require(harness.controller.restoreDefaultsPreview)
        #expect(plan.collidingImports.map(\.name) == ["Custom X"])
        #expect(
            UnpolarSettingsLocalization.restoreDefaultsConfirmationMessage(preview: plan).contains("Custom X")
        )
        harness.controller.cancelRestoreDefaults()
        #expect(harness.controller.snapshot.importedSitesCount == 2)

        harness.controller.prepareRestoreDefaults()
        harness.controller.confirmRestoreDefaults()
        #expect(harness.controller.snapshot.sites.contains { $0.id == "x" && !$0.isImported })
        #expect(harness.controller.snapshot.sites.contains { $0.name == "Example Forum" && $0.isImported })
        #expect(harness.controller.snapshot.sites.allSatisfy { $0.name != "Custom X" })
        if case .present(let stored) = try harness.stores.filterSettings.filterRevision.read().get() {
            #expect(stored.filters == [xFilter])
        } else {
            Issue.record("Expected x.com filter to remain preserved")
        }
    }

    /// @task-081 @REQ-IMPORTED-SITES @REQ-INFORMED-CONSENT
    @MainActor
    @Test("B6 B11: Agreement summary and EN/PL AI instructions prompts carry pinned catalog URLs")
    func agreementSummaryAndAIInstructionsPrompts() throws {
        let harness = try Self.makeHarness("b6-b11")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        #expect(!UnpolarSettingsLocalization.r1AgreementImportedSitesSummary().isEmpty)
        let formatURL = try #require(harness.controller.aiInstructionURLs["sites_format_guide"])
        let enPrompt = harness.controller.aiInstructionsPrompt(languageCode: "en")
        let plPrompt = harness.controller.aiInstructionsPrompt(languageCode: "pl")
        #expect(enPrompt.contains(formatURL))
        #expect(plPrompt.contains(formatURL))
        #expect(!enPrompt.contains("unpolar-081"))
        #expect(!plPrompt.contains("unpolar-081"))
    }
}

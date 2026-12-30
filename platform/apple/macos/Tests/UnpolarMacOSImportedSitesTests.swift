import Foundation
import Testing

@testable import UnpolarMacOS

/// Behavioral and architecture tests for task 081 on macOS (`081-bdd` B1–B11, A1–A3).
/// @task-081 @REQ-IMPORTED-SITES @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT @REQ-USER-FILTERS
/// @entry-platform-apple-20261230-04 @entry-platform-apple-macos-20261230-03
@Suite("macOS Primitive Imported Sites and AI Instructions @task-081")
struct UnpolarMacOSImportedSitesTests {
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

    private struct Harness {
        let dir: URL
        let controller: AppSiteSettingsController
        let bridge: NativeBridgeHandler
    }

    @MainActor
    private static func makeHarness(_ suffix: String) throws -> Harness {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-081-mac-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let docs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "d", count: 64))
                )
            ]
        )
        let catalog = try UnpolarAppComposition.Catalog(sites: [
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
            )
        ])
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
        return Harness(dir: dir, controller: controller, bridge: bridge)
    }

    private static func getStatus(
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

    /// @task-081 @REQ-IMPORTED-SITES @REQ-SITE-CHOICE @REQ-USER-FILTERS
    @MainActor
    @Test("B1 B3 B4 B9 B10 A3: macOS import, bridge sync, remove default, and Restore defaults")
    func macOSImportBridgeSyncRemoveAndRestoreDefaults() throws {
        let harness = try Self.makeHarness("mac-081")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        harness.controller.pastedDocumentInput = Self.validForumJSON
        harness.controller.validatePastedDocument()
        harness.controller.confirmPendingImport()
        let imported = try #require(harness.controller.snapshot.sites.first { $0.isImported })
        #expect(imported.status == .needsSafariAccess)

        let reply1 = Self.getStatus(
            bridge: harness.bridge,
            requestId: "req-081-mac-1",
            safariAccess: [["siteId": imported.id, "access": "notGranted"]]
        )
        #expect((reply1["effectiveRevision"] as? [String: Int])?["importedSiteRevision"] == 1)
        #expect((reply1["importedSites"] as? [[String: Any]])?.first?["siteId"] as? String == imported.id)

        let xRow = try #require(harness.controller.snapshot.sites.first { $0.id == "x" })
        harness.controller.requestRemoveSite(xRow)
        harness.controller.confirmRemoveSite()
        let reply2 = Self.getStatus(bridge: harness.bridge, requestId: "req-081-mac-2")
        let sites2 = try #require(reply2["sites"] as? [[String: Any]])
        #expect(sites2.allSatisfy { ($0["siteId"] as? String) != "x" })

        harness.controller.prepareRestoreDefaults()
        harness.controller.confirmRestoreDefaults()
        #expect(harness.controller.snapshot.sites.contains { $0.id == "x" })
        #expect(harness.controller.snapshot.sites.contains { $0.name == "Example Forum" && $0.isImported })
    }

    /// @task-081 @REQ-IMPORTED-SITES @REQ-INFORMED-CONSENT
    @MainActor
    @Test("B6 B11: macOS AI instructions prompts carry pinned URLs from urls.json")
    func macOSAIInstructionsPrompts() throws {
        let harness = try Self.makeHarness("mac-081-b11")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        let schemaURL = try #require(harness.controller.aiInstructionURLs["sites_document_schema"])
        #expect(harness.controller.aiInstructionsPrompt(languageCode: "en").contains(schemaURL))
        #expect(harness.controller.aiInstructionsPrompt(languageCode: "pl").contains(schemaURL))
        #expect(!UnpolarSettingsLocalization.r1AgreementImportedSitesSummary().isEmpty)
    }
}

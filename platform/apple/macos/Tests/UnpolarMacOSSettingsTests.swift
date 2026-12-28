import Foundation
import Testing

@testable import UnpolarMacOS

/// Integration tests for task 040 on macOS (`040-bdd` B1–B3, B6, A1).
/// Focuses on macOS app + Safari extension popup bridge agreement and real private-container hygiene.
/// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
@Suite("macOS App Site Settings @task-040")
struct UnpolarMacOSSettingsTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040-mac-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func makeDocs() throws -> UnpolarAppComposition.ConsentDocumentSet {
        try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "b", count: 64))
                )
            ]
        )
    }

    private static func makeFixtureCatalog() throws -> UnpolarAppComposition.Catalog {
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
            )
        ])
    }

    private static func popupStatusReq(_ id: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "alpha", "access": "granted"]],
            "pluginHealth": [["siteId": "alpha", "health": ["kind": "ok"]]],
        ]
    }

    /// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY
    /// @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
    @MainActor
    @Test("B1 B2 B6 A1: macOS Settings commits agree with popup bridge and write no private copy")
    func macOSSettingsCommitsAgreeWithPopupBridgeAndLeaveZeroPrivateCopy() throws {
        let dir = try Self.makeTempDir("mac-bridge-a1")
        defer { try? FileManager.default.removeItem(at: dir) }

        let defaultsKeysBefore = Set(UserDefaults.standard.dictionaryRepresentation().keys)
        let docs = try Self.makeDocs()
        let catalog = try Self.makeFixtureCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2026-12-28T10:00:00Z", appVersion: "0.1.0").get()

        let controller = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        let popupBridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        controller.setSiteFiltering(siteId: alphaId, enabled: false)
        controller.applyDecisionSettings(timeoutSeconds: 5, windowItems: 3, cacheEntries: 2000)

        let popupStatus = popupBridge.handleSafariMessageObject(
            Self.popupStatusReq("req-040-mac-b6"), sender: Self.sender)
        let effectiveRev = popupStatus["effectiveRevision"] as? [String: Int]
        let waitSettings = popupStatus["waitSettings"] as? [String: Int]
        #expect(effectiveRev?["preferencesRevision"] == 1)
        #expect(effectiveRev?["decisionSettingsRevision"] == 1)
        #expect(waitSettings?["windowItems"] == 3)
        #expect(waitSettings?["lookaheadItems"] == 3)

        let relaunched = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(relaunched.snapshot.waitSettings.windowItems == 3)
        #expect(relaunched.snapshot.effectiveRevision.preferencesRevision == 1)
        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])

        let privateDirs = [
            FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first,
            FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first,
            FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first,
        ].compactMap(\.self)
        #expect(AppGroupStore.auditPrivateContainer(directories: privateDirs, excluding: dir).isEmpty)
        let addedDefaultKeys = Set(UserDefaults.standard.dictionaryRepresentation().keys)
            .subtracting(defaultsKeysBefore)
        let leakedKeys = addedDefaultKeys.filter { key in
            let lowered = key.lowercased()
            return lowered.contains("unpolar") || lowered.contains("site")
        }
        #expect(leakedKeys.isEmpty)
    }
}

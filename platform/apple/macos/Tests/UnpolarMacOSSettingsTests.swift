import Foundation
import Testing

@testable import UnpolarMacOS

/// Integration tests for task 040 on macOS (`040-bdd` B1–B3, B6, A1).
/// Focuses on macOS app + Safari extension popup bridge agreement and real private-container hygiene.
/// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
@Suite("macOS App Site Settings @task-040")
struct UnpolarMacOSSettingsTests {
    fileprivate static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    fileprivate static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040-mac-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    fileprivate static func makeDocs() throws -> UnpolarAppComposition.ConsentDocumentSet {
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
        controller.applyDecisionSettings(
            timeoutSeconds: 5, lateDecisionAction: .dimWhenReady, windowItems: 3, lookaheadItems: 2,
            maxVisibleItems: 8, classificationCapPerMinute: 45, cacheEntries: 150
        )

        let popupStatus = popupBridge.handleSafariMessageObject(
            Self.popupStatusReq("req-040-mac-b6"), sender: Self.sender)
        let effectiveRev = popupStatus["effectiveRevision"] as? [String: Int]
        let waitSettings = popupStatus["waitSettings"] as? [String: Any]
        #expect(effectiveRev?["preferencesRevision"] == 1)
        #expect(effectiveRev?["decisionSettingsRevision"] == 1)
        #expect(waitSettings?["windowItems"] as? Int == 3)
        #expect(waitSettings?["lookaheadItems"] as? Int == 2)
        #expect(waitSettings?["lateDecisionAction"] as? String == "dimWhenReady")
        #expect(waitSettings?["maxVisibleItems"] as? Int == 8)
        #expect(waitSettings?["classificationCapPerMinute"] as? Int == 45)
        #expect(waitSettings?["cacheEntries"] as? Int == 150)

        let relaunched = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(relaunched.snapshot.waitSettings.windowItems == 3)
        #expect(!relaunched.snapshot.isWaitSettingsDefault)
        #expect(relaunched.snapshot.effectiveRevision.preferencesRevision == 1)
        relaunched.confirmResetDecisionSettingsToDefaults()
        #expect(relaunched.snapshot.isWaitSettingsDefault)
        #expect(relaunched.snapshot.effectiveRevision.decisionSettingsRevision == 2)
        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])
        Self.assertZeroPrivateCopy(excluding: dir, defaultsKeysBefore: defaultsKeysBefore)
    }

    private static func assertZeroPrivateCopy(excluding dir: URL, defaultsKeysBefore: Set<String>) {
        let privateDirs = [
            FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first,
            FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first,
            FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first,
        ].compactMap(\.self)
        #expect(AppGroupStore.auditPrivateContainer(directories: privateDirs, excluding: dir).isEmpty)
        let addedKeys = Set(UserDefaults.standard.dictionaryRepresentation().keys)
            .subtracting(defaultsKeysBefore)
        let leakedKeys = addedKeys.filter { key in
            let lowered = key.lowercased()
            return lowered.contains("unpolar") || lowered.contains("site")
        }
        #expect(leakedKeys.isEmpty)
    }
}

/// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-macos-20261229-03
@Suite("macOS Bundled X and Instagram @task-045a")
struct UnpolarMacOSBundledSitesTests {
    private static func loadBundledCatalog() throws -> UnpolarAppComposition.Catalog {
        let url = try #require(Bundle.main.url(forResource: "catalog", withExtension: "json"))
        let data = try Data(contentsOf: url)
        return try UnpolarAppComposition.CatalogCodec.decode(utf8Bytes: Array(data))
    }

    private static func statusReq(
        _ id: String,
        xAccess: String = "granted",
        igAccess: String = "granted",
        xHealth: [String: Any] = ["kind": "ok"],
        igHealth: [String: Any] = ["kind": "ok"]
    ) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": [
                ["siteId": "x", "access": xAccess],
                ["siteId": "instagram", "access": igAccess],
            ],
            "pluginHealth": [
                ["siteId": "x", "health": xHealth],
                ["siteId": "instagram", "health": igHealth],
            ],
        ]
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-macos-20261229-03
    @MainActor
    @Test("045a B1 B3 B4: macOS bundled X and Instagram default on and isolate Degraded")
    func macOSBundledSitesDefaultOnAndIsolateDegraded() throws {
        let dir = try UnpolarMacOSSettingsTests.makeTempDir("045a-b1-b3-b4")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarMacOSSettingsTests.makeDocs()
        let catalog = try Self.loadBundledCatalog()
        #expect(catalog.sites.map(\.siteId.rawValue) == ["x", "instagram"])

        let stubBridge = try PreInferenceFixtureBridgeStub.makeBridgeHandler(
            currentDocuments: docs, catalog: catalog, appGroupOverride: dir
        )
        let appController = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs,
            modelReadinessProvider: { .ready },
            safariAccessProvider: { cat in cat.sites.map { .init(siteId: $0.siteId, access: .granted) } },
            appGroupOverride: dir
        )
        #expect(appController.snapshot.sites.map(\.siteId.rawValue) == ["x", "instagram"])
        #expect(
            appController.snapshot.sites.allSatisfy {
                $0.switchPresentation.isChecked && $0.status == .active
            })

        let healthReply = stubBridge.handleSafariMessageObject(
            Self.statusReq(
                "req-045a-mac-b3-b4", igHealth: ["kind": "degraded", "reason": "extractionBroken"]),
            sender: UnpolarMacOSSettingsTests.sender
        )
        let sites = try #require(healthReply["sites"] as? [[String: Any]])
        let xSite = try #require(sites.first { $0["siteId"] as? String == "x" })
        let igSite = try #require(sites.first { $0["siteId"] as? String == "instagram" })
        #expect((xSite["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect((igSite["status"] as? [String: Any])?["kind"] as? String == "degraded")
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-macos-20261229-03
    @MainActor
    @Test("045a B5 B6: macOS denied Safari access shows NeedsSafariAccess and stored off persists")
    func macOSDeniedAccessAndStoredOffPersist() throws {
        let dir = try UnpolarMacOSSettingsTests.makeTempDir("045a-b5-b6")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarMacOSSettingsTests.makeDocs()
        let catalog = try Self.loadBundledCatalog()
        let stubBridge = try PreInferenceFixtureBridgeStub.makeBridgeHandler(
            currentDocuments: docs, catalog: catalog, appGroupOverride: dir
        )
        let appController = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs,
            modelReadinessProvider: { .ready },
            safariAccessProvider: { cat in cat.sites.map { .init(siteId: $0.siteId, access: .granted) } },
            appGroupOverride: dir
        )
        let igId = try UnpolarAppComposition.SiteIdentifier("instagram")
        appController.setSiteFiltering(siteId: igId, enabled: false)

        let b5b6Reply = stubBridge.handleSafariMessageObject(
            Self.statusReq("req-045a-mac-b5-b6", xAccess: "notGranted"),
            sender: UnpolarMacOSSettingsTests.sender
        )
        let sites = try #require(b5b6Reply["sites"] as? [[String: Any]])
        let xSite = try #require(sites.first { $0["siteId"] as? String == "x" })
        let igSite = try #require(sites.first { $0["siteId"] as? String == "instagram" })
        #expect((xSite["status"] as? [String: Any])?["kind"] as? String == "needsSafariAccess")
        #expect((igSite["status"] as? [String: Any])?["kind"] as? String == "off")
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-macos-20261229-03
    @Test("045a macOS live extension bridge commits preferences and Debug canary arms pre-inference stub")
    func macOSLiveExtensionBridgeAndDebugPreInferenceRouting() throws {
        let dir = try UnpolarMacOSSettingsTests.makeTempDir("045a-mac-live-ext")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2026-12-29T12:00:00Z", appVersion: "0.1.0").get()
        let liveHandler = UnpolarAppComposition.makeLiveExtensionBridgeHandler(appGroupOverride: dir)
        let commitReply = liveHandler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-045a-mac-set", "type": "SetSiteFiltering",
                "siteId": "instagram", "enabled": false, "expectedRevision": 0,
            ],
            sender: UnpolarMacOSSettingsTests.sender
        )
        #expect(commitReply["committed"] as? Bool == true)

        try PreInferenceFixtureBridgeStub.enableInAppGroup(appGroupOverride: dir)
        defer { PreInferenceFixtureBridgeStub.disableInAppGroup(appGroupOverride: dir) }
        let debugHandler = NativeBridgeHandler(
            effectSink: LifecycleCanaryNativeBridgeEffectSink(appGroupOverride: dir),
            originPolicy: .safariNativeExtensionBoundary
        )
        let armed = debugHandler.handleSafariMessageObject(
            Self.statusReq("req-045a-mac-armed"), sender: UnpolarMacOSSettingsTests.sender
        )
        #expect((armed["modelReadiness"] as? [String: Any])?["kind"] as? String == "ready")
        let armedSites = try #require(armed["sites"] as? [[String: Any]])
        let xArmed = try #require(armedSites.first { $0["siteId"] as? String == "x" })
        let igArmed = try #require(armedSites.first { $0["siteId"] as? String == "instagram" })
        #expect((xArmed["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect((igArmed["status"] as? [String: Any])?["kind"] as? String == "off")
    }
}

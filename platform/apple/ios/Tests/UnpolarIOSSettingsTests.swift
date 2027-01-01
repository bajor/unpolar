import Foundation
import OSLog
import Testing

@testable import UnpolarIOS

/// Behavioral and integration tests for task 040 on iOS/iPadOS (`040-bdd` B1–B6, A1–A3).
/// Drives `AppSiteSettingsController` and `SiteStatusNativeBridgeEffectSink` against the same
/// App Group `Sensitive/` directory and audits real private containers + `UserDefaults` (`M2`).
/// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
@Suite("iOS App Site Settings @task-040")
struct UnpolarIOSSettingsTests {
    fileprivate static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    fileprivate static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040-ios-\(suffix)-\(UUID().uuidString)", isDirectory: true)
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
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "a", count: 64))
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

    private static func popupStatusReq(_ id: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": [
                ["siteId": "alpha", "access": "granted"],
                ["siteId": "beta", "access": "granted"],
            ],
            "pluginHealth": [
                ["siteId": "alpha", "health": ["kind": "ok"]],
                ["siteId": "beta", "health": ["kind": "ok"]],
            ],
        ]
    }

    private static func assertZeroPrivatePreferenceCopy(
        excluding dir: URL,
        defaultsKeysBefore: Set<String>
    ) {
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

    /// @task-040 @REQ-SITE-CHOICE @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
    @MainActor
    @Test("B1 B2 B3 A1: App and popup share Sensitive/ revisions and write no private copy")
    func appAndPopupShareCommittedRevisionsConflictsAndZeroPrivateCopy() throws {
        let dir = try Self.makeTempDir("b1-b3-a1")
        defer { try? FileManager.default.removeItem(at: dir) }

        let defaultsKeysBefore = Set(UserDefaults.standard.dictionaryRepresentation().keys)
        let docs = try Self.makeDocs()
        let catalog = try Self.makeFixtureCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2026-12-28T10:00:00Z", appVersion: "0.1.0").get()

        let appController = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            safariAccessProvider: { cat in cat.sites.map { .init(siteId: $0.siteId, access: .granted) } },
            appGroupOverride: dir
        )
        let popupBridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        let betaId = try UnpolarAppComposition.SiteIdentifier("beta")
        appController.setSiteFiltering(siteId: alphaId, enabled: false)
        let b1Popup = popupBridge.handleSafariMessageObject(
            Self.popupStatusReq("req-040-b1"), sender: Self.sender)
        #expect((b1Popup["effectiveRevision"] as? [String: Int])?["preferencesRevision"] == 1)
        let b1Alpha = (b1Popup["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect((b1Alpha?["status"] as? [String: Any])?["kind"] as? String == "off")

        let popupCommit = popupBridge.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-040-b3-popup", "type": "SetSiteFiltering",
                "siteId": "beta", "enabled": false, "expectedRevision": 1,
            ],
            sender: Self.sender
        )
        #expect(popupCommit["committed"] as? Bool == true)

        appController.setSiteFiltering(siteId: alphaId, enabled: true)
        #expect(appController.preferencesAlert == .staleRevision(committedRevision: 2))
        #expect(appController.snapshot.effectiveRevision.preferencesRevision == 2)
        #expect(appController.snapshot.sites.first { $0.siteId == alphaId }?.status == .off)
        #expect(appController.snapshot.sites.first { $0.siteId == betaId }?.status == .off)

        let relaunched = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, catalog: catalog, modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(relaunched.snapshot.effectiveRevision.preferencesRevision == 2)
        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])
        Self.assertZeroPrivatePreferenceCopy(excluding: dir, defaultsKeysBefore: defaultsKeysBefore)
    }

    /// @task-040 @task-040a @REQ-EFFICIENCY @REQ-AGENCY
    /// @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
    /// @entry-platform-apple-20261230-03 @entry-platform-apple-ios-20261230-02
    @MainActor
    @Test("B6/B2/B3 H1: Controller enforces all 7 v2 bounds and confirmation reset")
    func decisionSettingsOverflowRefusalAndCommit() throws {
        let dir = try Self.makeTempDir("b6-h1")
        defer { try? FileManager.default.removeItem(at: dir) }

        let controller = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: try Self.makeDocs(),
            catalog: try Self.makeFixtureCatalog(),
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        #expect(controller.snapshot.isWaitSettingsDefault == true)
        #expect(controller.tuningSummary.isEmpty && controller.tuningSummary.hints.isEmpty)

        Self.fillDraft(controller, timeout: "9223372036854776", window: "10", look: "3", maxVis: "16")
        controller.saveDraftDecisionSettings()
        let overflowErr = AppDecisionSettingsErrorKind.timeoutOutOfRange(
            minSeconds: 1, maxSeconds: 60, stepSeconds: 1
        )
        #expect(controller.decisionSettingsError == overflowErr)
        #expect(controller.snapshot.effectiveRevision.decisionSettingsRevision == 0)

        controller.timeoutSecondsInput = String(Int.max)
        controller.stepTimeoutSeconds(by: 1)
        #expect(controller.timeoutSecondsInput == "60")
        controller.timeoutSecondsInput = String(Int.min)
        controller.stepTimeoutSeconds(by: -1)
        #expect(controller.timeoutSecondsInput == "1")

        controller.timeoutSecondsInput = "5"
        controller.lateDecisionActionInput = .dimWhenReady
        controller.windowItemsInput = "8"
        controller.stepTimeoutSeconds(by: 1)
        #expect(
            controller.lateDecisionActionInput == .dimWhenReady && controller.windowItemsInput == "8"
                && controller.timeoutSecondsInput == "6"
                && controller.snapshot.effectiveRevision.decisionSettingsRevision == 0
        )

        Self.fillDraft(controller, timeout: "5", window: "2", look: "3", maxVis: "16")
        controller.saveDraftDecisionSettings()
        #expect(controller.decisionSettingsError == .lookaheadExceedsWindow(lookahead: 3, window: 2))

        Self.fillDraft(
            controller, timeout: "12", window: "3", look: "2", maxVis: "8", cap: "45", cache: "150",
            dimWhenReady: true
        )
        controller.saveDraftDecisionSettings()
        let snap1 = controller.snapshot
        #expect(controller.decisionSettingsError == nil && !snap1.isWaitSettingsDefault)
        #expect(snap1.effectiveRevision.decisionSettingsRevision == 1)
        #expect(snap1.waitSettings.lateDecisionAction == .dimWhenReady)
        #expect(snap1.waitSettings.cacheEntries == 150)

        controller.confirmResetDecisionSettingsToDefaults()
        let snap2 = controller.snapshot
        #expect(snap2.effectiveRevision.decisionSettingsRevision == 2 && snap2.isWaitSettingsDefault)
        #expect(snap2.waitSettings.timeoutMs == 5000)
    }

    /// @task-040a @REQ-EFFICIENCY @REQ-AGENCY
    /// @entry-platform-apple-20261230-03 @entry-platform-apple-ios-20261230-02
    @MainActor
    @Test("B5: Local Tuning Stats render, reset across generations, and resolve info/hint copy")
    func localTuningStatsAndLocalizedInfoCopy() throws {
        let dir = try Self.makeTempDir("040a-b5")
        defer { try? FileManager.default.removeItem(at: dir) }

        let controller = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: try Self.makeDocs(),
            catalog: try Self.makeFixtureCatalog(),
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)
        let statsJSON = Self.seededTuningStatsJSON
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let g0URL = sensitiveDir.appendingPathComponent("inference-stats-g0.json")
        try Data(statsJSON.utf8).write(to: g0URL)
        controller.refreshTuningStats()
        #expect(!controller.tuningSummary.isEmpty && controller.tuningSummary.hints.count == 2)
        let readStats = try stores.filterSettings.inferenceStats.read(generation: 0).get()
        if case .present(let loadedStats) = readStats {
            let writeRes = stores.filterSettings.inferenceStats.write(loadedStats, role: .extensionHandler)
            #expect(writeRes == .success(loadedStats))
        }
        guard case .success(let audit) = stores.appGroup.inspectLayout() else {
            Issue.record("Expected AppGroup layout audit success")
            return
        }
        let statsAudit = try #require(
            audit.sensitiveEntries.first { $0.relativePath == "Sensitive/inference-stats-g0.json" }
        )
        #expect(statsAudit.isExcludedFromBackup)
        #if !targetEnvironment(simulator)
            #expect(statsAudit.fileProtectionClass == FileProtectionType.complete.rawValue)
        #endif

        controller.resetTuningStats()
        #expect(controller.snapshot.statsResetGeneration == 1 && controller.tuningSummary.isEmpty)
        try Data(statsJSON.utf8).write(to: g0URL)
        controller.refreshTuningStats()
        #expect(controller.tuningSummary.isEmpty)

        let badURL = sensitiveDir.appendingPathComponent("decision-settings.v1.r00000000000000000009.json")
        try Data("{corrupt".utf8).write(to: badURL)
        controller.refreshTuningStats()
        #expect(controller.snapshot.statsResetGeneration == nil && controller.tuningSummary.isEmpty)

        for topic in DecisionSettingInfoTopic.allCases {
            #expect(!UnpolarSettingsLocalization.infoTitle(for: topic).isEmpty)
            #expect(!UnpolarSettingsLocalization.infoBody(for: topic).isEmpty)
        }
        for hint in UnpolarAppComposition.TuningHint.allCases {
            #expect(!UnpolarSettingsLocalization.tuningHintMessage(for: hint).isEmpty)
        }
    }
}

extension UnpolarIOSSettingsTests {
    @MainActor
    private static func fillDraft(
        _ controller: AppSiteSettingsController,
        timeout: String,
        window: String,
        look: String,
        maxVis: String,
        cap: String = "60",
        cache: String = "2000",
        dimWhenReady: Bool = false
    ) {
        controller.timeoutSecondsInput = timeout
        controller.windowItemsInput = window
        controller.lookaheadItemsInput = look
        controller.maxVisibleItemsInput = maxVis
        controller.classificationCapInput = cap
        controller.cacheEntriesInput = cache
        if dimWhenReady { controller.lateDecisionActionInput = .dimWhenReady }
    }

    private static let seededTuningStatsJSON =
        #"{"cacheCapacityEntries":2000,"cacheCurrentEntries":400,"cacheEvictions":30,"#
        + #""cacheHits":10,"cacheMisses":25,"capPerMinuteDeferCount":6,"decodedCount":25,"#
        + #""expiredBeforeStartCount":2,"governorStepDownCount":4,"lateCacheOnlyCount":8,"#
        + #""lateDimmedCount":3,"latencyBuckets":[0,2,4,4,4,6,4,1],"memoryCacheDropCount":2,"#
        + #""onTimeCount":14,"prefetchedEnteredViewportCount":2,"prefetchedOffScreenCount":20,"#
        + #""resetGeneration":0,"schemaVersion":1,"thermalOrLowPowerPauseCount":1,"#
        + #""totalDecodeMs":135000,"visibleWaitedForDecodeCount":12}"#
}

/// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-ios-20261229-02
@Suite("iOS Bundled X and Instagram @task-045a")
struct UnpolarIOSBundledSitesTests {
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

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-ios-20261229-02
    @MainActor
    @Test("045a B1 B3 B4: Bundled X and Instagram default on and isolate Degraded per site")
    func bundledSitesDefaultOnAndIsolateDegraded() throws {
        let dir = try UnpolarIOSSettingsTests.makeTempDir("045a-b1-b3-b4")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarIOSSettingsTests.makeDocs()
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

        let degradedReply = stubBridge.handleSafariMessageObject(
            Self.statusReq("req-045a-b3-b4", xHealth: ["kind": "degraded", "reason": "extractionBroken"]),
            sender: UnpolarIOSSettingsTests.sender
        )
        let sites = try #require(degradedReply["sites"] as? [[String: Any]])
        let xEntry = try #require(sites.first { $0["siteId"] as? String == "x" })
        let igEntry = try #require(sites.first { $0["siteId"] as? String == "instagram" })
        #expect((xEntry["status"] as? [String: Any])?["kind"] as? String == "degraded")
        #expect((xEntry["status"] as? [String: Any])?["reason"] as? String == "extractionBroken")
        #expect((igEntry["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect(igEntry["activeQuestions"] as? Int == 1)
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-ios-20261229-02
    @MainActor
    @Test("045a B5 B6: Denied Safari access shows NeedsSafariAccess and stored off persists across updates")
    func deniedSafariAccessAndStoredOffPersistAcrossCatalogUpdate() throws {
        let dir = try UnpolarIOSSettingsTests.makeTempDir("045a-b5-b6")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarIOSSettingsTests.makeDocs()
        let catalog = try Self.loadBundledCatalog()
        let stubBridge = try PreInferenceFixtureBridgeStub.makeBridgeHandler(
            currentDocuments: docs, catalog: catalog, appGroupOverride: dir
        )
        let deniedReply = stubBridge.handleSafariMessageObject(
            Self.statusReq("req-045a-b5", igAccess: "notGranted"), sender: UnpolarIOSSettingsTests.sender
        )
        let sites = try #require(deniedReply["sites"] as? [[String: Any]])
        let xB5 = try #require(sites.first { $0["siteId"] as? String == "x" })
        let igB5 = try #require(sites.first { $0["siteId"] as? String == "instagram" })
        #expect((xB5["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect((igB5["status"] as? [String: Any])?["kind"] as? String == "needsSafariAccess")

        let appController = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs, modelReadinessProvider: { .ready },
            safariAccessProvider: { cat in cat.sites.map { .init(siteId: $0.siteId, access: .granted) } },
            appGroupOverride: dir
        )
        let xId = try UnpolarAppComposition.SiteIdentifier("x")
        appController.setSiteFiltering(siteId: xId, enabled: false)

        let extraSite = try UnpolarAppComposition.CatalogEntry(
            siteId: try UnpolarAppComposition.SiteIdentifier("example-new"),
            name: "Example New",
            matches: [
                try UnpolarAppComposition.CatalogMatch(
                    pattern: "https://example-new.invalid/*",
                    registrableDomain: try UnpolarAppComposition.Domain("example-new.invalid"),
                    canonicalDomain: try UnpolarAppComposition.Domain("example-new.invalid")
                )
            ],
            reads: ["post text"]
        )
        let bumped = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: docs,
            catalog: try UnpolarAppComposition.Catalog(sites: catalog.sites + [extraSite]),
            modelReadinessProvider: { .ready },
            safariAccessProvider: { cat in cat.sites.map { .init(siteId: $0.siteId, access: .granted) } },
            appGroupOverride: dir
        )
        #expect(bumped.snapshot.sites.first { $0.siteId == xId }?.status == .off)
        #expect(bumped.snapshot.sites.first { $0.siteId.rawValue == "instagram" }?.status == .active)
        #expect(bumped.snapshot.sites.first { $0.siteId.rawValue == "example-new" }?.status == .active)
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-ios-20261229-02
    @Test(
        "045a Live extension bridge reads real consent/preferences and Debug canary arms pre-inference stub")
    func liveExtensionBridgeAndDebugPreInferenceRouting() throws {
        let dir = try UnpolarIOSSettingsTests.makeTempDir("045a-live-ext")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let liveHandler = UnpolarAppComposition.makeLiveExtensionBridgeHandler(appGroupOverride: dir)
        let before = liveHandler.handleSafariMessageObject(
            Self.statusReq("req-045a-live-0"), sender: UnpolarIOSSettingsTests.sender
        )
        #expect(before["consentStatus"] as? String == "missing")

        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2026-12-29T12:00:00Z", appVersion: "0.1.0").get()
        let commitReply = liveHandler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-045a-live-set", "type": "SetSiteFiltering",
                "siteId": "x", "enabled": false, "expectedRevision": 0,
            ],
            sender: UnpolarIOSSettingsTests.sender
        )
        #expect(commitReply["committed"] as? Bool == true)

        let after = liveHandler.handleSafariMessageObject(
            Self.statusReq("req-045a-live-1"), sender: UnpolarIOSSettingsTests.sender
        )
        #expect(after["consentStatus"] as? String == "current")
        #expect((after["modelReadiness"] as? [String: Any])?["kind"] as? String == "needsPreparation")

        try PreInferenceFixtureBridgeStub.enableInAppGroup(appGroupOverride: dir)
        defer { PreInferenceFixtureBridgeStub.disableInAppGroup(appGroupOverride: dir) }
        let debugHandler = NativeBridgeHandler(
            effectSink: LifecycleCanaryNativeBridgeEffectSink(appGroupOverride: dir),
            originPolicy: .safariNativeExtensionBoundary
        )
        let armed = debugHandler.handleSafariMessageObject(
            Self.statusReq("req-045a-armed"), sender: UnpolarIOSSettingsTests.sender
        )
        #expect((armed["modelReadiness"] as? [String: Any])?["kind"] as? String == "ready")
        let armedSites = try #require(armed["sites"] as? [[String: Any]])
        let igArmed = try #require(armedSites.first { $0["siteId"] as? String == "instagram" })
        #expect((igArmed["status"] as? [String: Any])?["kind"] as? String == "on")
        let xArmed = try #require(armedSites.first { $0["siteId"] as? String == "x" })
        #expect((xArmed["status"] as? [String: Any])?["kind"] as? String == "off")
    }

    /// @task-045a @REQ-SITE-CHOICE @entry-platform-apple-20261229-03 @entry-platform-apple-ios-20261229-02
    @Test("045a Debug canary preserves fixture-loopback bridge probe compatibility")
    func debugCanaryPreservesFixtureLoopbackBridgeProbe() throws {
        let dir = try UnpolarIOSSettingsTests.makeTempDir("045a-loopback-probe")
        defer { try? FileManager.default.removeItem(at: dir) }

        let debugHandler = NativeBridgeHandler(
            effectSink: LifecycleCanaryNativeBridgeEffectSink(appGroupOverride: dir),
            originPolicy: .safariNativeExtensionBoundary
        )
        let probeReply = debugHandler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-safari-b1-probe", "type": "GetSiteStatus",
                "safariAccess": [["siteId": "fixture-loopback", "access": "granted"]],
                "pluginHealth": [["siteId": "fixture-loopback", "health": ["kind": "ok"]]],
            ],
            sender: UnpolarIOSSettingsTests.sender
        )
        let probeSites = try #require(probeReply["sites"] as? [[String: Any]])
        let probeEntry = try #require(probeSites.first { $0["siteId"] as? String == "fixture-loopback" })
        #expect((probeEntry["status"] as? [String: Any])?["kind"] as? String == "paused")
    }

    private static func itemBatch050(
        requestId: String,
        sentinel: String
    ) -> [String: Any] {
        [
            "schemaVersion": "1.0.0", "requiredCapabilities": [],
            "requestId": requestId, "type": "ItemBatch",
            "token": ["instanceId": "bg-050", "counter": 1],
            "siteId": "instagram", "domain": "instagram.com",
            "expectedEffectiveRevision": [
                "preferencesRevision": 0, "consentRevision": 1, "filterRevision": 1,
                "decisionSettingsRevision": 0, "modelGeneration": 1, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-050", "counter": 1], "sequence": 1,
                "visible": ["ig:s1:p:999001:1"], "below": [],
            ],
            "items": [
                [
                    "itemId": "ig:s1:p:999001:1", "sightingId": "sg-1", "contentRevision": 1,
                    "domBindingId": "b-1", "remainingMs": 4000, "isVisible": true,
                    "item": [
                        "stateText": sentinel, "itemDigest": String(repeating: "a", count: 64),
                        "contextRevision": 1, "normalizationRevision": 1,
                    ],
                ]
            ],
        ]
    }

    /// @task-050 @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20270101-04 @entry-platform-apple-ios-20270101-03
    @Test("050 B3 B4 B5 A2: PreInferenceFixtureBridgeStub preserves withdrawal and isolation")
    func preInferenceStubPreservesWithdrawalAndBidirectionalIsolation() throws {
        let dir = try UnpolarIOSSettingsTests.makeTempDir("050-ios-lifecycle")
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarIOSSettingsTests.makeDocs()
        let catalog = try Self.loadBundledCatalog()
        let profileA = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: UUID()
        )
        let profileB = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: UUID()
        )
        let handler = try PreInferenceFixtureBridgeStub.makeBridgeHandler(
            currentDocuments: docs, catalog: catalog, appGroupOverride: dir
        )

        let logStart = Date()
        Logger(subsystem: "app.unpolar.test", category: "a2-probe").notice("a2-probe-ios-active")
        let activeSentinel = "SYNTHETIC_050_IOS_ACTIVE_SECRET"
        let activeBatchReply = handler.handleSafariMessageObject(
            Self.itemBatch050(requestId: "req-050-ios-active", sentinel: activeSentinel),
            sender: profileA
        )
        #expect(activeBatchReply["type"] as? String == "ItemBatchResponse")
        #expect(activeBatchReply["stateTransition"] as? String == nil)
        let activeResults = try #require(activeBatchReply["results"] as? [[String: Any]])
        let activeDecision = try #require(activeResults.first?["decision"] as? [String: Any])
        #expect(activeDecision["reason"] as? String == "unavailable")

        try Self.assertIOSProfileIsolation(handler: handler, profileA: profileA, profileB: profileB)

        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        _ = try stores.consentAuthority(currentDocuments: docs)
            .withdraw(recordedAtUtc: "2027-01-01T12:00:00Z", appVersion: "0.1.0").get()
        let restarted = try PreInferenceFixtureBridgeStub.makeBridgeHandler(
            currentDocuments: docs, catalog: catalog, appGroupOverride: dir
        )
        try Self.assertIOSWithdrawalAndRedactedDiag(
            handler: restarted,
            profiles: [profileA, profileB],
            logStart: logStart,
            activeSentinel: activeSentinel,
            activeBatchReply: activeBatchReply
        )
    }
}

extension UnpolarIOSBundledSitesTests {
    private static func assertIOSProfileIsolation(
        handler: NativeBridgeHandler,
        profileA: NativeBridgeSenderContext,
        profileB: NativeBridgeSenderContext
    ) throws {
        let xRevoked = handler.handleSafariMessageObject(
            Self.statusReq("req-050-ios-b4", xAccess: "notGranted"), sender: profileA
        )
        let revSites = try #require(xRevoked["sites"] as? [[String: Any]])
        let xKind =
            (revSites.first { $0["siteId"] as? String == "x" }?["status"] as? [String: Any])?["kind"]
        let igKind =
            (revSites.first { $0["siteId"] as? String == "instagram" }?["status"] as? [String: Any])?["kind"]
        #expect(xKind as? String == "needsSafariAccess" && igKind as? String == "on")

        let degHealth: [String: Any] = ["kind": "degraded", "reason": "extractionBroken"]
        let peerReply = handler.handleSafariMessageObject(
            Self.statusReq("req-050-ios-b3-iso", igHealth: degHealth), sender: profileB
        )
        let isoSites = try #require(peerReply["sites"] as? [[String: Any]])
        let peerX =
            (isoSites.first { $0["siteId"] as? String == "x" }?["status"] as? [String: Any])?["kind"]
        let peerIg =
            (isoSites.first { $0["siteId"] as? String == "instagram" }?["status"] as? [String: Any])?["kind"]
        #expect(peerX as? String == "on" && peerIg as? String == "degraded")
    }

    private static func assertIOSWithdrawalAndRedactedDiag(
        handler: NativeBridgeHandler,
        profiles: [NativeBridgeSenderContext],
        logStart: Date,
        activeSentinel: String,
        activeBatchReply: [String: Any]
    ) throws {
        for (idx, profile) in profiles.enumerated() {
            let withdrawn = handler.handleSafariMessageObject(
                Self.statusReq("req-050-ios-b3-\(idx)"), sender: profile
            )
            #expect(withdrawn["consentStatus"] as? String == "missing")
            let wdSites = try #require(withdrawn["sites"] as? [[String: Any]])
            #expect(
                wdSites.allSatisfy {
                    ($0["status"] as? [String: Any])?["reason"] as? String == "agreementMissing"
                })
        }
        let sentinel = "SYNTHETIC_050_IOS_NATIVE_SECRET"
        let batchReply = handler.handleSafariMessageObject(
            Self.itemBatch050(requestId: "req-050-ios-stale", sentinel: sentinel),
            sender: profiles[1]
        )
        let badReq: [String: Any] = [
            "schemaVersion": "1.0.0", "requestId": "req-050-bad",
            "type": "ItemBatch", "items": sentinel,
        ]
        let malformedReply = handler.handleSafariMessageObject(badReq, sender: profiles[1])
        let diagData = try JSONSerialization.data(
            withJSONObject: ["active": activeBatchReply, "batch": batchReply, "err": malformedReply]
        )
        let diagJSON = try #require(String(bytes: diagData, encoding: .utf8))
        let logStore = try OSLogStore(scope: .currentProcessIdentifier)
        let nativeLogs = try logStore.getEntries(at: logStore.position(date: logStart))
            .map(\.composedMessage).joined(separator: "\n")
        #expect(nativeLogs.contains("a2-probe-ios-active"))
        let diagText = diagJSON + String(describing: malformedReply) + nativeLogs
        #expect(batchReply["stateTransition"] as? String == "stopAndReveal")
        #expect(
            !diagText.contains(activeSentinel) && !diagText.contains(sentinel)
                && !diagText.contains("stateText")
        )
    }
}

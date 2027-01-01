import Foundation
import Testing
import os

@testable import UnpolarIOS

/// End-to-end iOS `ExtensionInferenceRuntime` + `SiteStatusNativeBridgeEffectSink` + `NativeBridgeHandler`
/// tests (`072a`, B3-B5) over canonical CON-01 wire JSON.
/// @task-072a @REQ-LOCAL-INFERENCE @entry-platform-apple-20270101-01 @entry-platform-apple-ios-20270101-01
@Suite("Unpolar iOS engine port and extension runtime @task-072a @REQ-LOCAL-INFERENCE")
struct UnpolarIOSEnginePortTests {
    private static let artifactSha = String(repeating: "a", count: 64)
    private static let runtimeSha = String(repeating: "1", count: 64)
    private static let tokenizerSha = String(repeating: "3", count: 64)
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private struct BatchItemSpec {
        let itemId: String
        let text: String
        let digestHex: String
        let remainingMs: Int
    }

    private struct TestHarness {
        let dir: URL
        let stores: UnpolarR1Stores
        let catalog: UnpolarAppComposition.Catalog
        let descriptor: UnpolarAppComposition.BundledDescriptor
        let runtime: ExtensionInferenceRuntime
        let handler: NativeBridgeHandler
        let consentRev: Int64
        let askCalls: OSAllocatedUnfairLock<Int>
        let simulatedDecodeCostMs: OSAllocatedUnfairLock<Int64>
    }

    @Test(
        "B3 iOS handler refuses un-prepared stamp and maps nothing until prepared @task-072a @REQ-LOCAL-INFERENCE"
    )
    func iosHandlerRefusesUnpreparedStampAndServesMobileBatch() throws {
        let harness = try makeHarness("b3-b4")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        try verifyUnpreparedRefusal(harness: harness)
        try UnpolarAppComposition.writePreparedStamp(for: harness.descriptor, into: harness.stores)
        let warmupResp = try send(
            harness.handler, makeWarmupDict(id: "req-warmup-1", consentRev: harness.consentRev)
        )
        #expect((warmupResp["readiness"] as? [String: Any])?["kind"] as? String == "ready")
        #expect(harness.runtime.isEngineLoaded)

        let twoItems = [
            BatchItemSpec(
                itemId: "p1", text: "BUY NOW offer", digestHex: String(repeating: "1", count: 64),
                remainingMs: 5000
            ),
            BatchItemSpec(
                itemId: "p2", text: "Calm weather", digestHex: String(repeating: "2", count: 64),
                remainingMs: 5000
            ),
        ]
        let batch1 = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-1", consentRev: harness.consentRev, decisionRev: 0, items: twoItems,
                prefetchedDelta: 2
            )
        )
        let resultsOne = batch1["results"] as? [[String: Any]] ?? []
        #expect(resultsOne.count == 2)
        #expect((resultsOne[0]["decision"] as? [String: Any])?["kind"] as? String == "covered")
        #expect((resultsOne[1]["decision"] as? [String: Any])?["reason"] as? String == "deferred")
        #expect(harness.askCalls.withLock { $0 } == 1)

        let batch2 = try send(
            harness.handler,
            makeBatchDict(id: "req-batch-2", consentRev: harness.consentRev, decisionRev: 0, items: twoItems)
        )
        let resultsTwo = batch2["results"] as? [[String: Any]] ?? []
        #expect((resultsTwo[0]["decision"] as? [String: Any])?["kind"] as? String == "covered")
        #expect((resultsTwo[1]["decision"] as? [String: Any])?["kind"] as? String == "visible")
        #expect(harness.askCalls.withLock { $0 } == 2)

        // All-cache-hit fast path serves cached decisions even when the engine is unloaded (zero load/decode!).
        harness.runtime.engine.unload()
        #expect(!harness.runtime.isEngineLoaded)
        let batch3 = try send(
            harness.handler,
            makeBatchDict(id: "req-batch-3", consentRev: harness.consentRev, decisionRev: 0, items: twoItems)
        )
        let resultsThree = batch3["results"] as? [[String: Any]] ?? []
        #expect((resultsThree[0]["decision"] as? [String: Any])?["kind"] as? String == "covered")
        #expect((resultsThree[1]["decision"] as? [String: Any])?["kind"] as? String == "visible")
        #expect(!harness.runtime.isEngineLoaded)
        #expect(harness.askCalls.withLock { $0 } == 2)
    }

    @Test("B5 iOS lateCacheOnly, predictive drop, dimWhenReady, and stale-revision delta discard @task-072a")
    func iosLateCacheOnlyPredictiveDropDimWhenReadyAndStats() throws {
        let harness = try makeHarness("b5-late")
        defer { try? FileManager.default.removeItem(at: harness.dir) }
        try UnpolarAppComposition.writePreparedStamp(for: harness.descriptor, into: harness.stores)

        harness.simulatedDecodeCostMs.withLock { $0 = 600 }
        let digestFour = String(repeating: "4", count: 64)
        try verifyLateCacheOnlyAndPredictiveDrop(harness: harness, digestFour: digestFour)

        let patch = UnpolarAppComposition.DecisionSettingsPatch(
            dimWhenReady: true, classificationCapPerMinute: 10, cacheEntries: 500, expectedRevision: 0
        )
        let decRev = try #require(
            UnpolarAppComposition.updateDecisionSettings(
                stores: harness.stores, catalog: harness.catalog, patch: patch)
        )
        let dimItem = BatchItemSpec(
            itemId: "p4", text: "BUY NOW dim", digestHex: digestFour, remainingMs: 200)
        let batchDim = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-dim", consentRev: harness.consentRev, decisionRev: decRev, items: [dimItem])
        )
        #expect(firstDecision(batchDim)?["kind"] as? String == "covered")

        let staleItem = BatchItemSpec(
            itemId: "p5", text: "Stale", digestHex: String(repeating: "5", count: 64), remainingMs: 5000
        )
        let staleBatch = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-stale",
                consentRev: harness.consentRev,
                decisionRev: 0,
                items: [staleItem],
                prefetchedDelta: 99
            )
        )
        #expect(staleBatch["stateTransition"] as? String == "stopAndReveal")
        let windowResp = try send(harness.handler, makeWindowDict(id: "req-window-delta", delta: 77))
        #expect(windowResp["type"] as? String == "WindowAck")
        try verifyFlushedLateStats(harness: harness)
    }

    @Test("B3 cold-load consent withdrawal stops batch and stale Warmup skips load @task-072a")
    func coldLoadConsentWithdrawalStopsBatchBeforeDecode() throws {
        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let harness = try makeHarness("coldrevoke") { stores in
            _ = stores.consentAuthority(currentDocuments: docs)
                .withdraw(recordedAtUtc: "2027-01-01T00:00:05Z", appVersion: "0.1.0")
        }
        defer { try? FileManager.default.removeItem(at: harness.dir) }
        try UnpolarAppComposition.writePreparedStamp(for: harness.descriptor, into: harness.stores)

        let staleWarmup = try send(
            harness.handler, makeWarmupDict(id: "req-warmup-stale", consentRev: harness.consentRev + 5)
        )
        #expect(!harness.runtime.isEngineLoaded)
        #expect((staleWarmup["readiness"] as? [String: Any])?["kind"] as? String == "ready")

        let item = BatchItemSpec(
            itemId: "p-rev", text: "BUY NOW", digestHex: Self.artifactSha, remainingMs: 5000)
        let resp = try send(
            harness.handler,
            makeBatchDict(
                id: "req-cold-revoke", consentRev: harness.consentRev, decisionRev: 0, items: [item])
        )
        #expect(resp["stateTransition"] as? String == "stopAndReveal")
        #expect(firstDecision(resp)?["reason"] as? String == "staleRevision")
        #expect(harness.askCalls.withLock { $0 } == 0)
    }

    @Test("B3 Safari update journey: routine build keeps filtering, stamp change pauses @task-072a")
    func safariUpdateJourneyRoutineVsStampChangeAndRecovery() throws {
        let harness = try makeHarness("b3-upgrade")
        defer { try? FileManager.default.removeItem(at: harness.dir) }
        try UnpolarAppComposition.writePreparedStamp(for: harness.descriptor, into: harness.stores)
        let item = BatchItemSpec(
            itemId: "p-up", text: "BUY NOW", digestHex: Self.artifactSha, remainingMs: 5000)

        do {
            let build2 = try makeSiblingHandler(
                stores: harness.stores, catalog: harness.catalog, descriptor: harness.descriptor)
            let b2Status = try send(build2, makeGetSiteStatusDict(id: "req-b2-status"))
            #expect((b2Status["modelReadiness"] as? [String: Any])?["kind"] as? String == "ready")
            let b2Batch = try send(
                build2,
                makeBatchDict(
                    id: "req-b2-batch", consentRev: harness.consentRev, decisionRev: 0, items: [item]))
            #expect(firstDecision(b2Batch)?["kind"] as? String == "covered")
        }

        let bumpedDesc = try UnpolarAppComposition.makeSyntheticBundledDescriptor(
            artifactDigest: try UnpolarAppComposition.Digest(String(repeating: "b", count: 64)),
            runtimeBinaryDigest: try UnpolarAppComposition.Digest(Self.runtimeSha),
            tokenizerDigest: try UnpolarAppComposition.Digest(Self.tokenizerSha)
        )
        let build3 = try makeSiblingHandler(
            stores: harness.stores, catalog: harness.catalog, descriptor: bumpedDesc)
        let b3Status = try send(build3, makeGetSiteStatusDict(id: "req-b3-status"))
        #expect((b3Status["modelReadiness"] as? [String: Any])?["kind"] as? String == "needsPreparation")
        let b3Batch = try send(
            build3,
            makeBatchDict(id: "req-b3-batch", consentRev: harness.consentRev, decisionRev: 0, items: [item]))
        #expect(b3Batch["stateTransition"] as? String == "stopAndReveal")
        #expect(firstDecision(b3Batch)?["reason"] as? String == "unavailable")

        try UnpolarAppComposition.writePreparedStamp(
            for: bumpedDesc, into: harness.stores, revision: 2, expectedRevision: 1)
        let okStatus = try send(build3, makeGetSiteStatusDict(id: "req-b3-ok-status"))
        #expect((okStatus["modelReadiness"] as? [String: Any])?["kind"] as? String == "ready")
        let okBatch = try send(
            build3,
            makeBatchDict(
                id: "req-b3-ok-batch", consentRev: harness.consentRev, decisionRev: 0, items: [item]))
        #expect(firstDecision(okBatch)?["kind"] as? String == "covered")
    }
}

extension UnpolarIOSEnginePortTests {
    private func verifyUnpreparedRefusal(harness: TestHarness) throws {
        let statusBefore = try send(harness.handler, makeGetSiteStatusDict(id: "req-status-before"))
        #expect((statusBefore["modelReadiness"] as? [String: Any])?["kind"] as? String == "needsPreparation")
        let item = BatchItemSpec(
            itemId: "p1", text: "BUY NOW", digestHex: Self.artifactSha, remainingMs: 5000)
        let batchBefore = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-before", consentRev: harness.consentRev, decisionRev: 0, items: [item])
        )
        #expect(firstDecision(batchBefore)?["reason"] as? String == "unavailable")
        #expect(batchBefore["stateTransition"] as? String == "stopAndReveal")
        #expect(!harness.runtime.isEngineLoaded)
        #expect(harness.askCalls.withLock { $0 } == 0)
    }

    private func verifyLateCacheOnlyAndPredictiveDrop(harness: TestHarness, digestFour: String) throws {
        let slowItem = BatchItemSpec(
            itemId: "p3", text: "BUY NOW slow", digestHex: String(repeating: "3", count: 64), remainingMs: 400
        )
        let batchLate = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-late", consentRev: harness.consentRev, decisionRev: 0, items: [slowItem],
                prefetchedDelta: 2
            )
        )
        #expect(firstDecision(batchLate)?["reason"] as? String == "lateCacheOnly")

        let asksBeforeDrop = harness.askCalls.withLock { $0 }
        let dropItem = BatchItemSpec(
            itemId: "p4", text: "BUY NOW drop", digestHex: digestFour, remainingMs: 200)
        let batchDrop = try send(
            harness.handler,
            makeBatchDict(
                id: "req-batch-drop", consentRev: harness.consentRev, decisionRev: 0, items: [dropItem])
        )
        #expect(firstDecision(batchDrop)?["reason"] as? String == "expired")
        #expect(harness.askCalls.withLock { $0 } == asksBeforeDrop)
    }

    private func firstDecision(_ response: [String: Any]) -> [String: Any]? {
        ((response["results"] as? [[String: Any]])?.first)?["decision"] as? [String: Any]
    }

    private func verifyFlushedLateStats(harness: TestHarness) throws {
        _ = harness.runtime.flushStatsNow()
        guard
            case .success(.present(let stats)) = harness.stores.filterSettings.inferenceStats.read(
                generation: 0)
        else {
            Issue.record("Expected flushed stats g0")
            return
        }
        #expect(stats.prefetchedEnteredViewportCount == 2)
        #expect(stats.expiredBeforeStartCount == 1)
        #expect(stats.lateCacheOnlyCount == 1)
        #expect(stats.lateDimmedCount == 1)
    }

    private func makeCatalog() throws -> UnpolarAppComposition.Catalog {
        let domain = try UnpolarAppComposition.Domain("x.com")
        let match = try UnpolarAppComposition.CatalogMatch(
            pattern: "https://x.com/*", registrableDomain: domain, canonicalDomain: domain
        )
        let xSite = try UnpolarAppComposition.CatalogEntry(
            siteId: try UnpolarAppComposition.SiteIdentifier("x"), name: "X", matches: [match],
            reads: ["posts"]
        )
        return try UnpolarAppComposition.Catalog(sites: [xSite])
    }

    private func makeRuntime(
        stores: UnpolarR1Stores,
        descriptor: UnpolarAppComposition.BundledDescriptor,
        askCalls: OSAllocatedUnfairLock<Int>,
        costMs: OSAllocatedUnfairLock<Int64>,
        onLoadHook: @escaping @Sendable (UnpolarR1Stores) -> Void = { _ in }
    ) throws -> ExtensionInferenceRuntime {
        let clockMs = OSAllocatedUnfairLock<Int64>(initialState: 10_000)
        let filterSpec = try UnpolarAppComposition.makeActiveFilterQuestionSpec(
            .init(
                filterId: "f-promo",
                questionId: "q-promo",
                question: "Hide promotional content?",
                answers: ["Yes", "No"],
                digestHex: String(repeating: "c", count: 64),
                hidingAnswerIndices: [0]
            )
        )
        let engine = UnpolarAppComposition.makeDeterministicExtensionEngine(
            descriptorProvider: { descriptor },
            stampStore: stores.preparationStamp,
            onLoad: {
                onLoadHook(stores)
                return .ready
            },
            onAsk: { text, _ in
                askCalls.withLock { $0 += 1 }
                let cost = costMs.withLock { $0 }
                clockMs.withLock { $0 += cost }
                return text.contains("BUY NOW") ? [0.92, 0.08] : [0.10, 0.90]
            }
        )
        let config = ExtensionInferenceRuntimeConfig(
            isMobilePlatform: true,
            warmupTimeoutMs: 3_000,
            maxQuestionsPerItem: 3,
            maxStateTokens: 600,
            installProcessHooks: false
        )
        return ExtensionInferenceRuntime(
            engine: engine,
            statsAccumulator: UnpolarAppComposition.StatsAccumulator(
                store: stores.filterSettings.inferenceStats,
                policy: UnpolarAppComposition.StatsFlushPolicy(minIntervalSeconds: 30.0, minEvents: 2)
            ),
            config: config,
            questionProvider: { _, _, _ in [filterSpec] },
            clockMs: { clockMs.withLock { $0 } }
        )
    }

    private func makeHarness(
        _ label: String,
        onLoadHook: @escaping @Sendable (UnpolarR1Stores) -> Void = { _ in }
    ) throws -> TestHarness {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-072a-\(label)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let catalog = try makeCatalog()
        let descriptor = try UnpolarAppComposition.makeSyntheticBundledDescriptor(
            artifactDigest: try UnpolarAppComposition.Digest(Self.artifactSha),
            runtimeBinaryDigest: try UnpolarAppComposition.Digest(Self.runtimeSha),
            tokenizerDigest: try UnpolarAppComposition.Digest(Self.tokenizerSha)
        )
        let askCalls = OSAllocatedUnfairLock(initialState: 0)
        let costMs = OSAllocatedUnfairLock<Int64>(initialState: 100)
        let runtime = try makeRuntime(
            stores: stores, descriptor: descriptor, askCalls: askCalls, costMs: costMs,
            onLoadHook: onLoadHook
        )
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: stores.consentAuthority(currentDocuments: docs),
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            modelReadinessProvider: { runtime.currentModelReadiness() },
            modelGenerationProvider: { 0 },
            filterStores: stores.filterSettings,
            extensionRuntime: runtime
        )
        let consentToken = try stores.consentAuthority(currentDocuments: docs)
            .accept(recordedAtUtc: "2027-01-01T00:00:00Z", appVersion: "0.1.0").get()
        return TestHarness(
            dir: dir,
            stores: stores,
            catalog: catalog,
            descriptor: descriptor,
            runtime: runtime,
            handler: NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary),
            consentRev: consentToken.consentRevision,
            askCalls: askCalls,
            simulatedDecodeCostMs: costMs
        )
    }

    private func send(_ handler: NativeBridgeHandler, _ obj: [String: Any]) throws -> [String: Any] {
        let data = try JSONSerialization.data(withJSONObject: obj, options: [])
        let outcome = handler.handle(utf8Bytes: Array(data), sender: Self.sender)
        #expect(outcome.isValidCon01Reply)
        return NativeBridgeHandler.encodeOutcomeForSafari(outcome)
    }

    private func makeSiblingHandler(
        stores: UnpolarR1Stores,
        catalog: UnpolarAppComposition.Catalog,
        descriptor: UnpolarAppComposition.BundledDescriptor
    ) throws -> NativeBridgeHandler {
        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let runtime = try makeRuntime(
            stores: stores,
            descriptor: descriptor,
            askCalls: OSAllocatedUnfairLock(initialState: 0),
            costMs: OSAllocatedUnfairLock<Int64>(initialState: 50)
        )
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: stores.consentAuthority(currentDocuments: docs),
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            modelReadinessProvider: { runtime.currentModelReadiness() },
            modelGenerationProvider: { 0 },
            filterStores: stores.filterSettings,
            extensionRuntime: runtime
        )
        return NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
    }

    private func makeWindowDict(id: String, delta: Int) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "Window",
            "window": [
                "token": ["instanceId": "bg-ios", "counter": 2],
                "sequence": 1,
                "visible": ["s-1"],
                "below": [],
            ],
            "prefetchedEnteredViewportDelta": delta,
        ]
    }

    private func makeGetSiteStatusDict(id: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "x", "access": "granted"]],
            "pluginHealth": [["siteId": "x", "health": ["kind": "ok"]]],
        ]
    }

    private func makeWarmupDict(id: String, consentRev: Int64) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "Warmup",
            "token": ["instanceId": "bg-ios", "counter": 1],
            "expectedEffectiveRevision": [
                "preferencesRevision": 0,
                "consentRevision": consentRev,
                "filterRevision": 0,
                "decisionSettingsRevision": 0,
                "modelGeneration": 0,
                "importedSiteRevision": 0,
            ],
            "platform": "ios",
            "warmupTimeoutMs": 3000,
        ]
    }

    private func makeBatchDict(
        id: String,
        consentRev: Int64,
        decisionRev: Int64,
        items: [BatchItemSpec],
        prefetchedDelta: Int = 0
    ) -> [String: Any] {
        let wireItems: [[String: Any]] = items.enumerated().map { idx, spec in
            [
                "itemId": spec.itemId,
                "sightingId": "s-\(idx + 1)",
                "contentRevision": 1,
                "domBindingId": "dom-\(idx + 1)",
                "remainingMs": spec.remainingMs,
                "isVisible": true,
                "item": [
                    "stateText": spec.text,
                    "itemDigest": spec.digestHex,
                    "contextRevision": 1,
                    "normalizationRevision": 1,
                ],
            ]
        }
        var dict: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": ["r1.inference.core", "r1.window.piggyback"],
            "requestId": id,
            "type": "ItemBatch",
            "token": ["instanceId": "bg-ios", "counter": 1],
            "siteId": "x",
            "domain": "x.com",
            "expectedEffectiveRevision": [
                "preferencesRevision": 0,
                "consentRevision": consentRev,
                "filterRevision": 0,
                "decisionSettingsRevision": decisionRev,
                "modelGeneration": 0,
                "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-ios", "counter": 1],
                "sequence": 1,
                "visible": items.indices.map { "s-\($0 + 1)" },
                "below": [],
            ],
            "items": wireItems,
        ]
        if prefetchedDelta > 0 { dict["prefetchedEnteredViewportDelta"] = prefetchedDelta }
        return dict
    }
}

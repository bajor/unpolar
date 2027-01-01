import Foundation
import Testing
import os

@testable import UnpolarMacOS

/// End-to-end macOS `ExtensionInferenceRuntime` + `SiteStatusNativeBridgeEffectSink` + `NativeBridgeHandler`
/// tests (`072a`, B3-B5) over canonical CON-01 wire JSON.
/// @task-072a @REQ-LOCAL-INFERENCE @entry-platform-apple-20270101-01 @entry-platform-apple-macos-20270101-01
@Suite("Unpolar macOS engine port and extension runtime @task-072a @REQ-LOCAL-INFERENCE")
struct UnpolarMacOSEnginePortTests {
    private static let artifactSha = String(repeating: "a", count: 64)
    private static let runtimeSha = String(repeating: "1", count: 64)
    private static let tokenizerSha = String(repeating: "3", count: 64)
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private struct BatchItemSpec {
        let itemId: String
        let sighting: String
        let dom: String
        let text: String
        let digest: String
    }

    private struct TestHarness {
        let dir: URL
        let handler: NativeBridgeHandler
        let consentRev: Int64
        let decRev: Int64
    }

    @Test("B5 macOS classificationCapPerMinute capReached and cache hits @task-072a @REQ-LOCAL-INFERENCE")
    func macosCapReachedAndCacheHits() throws {
        let harness = try makeHarness("cap")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        let firstDigest = String(repeating: "a", count: 64)
        for idx in 0..<10 {
            let digest = idx == 0 ? firstDigest : String(format: "%064x", idx + 1)
            let spec = BatchItemSpec(
                itemId: "p-\(idx)",
                sighting: "s-\(idx)",
                dom: "d-\(idx)",
                text: idx == 0 ? "SPAM offer" : "Regular post \(idx)",
                digest: digest
            )
            let resp = try send(
                harness.handler,
                makeBatchDict(id: "req-mac-\(idx)", harness: harness, seq: idx + 1, items: [spec])
            )
            let dec = ((resp["results"] as? [[String: Any]])?.first)?["decision"] as? [String: Any]
            #expect(dec?["kind"] as? String == (idx == 0 ? "covered" : "visible"))
        }

        let cachedItem = BatchItemSpec(
            itemId: "p-0", sighting: "s-hit", dom: "d-hit", text: "SPAM offer", digest: firstDigest
        )
        let eleventhItem = BatchItemSpec(
            itemId: "p-11",
            sighting: "s-cap",
            dom: "d-cap",
            text: "Uncached 11th post",
            digest: String(repeating: "f", count: 64)
        )
        let capResp = try send(
            harness.handler,
            makeBatchDict(id: "req-mac-cap", harness: harness, seq: 20, items: [cachedItem, eleventhItem])
        )
        let capResults = capResp["results"] as? [[String: Any]] ?? []
        #expect(capResults.count == 2)
        #expect((capResults[0]["decision"] as? [String: Any])?["kind"] as? String == "covered")
        #expect((capResults[1]["decision"] as? [String: Any])?["reason"] as? String == "capReached")
    }

    @Test("B5 macOS Supersede updates token outside inference queue and rejects stale token @task-072a")
    func macosSupersedeControlNonBlocking() throws {
        let harness = try makeHarness("sup")
        defer { try? FileManager.default.removeItem(at: harness.dir) }

        let supResp = try send(
            harness.handler,
            [
                "schemaVersion": "1.0.0",
                "requiredCapabilities": [],
                "requestId": "req-sup",
                "type": "Supersede",
                "token": ["instanceId": "bg-mac", "counter": 2],
            ]
        )
        #expect(supResp["type"] as? String == "SupersedeAck")

        let staleSpec = BatchItemSpec(
            itemId: "p-old",
            sighting: "s-old",
            dom: "d-old",
            text: "Superseded post",
            digest: String(repeating: "e", count: 64)
        )
        let supBatch = try send(
            harness.handler,
            makeBatchDict(
                id: "req-mac-sup-batch", harness: harness, seq: 21, tokenCounter: 1, items: [staleSpec])
        )
        let supDec = ((supBatch["results"] as? [[String: Any]])?.first)?["decision"] as? [String: Any]
        #expect(supDec?["reason"] as? String == "superseded")
    }
}

extension UnpolarMacOSEnginePortTests {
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
        descriptor: UnpolarAppComposition.BundledDescriptor
    ) throws -> ExtensionInferenceRuntime {
        let clockMs = OSAllocatedUnfairLock<Int64>(initialState: 1_000)
        let filterSpec = try UnpolarAppComposition.makeActiveFilterQuestionSpec(
            .init(
                filterId: "f-spam",
                questionId: "q-spam",
                question: "Spam?",
                answers: ["Yes", "No"],
                digestHex: String(repeating: "d", count: 64),
                hidingAnswerIndices: [0]
            )
        )
        let engine = UnpolarAppComposition.makeDeterministicExtensionEngine(
            descriptorProvider: { descriptor },
            stampStore: stores.preparationStamp,
            onAsk: { text, _ in
                clockMs.withLock { $0 += 20 }
                return text.contains("SPAM") ? [0.95, 0.05] : [0.05, 0.95]
            }
        )
        return ExtensionInferenceRuntime(
            engine: engine,
            statsAccumulator: UnpolarAppComposition.StatsAccumulator(
                store: stores.filterSettings.inferenceStats),
            config: ExtensionInferenceRuntimeConfig(
                isMobilePlatform: false,
                warmupTimeoutMs: 15_000,
                maxQuestionsPerItem: 9,
                maxStateTokens: 1_500,
                installProcessHooks: false
            ),
            questionProvider: { _, _, _ in [filterSpec] },
            clockMs: { clockMs.withLock { $0 } }
        )
    }

    private func makeHarness(_ label: String) throws -> TestHarness {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-072a-\(label)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let docs = UnpolarAppComposition.defaultR1AgreementDocuments()
        let catalog = try makeCatalog()
        let descriptor = try UnpolarAppComposition.makeSyntheticBundledDescriptor(
            artifactDigest: try UnpolarAppComposition.Digest(Self.artifactSha),
            runtimeBinaryDigest: try UnpolarAppComposition.Digest(Self.runtimeSha),
            tokenizerDigest: try UnpolarAppComposition.Digest(Self.tokenizerSha)
        )
        let consentAuth = stores.consentAuthority(currentDocuments: docs)
        let token = try consentAuth.accept(recordedAtUtc: "2027-01-01T00:00:00Z", appVersion: "0.1.0").get()
        try UnpolarAppComposition.writePreparedStamp(for: descriptor, into: stores)
        let patch = UnpolarAppComposition.DecisionSettingsPatch(
            dimWhenReady: false, classificationCapPerMinute: 10, cacheEntries: 500, expectedRevision: 0
        )
        let decRev = try #require(
            UnpolarAppComposition.updateDecisionSettings(stores: stores, catalog: catalog, patch: patch)
        )
        let runtime = try makeRuntime(stores: stores, descriptor: descriptor)
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: consentAuth,
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            modelReadinessProvider: { runtime.currentModelReadiness() },
            modelGenerationProvider: { 0 },
            filterStores: stores.filterSettings,
            extensionRuntime: runtime
        )
        return TestHarness(
            dir: dir,
            handler: NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary),
            consentRev: token.consentRevision,
            decRev: decRev
        )
    }

    private func send(_ handler: NativeBridgeHandler, _ obj: [String: Any]) throws -> [String: Any] {
        let data = try JSONSerialization.data(withJSONObject: obj, options: [])
        let outcome = handler.handle(utf8Bytes: Array(data), sender: Self.sender)
        #expect(outcome.isValidCon01Reply)
        return NativeBridgeHandler.encodeOutcomeForSafari(outcome)
    }

    private func makeBatchDict(
        id: String,
        harness: TestHarness,
        seq: Int,
        tokenCounter: Int = 1,
        items: [BatchItemSpec]
    ) -> [String: Any] {
        let wireItems: [[String: Any]] = items.map { spec in
            [
                "itemId": spec.itemId,
                "sightingId": spec.sighting,
                "contentRevision": 1,
                "domBindingId": spec.dom,
                "remainingMs": 5000,
                "isVisible": true,
                "item": [
                    "stateText": spec.text,
                    "itemDigest": spec.digest,
                    "contextRevision": 1,
                    "normalizationRevision": 1,
                ],
            ]
        }
        return [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": ["r1.inference.core", "r1.window.piggyback"],
            "requestId": id,
            "type": "ItemBatch",
            "token": ["instanceId": "bg-mac", "counter": tokenCounter],
            "siteId": "x",
            "domain": "x.com",
            "expectedEffectiveRevision": [
                "preferencesRevision": 0,
                "consentRevision": harness.consentRev,
                "filterRevision": 0,
                "decisionSettingsRevision": harness.decRev,
                "modelGeneration": 0,
                "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-mac", "counter": tokenCounter],
                "sequence": seq,
                "visible": items.map(\.sighting),
                "below": [],
            ],
            "items": wireItems,
        ]
    }
}

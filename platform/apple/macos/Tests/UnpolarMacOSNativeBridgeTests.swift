import Foundation
import Testing
import os

@testable import UnpolarMacOS

/// @task-021 @entry-platform-apple-20261224-02 @entry-platform-apple-macos-20261224-03
@Suite("Unpolar macOS native bridge adapter")
struct UnpolarMacOSNativeBridgeTests {
    private static let secretMarker = "SYNTHETIC_MACOS_BRIDGE_SECRET_778899"

    /// @task-021 @REQ-SITE-CHOICE @REQ-NO-COLLECTION
    /// @entry-platform-apple-20261224-02 @entry-platform-apple-macos-20261224-03
    @Test("B1 B2 B3 B5 A1 A3 validates Safari dictionary bridge, deduplication, and redaction")
    func safariBridgeDictionaryValidationAndDeduplication() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "http://127.0.0.1:41973",
            declaredOrigin: "http://127.0.0.1:41973",
            profileIdentifier: UUID()
        )

        let rawStatus: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-macos-1",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "fixture-loopback", "access": "granted"]],
            "pluginHealth": [["siteId": "fixture-loopback", "health": ["kind": "ok"]]],
        ]
        let reply = handler.handleSafariMessageObject(rawStatus, sender: sender)
        #expect(reply["type"] as? String == "GetSiteStatusResponse")
        #expect(reply["requestId"] as? String == "req-macos-1")
        #expect(reply["consentStatus"] as? String == "missing")

        let duplicateReply = handler.handleSafariMessageObject(rawStatus, sender: sender)
        #expect(duplicateReply["bridgeOutcome"] as? String == "rejected")
        #expect(duplicateReply["code"] as? String == "duplicate_request")

        let spoofedSender = try NativeBridgeSenderContext.make(
            trustedOrigin: "http://127.0.0.1:41973",
            declaredOrigin: "https://x.com"
        )
        let spoofedStatus: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-macos-2",
            "type": "GetSiteStatus",
            "safariAccess": [],
            "pluginHealth": [],
        ]
        let spoofedReply = handler.handleSafariMessageObject(spoofedStatus, sender: spoofedSender)
        #expect(spoofedReply["code"] as? String == "origin_mismatch")
        #expect(handler.effectInvocationCount == 1)
    }

    /// @task-021 @REQ-NO-COLLECTION
    /// @entry-platform-apple-20261224-02 @entry-platform-apple-macos-20261224-03
    @Test("B5 A1 rejects unknown operation and unknown JSON key without leaking message text")
    func safariBridgeRejectsUnknownOpAndUnknownKeyWithoutLeaking() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "http://127.0.0.1:41973",
            declaredOrigin: "http://127.0.0.1:41973"
        )
        let arbitrary: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-macos-3",
            "type": Self.secretMarker,
        ]
        let rejected = handler.handleSafariMessageObject(arbitrary, sender: sender)
        #expect(rejected["code"] as? String == "unsupported_operation")
        #expect(!String(describing: rejected).contains(Self.secretMarker))

        let unknownKeyMsg: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-macos-4",
            "type": "GetSiteStatus",
            "safariAccess": [],
            "pluginHealth": [],
            Self.secretMarker: "x",
        ]
        let unknownKeyReply = handler.handleSafariMessageObject(unknownKeyMsg, sender: sender)
        #expect(unknownKeyReply["code"] as? String == "malformed_payload")
        #expect(unknownKeyReply["field"] as? String == "root")
        #expect(!String(describing: unknownKeyReply).contains(Self.secretMarker))
        #expect(handler.effectInvocationCount == 0)
    }

    /// @task-023 @REQ-SITE-CHOICE @entry-platform-apple-20261225-02 @entry-platform-apple-macos-20261225-02
    @Test("B2 B4 A3 Debug lifecycle canary reflects updated durable revision and cleans up zero leftovers")
    func debugLifecycleCanaryReflectsDurableRevisionAndCleansUp() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-023-macos-\(UUID().uuidString)", isDirectory: true
        )
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let sink = LifecycleCanaryNativeBridgeEffectSink(appGroupOverride: tempDir)
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
        let sender = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: nil
        )

        try LifecycleCanaryStore.writeState(
            LifecycleCanaryState(preferencesRevision: 1, siteOn: true, runId: "m1"),
            appGroupOverride: tempDir
        )
        let req1: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-023-mac-1",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "fixture-loopback", "access": "granted"]],
            "pluginHealth": [["siteId": "fixture-loopback", "health": ["kind": "ok"]]],
        ]
        let reply1 = handler.handleSafariMessageObject(req1, sender: sender)
        let rev1 = reply1["effectiveRevision"] as? [String: Any]
        #expect(rev1?["preferencesRevision"] as? Int == 1)

        try LifecycleCanaryStore.writeState(
            LifecycleCanaryState(preferencesRevision: 2, siteOn: false, runId: "m1"),
            appGroupOverride: tempDir
        )
        let req2: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-023-mac-2",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "fixture-loopback", "access": "granted"]],
            "pluginHealth": [["siteId": "fixture-loopback", "health": ["kind": "ok"]]],
        ]
        let reply2 = handler.handleSafariMessageObject(req2, sender: sender)
        let rev2 = reply2["effectiveRevision"] as? [String: Any]
        #expect(rev2?["preferencesRevision"] as? Int == 2)
        #expect(reply2["globalFilteringEnabled"] as? Bool == false)

        let trace = LifecycleCanaryStore.readNativeTrace(appGroupOverride: tempDir)
        #expect(trace.count == 2)
        #expect(LifecycleCanaryStore.cleanup(appGroupOverride: tempDir) == 0)
    }
}

/// @task-032 @REQ-INFORMED-CONSENT @entry-platform-apple-20261227-01 @entry-platform-apple-macos-20261227-01
@Suite("Unpolar macOS consent-gated native bridge @task-032")
struct UnpolarMacOSConsentBridgeTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeDocs() throws -> UnpolarAppComposition.ConsentDocumentSet {
        try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "1", count: 64))
                )
            ]
        )
    }

    private static func statusRequest(_ reqId: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": reqId,
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "x", "access": "granted"]],
            "pluginHealth": [["siteId": "x", "health": ["kind": "ok"]]],
        ]
    }

    @Test("B1-B2: Missing consent pauses with agreementMissing; accepted allows effect @task-032")
    func consentBridgeMissingAndAccepted() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-032-macos-a-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let docsV1 = try Self.makeDocs()
        let appAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docsV1, appGroupOverride: tempDir
        )
        let extAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docsV1, appGroupOverride: tempDir
        )
        let effectCalls = OSAllocatedUnfairLock(initialState: 0)
        let sink = ConsentGatedNativeBridgeEffectSink(authority: extAuth) { request, token, profileId in
            effectCalls.withLock { $0 += 1 }
            return ConsentGatedNativeBridgeEffectSink.inertAuthorizedEffect(
                request, token: token, profileIdentifier: profileId
            )
        }
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)

        let b1Reply = handler.handleSafariMessageObject(
            Self.statusRequest("req-032-mac-b1"), sender: Self.sender)
        #expect(b1Reply["consentStatus"] as? String == "missing")
        let b1Status = (b1Reply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(b1Status?["reason"] as? String == "agreementMissing")
        #expect(effectCalls.withLock { $0 } == 0)

        _ = try appAuth.accept(recordedAtUtc: "2026-12-27T01:00:00Z", appVersion: "0.1.0").get()
        let b2Reply = handler.handleSafariMessageObject(
            Self.statusRequest("req-032-mac-b2"), sender: Self.sender)
        #expect(b2Reply["consentStatus"] as? String == "current")
        #expect(effectCalls.withLock { $0 } == 1)

        let setFilteringObj: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-032-mac-set",
            "type": "SetFiltering",
            "enabled": true,
            "expectedRevision": 0,
        ]
        let setReply = handler.handleSafariMessageObject(setFilteringObj, sender: Self.sender)
        #expect(setReply["committed"] as? Bool == false)
    }

    @Test(
        "B5-B6: Withdrawal refuses stale token revalidation and corrupt file maps to storageError @task-032")
    func consentBridgeRevalidationAndCorruptStorageError() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-032-macos-b-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let docsV1 = try Self.makeDocs()
        let appAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docsV1, appGroupOverride: tempDir
        )
        let extAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docsV1, appGroupOverride: tempDir
        )
        let effectCalls = OSAllocatedUnfairLock(initialState: 0)
        let sink = ConsentGatedNativeBridgeEffectSink(authority: extAuth) { request, token, profileId in
            effectCalls.withLock { $0 += 1 }
            return ConsentGatedNativeBridgeEffectSink.inertAuthorizedEffect(
                request, token: token, profileIdentifier: profileId
            )
        }
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)

        let token = try appAuth.accept(recordedAtUtc: "2026-12-27T01:00:00Z", appVersion: "0.1.0").get()
        _ = try appAuth.withdraw(recordedAtUtc: "2026-12-27T01:02:00Z", appVersion: "0.1.0").get()
        let b6Reply = sink.executeRevalidatedSafariMessageObject(
            Self.statusRequest("req-032-mac-b6"), token: token
        )
        #expect(b6Reply["consentStatus"] as? String == "missing")
        #expect(effectCalls.withLock { $0 } == 0)

        let sensitiveDir = tempDir.appendingPathComponent(
            UnpolarAppComposition.ConsentStoreSchema.subdirectoryName, isDirectory: true
        )
        let activeRecord = try #require(
            FileManager.default.contentsOfDirectory(at: sensitiveDir, includingPropertiesForKeys: nil)
                .filter {
                    $0.lastPathComponent.hasPrefix("consent-record.v1.r") && $0.pathExtension == "json"
                }
                .sorted { $0.lastPathComponent < $1.lastPathComponent }
                .last
        )
        try Data("{corrupt".utf8).write(to: activeRecord)
        let b5Reply = handler.handleSafariMessageObject(
            Self.statusRequest("req-032-mac-b5"), sender: Self.sender)
        let b5Status = (b5Reply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(b5Status?["reason"] as? String == "storageError")
    }
}

/// @task-038 @REQ-SITE-CHOICE @entry-platform-apple-20261227-03 @entry-platform-apple-macos-20261227-02
@Suite("Unpolar macOS preference revisions and site status bridge @task-038")
struct UnpolarMacOSPreferencesBridgeTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeFixtureCatalog() throws -> UnpolarAppComposition.Catalog {
        let domainA = try UnpolarAppComposition.Domain("alpha.example")
        return try UnpolarAppComposition.Catalog(sites: [
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("alpha"),
                name: "Alpha",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://alpha.example/*",
                        registrableDomain: domainA,
                        canonicalDomain: domainA
                    )
                ],
                reads: ["post text"]
            )
        ])
    }

    private static func makeDocs() throws -> UnpolarAppComposition.ConsentDocumentSet {
        try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "1", count: 64))
                )
            ]
        )
    }

    private static func statusReq(_ reqId: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": reqId,
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "alpha", "access": "granted"]],
            "pluginHealth": [["siteId": "alpha", "health": ["kind": "ok"]]],
        ]
    }

    @Test("B1 B5 B8: macOS bridge reports needsPreparation, ready, and MarkSeen @task-038")
    func macOSBridgeReportsReadinessAndMarkSeen() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-038-macos-a-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let consentAuth = stores.consentAuthority(currentDocuments: try Self.makeDocs())
        let prefsAuth = stores.preferencesAuthority(catalog: try Self.makeFixtureCatalog())
        _ = try consentAuth.accept(recordedAtUtc: "2026-12-27T12:00:00Z", appVersion: "0.1.0").get()
        let readinessBox = OSAllocatedUnfairLock<UnpolarAppComposition.Readiness>(
            initialState: .needsPreparation
        )
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: consentAuth,
            preferencesAuthority: prefsAuth,
            modelReadinessProvider: { readinessBox.withLock { $0 } }
        )
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)

        let prepReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-mac-1"), sender: Self.sender)
        let prepAlpha = (prepReply["sites"] as? [[String: Any]])?.first
        #expect((prepAlpha?["status"] as? [String: Any])?["reason"] as? String == "needsPreparation")
        #expect(prepAlpha?["isNew"] as? Bool == true)

        let rev1 = try #require(prepReply["effectiveRevision"] as? [String: Int])
        let mark = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-038-mac-mark", "type": "MarkSeen", "siteIds": ["alpha"],
            ],
            sender: Self.sender
        )
        #expect(mark["type"] as? String == "MarkSeenAck")

        readinessBox.withLock { $0 = .ready }
        let readyReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-mac-2"), sender: Self.sender)
        let readyAlpha = (readyReply["sites"] as? [[String: Any]])?.first
        #expect(readyReply["effectiveRevision"] as? [String: Int] == rev1)
        #expect((readyAlpha?["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect(readyAlpha?["isNew"] as? Bool == false)
    }

    @Test("B2: macOS bridge rejects stale extension write after app revision commit @task-038")
    func macOSBridgeRejectsStaleExtensionWrite() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-038-macos-b-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try Self.makeDocs()
        let catalog = try Self.makeFixtureCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let consentAuth = stores.consentAuthority(currentDocuments: docs)
        let prefsAuth = stores.preferencesAuthority(catalog: catalog)
        _ = try consentAuth.accept(recordedAtUtc: "2026-12-27T12:00:00Z", appVersion: "0.1.0").get()
        let handler = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: docs,
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        #expect(
            prefsAuth.apply(.setFiltering(enabled: false, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true)
        )
        let stale = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-038-mac-stale", "type": "SetSiteFiltering",
                "siteId": "alpha", "enabled": false, "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(stale["committed"] as? Bool == false)
        #expect(stale["conflictReason"] as? String == "staleRevision")
    }

    /// @task-042 @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-01
    /// @entry-platform-apple-20261229-01 @entry-platform-apple-macos-20261229-01
    @Test("042 B4 B5 B7: Native site status reports activeQuestions=0 and monotonic off transition")
    func nativeStatusReportsZeroActiveQuestionsAndMonotonicOffTransition() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-042-mac-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try Self.makeDocs()
        let catalog = try Self.makeFixtureCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let consentAuth = stores.consentAuthority(currentDocuments: docs)
        let prefsAuth = stores.preferencesAuthority(catalog: catalog)
        _ = try consentAuth.accept(recordedAtUtc: "2026-12-28T12:00:00Z", appVersion: "0.1.0").get()
        let handler = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: docs,
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        let enableAlpha = prefsAuth.apply(
            .setSiteFiltering(siteId: alphaId, enabled: true, expectedRevision: 0),
            role: .containingApp
        )
        #expect(enableAlpha == .committed(revision: 1, changed: true))
        let makeReq: (String) -> [String: Any] = { reqId in
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": reqId, "type": "GetSiteStatus",
                "safariAccess": [["siteId": "alpha", "access": "granted"]],
                "pluginHealth": [["siteId": "alpha", "health": ["kind": "ok"]]],
            ]
        }
        let reply1 = handler.handleSafariMessageObject(makeReq("req-042-mac-1"), sender: Self.sender)
        let alpha1 = (reply1["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect((alpha1?["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect(alpha1?["activeQuestions"] as? Int == 0)

        let disableAlpha = prefsAuth.apply(
            .setSiteFiltering(siteId: alphaId, enabled: false, expectedRevision: 1),
            role: .containingApp
        )
        #expect(disableAlpha == .committed(revision: 2, changed: true))
        let reply2 = handler.handleSafariMessageObject(makeReq("req-042-mac-2"), sender: Self.sender)
        let rev2 = reply2["effectiveRevision"] as? [String: Any]
        let alpha2 = (reply2["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect(rev2?["preferencesRevision"] as? Int == 2)
        #expect((alpha2?["status"] as? [String: Any])?["kind"] as? String == "off")
    }
}

import Foundation
import Testing
import os

@testable import UnpolarIOS

/// @task-021 @entry-platform-apple-20261224-02 @entry-platform-apple-ios-20261224-03
@Suite("Unpolar iOS native bridge adapter")
struct UnpolarIOSNativeBridgeTests {
    private static let secretMarker = "SYNTHETIC_SENSITIVE_NATIVE_MARKER_445566"

    private static func jsonBytes(_ object: [String: Any]) throws -> [UInt8] {
        let data = try JSONSerialization.data(withJSONObject: object, options: [])
        return Array(data)
    }

    private static func makeItemBatchObject(
        requestId: String,
        domain: String = "x.com",
        remainingMs: Int = 4000,
        stateText: String = "Synthetic post text"
    ) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": ["r1.inference.core", "r1.window.piggyback"],
            "requestId": requestId,
            "type": "ItemBatch",
            "token": ["instanceId": "bg-1", "counter": 1],
            "siteId": "x",
            "domain": domain,
            "expectedEffectiveRevision": [
                "preferencesRevision": 0, "consentRevision": 0, "filterRevision": 0,
                "decisionSettingsRevision": 0, "modelGeneration": 0, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-1", "counter": 1],
                "sequence": 1,
                "visible": ["s-1"],
                "below": [],
            ],
            "items": [
                [
                    "itemId": "post-1",
                    "sightingId": "s-1",
                    "contentRevision": 1,
                    "domBindingId": "dom-1",
                    "remainingMs": remainingMs,
                    "isVisible": true,
                    "item": [
                        "stateText": stateText,
                        "itemDigest": String(repeating: "a", count: 64),
                        "contextRevision": 1,
                        "normalizationRevision": 1,
                    ],
                ]
            ],
        ]
    }

    /// @task-021 @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20261224-02 @entry-platform-apple-ios-20261224-03
    @Test("B1 A3 round-trips GetSiteStatus and SetFiltering via CON-01 without consent bypass")
    func typedOperationsRoundTripViaCon01WithoutConsentBypass() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "https://x.com",
            declaredOrigin: "https://x.com",
            profileIdentifier: UUID()
        )
        let statusObj: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-ios-status-1",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "x", "access": "granted"]],
            "pluginHealth": [["siteId": "x", "health": ["kind": "ok"]]],
        ]
        let statusOutcome = handler.handle(utf8Bytes: try Self.jsonBytes(statusObj), sender: sender)
        #expect(statusOutcome.isValidCon01Reply)
        let statusDict = NativeBridgeHandler.encodeOutcomeForSafari(statusOutcome)
        #expect(statusDict["type"] as? String == "GetSiteStatusResponse")
        #expect(statusDict["requestId"] as? String == "req-ios-status-1")
        #expect(statusDict["consentStatus"] as? String == "missing")
        #expect(statusDict["globalFilteringEnabled"] as? Bool == false)

        let setObj: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-ios-set-1",
            "type": "SetFiltering",
            "enabled": true,
            "expectedRevision": 0,
        ]
        let setOutcome = handler.handle(utf8Bytes: try Self.jsonBytes(setObj), sender: sender)
        #expect(setOutcome.isValidCon01Reply)
        let setDict = NativeBridgeHandler.encodeOutcomeForSafari(setOutcome)
        #expect(setDict["type"] as? String == "SetFilteringResponse")
        #expect(setDict["committed"] as? Bool == false)
        #expect(setDict["conflictReason"] as? String == "agreementMissing")
    }

    /// @task-021 @REQ-SITE-CHOICE @entry-platform-apple-20261224-02 @entry-platform-apple-ios-20261224-03
    @Test("B2 rejects mismatched origin, mismatched domain, and missing trusted origin signal")
    func originValidationRejectsMismatchAndMissingSignal() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let bytes = try Self.jsonBytes(Self.makeItemBatchObject(requestId: "req-ios-b2-1", domain: "x.com"))

        let mismatchSender = try NativeBridgeSenderContext.make(
            trustedOrigin: "http://127.0.0.1:41973",
            declaredOrigin: "https://x.com"
        )
        if case .rejected(let err) = handler.handle(utf8Bytes: bytes, sender: mismatchSender) {
            #expect(err.code == .originMismatch)
        } else {
            Issue.record("Expected originMismatch rejection")
        }

        let domainMismatchSender = try NativeBridgeSenderContext.make(
            trustedOrigin: "https://instagram.com",
            declaredOrigin: "https://instagram.com"
        )
        if case .rejected(let err) = handler.handle(utf8Bytes: bytes, sender: domainMismatchSender) {
            #expect(err.code == .originMismatch)
            #expect(err.field == "domain")
        } else {
            Issue.record("Expected domain originMismatch rejection")
        }

        let missingOriginSender = try NativeBridgeSenderContext.make(
            trustedOrigin: nil,
            declaredOrigin: "https://x.com"
        )
        if case .rejected(let err) = handler.handle(utf8Bytes: bytes, sender: missingOriginSender) {
            #expect(err.code == .originUnavailable)
        } else {
            Issue.record("Expected originUnavailable fail-closed rejection")
        }
        #expect(handler.effectInvocationCount == 0)
    }

    /// @task-021 @REQ-NO-COLLECTION @entry-platform-apple-20261224-02 @entry-platform-apple-ios-20261224-03
    @Test("B5 A1 rejects unknown ops, generic envelopes, and over-bound text without leaking text")
    func rejectsUnknownOpsAndOverBoundWithoutLeakingText() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "https://x.com",
            declaredOrigin: "https://x.com"
        )

        let badOpJson =
            #"{"schemaVersion":"1.0.0","requiredCapabilities":[],"requestId":"req-a1","#
            + #""type":"\#(Self.secretMarker)"}"#
        if case .rejected(let err) = handler.handle(utf8Bytes: Array(badOpJson.utf8), sender: sender) {
            #expect(err.code == .unsupportedOperation)
            #expect(!err.description.contains(Self.secretMarker))
            #expect(!String(describing: err.toWireDictionary()).contains(Self.secretMarker))
        } else {
            Issue.record("Expected unsupportedOperation")
        }

        let genericEnv = #"{"op":"exec","args":["secret"]}"#
        if case .rejected(let err) = handler.handle(utf8Bytes: Array(genericEnv.utf8), sender: sender) {
            #expect(err.code == .forbiddenEnvelope)
        } else {
            Issue.record("Expected forbiddenEnvelope")
        }

        let hugeText = Self.secretMarker + String(repeating: "z", count: 3000)
        let overBoundObj = Self.makeItemBatchObject(requestId: "req-b3-big", stateText: hugeText)
        let reply = handler.handleSafariMessageObject(overBoundObj, sender: sender)
        #expect(reply["code"] as? String == "bound_exceeded")
        #expect(!String(describing: reply).contains(Self.secretMarker))

        let unknownKeyJson =
            #"{"schemaVersion":"1.0.0","requiredCapabilities":[],"requestId":"req-b5-key","#
            + #""type":"GetSiteStatus","safariAccess":[],"pluginHealth":[],"\#(Self.secretMarker)":"x"}"#
        if case .rejected(let err) = handler.handle(utf8Bytes: Array(unknownKeyJson.utf8), sender: sender) {
            #expect(err.code == .malformedPayload)
            #expect(err.field == "root")
            #expect(!err.description.contains(Self.secretMarker))
            #expect(!String(describing: err.toWireDictionary()).contains(Self.secretMarker))
        } else {
            Issue.record("Expected malformedPayload for unknown field")
        }
    }

    /// @task-021 @REQ-EFFICIENCY @entry-platform-apple-20261224-02 @entry-platform-apple-ios-20261224-03
    @Test("B3 B4 rejects past-deadline, cancelled, and duplicate messages without double effect")
    func rejectsExpiredCancelledAndDuplicateWithoutDoubleEffect() throws {
        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "https://x.com",
            declaredOrigin: "https://x.com"
        )

        let zeroRemBytes = try Self.jsonBytes(
            Self.makeItemBatchObject(requestId: "req-b3-rem0", remainingMs: 0))
        if case .rejected(let err) = handler.handle(utf8Bytes: zeroRemBytes, sender: sender) {
            #expect(err.code == .deadlineExpired)
        } else {
            Issue.record("Expected deadlineExpired for remainingMs=0")
        }

        let validBytes = try Self.jsonBytes(Self.makeItemBatchObject(requestId: "req-b3-dup"))
        let expiredOutcome = handler.handle(
            utf8Bytes: validBytes,
            sender: sender,
            deadlineEpochMs: 1000,
            nowEpochMs: 1000
        )
        if case .rejected(let err) = expiredOutcome {
            #expect(err.code == .deadlineExpired)
        } else {
            Issue.record("Expected deadlineExpired for elapsed clock")
        }

        let cancelled = handler.handle(utf8Bytes: validBytes, sender: sender, isCancelled: true)
        if case .rejected(let err) = cancelled {
            #expect(err.code == .cancelled)
        } else {
            Issue.record("Expected cancelled")
        }

        let first = handler.handle(utf8Bytes: validBytes, sender: sender)
        #expect(first.isValidCon01Reply)
        if case .rejected(let err) = handler.handle(utf8Bytes: validBytes, sender: sender) {
            #expect(err.code == .duplicateRequest)
        } else {
            Issue.record("Expected duplicateRequest on second delivery")
        }
        #expect(handler.effectInvocationCount == 1)
    }

    /// @task-023 @REQ-SITE-CHOICE @entry-platform-apple-20261225-02 @entry-platform-apple-ios-20261225-02
    @Test(
        "B2 B3 A3 Debug lifecycle canary store writes atomic revisions, rejects stale ItemBatch, and cleans up"
    )
    func debugLifecycleCanaryStoreAndSinkBehavior() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-023-ios-\(UUID().uuidString)", isDirectory: true
        )
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let sink = LifecycleCanaryNativeBridgeEffectSink(appGroupOverride: tempDir)
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)
        let sender = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: nil
        )

        // With no canary state file, non-023 requests fall through unchanged to agreementMissing.
        let baselineStatus: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-baseline-021",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "fixture-loopback", "access": "granted"]],
            "pluginHealth": [["siteId": "fixture-loopback", "health": ["kind": "ok"]]],
        ]
        let baseReply = handler.handleSafariMessageObject(baselineStatus, sender: sender)
        #expect(baseReply["consentStatus"] as? String == "missing")

        try LifecycleCanaryStore.writeState(
            LifecycleCanaryState(preferencesRevision: 2, siteOn: false, runId: "r1"),
            appGroupOverride: tempDir
        )
        let staleBatch = Self.makeItemBatchObject(requestId: "req-023-stale-1", domain: "127.0.0.1")
        let staleReply = handler.handleSafariMessageObject(staleBatch, sender: sender)
        #expect(staleReply["type"] as? String == "ItemBatchResponse")
        #expect(staleReply["stateTransition"] as? String == "stopAndReveal")

        let trace = LifecycleCanaryStore.readNativeTrace(appGroupOverride: tempDir)
        #expect(trace.count == 1)
        #expect(trace.first?.requestId == "req-023-stale-1")
        #expect(trace.first?.operation == "ItemBatch")

        let leftover = LifecycleCanaryStore.cleanup(appGroupOverride: tempDir)
        #expect(leftover == 0)
        #expect(LifecycleCanaryStore.readState(appGroupOverride: tempDir) == nil)
    }
}

/// @task-032 @REQ-INFORMED-CONSENT @entry-platform-apple-20261227-01 @entry-platform-apple-ios-20261227-01
@Suite("Unpolar iOS consent-gated native bridge @task-032")
struct UnpolarIOSConsentBridgeTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeDocs(digestDigit: Character) throws -> UnpolarAppComposition.ConsentDocumentSet {
        try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2026-12",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "privacy",
                    version: "1.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: digestDigit, count: 64))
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

    private static func itemBatchRequest(_ reqId: String, consentRevision: Int = 0) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": ["r1.inference.core", "r1.window.piggyback"],
            "requestId": reqId,
            "type": "ItemBatch",
            "token": ["instanceId": "bg-1", "counter": 1],
            "siteId": "x",
            "domain": "x.com",
            "expectedEffectiveRevision": [
                "preferencesRevision": 0, "consentRevision": consentRevision, "filterRevision": 0,
                "decisionSettingsRevision": 0, "modelGeneration": 0, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-1", "counter": 1], "sequence": 1, "visible": ["s-1"], "below": [],
            ],
            "items": [
                [
                    "itemId": "post-1", "sightingId": "s-1", "contentRevision": 1,
                    "domBindingId": "dom-1", "remainingMs": 4000, "isVisible": true,
                    "item": [
                        "stateText": "Synthetic post", "itemDigest": String(repeating: "a", count: 64),
                        "contextRevision": 1, "normalizationRevision": 1,
                    ],
                ]
            ],
        ]
    }

    private static func markSeenRequest(_ reqId: String) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": reqId,
            "type": "MarkSeen",
            "siteIds": ["x"],
        ]
    }

    private static func setFilteringRequest(_ reqId: String, expectedRevision: Int) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": reqId,
            "type": "SetFiltering",
            "enabled": true,
            "expectedRevision": expectedRevision,
        ]
    }

    private static func makeBridge(
        docs: UnpolarAppComposition.ConsentDocumentSet,
        tempDir: URL,
        effectCalls: OSAllocatedUnfairLock<Int>
    ) -> (ConsentGatedNativeBridgeEffectSink, NativeBridgeHandler) {
        let extAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docs, appGroupOverride: tempDir
        )
        let sink = ConsentGatedNativeBridgeEffectSink(authority: extAuth) { request, token, profileId in
            effectCalls.withLock { $0 += 1 }
            return ConsentGatedNativeBridgeEffectSink.inertAuthorizedEffect(
                request, token: token, profileIdentifier: profileId
            )
        }
        return (sink, NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary))
    }

    @Test("B1-B3: Missing, accepted current, and digest-changed outdated states on iOS bridge @task-032")
    func consentBridgeMissingCurrentAndOutdated() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-032-ios-a-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let docsV1 = try Self.makeDocs(digestDigit: "1")
        let appAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: docsV1, appGroupOverride: tempDir
        )
        let effectCalls = OSAllocatedUnfairLock(initialState: 0)
        let (_, handler) = Self.makeBridge(docs: docsV1, tempDir: tempDir, effectCalls: effectCalls)

        let b1Reply = handler.handleSafariMessageObject(Self.statusRequest("req-032-b1"), sender: Self.sender)
        let b1Status = (b1Reply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(b1Reply["consentStatus"] as? String == "missing")
        #expect(b1Status?["reason"] as? String == "agreementMissing")
        let b1Batch = handler.handleSafariMessageObject(
            Self.itemBatchRequest("req-032-b1-batch"), sender: Self.sender)
        let b1MarkSeen = handler.handleSafariMessageObject(
            Self.markSeenRequest("req-032-b1-mark"), sender: Self.sender)
        let b1Set = handler.handleSafariMessageObject(
            Self.setFilteringRequest("req-032-b1-set", expectedRevision: 5), sender: Self.sender)
        let b1SetRev = b1Set["effectiveRevision"] as? [String: Any]
        #expect(b1Batch["stateTransition"] as? String == "stopAndReveal")
        #expect(
            b1MarkSeen["bridgeOutcome"] as? String == "rejected"
                && b1MarkSeen["field"] as? String == "consent")
        #expect(
            b1Set["committed"] as? Bool == false && b1Set["conflictReason"] as? String == "agreementMissing")
        #expect(b1SetRev?["preferencesRevision"] as? Int == 5 && effectCalls.withLock { $0 } == 0)

        _ = try appAuth.accept(recordedAtUtc: "2026-12-27T01:00:00Z", appVersion: "0.1.0").get()
        let b2Reply = handler.handleSafariMessageObject(Self.statusRequest("req-032-b2"), sender: Self.sender)
        let b2MarkSeen = handler.handleSafariMessageObject(
            Self.markSeenRequest("req-032-b2-mark"), sender: Self.sender)
        #expect(b2Reply["consentStatus"] as? String == "current")
        #expect(
            b2MarkSeen["bridgeOutcome"] as? String == "rejected"
                && b2MarkSeen["field"] as? String == "markSeen" && effectCalls.withLock { $0 } == 2)

        let outdatedAuth = UnpolarAppComposition.makeConsentAuthority(
            currentDocuments: try Self.makeDocs(digestDigit: "2"), appGroupOverride: tempDir)
        let outdatedHandler = NativeBridgeHandler(
            effectSink: ConsentGatedNativeBridgeEffectSink(
                authority: outdatedAuth,
                authorizedEffect: ConsentGatedNativeBridgeEffectSink.inertAuthorizedEffect),
            originPolicy: .safariNativeExtensionBoundary)
        let b3Reply = outdatedHandler.handleSafariMessageObject(
            Self.statusRequest("req-032-b3"), sender: Self.sender)
        let b3Status = (b3Reply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(b3Reply["consentStatus"] as? String == "outdated")
        #expect(b3Status?["reason"] as? String == "agreementMissing")
    }

    private static func latestConsentRecord(in tempDir: URL) throws -> URL {
        let sensitiveDir = tempDir.appendingPathComponent(
            UnpolarAppComposition.ConsentStoreSchema.subdirectoryName, isDirectory: true
        )
        return try #require(
            FileManager.default.contentsOfDirectory(at: sensitiveDir, includingPropertiesForKeys: nil)
                .filter {
                    $0.lastPathComponent.hasPrefix("consent-record.v1.r") && $0.pathExtension == "json"
                }
                .sorted { $0.lastPathComponent < $1.lastPathComponent }
                .last
        )
    }

    @Test("B5-B6: Revalidation refusal, corrupt storageError, and iOS locked paused reason @task-032")
    func consentBridgeRevalidationCorruptAndLocked() throws {
        let tempDir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-032-ios-b-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let docsV1 = try Self.makeDocs(digestDigit: "1")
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
            Self.itemBatchRequest("req-032-b6", consentRevision: 1), token: token
        )
        let b6Rev = b6Reply["effectiveRevision"] as? [String: Any]
        #expect(b6Reply["stateTransition"] as? String == "stopAndReveal")
        #expect(b6Rev?["consentRevision"] as? Int == 2 && effectCalls.withLock { $0 } == 0)

        let activeRecord = try Self.latestConsentRecord(in: tempDir)
        try Data("{corrupt".utf8).write(to: activeRecord)
        let b5Reply = handler.handleSafariMessageObject(Self.statusRequest("req-032-b5"), sender: Self.sender)
        let b5Status = (b5Reply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(b5Status?["reason"] as? String == "storageError")
        let b5Batch = handler.handleSafariMessageObject(
            Self.itemBatchRequest("req-032-b5-batch", consentRevision: 3), sender: Self.sender
        )
        let b5Rev = b5Batch["effectiveRevision"] as? [String: Any]
        #expect(b5Rev?["consentRevision"] as? Int == 3)

        let sensitiveDir = activeRecord.deletingLastPathComponent()
        try FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: sensitiveDir.path)
        defer {
            try? FileManager.default.setAttributes(
                [.posixPermissions: 0o700], ofItemAtPath: sensitiveDir.path)
        }
        let lockedReply = handler.handleSafariMessageObject(
            Self.statusRequest("req-032-locked"), sender: Self.sender
        )
        let lockedStatus = (lockedReply["sites"] as? [[String: Any]])?.first?["status"] as? [String: Any]
        #expect(lockedStatus?["reason"] as? String == "locked")
    }
}

/// @task-038 @REQ-SITE-CHOICE @entry-platform-apple-20261227-03 @entry-platform-apple-ios-20261227-02
/// @entry-platform-web-extension-20261227-01
@Suite("Unpolar iOS preference revisions and site status bridge @task-038")
struct UnpolarIOSPreferencesBridgeTests {
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    static func makeFixtureCatalog() throws -> UnpolarAppComposition.Catalog {
        let domainA = try UnpolarAppComposition.Domain("alpha.example")
        let domainB = try UnpolarAppComposition.Domain("beta.example")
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
            ),
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("beta"),
                name: "Beta",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://beta.example/*",
                        registrableDomain: domainB,
                        canonicalDomain: domainB
                    )
                ],
                reads: ["post captions"]
            ),
        ])
    }

    static func makeDocs() throws -> UnpolarAppComposition.ConsentDocumentSet {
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

    private static func statusReq(_ reqId: String, healthKind: String = "ok") -> [String: Any] {
        let alphaHealth: [String: Any] =
            healthKind == "ok" ? ["kind": "ok"] : ["kind": "degraded", "reason": healthKind]
        return [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": reqId,
            "type": "GetSiteStatus",
            "safariAccess": [
                ["siteId": "alpha", "access": "granted"],
                ["siteId": "beta", "access": "unknown"],
            ],
            "pluginHealth": [
                ["siteId": "alpha", "health": alphaHealth],
                ["siteId": "beta", "health": ["kind": "ok"]],
            ],
        ]
    }

    private static func makeWiredBridge(
        in dir: URL,
        readiness: OSAllocatedUnfairLock<UnpolarAppComposition.Readiness>
    ) throws -> (UnpolarR1Stores, NativeBridgeHandler) {
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let consentAuth = stores.consentAuthority(currentDocuments: try Self.makeDocs())
        let prefsAuth = stores.preferencesAuthority(catalog: try Self.makeFixtureCatalog())
        _ = try consentAuth.accept(recordedAtUtc: "2026-12-27T12:00:00Z", appVersion: "0.1.0").get()
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: consentAuth,
            preferencesAuthority: prefsAuth,
            modelReadinessProvider: { readiness.withLock { $0 } }
        )
        return (stores, NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary))
    }

    @Test("B1 B4 B8: Shared authority computes status, activeQuestions, and MarkSeen @task-038")
    func sharedAuthorityComputesStatusAndMarkSeen() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-038-ios-a-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let readiness = OSAllocatedUnfairLock<UnpolarAppComposition.Readiness>(initialState: .ready)
        let (stores, handler) = try Self.makeWiredBridge(in: dir, readiness: readiness)
        let filterRec = try UnpolarAppComposition.FilterRecord(
            filterRevision: 1,
            filters: [
                try UnpolarAppComposition.DomainFilter(
                    filterId: try UnpolarAppComposition.FilterIdentifier("flt-alpha"),
                    domain: try UnpolarAppComposition.Domain("alpha.example"),
                    active: true,
                    questionIds: [
                        try UnpolarAppComposition.QuestionIdentifier("q-1"),
                        try UnpolarAppComposition.QuestionIdentifier("q-2"),
                    ]
                )
            ]
        )
        _ = try stores.filterSettings.filterRevision.write(
            filterRec, expectedRevision: 0, role: .containingApp
        ).get()

        let initialReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-s1"), sender: Self.sender)
        let sites1 = try #require(initialReply["sites"] as? [[String: Any]])
        let alpha1 = try #require(sites1.first { $0["siteId"] as? String == "alpha" })
        let beta1 = try #require(sites1.first { $0["siteId"] as? String == "beta" })
        #expect((alpha1["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect(alpha1["activeQuestions"] as? Int == 2)
        #expect(alpha1["isNew"] as? Bool == true)
        #expect((beta1["status"] as? [String: Any])?["kind"] as? String == "on")

        let revBefore = try #require(initialReply["effectiveRevision"] as? [String: Int])
        let markReply = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-038-mark", "type": "MarkSeen", "siteIds": ["alpha"],
            ],
            sender: Self.sender
        )
        #expect(markReply["type"] as? String == "MarkSeenAck")
        let afterMarkReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-s2"), sender: Self.sender)
        #expect(afterMarkReply["effectiveRevision"] as? [String: Int] == revBefore)
        let alpha2 = (afterMarkReply["sites"] as? [[String: Any]])?.first {
            $0["siteId"] as? String == "alpha"
        }
        #expect(alpha2?["isNew"] as? Bool == false)
    }

    @Test("B2 B5: Bridge enforces CAS conflicts, Off before ModelUnavailable, and storageError @task-038")
    func bridgeEnforcesCASModelUnavailableAndStorageError() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-038-ios-b-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let readiness = OSAllocatedUnfairLock<UnpolarAppComposition.Readiness>(initialState: .ready)
        let (_, handler) = try Self.makeWiredBridge(in: dir, readiness: readiness)

        let setOff = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-038-off", "type": "SetSiteFiltering",
                "siteId": "beta", "enabled": false, "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(setOff["committed"] as? Bool == true)
        let stale = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": "req-038-stale", "type": "SetSiteFiltering",
                "siteId": "beta", "enabled": true, "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(stale["committed"] as? Bool == false)
        #expect(stale["conflictReason"] as? String == "staleRevision")

        readiness.withLock { $0 = .unavailable(.memory) }
        let unavailReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-s3"), sender: Self.sender)
        let sites3 = try #require(unavailReply["sites"] as? [[String: Any]])
        let alpha3 = try #require(sites3.first { $0["siteId"] as? String == "alpha" })
        let beta3 = try #require(sites3.first { $0["siteId"] as? String == "beta" })
        #expect((alpha3["status"] as? [String: Any])?["kind"] as? String == "modelUnavailable")
        #expect((beta3["status"] as? [String: Any])?["kind"] as? String == "off")

        let sensDir = dir.appendingPathComponent(
            UnpolarAppComposition.FilterStoreSchema.subdirectoryName, isDirectory: true)
        let prefFile = try #require(
            FileManager.default.contentsOfDirectory(at: sensDir, includingPropertiesForKeys: nil)
                .first { $0.lastPathComponent.hasPrefix("user-preferences.v1.r") }
        )
        try Data("{corrupt".utf8).write(to: prefFile)
        let corruptReply = handler.handleSafariMessageObject(
            Self.statusReq("req-038-s4"), sender: Self.sender)
        let alpha4 = (corruptReply["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect((alpha4?["status"] as? [String: Any])?["reason"] as? String == "storageError")
    }

    /// @task-039 @REQ-SITE-CHOICE @entry-platform-web-extension-20261227-02
    /// @entry-platform-apple-20261227-04 @entry-platform-apple-ios-20261227-03
    @Test("039 B5 A3: Empty-catalog popup GetSiteStatus returns zero sites and rejects SetFiltering")
    func emptyCatalogPopupStatusAndMissingConsentRejection() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-039-ios-empty-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let consentAuth = stores.consentAuthority(currentDocuments: try Self.makeDocs())
        let emptyCatalog = try UnpolarAppComposition.Catalog(sites: [])
        let prefsAuth = stores.preferencesAuthority(catalog: emptyCatalog)
        let sink = SiteStatusNativeBridgeEffectSink(
            consentAuthority: consentAuth,
            preferencesAuthority: prefsAuth,
            modelReadinessProvider: { .needsPreparation }
        )
        let handler = NativeBridgeHandler(effectSink: sink, originPolicy: .safariNativeExtensionBoundary)

        let statusReply = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0",
                "requiredCapabilities": [],
                "requestId": "popup-state-empty-1",
                "type": "GetSiteStatus",
                "safariAccess": [],
                "pluginHealth": [],
            ],
            sender: Self.sender
        )
        #expect(statusReply["type"] as? String == "GetSiteStatusResponse")
        #expect(statusReply["consentStatus"] as? String == "missing")
        #expect((statusReply["sites"] as? [[String: Any]])?.isEmpty == true)

        let toggleReply = handler.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0",
                "requiredCapabilities": ["r1.control.bypass"],
                "requestId": "popup-global-empty-2",
                "type": "SetFiltering",
                "enabled": false,
                "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(toggleReply["type"] as? String == "SetFilteringResponse")
        #expect(toggleReply["committed"] as? Bool == false)
        #expect(toggleReply["conflictReason"] as? String == "agreementMissing")
    }
}

/// @task-042 @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-01
/// @entry-platform-apple-20261229-01 @entry-platform-apple-ios-20261229-01
@Suite("Unpolar iOS Page Activation Native Status (042)")
struct UnpolarIOSPageActivationStatusTests {
    /// @task-042 @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-01
    /// @entry-platform-apple-20261229-01 @entry-platform-apple-ios-20261229-01
    @Test("042 B5 B7: Native site status reports activeQuestions=0 and monotonic off transition")
    func nativeStatusReportsZeroActiveQuestionsAndMonotonicOffTransition() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(
            "unpolar-042-ios-\(UUID().uuidString)", isDirectory: true
        )
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let docs = try UnpolarIOSPreferencesBridgeTests.makeDocs()
        let catalog = try UnpolarIOSPreferencesBridgeTests.makeFixtureCatalog()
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
        let sender = NativeBridgeSenderContext(
            originSignal: .unavailableOnSafariNativeBoundary,
            declaredOrigin: nil,
            profileIdentifier: nil
        )
        let statusReq: (String) -> [String: Any] = { reqId in
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [],
                "requestId": reqId, "type": "GetSiteStatus",
                "safariAccess": [["siteId": "alpha", "access": "granted"]],
                "pluginHealth": [["siteId": "alpha", "health": ["kind": "ok"]]],
            ]
        }

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        let enableAlpha = prefsAuth.apply(
            .setSiteFiltering(siteId: alphaId, enabled: true, expectedRevision: 0),
            role: .containingApp
        )
        #expect(enableAlpha == .committed(revision: 1, changed: true))
        let reply1 = handler.handleSafariMessageObject(statusReq("req-042-ios-1"), sender: sender)
        let alpha1 = (reply1["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect((alpha1?["status"] as? [String: Any])?["kind"] as? String == "on")
        #expect(alpha1?["activeQuestions"] as? Int == 0)

        let disableAlpha = prefsAuth.apply(
            .setSiteFiltering(siteId: alphaId, enabled: false, expectedRevision: 1),
            role: .containingApp
        )
        #expect(disableAlpha == .committed(revision: 2, changed: true))
        let reply2 = handler.handleSafariMessageObject(statusReq("req-042-ios-2"), sender: sender)
        let rev2 = reply2["effectiveRevision"] as? [String: Any]
        let alpha2 = (reply2["sites"] as? [[String: Any]])?.first { $0["siteId"] as? String == "alpha" }
        #expect(rev2?["preferencesRevision"] as? Int == 2)
        #expect((alpha2?["status"] as? [String: Any])?["kind"] as? String == "off")
    }
}

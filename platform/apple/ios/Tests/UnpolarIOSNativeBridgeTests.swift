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
                "decisionSettingsRevision": 0, "modelGeneration": 0,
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

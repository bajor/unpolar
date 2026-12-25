import Foundation
import Testing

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

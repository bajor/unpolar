import Foundation
import Testing

@testable import UnpolarMacOS

/// @task-022 @REQ-INFORMED-CONSENT
/// @entry-platform-apple-20261225-01 @entry-platform-apple-macos-20261225-01
@Suite("Unpolar macOS smoke bridge journey @task-022")
struct UnpolarMacOSSmokeBridgeTests {
    /// @task-022 @REQ-INFORMED-CONSENT
    /// @entry-platform-apple-20261225-01 @entry-platform-apple-macos-20261225-01
    @Test(
        "B4 inert snapshot reports absent consent and typed CON-01 bridge stays closed with zero collection")
    func inertSnapshotAndTypedBridgeEnforceAbsentConsent() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-smoke-bridge-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
        #expect(snapshot.consentStatus == .missing)
        #expect(try AppGroupContainerResolver.containerEntryCount(in: tempDir) == 0)

        let handler = NativeBridgeHandler(originPolicy: .requireVerifiedOrigin)
        let sender = try NativeBridgeSenderContext.make(
            trustedOrigin: "https://x.com",
            declaredOrigin: "https://x.com",
            profileIdentifier: UUID()
        )
        let request: [String: Any] = [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": "req-022-macos-smoke-1",
            "type": "GetSiteStatus",
            "safariAccess": [["siteId": "x", "access": "granted"]],
            "pluginHealth": [["siteId": "x", "health": ["kind": "ok"]]],
        ]
        let payload = Array(try JSONSerialization.data(withJSONObject: request, options: []))
        let outcome = handler.handle(utf8Bytes: payload, sender: sender)
        #expect(outcome.isValidCon01Reply)
        let wire = NativeBridgeHandler.encodeOutcomeForSafari(outcome)
        #expect(wire["type"] as? String == "GetSiteStatusResponse")
        #expect(wire["requestId"] as? String == "req-022-macos-smoke-1")
        #expect(wire["consentStatus"] as? String == "missing")
        #expect(wire["globalFilteringEnabled"] as? Bool == false)
        #expect(try AppGroupContainerResolver.containerEntryCount(in: tempDir) == 0)
    }
}

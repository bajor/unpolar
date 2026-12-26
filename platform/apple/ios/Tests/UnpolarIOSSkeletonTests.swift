import Foundation
import Testing
import UnpolarBundledModel

@testable import UnpolarIOS

@Suite("Unpolar iOS skeleton @task-018")
struct UnpolarIOSSkeletonTests {
    @Test("Inert composition resolves injected container without writing records @REQ-NO-COLLECTION")
    func inertCompositionDoesNotWriteToContainer() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-skeleton-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
        #expect(snapshot.appGroupStatus == .available(tempDir))
        #expect(snapshot.contractSchemaVersion.canonicalString == "1.0.0")
        #expect(try AppGroupContainerResolver.containerEntryCount(in: tempDir) == 0)
    }

    @Test("UnpolarBundledModel framework exposes manifest and ships zero GGUF weights")
    func bundledModelFrameworkHasManifestAndNoWeights() {
        #expect(BundledModelBundle.manifestURL != nil)
        #expect(BundledModelBundle.bundledWeightURLs().isEmpty)
    }

    @Test("Extension handler reply stays inert with filtering off @REQ-FREE @REQ-NO-COLLECTION")
    func inertExtensionReplyPayloadDisablesFiltering() {
        let reply = UnpolarAppComposition.inertExtensionReplyPayload()
        #expect(reply["status"] == "inert")
        #expect(reply["filtering"] == "off")
        #expect(reply["contractSchemaVersion"] == "1.0.0")
    }

    @Test("iOS App Group identifier is locked to group.app.unpolar.shared")
    func iosAppGroupIdentifierIsLocked() {
        #expect(
            AppGroupContainerResolver.resolveEntitlementGroupIdentifier()
                == "group.app.unpolar.shared"
        )
    }

    #if DEBUG
        @Test("Debug fixture mode without temp directory fails closed")
        func debugFixtureModeWithoutTempDirFailsClosed() {
            let resolution = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: ["Unpolar", AppGroupContainerResolver.fixtureModeArgument]
            )
            #expect(resolution == .unavailable(.fixtureOverrideInvalid))
        }

        /// @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-20261226-01 @entry-platform-apple-ios-20261226-01
        @Test(
            "Task 030 store qualification canary exercises all 6 R1 stores and cleans up with zero FDs @task-030"
        )
        func storeQualificationCanaryRoundTrip() throws {
            let tempDir = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-ios-030-\(UUID().uuidString)", isDirectory: true)
            try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
            defer { try? FileManager.default.removeItem(at: tempDir) }

            let seeded = StoreQualificationCanary.seedAllSixStores(appGroupOverride: tempDir)
            #expect(seeded.contains("unpolar-030-app:seeded:") && seeded.contains(":fds=0"))
            let verified = StoreQualificationCanary.verifyAllSixStoresAfterRestart(appGroupOverride: tempDir)
            #expect(verified.contains("unpolar-030-app:verified:") && verified.contains(":filters=12:"))
            let b4b5 = StoreQualificationCanary.verifyAppB4AndB5(appGroupOverride: tempDir)
            #expect(b4b5.contains("unavail=1:filters=5/12:seen=3/8:fds=0"))
            #expect(StoreQualificationCanary.cleanup(appGroupOverride: tempDir) == 0)
        }
    #endif
}

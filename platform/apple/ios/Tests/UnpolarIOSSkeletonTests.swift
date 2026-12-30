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

    /// @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
    /// @entry-platform-apple-20261230-01 @entry-platform-apple-ios-20261230-01
    @Test("UnpolarBundledModel framework exposes single iOS pico-t GGUF and maps it read-only @task-071a")
    func bundledModelFrameworkHasManifestAndMapsSingleIOSDefault() throws {
        #expect(BundledModelBundle.manifestURL != nil)
        let manifest = try #require(BundledModelBundle.loadManifest())
        #expect(manifest.status == "bundled")
        #expect(manifest.profile == "ios-decision")
        #expect(manifest.modelId == "pico-t-q8_0")
        #expect(manifest.capMiB == 572)

        let weights = BundledModelBundle.bundledWeightURLs()
        #expect(weights.map(\.lastPathComponent) == ["pico-t-Q8_0.gguf"])

        let mapped = try BundledModelBundle.probeReadOnlyMappedWeight()
        #expect(mapped.filename == "pico-t-Q8_0.gguf")
        #expect(mapped.byteCount == 575_628_192)
        #expect(mapped.magicHeaderASCII == "GGUF")
        #expect(mapped.isInsideBundledFramework)

        let ackURL = try #require(Bundle.main.url(forResource: "ACKNOWLEDGEMENTS", withExtension: "md"))
        let ackText = try String(contentsOf: ackURL, encoding: .utf8)
        #expect(ackText.contains("### pico-t-q8_0"))
        #expect(ackText.contains("### pico-t-tokenizer"))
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

        /// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-20261226-02
        /// @entry-platform-apple-ios-20261226-02
        @Test("Task 031 AppGroupStore protects Sensitive/ and RuntimeState/ boundaries @task-031")
        func protectedAppGroupStorageLayoutResetAndBoundaries() throws {
            let tempDir = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-ios-031-\(UUID().uuidString)", isDirectory: true)
            try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
            defer { try? FileManager.default.removeItem(at: tempDir) }

            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: tempDir)
            let seeded = StoreQualificationCanary.seedAllSixStores(appGroupOverride: tempDir)
            #expect(seeded.contains("unpolar-030-app:seeded:"))

            let marker = RuntimeCrashMarker(
                pid: getpid(),
                bootSessionId: "sim-boot-031",
                phase: .load,
                startedAtEpochMs: 1_700_000_000_000
            )
            #expect(stores.appGroup.writeCrashMarker(marker) == .success(marker))
            #expect(stores.appGroup.readCrashMarker() == .success(marker))

            let beforeReport = ProtectedStorageCanary.runAppB1AndAudit(
                phase: "sim-before", runReset: false, appGroupOverride: tempDir
            )
            #expect(beforeReport.passed)
            #expect(beforeReport.audit?.allExcludedFromBackup == true)
            #if !targetEnvironment(simulator)
                #expect(beforeReport.audit?.allSensitiveCompleteOnIOS == true)
                #expect(beforeReport.audit?.allRuntimeStateAfterFirstUnlockOnIOS == true)
            #endif
            #expect(beforeReport.audit?.zeroSQLiteSidecars == true)

            let afterReport = ProtectedStorageCanary.runAppB1AndAudit(
                phase: "sim-reset", runReset: true, appGroupOverride: tempDir
            )
            #expect(afterReport.passed)
            #expect(afterReport.consentRevision == 1)
            #expect(afterReport.stampRevision == 1)
            #expect(afterReport.prefsRevision == 2)
            #expect(afterReport.filterRevision == 2)
            #expect(afterReport.decisionRevision == 2)
            #expect(afterReport.siteStateRevision == 2)
            #expect(stores.appGroup.readCrashMarker() == .success(nil))

            let b4Report = ProtectedStorageCanary.runAppB4LockedAndUnavailable(appGroupOverride: tempDir)
            #expect(b4Report.passed)
            #expect(b4Report.diagnosticsClean)
            #expect(b4Report.privateContainerViolations.isEmpty)

            let fakePrivate = tempDir.appendingPathComponent("FakePrivateDocs", isDirectory: true)
            try FileManager.default.createDirectory(at: fakePrivate, withIntermediateDirectories: true)
            let leakedFile = fakePrivate.appendingPathComponent(
                "user-preferences.v1.r00000000000000000001.json")
            try Data("{}".utf8).write(to: leakedFile)
            let violations = AppGroupStore.auditPrivateContainer(directories: [fakePrivate])
            #expect(violations.contains { $0.contains("user-preferences.v1") })

            #expect(ProtectedStorageCanary.cleanup(appGroupOverride: tempDir) == 0)
        }
    #endif
}

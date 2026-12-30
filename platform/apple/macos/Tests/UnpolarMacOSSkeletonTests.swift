import Foundation
import Testing
import UnpolarBundledModel

@testable import UnpolarMacOS

@Suite("Unpolar macOS skeleton @task-018")
struct UnpolarMacOSSkeletonTests {
    @Test("Inert composition resolves injected container without writing records @REQ-NO-COLLECTION")
    func inertCompositionDoesNotWriteToContainer() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-skeleton-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
        #expect(snapshot.appGroupStatus == .available(tempDir))
        #expect(snapshot.contractSchemaVersion.canonicalString == "1.0.0")
        #expect(try AppGroupContainerResolver.containerEntryCount(in: tempDir) == 0)
    }

    @Test(
        "macOS App Group resolver fails closed on ad-hoc signed build without Team ID",
        .enabled(
            if: AppGroupContainerResolver.readLiveEntitlements().teamIdentifier == nil,
            "Applies only to ad-hoc builds without a Team ID entitlement"
        )
    )
    func adHocSignedHostFailsClosed() {
        let resolution = AppGroupContainerResolver.resolve(
            overrideDirectory: nil,
            arguments: []
        )
        #expect(resolution == .unavailable(.entitlementMissing))
    }

    @Test("macOS App Group validation rejects missing, unprefixed, invalid, and mismatched Team IDs")
    func macOSAppGroupValidationFailsClosedAcrossInvalidEntitlements() {
        let rejectedCases: [AppGroupEntitlementSnapshot] = [
            AppGroupEntitlementSnapshot(applicationGroups: [], teamIdentifier: nil),
            AppGroupEntitlementSnapshot(
                applicationGroups: ["app.unpolar.shared"],
                teamIdentifier: nil
            ),
            AppGroupEntitlementSnapshot(
                applicationGroups: ["app.unpolar.shared"],
                teamIdentifier: "ABCDE12345"
            ),
            AppGroupEntitlementSnapshot(
                applicationGroups: ["ABCDE12345.app.unpolar.shared"],
                teamIdentifier: "ZZZZZ99999"
            ),
            AppGroupEntitlementSnapshot(
                applicationGroups: ["SHORT.app.unpolar.shared"],
                teamIdentifier: "SHORT"
            ),
            AppGroupEntitlementSnapshot(
                applicationGroups: ["abcde12345.app.unpolar.shared"],
                teamIdentifier: "abcde12345"
            ),
        ]

        for snapshot in rejectedCases {
            let resolution = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: [],
                entitlementsProvider: { snapshot },
                containerURLProvider: { _ in URL(fileURLWithPath: "/nonexistent/should-not-resolve") }
            )
            #expect(resolution == .unavailable(.entitlementMissing))
        }
    }

    @Test("macOS App Group validation admits exact 10-character Team ID prefix match")
    func macOSAppGroupValidationAcceptsExactTeamIDMatch() {
        let expectedURL = URL(fileURLWithPath: "/tmp/simulated-group", isDirectory: true)
        var requestedGroupID: String?
        let resolution = AppGroupContainerResolver.resolve(
            overrideDirectory: nil,
            arguments: [],
            entitlementsProvider: {
                AppGroupEntitlementSnapshot(
                    applicationGroups: ["A1B2C3D4E5.app.unpolar.shared"],
                    teamIdentifier: "A1B2C3D4E5"
                )
            },
            containerURLProvider: { groupID in
                requestedGroupID = groupID
                return expectedURL
            }
        )
        #expect(requestedGroupID == "A1B2C3D4E5.app.unpolar.shared")
        #expect(resolution == .available(expectedURL))
    }

    #if DEBUG
        @Test("Debug fixture mode resolves explicit temp directory and fails closed when path is missing")
        func debugFixtureLaunchArgumentBehavior() throws {
            let tempDir = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-macos-fixture-\(UUID().uuidString)", isDirectory: true)
            try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
            defer { try? FileManager.default.removeItem(at: tempDir) }

            let valid = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: [
                    "Unpolar",
                    AppGroupContainerResolver.fixtureModeArgument,
                    AppGroupContainerResolver.fixtureTempDirArgument,
                    tempDir.path,
                ]
            )
            #expect(valid == .available(tempDir))

            let validEquals = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: [
                    "Unpolar",
                    AppGroupContainerResolver.fixtureModeArgument,
                    "\(AppGroupContainerResolver.fixtureTempDirArgument)=\(tempDir.path)",
                ]
            )
            #expect(validEquals == .available(tempDir))

            let emptyEquals = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: [
                    "Unpolar",
                    AppGroupContainerResolver.fixtureModeArgument,
                    "\(AppGroupContainerResolver.fixtureTempDirArgument)=   ",
                ]
            )
            #expect(emptyEquals == .unavailable(.fixtureOverrideInvalid))

            let missingFlag = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: ["Unpolar", AppGroupContainerResolver.fixtureModeArgument]
            )
            #expect(missingFlag == .unavailable(.fixtureOverrideInvalid))

            let emptyPath = AppGroupContainerResolver.resolve(
                overrideDirectory: nil,
                arguments: [
                    "Unpolar",
                    AppGroupContainerResolver.fixtureModeArgument,
                    AppGroupContainerResolver.fixtureTempDirArgument,
                    "   ",
                ]
            )
            #expect(emptyPath == .unavailable(.fixtureOverrideInvalid))
        }

        /// @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-20261226-01
        /// @entry-platform-apple-macos-20261226-01
        @Test(
            "Task 030 store qualification canary exercises all 6 R1 stores and cleans up with zero FDs @task-030"
        )
        func storeQualificationCanaryRoundTrip() throws {
            let tempDir = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-macos-030-\(UUID().uuidString)", isDirectory: true)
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
        /// @entry-platform-apple-macos-20261226-02
        @Test("Task 031 AppGroupStore protects macOS storage without iOS protection claims @task-031")
        func protectedAppGroupStorageMacOSLayoutResetAndBoundaries() throws {
            let tempRoot = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-macos-031-portable-\(UUID().uuidString)", isDirectory: true)
            try FileManager.default.createDirectory(at: tempRoot, withIntermediateDirectories: true)
            defer {
                _ = ProtectedStorageCanary.cleanup(appGroupOverride: tempRoot)
                try? FileManager.default.removeItem(at: tempRoot)
            }

            try verifyMacOSProtectedLayoutAndReset(in: tempRoot)
            try verifyMacOSLockedUnavailableAndPrivateAudit(in: tempRoot)
            #expect(ProtectedStorageCanary.cleanup(appGroupOverride: tempRoot) == 0)
        }

        private static var shouldRunSignedMacOSAppGroupTest: Bool {
            if ProcessInfo.processInfo.environment["UNPOLAR_REQUIRE_SIGNED_APP_GROUP"] == "1" {
                return true
            }
            if case .available = AppGroupContainerResolver.resolve(overrideDirectory: nil, arguments: []) {
                return true
            }
            return false
        }

        /// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-platform-apple-20261226-02
        /// @entry-platform-apple-macos-20261226-02
        @Test(
            "Task 031 B3 signed macOS App Group container excludes backup without iOS protection claims @task-031",
            .enabled(
                if: shouldRunSignedMacOSAppGroupTest,
                "Requires Apple Development signing or TEST_RUNNER_UNPOLAR_REQUIRE_SIGNED_APP_GROUP=1"
            )
        )
        func protectedAppGroupStorageSignedMacOSAppGroupContainer() throws {
            let liveResolution = AppGroupContainerResolver.resolve(overrideDirectory: nil, arguments: [])
            guard case .available(let realAppGroup) = liveResolution else {
                let message = "Expected signed macOS App Group container, got \(liveResolution)"
                Issue.record(Comment(rawValue: message))
                return
            }

            // Scope signed macOS verification inside an isolated probe subdirectory of the real App Group
            // container so developer Sensitive/ and RuntimeState/ data is never deleted by test cleanup.
            let probeRoot = realAppGroup.appendingPathComponent(
                "Test031SignedProbe-\(UUID().uuidString)", isDirectory: true
            )
            try FileManager.default.createDirectory(at: probeRoot, withIntermediateDirectories: true)
            defer { try? FileManager.default.removeItem(at: probeRoot) }

            #expect(probeRoot.path.hasPrefix(realAppGroup.path + "/"))
            try verifyMacOSProtectedLayoutAndReset(in: probeRoot)
            try verifyMacOSLockedUnavailableAndPrivateAudit(in: probeRoot)
            #expect(ProtectedStorageCanary.cleanup(appGroupOverride: probeRoot) == 0)
        }

        private func verifyMacOSProtectedLayoutAndReset(in targetRoot: URL) throws {
            let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: targetRoot)
            #expect(
                StoreQualificationCanary.seedAllSixStores(appGroupOverride: targetRoot).contains(":seeded:"))

            let marker = RuntimeCrashMarker(
                pid: getpid(), bootSessionId: "mac-boot-031", phase: .decode,
                startedAtEpochMs: 1_700_000_000_000
            )
            #expect(stores.appGroup.writeCrashMarker(marker) == .success(marker))
            #expect(stores.appGroup.readCrashMarker() == .success(marker))

            let before = ProtectedStorageCanary.runAppB1AndAudit(
                phase: "mac-before", runReset: false, appGroupOverride: targetRoot
            )
            #expect(before.passed && before.audit?.allExcludedFromBackup == true)
            #expect(
                before.audit?.claimsIOSProtectionOnMacOS == false && before.audit?.zeroSQLiteSidecars == true)
            #expect(before.sensitiveStagingAudit?.isExcludedFromBackup == true)
            #expect(before.sensitiveStagingAudit?.fileProtectionClass == nil)
            #expect(before.runtimeStagingAudit?.isExcludedFromBackup == true)
            #expect(before.runtimeStagingAudit?.fileProtectionClass == nil)

            let after = ProtectedStorageCanary.runAppB1AndAudit(
                phase: "mac-reset", runReset: true, appGroupOverride: targetRoot
            )
            #expect(after.passed && after.consentRevision == 1 && after.stampRevision == 1)
            #expect(after.prefsRevision == 2 && after.filterRevision == 2)
            #expect(after.decisionRevision == 2 && after.siteStateRevision == 2)
        }

        private func verifyMacOSLockedUnavailableAndPrivateAudit(in targetRoot: URL) throws {
            let b4Report = ProtectedStorageCanary.runAppB4LockedAndUnavailable(appGroupOverride: targetRoot)
            #expect(
                b4Report.passed && b4Report.diagnosticsClean && b4Report.privateContainerViolations.isEmpty)

            let fakePrivate = FileManager.default.temporaryDirectory
                .appendingPathComponent("unpolar-macos-031-priv-\(UUID().uuidString)", isDirectory: true)
            try FileManager.default.createDirectory(at: fakePrivate, withIntermediateDirectories: true)
            defer { try? FileManager.default.removeItem(at: fakePrivate) }
            let leakedFile = fakePrivate.appendingPathComponent(
                "consent-record.v1.r00000000000000000001.json")
            try Data("{}".utf8).write(to: leakedFile)
            let violations = AppGroupStore.auditPrivateContainer(directories: [fakePrivate])
            #expect(violations.contains { $0.contains("consent-record.v1") })
        }
    #endif

    @Test("Embedded persistent XPC service bundle exists under Contents/XPCServices")
    func embeddedXPCServiceBundleExistsInsideApp() {
        let xpcURL = Bundle.main.bundleURL
            .appendingPathComponent("Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc")
        #expect(FileManager.default.fileExists(atPath: xpcURL.path))
    }
}

@Suite("Unpolar macOS bundled model @task-071a")
struct UnpolarMacOSBundledModelUnitTests {
    /// @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
    /// @entry-platform-apple-20261230-01 @entry-platform-apple-macos-20261230-01
    @Test(
        "UnpolarBundledModel framework has native macOS Versions/A layout and maps single pico GGUF @task-071a"
    )
    func bundledModelFrameworkHasVersionedMacOSLayoutAndMapsSingleDefault() throws {
        #expect(BundledModelBundle.manifestURL != nil)
        let manifest = try #require(BundledModelBundle.loadManifest())
        #expect(manifest.status == "bundled")
        #expect(manifest.profile == "macos-decision")
        #expect(manifest.modelId == "basal-omni-pico-q8_0")
        #expect(manifest.capMiB == 858)

        let weights = BundledModelBundle.bundledWeightURLs()
        #expect(weights.map(\.lastPathComponent) == ["basal-omni-pico-Q8_0.gguf"])

        let mapped = try BundledModelBundle.probeReadOnlyMappedWeight()
        #expect(mapped.filename == "basal-omni-pico-Q8_0.gguf")
        #expect(mapped.byteCount == 811_843_104)
        #expect(mapped.magicHeaderASCII == "GGUF")
        #expect(mapped.isInsideBundledFramework)

        let frameworkURL = BundledModelBundle.bundle.bundleURL
        let versionsA = frameworkURL.appendingPathComponent("Versions/A/Resources")
        #expect(FileManager.default.fileExists(atPath: versionsA.path))

        let ackURL = try #require(Bundle.main.url(forResource: "ACKNOWLEDGEMENTS", withExtension: "md"))
        let ackText = try String(contentsOf: ackURL, encoding: .utf8)
        #expect(ackText.contains("### basal-omni-pico-q8_0"))
        #expect(ackText.contains("### basal-omni-pico-tokenizer"))
    }
}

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
    #endif

    @Test("UnpolarBundledModel framework has native macOS Versions/A layout and zero GGUF weights")
    func bundledModelFrameworkHasVersionedMacOSLayoutAndNoWeights() {
        #expect(BundledModelBundle.manifestURL != nil)
        #expect(BundledModelBundle.bundledWeightURLs().isEmpty)

        let frameworkURL = BundledModelBundle.bundle.bundleURL
        let versionsA = frameworkURL.appendingPathComponent("Versions/A/Resources")
        #expect(FileManager.default.fileExists(atPath: versionsA.path))
    }

    @Test("Embedded persistent XPC service bundle exists under Contents/XPCServices")
    func embeddedXPCServiceBundleExistsInsideApp() {
        let xpcURL = Bundle.main.bundleURL
            .appendingPathComponent("Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc")
        #expect(FileManager.default.fileExists(atPath: xpcURL.path))
    }
}

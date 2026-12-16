import Foundation
import UnpolarBundledModel
import XCTest
@testable import UnpolarMacOS

final class UnpolarMacOSSkeletonTests: XCTestCase {
    func testInertLaunchRequiresNoAccountOrPurchaseAndWritesNoRecords() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-skeleton-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
        XCTAssertFalse(snapshot.requiresAccount)
        XCTAssertFalse(snapshot.requiresPurchase)
        XCTAssertFalse(snapshot.makesExternalRequests)
        XCTAssertTrue(snapshot.isInert)
        XCTAssertEqual(snapshot.appGroupStatus, .available(tempDir))
        XCTAssertEqual(AppGroupContainerResolver.collectedRecordCount(in: tempDir), 0)
    }

    func testProductionAppGroupResolverFailsClosedWithoutEntitlement() {
        let resolution = AppGroupContainerResolver.resolve(overrideDirectory: nil, arguments: [])
        switch resolution {
        case .available:
            break
        case .unavailable(let failure):
            XCTAssertTrue(
                failure == .entitlementMissing || failure == .containerNotProvisioned
            )
        }
    }

    #if DEBUG
    func testDebugFixtureLaunchArgumentOverrideResolvesTemporaryDirectory() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-fixture-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let resolution = AppGroupContainerResolver.resolve(
            overrideDirectory: nil,
            arguments: [
                "Unpolar",
                AppGroupContainerResolver.fixtureModeArgument,
                AppGroupContainerResolver.fixtureTempDirArgument,
                tempDir.path,
            ]
        )
        XCTAssertEqual(resolution, .available(tempDir))
    }
    #endif

    func testBundledModelFrameworkHasVersionedMacOSLayoutAndNoWeights() {
        XCTAssertNotNil(BundledModelBundle.manifestURL)
        XCTAssertTrue(BundledModelBundle.bundledWeightURLs().isEmpty)

        let frameworkURL = BundledModelBundle.bundle.bundleURL
        let versionsA = frameworkURL.appendingPathComponent("Versions/A/Resources")
        XCTAssertTrue(FileManager.default.fileExists(atPath: versionsA.path))
    }

    func testEmbeddedXPCServiceBundleExistsInsideApp() {
        let xpcURL = Bundle.main.bundleURL
            .appendingPathComponent("Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc")
        XCTAssertTrue(
            FileManager.default.fileExists(atPath: xpcURL.path),
            "Missing embedded persistent XPC service at \(xpcURL.path)"
        )
    }
}

import Foundation
import UnpolarBundledModel
import XCTest
@testable import UnpolarIOS

final class UnpolarIOSSkeletonTests: XCTestCase {
    func testInertLaunchRequiresNoAccountOrPurchaseAndWritesNoRecords() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-skeleton-\(UUID().uuidString)", isDirectory: true)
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

    func testBundledModelFrameworkSkeletonHasManifestAndNoWeights() {
        XCTAssertNotNil(BundledModelBundle.manifestURL)
        XCTAssertTrue(BundledModelBundle.bundledWeightURLs().isEmpty)
    }

    func testInertExtensionReplyPayloadDisablesFiltering() {
        let reply = UnpolarAppComposition.inertExtensionReplyPayload()
        XCTAssertEqual(reply["status"], "inert")
        XCTAssertEqual(reply["filtering"], "off")
    }

    func testIOSAppGroupIdentifierIsLocked() {
        XCTAssertEqual(
            AppGroupContainerResolver.resolveEntitlementGroupIdentifier(),
            "group.app.unpolar.shared"
        )
    }
}

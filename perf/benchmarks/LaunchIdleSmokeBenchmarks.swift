import Foundation
import UnpolarBundledModel
import XCTest
#if os(iOS)
@testable import UnpolarIOS
#elseif os(macOS)
@testable import UnpolarMacOS
#endif

/// Maintained native launch/idle smoke benchmarks (task 018 / PERF-09).
/// Physical floor-mobile (iPad Air M3) and floor-mac baselines are captured and locked in task P09.
final class LaunchIdleSmokeBenchmarks: XCTestCase {
    func testInertCompositionColdWarmSmokeLatency() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-bench-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let options = XCTMeasureOptions()
        options.iterationCount = 5
        measure(metrics: [XCTClockMetric()], options: options) {
            let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
            XCTAssertTrue(snapshot.isInert)
            XCTAssertNotNil(BundledModelBundle.manifestURL)
        }
    }

    func testIdleFootprintSmokeMeasurement() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-idle-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let options = XCTMeasureOptions()
        options.iterationCount = 3
        measure(metrics: [XCTMemoryMetric()], options: options) {
            let snapshot = UnpolarAppComposition.makeInertSnapshot(appGroupOverride: tempDir)
            XCTAssertEqual(AppGroupContainerResolver.collectedRecordCount(in: tempDir), 0)
            XCTAssertFalse(snapshot.makesExternalRequests)
        }
    }
}

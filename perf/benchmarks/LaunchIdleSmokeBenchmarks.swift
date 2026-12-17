import Foundation
import XCTest

/// Maintained native XCUITest launch/idle smoke verification and benchmarks (task 018 / PERF-09).
/// Drives the built application externally with zero module imports (`perf/AGENTS.md` DEP-01).
/// Physical floor-mobile (iPad Air M3) and floor-mac baselines are captured and locked in task P09.
final class LaunchIdleSmokeBenchmarks: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    @MainActor
    func testInertLaunchShowsStatusWithoutAccountOrPurchaseAndLeavesContainerEmpty() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-xcuitest-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir",
            tempDir.path,
        ]
        app.launch()

        let statusContainer = app.otherElements["unpolar.inert.status"]
        XCTAssertTrue(
            statusContainer.waitForExistence(timeout: 10),
            "Expected inert status container after app launch"
        )
        XCTAssertFalse(app.buttons["Sign In"].exists)
        XCTAssertFalse(app.buttons["Subscribe"].exists)
        XCTAssertFalse(app.buttons["Buy"].exists)

        let entries = try FileManager.default.contentsOfDirectory(atPath: tempDir.path)
        XCTAssertTrue(entries.isEmpty, "Expected empty App Group container after inert launch, found: \(entries)")
        app.terminate()
    }

    @MainActor
    func testApplicationLaunchSmokeMetric() throws {
        let options = XCTMeasureOptions()
        options.iterationCount = 5
        measure(metrics: [XCTApplicationLaunchMetric(waitUntilResponsive: true)], options: options) {
            let app = XCUIApplication()
            app.launch()
            app.terminate()
        }
    }

    @MainActor
    func testApplicationIdleMemorySmokeMetric() throws {
        let app = XCUIApplication()
        app.launch()
        defer { app.terminate() }

        let statusContainer = app.otherElements["unpolar.inert.status"]
        XCTAssertTrue(statusContainer.waitForExistence(timeout: 10))

        let options = XCTMeasureOptions()
        options.iterationCount = 5
        measure(metrics: [XCTMemoryMetric(application: app)], options: options) {
            XCTAssertTrue(statusContainer.exists)
        }
    }
}

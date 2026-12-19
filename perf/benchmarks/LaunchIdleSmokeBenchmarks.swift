import Foundation
import XCTest

/// Maintained native XCUITest launch/idle smoke verification and benchmarks (task 018 / task P09 / PERF-09).
/// Drives the built application externally with zero module imports (`perf/AGENTS.md` DEP-01).
/// @task-018
final class LaunchIdleSmokeBenchmarks: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @REQ-FREE @REQ-NO-COLLECTION
    @MainActor func testInertLaunchShowsStatusWithoutAccountOrPurchaseAndLeavesContainerEmpty() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-xcuitest-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        app.launch()
        defer { app.terminate() }
        #if os(macOS)
            app.activate()
        #endif

        let statusContainer = app.descendants(matching: .any)["unpolar.inert.status"].firstMatch
        XCTAssertTrue(
            statusContainer.waitForExistence(timeout: 15),
            "Expected inert status container after app launch. Hierarchy:\n\(app.debugDescription)"
        )
        XCTAssertFalse(app.buttons["Sign In"].exists)
        XCTAssertFalse(app.buttons["Subscribe"].exists)
        XCTAssertFalse(app.buttons["Buy"].exists)

        let entries = try recursiveEntries(in: tempDir)
        XCTAssertTrue(
            entries.isEmpty, "Expected empty App Group container after inert launch, found: \(entries)")
    }

    /// @task-P09 @REQ-EFFICIENCY @entry-perf-20261217-02 @device
    @MainActor func testApplicationLaunchSmokeMetric() throws {
        defer { XCUIApplication().terminate() }
        let options = XCTMeasureOptions()
        options.iterationCount = 5
        #if os(iOS)
            // iPadOS 27.2.1 drops XCTApplicationLaunchMetric signposts over local_network;
            // measure launch-to-first-responsive-UI duration via XCTClockMetric excluding teardown.
            options.invocationOptions = [.manuallyStart, .manuallyStop]
            measure(metrics: [XCTClockMetric()], options: options) {
                let app = XCUIApplication()
                app.terminate()
                startMeasuring()
                app.launch()
                let statusContainer = app.descendants(matching: .any)["unpolar.inert.status"].firstMatch
                XCTAssertTrue(statusContainer.waitForExistence(timeout: 10))
                stopMeasuring()
            }
        #else
            measure(metrics: [XCTApplicationLaunchMetric(waitUntilResponsive: true)], options: options) {
                XCUIApplication().launch()
            }
        #endif
    }

    /// @task-P09 @REQ-EFFICIENCY @entry-perf-20261217-02 @device
    @MainActor func testApplicationWarmLaunchSmokeMetric() throws {
        let warmupApp = XCUIApplication()
        defer { warmupApp.terminate() }
        for _ in 0..<2 {
            warmupApp.launch()
            _ = warmupApp.descendants(matching: .any)["unpolar.inert.status"].firstMatch.waitForExistence(
                timeout: 10)
            warmupApp.terminate()
        }

        let options = XCTMeasureOptions()
        options.iterationCount = 5
        options.invocationOptions = [.manuallyStart, .manuallyStop]
        measure(metrics: [XCTClockMetric()], options: options) {
            let app = XCUIApplication()
            startMeasuring()
            app.launch()
            let statusContainer = app.descendants(matching: .any)["unpolar.inert.status"].firstMatch
            XCTAssertTrue(statusContainer.waitForExistence(timeout: 10))
            stopMeasuring()
            app.terminate()
        }
    }

    /// @task-P09 @REQ-EFFICIENCY @entry-perf-20261217-02 @device
    @MainActor func testApplicationIdleMemorySmokeMetric() throws {
        let app = XCUIApplication()
        app.launch()
        defer { app.terminate() }

        let statusContainer = app.descendants(matching: .any)["unpolar.inert.status"].firstMatch
        XCTAssertTrue(statusContainer.waitForExistence(timeout: 10))

        let options = XCTMeasureOptions()
        options.iterationCount = 5
        measure(metrics: [XCTMemoryMetric(application: app)], options: options) {
            XCTAssertTrue(statusContainer.exists)
        }
    }

    private func recursiveEntries(in directory: URL) throws -> [String] {
        var enumerationError: Error?
        guard
            let enumerator = FileManager.default.enumerator(
                at: directory,
                includingPropertiesForKeys: nil,
                options: [],
                errorHandler: { _, error in
                    enumerationError = error
                    return false
                }
            )
        else {
            throw CocoaError(.fileReadUnknown)
        }
        var found: [String] = []
        for case let url as URL in enumerator {
            found.append(url.path)
        }
        if let enumerationError {
            throw enumerationError
        }
        return found
    }
}

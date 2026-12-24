import Foundation
import XCTest

private struct IOSVisualElementMetric: Codable {
    let identifier: String
    let width: Double
    let height: Double
    let truncated: Bool
    let overflowsContainer: Bool
}

private struct IOSVisualScreenMetrics: Codable {
    let platform: String
    let screen: String
    let appearance: String
    let textSize: String
    let elements: [IOSVisualElementMetric]
}

/// Native iOS/iPadOS inert shell visual screenshot and layout-metrics capture suite (Task P12, ios-app-visual).
/// Captures the inert shell across light/dark appearances and default vs AccessibilityXXXL Dynamic Type.
/// @task-P12 @entry-platform-apple-ios-20261224-01
final class UnpolarIOSVisualCaptureTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P12 @entry-platform-apple-ios-20261224-01
    @MainActor func testCaptureInertShellLight() throws {
        try captureInertShellPair(appearance: "light")
    }

    /// @task-P12 @entry-platform-apple-ios-20261224-01
    @MainActor func testCaptureInertShellDark() throws {
        try captureInertShellPair(appearance: "dark")
    }

    @MainActor private func captureInertShellPair(appearance: String) throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-visual-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let baseArgs = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        let defaultMetrics = try captureSingleShell(
            launchArguments: baseArgs + ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryL"],
            appearance: appearance,
            textSize: "default",
            baselineHeights: nil
        )
        let baselineByID = Dictionary(uniqueKeysWithValues: defaultMetrics.map { ($0.identifier, $0.height) })
        _ = try captureSingleShell(
            launchArguments: baseArgs
                + ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXXXL"],
            appearance: appearance,
            textSize: "accessibility-max",
            baselineHeights: baselineByID
        )
    }

    @MainActor private func captureSingleShell(
        launchArguments: [String],
        appearance: String,
        textSize: String,
        baselineHeights: [String: Double]?
    ) throws -> [IOSVisualElementMetric] {
        let app = XCUIApplication()
        app.launchArguments = launchArguments
        app.launch()
        defer { app.terminate() }

        let titleEl = app.staticTexts["unpolar.inert.title"]
        let statusEl = app.staticTexts["unpolar.inert.status.body"]
        let privacyEl = app.staticTexts["unpolar.inert.privacy"]
        XCTAssertTrue(titleEl.waitForExistence(timeout: 15), "Missing unpolar.inert.title")
        XCTAssertTrue(statusEl.waitForExistence(timeout: 5), "Missing unpolar.inert.status.body")
        XCTAssertTrue(privacyEl.waitForExistence(timeout: 5), "Missing unpolar.inert.privacy")

        let appBounds = app.frame
        let elements = [titleEl, statusEl, privacyEl]
        let metrics = elements.enumerated().map { idx, element -> IOSVisualElementMetric in
            let frame = element.frame
            let overlapsNext =
                idx + 1 < elements.count && frame.maxY > elements[idx + 1].frame.minY + 1
            let failedToGrow =
                baselineHeights?[element.identifier].map { Double(frame.height) <= $0 } ?? false
            let overflows =
                frame.minX < appBounds.minX - 1
                || frame.maxX > appBounds.maxX + 1
                || frame.maxY > appBounds.maxY + 1
                || frame.height <= 0
                || overlapsNext
            return IOSVisualElementMetric(
                identifier: element.identifier,
                width: Double(frame.width),
                height: Double(frame.height),
                truncated: failedToGrow || overlapsNext || frame.height <= 0,
                overflowsContainer: overflows
            )
        }

        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "visual-ios-inert-status-\(appearance)-\(textSize).png"
        shot.lifetime = .keepAlways
        add(shot)

        let payload = IOSVisualScreenMetrics(
            platform: "ios",
            screen: "UnpolarInertStatusView",
            appearance: appearance,
            textSize: textSize,
            elements: metrics
        )
        try attachMetrics(payload, name: "visual-metrics-ios-inert-status-\(appearance)-\(textSize).json")
        return metrics
    }

    private func attachMetrics(_ payload: IOSVisualScreenMetrics, name: String) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let text = String(bytes: try encoder.encode(payload), encoding: .utf8) ?? ""
        let attachment = XCTAttachment(string: text)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}

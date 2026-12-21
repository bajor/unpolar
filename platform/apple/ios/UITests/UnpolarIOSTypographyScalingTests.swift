import Foundation
import XCTest

/// Native iOS/iPadOS accessibility text-scaling verification via system Dynamic Type launch arguments (Task P11, B5).
/// @task-P11 @entry-platform-apple-ios-20261221-01 @entry-platform-apple-20261221-01
final class UnpolarIOSTypographyScalingTests: XCTestCase {
    private struct TextMeasurement: Codable {
        let identifier: String
        let height: Double
        let width: Double
    }

    private struct ScalingComparison: Codable {
        let platform: String
        let defaultMeasurements: [TextMeasurement]
        let accessibilityMeasurements: [TextMeasurement]
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P11 @entry-platform-apple-ios-20261221-01 @entry-platform-apple-20261221-01
    @MainActor func testInertShellTextScalesAtLargestAccessibilitySize() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-ios-type-scale-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let baseArgs = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        let defaultMeasures = try captureMeasurements(
            launchArguments: baseArgs + [
                "-UIPreferredContentSizeCategoryName",
                "UICTContentSizeCategoryL",
            ],
            screenshotName: "typography-ios-default.png"
        )
        let accessibilityMeasures = try captureMeasurements(
            launchArguments: baseArgs + [
                "-UIPreferredContentSizeCategoryName",
                "UICTContentSizeCategoryAccessibilityXXXL",
            ],
            screenshotName: "typography-ios-accessibility-max.png"
        )

        let comparison = ScalingComparison(
            platform: "ios",
            defaultMeasurements: defaultMeasures,
            accessibilityMeasurements: accessibilityMeasures
        )
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let jsonText = String(bytes: try encoder.encode(comparison), encoding: .utf8) ?? ""
        let reportAttachment = XCTAttachment(string: jsonText)
        reportAttachment.name = "typography-ios-scaling.json"
        reportAttachment.lifetime = .keepAlways
        add(reportAttachment)

        XCTAssertEqual(defaultMeasures.count, accessibilityMeasures.count)
        for (defItem, axItem) in zip(defaultMeasures, accessibilityMeasures) {
            XCTAssertEqual(defItem.identifier, axItem.identifier)
            XCTAssertGreaterThan(
                axItem.height,
                defItem.height,
                "Expected iOS text '\(defItem.identifier)' to scale larger at AX5 "
                    + "(default height=\(defItem.height), AX5 height=\(axItem.height))"
            )
        }
    }

    @MainActor private func captureMeasurements(
        launchArguments: [String],
        screenshotName: String
    ) throws -> [TextMeasurement] {
        let app = XCUIApplication()
        app.launchArguments = launchArguments
        app.launch()
        defer { app.terminate() }

        let titleEl = app.staticTexts["unpolar.inert.title"]
        let statusEl = app.staticTexts["unpolar.inert.status.body"]
        let privacyEl = app.staticTexts["unpolar.inert.privacy"]

        XCTAssertTrue(titleEl.waitForExistence(timeout: 15), "Missing unpolar.inert.title in iOS shell")
        XCTAssertTrue(statusEl.waitForExistence(timeout: 5), "Missing unpolar.inert.status.body in iOS shell")
        XCTAssertTrue(privacyEl.waitForExistence(timeout: 5), "Missing unpolar.inert.privacy in iOS shell")

        let screenshot = XCTAttachment(screenshot: app.screenshot())
        screenshot.name = screenshotName
        screenshot.lifetime = .keepAlways
        add(screenshot)

        return [titleEl, statusEl, privacyEl].map { element in
            TextMeasurement(
                identifier: element.identifier,
                height: Double(element.frame.height),
                width: Double(element.frame.width)
            )
        }
    }
}

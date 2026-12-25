import Foundation
import XCTest

/// Native macOS smoke journey verifying inert launch, absent-consent state,
/// and zero collection in an isolated App Group fixture container (Task 022, SMK-01, B4).
/// @task-022 @REQ-INFORMED-CONSENT @entry-platform-apple-20261225-01 @entry-platform-apple-macos-20261225-01
final class UnpolarMacOSSmokeTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-022 @REQ-INFORMED-CONSENT @entry-platform-apple-20261225-01 @entry-platform-apple-macos-20261225-01
    @MainActor func testInertLaunchShowsAbsentConsentAndCollectsNothing() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-smoke-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        app.launch()
        defer { app.terminate() }

        let statusBody = app.staticTexts["unpolar.inert.status.body"]
        XCTAssertTrue(
            statusBody.waitForExistence(timeout: 15),
            "Expected inert status text on macOS launch. Hierarchy:\n\(app.debugDescription)"
        )

        let consentText = app.staticTexts["unpolar.inert.consent"]
        XCTAssertTrue(
            consentText.waitForExistence(timeout: 10),
            "Expected absent-consent state on macOS launch. Hierarchy:\n\(app.debugDescription)"
        )
        let consentCopy = (consentText.value as? String ?? consentText.label)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        XCTAssertFalse(
            consentCopy.isEmpty,
            "Absent-consent state must present non-empty localized copy"
        )

        let privacyText = app.staticTexts["unpolar.inert.privacy"]
        XCTAssertTrue(privacyText.exists, "Expected localized privacy statement on macOS inert launch")

        for blockedLabel in ["Sign In", "Log In", "Subscribe", "Buy", "Upgrade"] {
            XCTAssertFalse(app.buttons[blockedLabel].exists, "Unexpected blocking '\(blockedLabel)' button")
        }

        let collected = try FileManager.default.contentsOfDirectory(atPath: tempDir.path)
        XCTAssertTrue(
            collected.isEmpty,
            "macOS inert launch with absent consent must collect/write zero files, found: \(collected)"
        )
    }
}

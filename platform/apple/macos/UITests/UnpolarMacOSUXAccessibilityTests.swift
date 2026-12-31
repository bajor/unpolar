import Foundation
import XCTest

/// Native macOS UX accessibility-tree verification and screen capture (Task P10, macos-app-ux).
/// Drives the built macOS app externally through XCTest accessibility APIs.
/// @task-P10 @entry-platform-apple-macos-20261217-02
final class UnpolarMacOSUXAccessibilityTests: XCTestCase {
    private struct CapturedElement: Codable {
        let type: String
        let identifier: String
        let label: String
        let interactive: Bool
        let enabled: Bool
        let hittable: Bool
    }

    private struct AccessibilitySnapshot: Codable {
        let platform: String
        let screen: String
        let elements: [CapturedElement]
    }

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-P10 @entry-platform-apple-macos-20261217-02
    @MainActor func testCaptureMacOSAccessibilityTreeAndUsableDefaults() throws {
        let tempDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-macos-ux-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tempDir) }

        let app = XCUIApplication()
        app.launchArguments = [
            "--unpolar-fixture-mode",
            "--unpolar-app-group-temp-dir=\(tempDir.path)",
        ]
        app.launch()
        defer { app.terminate() }
        app.activate()

        let rootPredicate = NSPredicate(format: "identifier BEGINSWITH 'unpolar.'")
        let rootContainer = app.descendants(matching: .any).matching(rootPredicate).firstMatch
        XCTAssertTrue(
            rootContainer.waitForExistence(timeout: 15),
            "Expected an identifiable unpolar.* root view in macOS accessibility tree. "
                + "Hierarchy:\n\(app.debugDescription)"
        )
        let rootIdentifier = rootContainer.identifier
        let screenName = rootIdentifier == "unpolar.inert.status" ? "UnpolarInertStatusView" : rootIdentifier

        for blockedLabel in ["Sign In", "Log In", "Subscribe", "Buy", "Upgrade"] {
            XCTAssertFalse(
                app.buttons[blockedLabel].exists,
                "Usable defaults violation: unexpected blocking '\(blockedLabel)' button on launch"
            )
        }

        var captured: [CapturedElement] = [
            CapturedElement(
                type: "container",
                identifier: rootIdentifier,
                label: rootContainer.label,
                interactive: false,
                enabled: rootContainer.isEnabled,
                hittable: rootContainer.isHittable
            )
        ]
        captured.append(contentsOf: collectStaticTextElements(app: app))
        captured.append(contentsOf: collectInteractiveElements(app: app))
        try attachUXArtifacts(app: app, screenName: screenName, captured: captured)
    }

    @MainActor private func collectStaticTextElements(app: XCUIApplication) -> [CapturedElement] {
        let staticTexts = app.staticTexts.allElementsBoundByIndex
        XCTAssertGreaterThanOrEqual(
            staticTexts.count,
            3,
            "Expected localized title, status, and privacy static texts in macOS accessibility tree"
        )
        return staticTexts.map { textEl in
            let trimmed = (textEl.value as? String ?? textEl.label)
                .trimmingCharacters(in: .whitespacesAndNewlines)
            XCTAssertFalse(
                trimmed.isEmpty,
                "Static text in macOS accessibility tree must carry readable copy"
            )
            return CapturedElement(
                type: "staticText",
                identifier: textEl.identifier,
                label: trimmed,
                interactive: false,
                enabled: textEl.isEnabled,
                hittable: textEl.isHittable
            )
        }
    }

    @MainActor private func collectInteractiveElements(app: XCUIApplication) -> [CapturedElement] {
        var captured: [CapturedElement] = []
        let mainWindow = app.windows.firstMatch
        let interactiveQueries: [(String, XCUIElementQuery)] = [
            ("button", mainWindow.buttons),
            ("checkBox", mainWindow.checkBoxes),
            ("switch", mainWindow.switches),
            ("popUpButton", mainWindow.popUpButtons),
            ("slider", mainWindow.sliders),
            ("textField", mainWindow.textFields),
        ]
        for (kind, query) in interactiveQueries {
            for element in query.allElementsBoundByIndex where element.exists {
                let candidateLabel = element.label.isEmpty ? element.title : element.label
                let label = candidateLabel.trimmingCharacters(in: .whitespacesAndNewlines)
                if element.identifier.hasPrefix("_XCUI:") || element.identifier.hasPrefix("_NS:") {
                    continue
                }
                let isAppKitOverlayScroller =
                    kind == "button" && element.identifier.isEmpty && label.isEmpty
                    && !element.isEnabled && element.frame.width <= 16
                if isAppKitOverlayScroller {
                    continue
                }
                XCTAssertFalse(
                    label.isEmpty,
                    "Discoverability violation: interactive macOS \(kind) '\(element.identifier)' "
                        + "lacks an accessibility label"
                )
                captured.append(
                    CapturedElement(
                        type: kind,
                        identifier: element.identifier,
                        label: label,
                        interactive: true,
                        enabled: element.isEnabled,
                        hittable: element.isHittable
                    )
                )
            }
        }
        return captured
    }

    @MainActor private func attachUXArtifacts(
        app: XCUIApplication,
        screenName: String,
        captured: [CapturedElement]
    ) throws {
        let treeAttachment = XCTAttachment(string: app.debugDescription)
        treeAttachment.name = "ux-accessibility-tree.txt"
        treeAttachment.lifetime = .keepAlways
        add(treeAttachment)

        let snapshot = AccessibilitySnapshot(
            platform: "macos",
            screen: screenName,
            elements: captured
        )
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let snapshotData = try encoder.encode(snapshot)
        let snapshotText = String(bytes: snapshotData, encoding: .utf8) ?? ""
        let snapshotAttachment = XCTAttachment(string: snapshotText)
        snapshotAttachment.name = "ux-accessibility-snapshot.json"
        snapshotAttachment.lifetime = .keepAlways
        add(snapshotAttachment)

        let screenAttachment = XCTAttachment(screenshot: app.screenshot())
        screenAttachment.name = "ux-screen-inert-status.png"
        screenAttachment.lifetime = .keepAlways
        add(screenAttachment)
    }
}

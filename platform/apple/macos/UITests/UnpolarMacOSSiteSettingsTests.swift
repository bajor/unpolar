import Foundation
import XCTest

/// Native macOS accessibility-tree Settings journeys for task 040 (`040-bdd` B1–B6, A1–A2).
/// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
final class UnpolarMacOSSiteSettingsTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
    @MainActor func testB1B2B3B5A1A2SiteSwitchesConflictAndRelaunch() throws {
        try SiteSettingsJourneyRunner.runSiteSwitchesConflictAndRelaunch(platform: .macos)
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
    @MainActor func testB4DeniedAndUnknownSafariAccessGuidance() throws {
        try SiteSettingsJourneyRunner.runSafariAccessGuidance(platform: .macos)
    }

    /// @task-040 @task-040a @REQ-AGENCY @REQ-EFFICIENCY
    /// @entry-platform-apple-20261228-01 @entry-platform-apple-macos-20261228-01
    /// @entry-platform-apple-20261229-02 @entry-platform-apple-macos-20261229-02
    /// @entry-platform-apple-20261230-03 @entry-platform-apple-macos-20261230-02
    @MainActor func testB6DecisionSettingsValidationPersistenceAndInfoSheets() throws {
        try SiteSettingsJourneyRunner.runDecisionSettingsValidationAndInfo(platform: .macos)
    }

    /// @task-040a @REQ-EFFICIENCY @entry-platform-apple-20261230-03 @entry-platform-apple-macos-20261230-02
    @MainActor func test040aB5TuningStatsAndGenerationScopedReset() throws {
        try SiteSettingsJourneyRunner.runTuningStatsAndReset(platform: .macos)
    }
}

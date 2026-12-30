import Foundation
import XCTest

/// Native iOS/iPadOS accessibility-tree Settings journeys for task 040 (`040-bdd` B1–B6, A1–A2).
/// @task-040 @REQ-SITE-CHOICE @REQ-EFFICIENCY @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
final class UnpolarIOSSiteSettingsTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
    @MainActor func testB1B2B3B5A1A2SiteSwitchesConflictAndRelaunch() throws {
        try SiteSettingsJourneyRunner.runSiteSwitchesConflictAndRelaunch(platform: .ios)
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
    @MainActor func testB4DeniedAndUnknownSafariAccessGuidance() throws {
        try SiteSettingsJourneyRunner.runSafariAccessGuidance(platform: .ios)
    }

    /// @task-040 @task-040a @REQ-AGENCY @REQ-EFFICIENCY
    /// @entry-platform-apple-20261228-01 @entry-platform-apple-ios-20261228-01
    /// @entry-platform-apple-20261230-03 @entry-platform-apple-ios-20261230-02
    @MainActor func testB6DecisionSettingsValidationPersistenceAndInfoSheets() throws {
        try SiteSettingsJourneyRunner.runDecisionSettingsValidationAndInfo(platform: .ios)
    }

    /// @task-040a @REQ-EFFICIENCY @entry-platform-apple-20261230-03 @entry-platform-apple-ios-20261230-02
    @MainActor func test040aB5TuningStatsAndGenerationScopedReset() throws {
        try SiteSettingsJourneyRunner.runTuningStatsAndReset(platform: .ios)
    }
}

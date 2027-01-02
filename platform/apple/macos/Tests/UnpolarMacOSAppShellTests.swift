import Foundation
import Testing

@testable import UnpolarMacOS

/// Behavioral checks for task `041a` on macOS (`B1`–`B4`, `A1`).
/// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY @REQ-SENSITIVE-BY-DEFAULT
/// @entry-platform-apple-20270101-03 @entry-platform-apple-macos-20270101-02
@Suite("macOS App Shell, Safari Setup, Model Prep, and Local Reset @task-041a")
struct UnpolarMacOSAppShellTests {
    /// @task-041a @REQ-INFORMED-CONSENT @REQ-AGENCY
    /// @entry-platform-apple-20270101-03 @entry-platform-apple-macos-20270101-02
    @MainActor
    @Test("B1 B4: macOS shell handoff, model-prep transitions, and Legal & About resources")
    func macOSShellHandoffModelPrepAndLegalAbout() async throws {
        let dir = try Self.makeTempDir("b1-b4")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeSingleSiteCatalog()
        let agreement = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        agreement.hasTickedAcceptance = true
        agreement.acceptAgreement()
        agreement.finishOnboarding()
        #expect(agreement.stage == .complete)

        let prep = UnpolarAppComposition.makeModelPreparationController(
            readinessProvider: { .needsPreparation },
            runner: { report in
                report(0.5, .runningSelfCheck)
                return .success(Void())
            },
            appGroupOverride: dir
        )
        #expect(prep.state == .needsPreparation)
        prep.startPreparation()
        for _ in 0..<100 where prep.state != .ready {
            try await Task.sleep(nanoseconds: 20_000_000)
        }
        #expect(prep.state == .ready)

        let verified = try R1LegalBundle.loadVerifiedBundle()
        #expect(verified.document(language: .english, kind: .aiNotice) != nil)
        #expect(verified.document(language: .polish, kind: .aiNotice) != nil)
        #expect((R1LegalBundle.loadAcknowledgementsText() ?? "").contains("unpolar"))
    }

    /// @task-041a @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT
    /// @entry-platform-apple-20270101-03 @entry-platform-apple-macos-20270101-02
    @MainActor
    @Test("B2 B3: macOS local reset succeeds after withdrawal and increments revisions")
    func macOSLocalResetAfterWithdrawalIncrementsRevisions() throws {
        let dir = try Self.makeTempDir("b2-b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeSingleSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let agreement = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        agreement.hasTickedAcceptance = true
        agreement.acceptAgreement()
        agreement.finishOnboarding()

        let settings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        let filterRec = try UnpolarAppComposition.FilterRecord(
            filterRevision: 1,
            filters: [
                try UnpolarAppComposition.DomainFilter(
                    filterId: try UnpolarAppComposition.FilterIdentifier("flt-mac"),
                    domain: try UnpolarAppComposition.Domain("alpha.example"),
                    active: true,
                    questionIds: [try UnpolarAppComposition.QuestionIdentifier("q-1")]
                )
            ]
        )
        _ = try stores.filterSettings.filterRevision.write(
            filterRec, expectedRevision: 0, role: .containingApp
        ).get()
        settings.setSiteFiltering(siteId: try UnpolarAppComposition.SiteIdentifier("alpha"), enabled: false)
        settings.applyDecisionSettings(timeoutSeconds: 8, windowItems: 4, cacheEntries: 1000)

        #expect(agreement.withdrawAgreement())
        #expect(!agreement.isAuthorized)
        guard case .succeeded(let summary) = settings.confirmDeleteAllLocalData() else {
            Issue.record("B2/B3 failed on macOS: expected .succeeded reset after withdrawal")
            return
        }
        #expect(summary.filterRevision == 2 && summary.preferencesRevision == 2)
        #expect(summary.decisionSettingsRevision == 2 && summary.statsResetGeneration == 1)
        #expect(!agreement.isAuthorized)
    }

    /// Regression test for Swift 6 MainActor isolation and embedded Safari extension bundle ID match.
    @Test("SafariServices MainActor query @task-041c @REQ-AGENCY @entry-platform-apple-20270102-01")
    @MainActor
    func safariServicesStateQueryCompletesCleanlyOnMainActor() async throws {
        let appexURL = Bundle.main.bundleURL
            .appendingPathComponent("Contents/PlugIns/UnpolarSafariExtension.appex", isDirectory: true)
        let appexBundle = try #require(Bundle(url: appexURL))
        #expect(appexBundle.bundleIdentifier == UnpolarSafariSetupGuideView.macOSSafariExtensionBundleId)
        let state = await UnpolarSafariSetupGuideView.fetchMacOSSafariExtensionState()
        #expect(state != .checking)
    }

    /// Regression test: fixture tuning-stats seeding requires an isolated sandbox directory.
    @Test("Fixture tuning stats require sandbox @task-041c @REQ-AGENCY @entry-platform-apple-20270102-01")
    @MainActor
    func fixtureTuningStatsSeedRequiresIsolatedSandbox() throws {
        let sandbox = try Self.makeTempDir("seed-tuning")
        defer { try? FileManager.default.removeItem(at: sandbox) }
        let seeded = UnpolarAppComposition.makeSiteSettingsController(
            catalog: try Self.makeSingleSiteCatalog(),
            appGroupOverride: sandbox,
            arguments: ["--unpolar-fixture-mode", "--unpolar-fixture-seed-tuning-stats"]
        )
        #expect(!seeded.tuningSummary.isEmpty)
        seeded.resetTuningStats()
        #expect(seeded.tuningSummary.isEmpty)

        // Relaunch in same sandbox after reset must stay empty (statsResetGeneration > 0).
        let relaunched = UnpolarAppComposition.makeSiteSettingsController(
            catalog: try Self.makeSingleSiteCatalog(),
            appGroupOverride: sandbox,
            arguments: ["--unpolar-fixture-mode", "--unpolar-fixture-seed-tuning-stats"]
        )
        #expect(relaunched.tuningSummary.isEmpty)
    }

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041a-macos-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func makeSingleSiteCatalog() throws -> UnpolarAppComposition.Catalog {
        try UnpolarAppComposition.Catalog(sites: [
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("alpha"),
                name: "Alpha",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://alpha.example/*",
                        registrableDomain: try UnpolarAppComposition.Domain("alpha.example"),
                        canonicalDomain: try UnpolarAppComposition.Domain("alpha.example")
                    )
                ],
                reads: ["post text"]
            )
        ])
    }
}

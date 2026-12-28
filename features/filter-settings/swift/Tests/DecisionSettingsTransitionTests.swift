import FilterSettingsAdapters
import FilterSettingsComposition
import FilterSettingsDomain
import Foundation
import PropertyBased
import SharedContracts
import Testing

private struct BoundaryCase: Sendable {
    let timeoutMs: Int
    let window: Int
    let cache: Int
}

private struct PresentationCase: Sendable {
    let status: SiteStatus
    let activeQuestions: Int
    let safariAccess: SafariAccessState
    let expectedChecked: Bool
    let expectedDisabled: Bool
    let expectedGuidance: Bool
    let expectedWording: SiteStatusWording
}

/// Behavioral, integration, and property tests for task 040: `DecisionSettingsTransition`,
/// app-only `Sensitive/` persistence, and `SiteSettingsPresentation` rules (`040-bdd` B4, B6, A1).
/// @task-040 @REQ-EFFICIENCY @REQ-SITE-CHOICE @entry-filter-settings-20261228-01
@Suite("DecisionSettings transition and site presentation @task-040")
struct DecisionSettingsTransitionTests {
    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    /// @task-040 @REQ-EFFICIENCY @entry-filter-settings-20261228-01
    @Test("B6: Fresh defaults match budgets and out-of-range refusal writes nothing @task-040")
    func freshDefaultsAndOutOfRangeRefusalWriteNothing() throws {
        let dir = try Self.makeTempDir("b6-refuse")
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: .empty)

        let initial = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready
        )
        #expect(initial.effectiveRevision.decisionSettingsRevision == 0)
        #expect(initial.waitSettings.timeoutMs == 5000)
        #expect(initial.waitSettings.windowItems == 10)
        #expect(initial.waitSettings.lookaheadItems == 3)
        #expect(initial.waitSettings.cacheEntries == 2000)

        let refused = authority.apply(
            .setDecisionSettings(timeoutMs: 5000, windowItems: 11, cacheEntries: 2000, expectedRevision: 0),
            role: .containingApp
        )
        #expect(refused == .rejected(.windowOutOfRange(windowItems: 11, min: 1, max: 10), currentRevision: 0))
        #expect(stores.decisionSettings.read() == .success(.absent))
    }

    private static let namedInvalidBoundaryCases: [BoundaryCase] = [
        BoundaryCase(timeoutMs: 2000, window: 10, cache: 2000),
        BoundaryCase(timeoutMs: 31000, window: 10, cache: 2000),
        BoundaryCase(timeoutMs: 3500, window: 10, cache: 2000),
        BoundaryCase(timeoutMs: 5000, window: 0, cache: 2000),
        BoundaryCase(timeoutMs: 5000, window: 11, cache: 2000),
        BoundaryCase(timeoutMs: 5000, window: 10, cache: 99),
        BoundaryCase(timeoutMs: 5000, window: 10, cache: 10001),
    ]

    /// @task-040 @REQ-EFFICIENCY @entry-filter-settings-20261228-01
    @Test(
        "B6: All named out-of-range boundaries are rejected deterministically @task-040",
        arguments: namedInvalidBoundaryCases
    )
    private func namedOutOfRangeBoundariesRejected(_ spec: BoundaryCase) {
        let outcome = DecisionSettingsTransition.apply(
            command: .setDecisionSettings(
                timeoutMs: spec.timeoutMs,
                windowItems: spec.window,
                cacheEntries: spec.cache,
                expectedRevision: 0
            ),
            current: nil
        )
        guard case .rejected = outcome else {
            Issue.record("Expected rejection for \(spec), got \(outcome)")
            return
        }
    }

    /// @task-040 @REQ-EFFICIENCY @entry-filter-settings-20261228-01
    @Test("B6: Extension handler role cannot write DecisionSettings @task-040")
    func extensionRoleCannotWriteDecisionSettings() throws {
        let dir = try Self.makeTempDir("b6-role")
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: .empty)

        let result = authority.apply(
            .setDecisionSettings(timeoutMs: 5000, windowItems: 3, cacheEntries: 2000, expectedRevision: 0),
            role: .extensionHandler
        )
        #expect(result == .rejected(.forbiddenRole, currentRevision: 0))
        #expect(stores.decisionSettings.read() == .success(.absent))
    }

    /// @task-040 @REQ-EFFICIENCY @entry-filter-settings-20261228-01
    @Test("B6: Setting window=3 commits rev 1 in Sensitive/ with zero sync files and enforces CAS @task-040")
    func windowCommitCASAndSensitiveOnlyLayout() throws {
        let dir = try Self.makeTempDir("b6-save")
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: .empty)

        let saved = authority.apply(
            .setDecisionSettings(timeoutMs: 5000, windowItems: 3, cacheEntries: 2000, expectedRevision: 0),
            role: .containingApp
        )
        guard case .committed(let rev, let wait, let changed) = saved else {
            Issue.record("Expected window=3 commit, got \(saved)")
            return
        }
        #expect(rev == 1 && changed == true)
        #expect(wait.windowItems == 3 && wait.lookaheadItems == 3)

        let stale = authority.apply(
            .setDecisionSettings(timeoutMs: 6000, windowItems: 3, cacheEntries: 2000, expectedRevision: 0),
            role: .containingApp
        )
        #expect(stale == .rejected(.staleRevision(expected: 0, actual: 1), currentRevision: 1))

        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])
        let sensitiveFiles = try FileManager.default.contentsOfDirectory(
            atPath: dir.appendingPathComponent("Sensitive", isDirectory: true).path
        )
        #expect(
            sensitiveFiles.contains { $0.hasPrefix("decision-settings.v1.r") && $0.hasSuffix("1.json") }
        )
        #expect(sensitiveFiles.allSatisfy { !$0.lowercased().contains("sync") })
    }

    /// @task-040 @REQ-EFFICIENCY @entry-filter-settings-20261228-01
    @Test("B6 property check: DecisionSettingsTransition enforces bounds and lookahead clamp @task-040")
    func decisionSettingsPropertyCheck() async {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 250 : 80
        let gen = zip(Gen.int(in: 0...35), Gen.int(in: -1...13), Gen.int(in: 0...10500))
        await propertyCheck(count: count, input: gen) { timeoutSec, window, cache in
            let outcome = DecisionSettingsTransition.apply(
                command: .setDecisionSettings(
                    timeoutMs: timeoutSec * 1000,
                    windowItems: window,
                    cacheEntries: cache,
                    expectedRevision: 0
                ),
                current: nil
            )
            let valid =
                (3...30).contains(timeoutSec)
                && (1...10).contains(window)
                && (100...10000).contains(cache)
            switch outcome {
            case .updated(let rec):
                #expect(valid)
                #expect(rec.decisionSettingsRevision == 1)
                #expect(rec.waitSettings.lookaheadItems == min(3, window))
            case .unchanged:
                #expect(valid && timeoutSec == 5 && window == 10 && cache == 2000)
            case .rejected:
                #expect(!valid)
            }
        }
    }

    private static let presentationCases: [PresentationCase] = [
        PresentationCase(
            status: .needsSafariAccess, activeQuestions: 2, safariAccess: .notGranted,
            expectedChecked: true, expectedDisabled: false, expectedGuidance: true,
            expectedWording: .needsSafariAccess),
        PresentationCase(
            status: .active, activeQuestions: 2, safariAccess: .unknown,
            expectedChecked: true, expectedDisabled: false, expectedGuidance: false,
            expectedWording: .onSafariUnknown),
        PresentationCase(
            status: .active, activeQuestions: 0, safariAccess: .unknown,
            expectedChecked: true, expectedDisabled: false, expectedGuidance: false,
            expectedWording: .onNoFilters),
        PresentationCase(
            status: .paused(.agreementMissing), activeQuestions: 0, safariAccess: .unknown,
            expectedChecked: false, expectedDisabled: true, expectedGuidance: false,
            expectedWording: .paused(.agreementMissing)),
        PresentationCase(
            status: .off, activeQuestions: 2, safariAccess: .granted,
            expectedChecked: false, expectedDisabled: false, expectedGuidance: false,
            expectedWording: .off),
        PresentationCase(
            status: .degraded(.extractionBroken), activeQuestions: 2, safariAccess: .granted,
            expectedChecked: true, expectedDisabled: false, expectedGuidance: false,
            expectedWording: .degradedExtractionBroken),
        PresentationCase(
            status: .modelUnavailable(.memory), activeQuestions: 2, safariAccess: .granted,
            expectedChecked: true, expectedDisabled: false, expectedGuidance: false,
            expectedWording: .modelUnavailable(.memory)),
    ]

    /// @task-040 @REQ-SITE-CHOICE @entry-filter-settings-20261228-01
    @Test(
        "B4: SiteSettingsPresentation projects switch and wording states @task-040",
        arguments: presentationCases
    )
    private func siteSettingsPresentationProjectsStates(_ spec: PresentationCase) {
        let result = SiteSettingsPresentation.siteSwitch(
            status: spec.status, activeQuestions: spec.activeQuestions, safariAccess: spec.safariAccess
        )
        #expect(result.isChecked == spec.expectedChecked)
        #expect(result.isDisabled == spec.expectedDisabled)
        #expect(result.needsSafariGuidance == spec.expectedGuidance)
        #expect(result.wording == spec.expectedWording)
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-filter-settings-20261228-01
    @Test("B4: Global filtering switch disables on non-current consent or storage lock @task-040")
    func globalFilteringDisablementPolicy() throws {
        let alpha = try SiteId("alpha")
        let healthy = [
            try SiteStatusEntry(siteId: alpha, status: .active, activeQuestions: 1, isNew: false)
        ]
        let locked = [
            try SiteStatusEntry(siteId: alpha, status: .paused(.locked), activeQuestions: 0, isNew: false)
        ]
        #expect(
            SiteSettingsPresentation.isGlobalFilteringDisabled(
                consentStatus: .current, sites: healthy) == false
        )
        #expect(
            SiteSettingsPresentation.isGlobalFilteringDisabled(
                consentStatus: .missing, sites: healthy) == true
        )
        #expect(
            SiteSettingsPresentation.isGlobalFilteringDisabled(
                consentStatus: .current, sites: locked) == true
        )
    }
}

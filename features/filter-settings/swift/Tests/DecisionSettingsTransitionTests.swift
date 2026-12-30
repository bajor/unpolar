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
    let lookahead: Int
    let maxVisible: Int
    let capPerMinute: Int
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

/// Behavioral, integration, and property tests for tasks 040 & 040a: `DecisionSettingsTransition`,
/// app-only `Sensitive/` persistence, and `SiteSettingsPresentation` rules (`040-bdd`, `040a-bdd` B2).
/// @task-040 @task-040a @REQ-EFFICIENCY @REQ-AGENCY @REQ-SITE-CHOICE
/// @entry-filter-settings-20261228-01 @entry-filter-settings-20261230-01
@Suite("DecisionSettings transition and site presentation @task-040 @task-040a")
struct DecisionSettingsTransitionTests {
    /// @task-040 @task-040a @REQ-EFFICIENCY @REQ-AGENCY
    /// @entry-filter-settings-20261228-01 @entry-filter-settings-20261230-01
    @Test("B6/B2: Fresh defaults match budgets and out-of-range refusal writes nothing @task-040 @task-040a")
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
        #expect(initial.statsResetGeneration == 0)
        #expect(initial.waitSettings == DecisionWaitSettingsDTO.r1Default)
        #expect(DecisionWaitBounds.r1Default.isDefault(initial.waitSettings))

        let refused = authority.apply(
            .updateDecisionSettings(
                timeoutMs: 5000,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: 21,
                lookaheadItems: 3,
                maxVisibleItems: 16,
                classificationCapPerMinute: 60,
                cacheEntries: 2000,
                expectedRevision: 0
            ),
            role: .containingApp
        )
        #expect(refused == .rejected(.windowOutOfRange(windowItems: 21, min: 0, max: 20), currentRevision: 0))
        #expect(stores.decisionSettings.read() == .success(.absent))
    }

    /// @task-040 @task-040a @REQ-EFFICIENCY @REQ-AGENCY
    /// @entry-filter-settings-20261228-01 @entry-filter-settings-20261230-01
    @Test(
        "B6/B2: All named out-of-range boundaries are rejected deterministically @task-040 @task-040a",
        arguments: namedInvalidBoundaryCases
    )
    private func namedOutOfRangeBoundariesRejected(_ spec: BoundaryCase) {
        let outcome = DecisionSettingsTransition.apply(
            command: .updateDecisionSettings(
                timeoutMs: spec.timeoutMs,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: spec.window,
                lookaheadItems: spec.lookahead,
                maxVisibleItems: spec.maxVisible,
                classificationCapPerMinute: spec.capPerMinute,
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
            .updateDecisionSettings(
                timeoutMs: 5000,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: 3,
                lookaheadItems: 3,
                maxVisibleItems: 16,
                classificationCapPerMinute: 60,
                cacheEntries: 2000,
                expectedRevision: 0
            ),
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
            .updateDecisionSettings(
                timeoutMs: 5000,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: 3,
                lookaheadItems: 3,
                maxVisibleItems: 16,
                classificationCapPerMinute: 60,
                cacheEntries: 2000,
                expectedRevision: 0
            ),
            role: .containingApp
        )
        guard case .committed(let rev, let statsGen, let wait, let changed) = saved else {
            Issue.record("Expected window=3 commit, got \(saved)")
            return
        }
        #expect(rev == 1 && statsGen == 0 && changed == true)
        #expect(wait.windowItems == 3 && wait.lookaheadItems == 3)

        let stale = authority.apply(
            .updateDecisionSettings(
                timeoutMs: 6000,
                lateDecisionAction: .keepVisibleCacheOnly,
                windowItems: 3,
                lookaheadItems: 3,
                maxVisibleItems: 16,
                classificationCapPerMinute: 60,
                cacheEntries: 2000,
                expectedRevision: 0
            ),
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

    /// @task-040 @task-040a @REQ-EFFICIENCY @REQ-AGENCY
    /// @entry-filter-settings-20261228-01 @entry-filter-settings-20261230-01
    @Test("B6/B2 property check: DecisionSettingsTransition enforces all 7 v2 bounds @task-040 @task-040a")
    func decisionSettingsPropertyCheck() async {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 250 : 80
        let gen = zip(
            Gen.int(in: 0...65),
            Gen.int(in: -1...22),
            Gen.int(in: -1...12),
            Gen.int(in: 0...18),
            Gen.int(in: 5...125),
            Gen.int(in: -50...10050)
        )
        await propertyCheck(count: count, input: gen) { sec, win, look, maxVis, cap, cache in
            let outcome = DecisionSettingsTransition.apply(
                command: .updateDecisionSettings(
                    timeoutMs: sec * 1000,
                    lateDecisionAction: .keepVisibleCacheOnly,
                    windowItems: win,
                    lookaheadItems: look,
                    maxVisibleItems: maxVis,
                    classificationCapPerMinute: cap,
                    cacheEntries: cache,
                    expectedRevision: 0
                ),
                current: nil
            )
            let valid =
                (1...60).contains(sec)
                && (0...20).contains(win)
                && (0...10).contains(look)
                && look <= win
                && (1...16).contains(maxVis)
                && (10...120).contains(cap)
                && (cap - 10) % 5 == 0
                && (0...10000).contains(cache)
            switch outcome {
            case .updated(let rec):
                #expect(valid)
                #expect(rec.decisionSettingsRevision == 1)
                #expect(rec.schemaVersion == 2)
                #expect(rec.waitSettings.lookaheadItems <= rec.waitSettings.windowItems)
            case .unchanged:
                #expect(
                    valid && sec == 5 && win == 10 && look == 3
                        && maxVis == 16 && cap == 60 && cache == 2000
                )
            case .rejected:
                #expect(!valid)
            }
        }
    }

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

extension DecisionSettingsTransitionTests {
    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-040-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func invalidCase(
        timeout: Int = 5000,
        window: Int = 10,
        lookahead: Int = 3,
        maxVisible: Int = 16,
        cap: Int = 60,
        cache: Int = 2000
    ) -> BoundaryCase {
        BoundaryCase(
            timeoutMs: timeout, window: window, lookahead: lookahead,
            maxVisible: maxVisible, capPerMinute: cap, cache: cache
        )
    }

    private static let namedInvalidBoundaryCases: [BoundaryCase] = [
        invalidCase(timeout: 0),
        invalidCase(timeout: 61000),
        invalidCase(timeout: 3500),
        invalidCase(window: -1, lookahead: 0),
        invalidCase(window: 21),
        invalidCase(window: 2, lookahead: 3),
        invalidCase(window: 15, lookahead: 11),
        invalidCase(maxVisible: 0),
        invalidCase(maxVisible: 17),
        invalidCase(cap: 5),
        invalidCase(cap: 125),
        invalidCase(cap: 62),
        invalidCase(cache: -1),
        invalidCase(cache: 10001),
    ]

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
}

import FilterSettingsAdapters
import FilterSettingsComposition
import FilterSettingsDomain
import Foundation
import PropertyBased
import SharedContracts
import Testing
import os

private enum FixtureCatalogBuilder {
    static func makeTempDir(_ suffix: String) throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-038-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    static func makeCatalog(_ slugs: [String]) throws -> SiteCatalog {
        let entries = try slugs.map { slug in
            let domain = try RegistrableDomain("\(slug).example")
            let match = try SiteCatalogMatch(
                pattern: "https://\(slug).example/*",
                registrableDomain: domain,
                canonicalDomain: domain
            )
            return try SiteCatalogEntry(
                siteId: try SiteId(slug),
                name: "Fixture \(slug)",
                matches: [match],
                reads: ["post text"]
            )
        }
        return try SiteCatalog(sites: entries)
    }
}

/// Behavioral and architecture tests for task 038: preference revisions (`B1`–`B3`, `B6`–`B8`, `A1`, `A3`).
@Suite("Preference revisions @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02")
struct PreferenceRevisionsTests {
    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B1 & A3: Fresh preferences start On with no stored choice and persist in Sensitive/ @task-038")
    func freshPreferencesStartOnWithoutStoredChoice() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b1")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let beta = try SiteId("beta")
        let catalog = try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"])
        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(catalog: catalog)

        let result = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [
                SiteSafariAccess(siteId: alpha, access: .granted),
                SiteSafariAccess(siteId: beta, access: .granted),
            ]
        )

        #expect(result.snapshot.globalFilteringEnabled == true)
        #expect(result.effectiveRevision.preferencesRevision == 0)
        #expect(result.snapshot.sites.count == 2)
        #expect(result.snapshot.sites.allSatisfy { $0.status == .active })
        #expect(stores.userPreferences.read() == .success(.absent))

        let committed = authority.apply(
            .setSiteFiltering(siteId: alpha, enabled: false, expectedRevision: 0),
            role: .containingApp
        )
        #expect(committed == .committed(revision: 1, changed: true))
        let sensitiveDir = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        #expect(try FileManager.default.contentsOfDirectory(atPath: dir.path) == ["Sensitive"])
        let files = try FileManager.default.contentsOfDirectory(atPath: sensitiveDir.path)
        #expect(files.contains { $0.hasPrefix("user-preferences.v1.r") && $0.hasSuffix(".json") })
        #expect(
            try sensitiveDir.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true
        )
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B2: Stale expectedRevision fails with explicit conflict leaving stored state unchanged @task-038")
    func staleExpectedRevisionRejectedExplicitly() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b2")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(
            catalog: try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"]))

        #expect(
            authority.apply(
                .setSiteFiltering(siteId: alpha, enabled: false, expectedRevision: 0),
                role: .containingApp
            ) == .committed(revision: 1, changed: true)
        )
        #expect(
            authority.apply(
                .setFiltering(enabled: false, expectedRevision: 1),
                role: .extensionHandler
            ) == .committed(revision: 2, changed: true)
        )
        #expect(
            authority.apply(.setFiltering(enabled: true, expectedRevision: 1), role: .containingApp)
                == .conflict(.staleRevision(expected: 1, actual: 2), currentRevision: 2)
        )
        #expect(
            authority.apply(
                .setSiteFiltering(siteId: alpha, enabled: true, expectedRevision: 0),
                role: .extensionHandler
            ) == .conflict(.staleRevision(expected: 0, actual: 2), currentRevision: 2)
        )

        guard case .present(let record) = try stores.userPreferences.read().get() else {
            Issue.record("Expected persisted UserPreferencesRecord at revision 2")
            return
        }
        #expect(record.preferencesRevision == 2)
        #expect(record.globalFilteringEnabled == false)
        #expect(record.isSiteEnabled(alpha) == false)
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B3: Unknown future SiteId is preserved in preferences and stays inactive @task-038")
    func unknownFutureSiteIdPreservedAndInactive() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let futureSite = try SiteId("future-social")
        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let seeded = try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: true,
            siteChoices: [SitePreferenceEntry(siteId: futureSite, enabled: false)]
        )
        _ = try stores.userPreferences.write(seeded, expectedRevision: 0, role: .containingApp).get()

        let authority = stores.preferencesAuthority(
            catalog: try FixtureCatalogBuilder.makeCatalog(["alpha"]))
        let status = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [SiteSafariAccess(siteId: alpha, access: .granted)]
        )
        #expect(status.snapshot.sites.map(\.siteId) == [alpha])
        #expect(status.snapshot.inactiveUnknownSiteIds == [futureSite])
        #expect(
            authority.apply(
                .setSiteFiltering(siteId: futureSite, enabled: true, expectedRevision: 1),
                role: .containingApp
            ) == .conflict(.unknownSite(futureSite), currentRevision: 1)
        )
        #expect(
            authority.apply(
                .setSiteFiltering(siteId: alpha, enabled: false, expectedRevision: 1),
                role: .containingApp
            ) == .committed(revision: 2, changed: true)
        )

        guard case .present(let updated) = try stores.userPreferences.read().get() else {
            Issue.record("Expected updated UserPreferencesRecord")
            return
        }
        #expect(updated.siteChoices.contains(SitePreferenceEntry(siteId: futureSite, enabled: false)))
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B6: Concurrent app and extension writers resolve strictly by CAS independent of clocks @task-038")
    func concurrentAppAndExtensionConflictResolutionIgnoresClocks() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b6")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let beta = try SiteId("beta")
        let catalog = try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"])
        let appAuth = FilterSettingsStoreComposition.makeStores { .available(dir) }
            .preferencesAuthority(catalog: catalog)
        let extAuth = FilterSettingsStoreComposition.makeStores { .available(dir) }
            .preferencesAuthority(catalog: catalog)

        // Clock-skewed sequential conflict: second command at later clock with stale rev 0 must fail.
        #expect(
            appAuth.apply(
                .setSiteFiltering(siteId: alpha, enabled: false, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true)
        )
        #expect(
            extAuth.apply(
                .setSiteFiltering(siteId: beta, enabled: false, expectedRevision: 0), role: .extensionHandler
            ) == .conflict(.staleRevision(expected: 0, actual: 1), currentRevision: 1)
        )

        var currentRev: Int64 = 1
        var currentAlphaEnabled = false
        var currentGlobalEnabled = true
        for _ in 0..<12 {
            let nextAlpha = !currentAlphaEnabled
            let nextGlobal = !currentGlobalEnabled
            let winner = runConcurrentCASRound(
                expected: currentRev,
                alpha: alpha,
                nextAlphaEnabled: nextAlpha,
                nextGlobalEnabled: nextGlobal,
                authorities: (appAuth, extAuth)
            )
            currentRev += 1
            if winner == .app {
                currentAlphaEnabled = nextAlpha
            } else {
                currentGlobalEnabled = nextGlobal
            }
        }
    }

    private enum RaceWinner {
        case app
        case ext
    }

    private func runConcurrentCASRound(
        expected: Int64,
        alpha: SiteId,
        nextAlphaEnabled: Bool,
        nextGlobalEnabled: Bool,
        authorities: (PreferencesStateAuthority, PreferencesStateAuthority)
    ) -> RaceWinner {
        let group = DispatchGroup()
        let gate = DispatchSemaphore(value: 0)
        let outcomes = OSAllocatedUnfairLock<
            (PreferencesCommandResult?, PreferencesCommandResult?)
        >(initialState: (nil, nil))

        DispatchQueue.global(qos: .userInitiated).async(group: group) {
            gate.wait()
            let res = authorities.0.apply(
                .setSiteFiltering(siteId: alpha, enabled: nextAlphaEnabled, expectedRevision: expected),
                role: .containingApp
            )
            outcomes.withLock { $0.0 = res }
        }
        DispatchQueue.global(qos: .userInitiated).async(group: group) {
            gate.wait()
            let res = authorities.1.apply(
                .setFiltering(enabled: nextGlobalEnabled, expectedRevision: expected),
                role: .extensionHandler
            )
            outcomes.withLock { $0.1 = res }
        }
        gate.signal()
        gate.signal()
        group.wait()

        let pair = outcomes.withLock { $0 }
        let appCommitted = pair.0 == .committed(revision: expected + 1, changed: true)
        let extCommitted = pair.1 == .committed(revision: expected + 1, changed: true)
        let appConflict =
            pair.0
            == .conflict(
                .staleRevision(expected: expected, actual: expected + 1), currentRevision: expected + 1)
        let extConflict =
            pair.1
            == .conflict(
                .staleRevision(expected: expected, actual: expected + 1), currentRevision: expected + 1)
        #expect((appCommitted && extConflict) || (extCommitted && appConflict))
        return appCommitted ? .app : .ext
    }
}

/// Behavioral tests for task 038: catalog evolution and `MarkSeen` (`B7`, `B8`).
@Suite("Catalog stability and MarkSeen @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02")
struct CatalogStabilityAndMarkSeenTests {
    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B7: Stored off survives catalog additions, removals, and re-additions with zero writes @task-038")
    func storedOffSurvivesCatalogChangesWithoutRevisionWrite() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b7")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let beta = try SiteId("beta")
        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }

        let initialAuth = stores.preferencesAuthority(
            catalog: try FixtureCatalogBuilder.makeCatalog(["alpha"]))
        #expect(
            initialAuth.apply(
                .setSiteFiltering(siteId: alpha, enabled: false, expectedRevision: 0), role: .containingApp
            ) == .committed(revision: 1, changed: true)
        )

        let addedBeta = stores.preferencesAuthority(catalog: try FixtureCatalogBuilder.makeCatalog(["beta"]))
        let mid = try addedBeta.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [SiteSafariAccess(siteId: beta, access: .granted)]
        )
        #expect(mid.effectiveRevision.preferencesRevision == 1)
        #expect(mid.snapshot.sites.first { $0.siteId == beta }?.status == .active)
        #expect(mid.snapshot.inactiveUnknownSiteIds == [alpha])

        let returning = stores.preferencesAuthority(
            catalog: try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"]))
        let final = try returning.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [
                SiteSafariAccess(siteId: alpha, access: .granted),
                SiteSafariAccess(siteId: beta, access: .granted),
            ]
        )
        #expect(final.effectiveRevision.preferencesRevision == 1)
        #expect(final.snapshot.sites.first { $0.siteId == beta }?.status == .active)
        #expect(final.snapshot.sites.first { $0.siteId == alpha }?.status == .off)
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B8: MarkSeen clears New badge in DeviceSiteState with zero EffectiveStateRevision bump @task-038")
    func markSeenClearsNewBadgeWithoutBumpingEffectiveRevision() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b8")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let beta = try SiteId("beta")
        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let authority = stores.preferencesAuthority(
            catalog: try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"]))

        let wireMarkSeen = NativeRequest.markSeen(
            try MarkSeenRequest(requestId: try RequestId("req-038-b8"), siteIds: [beta])
        )
        #expect(wireMarkSeen.bypassesSerialExecutor == true)

        let before = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .ready
        )
        #expect(before.snapshot.sites.first { $0.siteId == beta }?.isNew == true)

        #expect(
            authority.markSeen([beta], role: .extensionHandler) == .committed(seenRevision: 1, changed: true))
        let after = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .ready
        )
        #expect(after.effectiveRevision == before.effectiveRevision)
        #expect(after.snapshot.sites.first { $0.siteId == beta }?.isNew == false)
        #expect(after.snapshot.sites.first { $0.siteId == alpha }?.isNew == true)
        #expect(stores.userPreferences.read() == .success(.absent))
    }
}

/// Behavioral and property tests for task 038: `SiteStatus` precedence & `SITE-01` invariants (`B4`, `B5`, `A1`).
@Suite(
    "SiteStatus precedence and SITE-01 properties @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02"
)
struct SiteStatusPrecedenceAndPropertyTests {
    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B4: Exhaustive SiteStatus precedence matches section 6/7 ordering @task-038")
    func exhaustiveSiteStatusPrecedence() {
        let modelStates: [ModelReadiness] = [.needsPreparation, .warmingUp, .unavailable(.memory), .ready]
        let pluginStates: [PluginHealth] = [
            .degraded(.extractionBroken), .degraded(.slowDevice), .degraded(.memoryPressure), .healthy,
        ]
        for storeHealth in SensitiveStoreHealth.allCases {
            for consent in ConsentStatus.allCases {
                for flags in [(false, false), (false, true), (true, false), (true, true)] {
                    for pending in [false, true] {
                        for model in modelStates {
                            for access in SafariAccessState.allCases {
                                for plugin in pluginStates {
                                    let ctx = SiteEvaluationContext(
                                        storeHealth: storeHealth,
                                        consentStatus: consent,
                                        globalFilteringEnabled: flags.0,
                                        isSiteEnabled: flags.1,
                                        settingsPending: pending,
                                        modelReadiness: model,
                                        safariAccess: access,
                                        pluginHealth: plugin
                                    )
                                    #expect(SiteStatusEvaluator.evaluateSiteStatus(ctx) == oracleStatus(ctx))
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    private func oraclePausedReason(_ ctx: SiteEvaluationContext) -> PausedReason? {
        if ctx.storeHealth == .locked { return .locked }
        if ctx.storeHealth == .storageError { return .storageError }
        if ctx.consentStatus != .current { return .agreementMissing }
        if !ctx.globalFilteringEnabled { return .filteringOff }
        if ctx.settingsPending { return .settingsPending }
        if ctx.modelReadiness == .needsPreparation { return .needsPreparation }
        if ctx.modelReadiness == .warmingUp { return .warmingUp }
        return nil
    }

    private func oracleStatus(_ ctx: SiteEvaluationContext) -> SiteStatus {
        if let paused = oraclePausedReason(ctx) { return .paused(paused) }
        if !ctx.isSiteEnabled { return .off }
        if case .unavailable(let reason) = ctx.modelReadiness { return .modelUnavailable(reason) }
        if ctx.safariAccess == .notGranted { return .needsSafariAccess }
        if case .degraded(let reason) = ctx.pluginHealth { return .degraded(reason) }
        return .active
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("B5: ModelReadiness gates On truthfully while Off precedes ModelUnavailable @task-038")
    func modelReadinessGatesOnAndPreservesOffBeforeUnavailable() throws {
        let dir = try FixtureCatalogBuilder.makeTempDir("b5")
        defer { try? FileManager.default.removeItem(at: dir) }

        let alpha = try SiteId("alpha")
        let beta = try SiteId("beta")
        let authority = FilterSettingsStoreComposition.makeStores { .available(dir) }
            .preferencesAuthority(catalog: try FixtureCatalogBuilder.makeCatalog(["alpha", "beta"]))
        _ = authority.apply(
            .setSiteFiltering(siteId: beta, enabled: false, expectedRevision: 0), role: .containingApp
        )
        let access = [
            SiteSafariAccess(siteId: alpha, access: .granted),
            SiteSafariAccess(siteId: beta, access: .granted),
        ]

        let needsPrep = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .needsPreparation,
            safariAccess: access
        )
        #expect(needsPrep.snapshot.sites.first { $0.siteId == alpha }?.status == .paused(.needsPreparation))

        let warming = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .warmingUp, safariAccess: access
        )
        #expect(warming.snapshot.sites.first { $0.siteId == alpha }?.status == .paused(.warmingUp))

        for reason in ModelUnavailableReason.allCases {
            let unavail = try authority.evaluateSiteStatus(
                consentStatus: .current,
                consentRevision: 1,
                modelReadiness: .unavailable(reason),
                safariAccess: access
            )
            #expect(unavail.snapshot.sites.first { $0.siteId == alpha }?.status == .modelUnavailable(reason))
            #expect(unavail.snapshot.sites.first { $0.siteId == beta }?.status == .off)
        }

        let ready = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .ready, safariAccess: access
        )
        #expect(ready.snapshot.sites.first { $0.siteId == alpha }?.status == .active)
        #expect(ready.snapshot.sites.first { $0.siteId == beta }?.status == .off)
    }

    /// @task-038 @REQ-SITE-CHOICE @entry-filter-settings-20261227-02
    @Test("A1: SITE-01 property tests verify default-on, stored-off retention, and stale CAS @task-038")
    func site01PropertyTests() async throws {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 300 : 80
        let pool = ["alpha", "beta", "gamma", "delta", "epsilon"]
        let gen = zip(Gen.int(in: 1...31), Gen.int(in: 1...31), Gen.int(in: 0...4), Gen.bool)
        await propertyCheck(count: count, input: gen) { maskA, maskB, offIndex, globalOn in
            let slugsA = pool.enumerated().compactMap { (maskA & (1 << $0.offset)) != 0 ? $0.element : nil }
            let slugsB = pool.enumerated().compactMap { (maskB & (1 << $0.offset)) != 0 ? $0.element : nil }
            let catA = try FixtureCatalogBuilder.makeCatalog(slugsA)
            let catB = try FixtureCatalogBuilder.makeCatalog(slugsB)
            let offSlug = pool[offIndex]
            let offId = try SiteId(offSlug)

            let fresh = try SiteStatusEvaluator.evaluate(
                SiteStatusInput(
                    consentStatus: .current, preferences: nil, filterRevision: nil,
                    deviceSiteState: nil, catalog: catA, modelReadiness: .ready
                )
            )
            #expect(fresh.sites.allSatisfy { $0.status == .active })

            let record = try buildStoredOffRecord(offId: offId, offSlug: offSlug, slugsA: slugsA, catA: catA)
            let stale = PreferencesTransition.apply(
                command: .setFiltering(enabled: globalOn, expectedRevision: 0), current: record, catalog: catB
            )
            #expect(stale == .conflict(.staleRevision(expected: 0, actual: record.preferencesRevision)))

            let shifted = try SiteStatusEvaluator.evaluate(
                SiteStatusInput(
                    consentStatus: .current, preferences: record, filterRevision: nil,
                    deviceSiteState: nil, catalog: catB, modelReadiness: .ready
                )
            )
            for entry in shifted.sites {
                #expect(entry.status == (entry.siteId == offId ? .off : .active))
            }
            if !slugsB.contains(offSlug) {
                #expect(shifted.inactiveUnknownSiteIds.contains(offId))
            }
        }
    }

    private func buildStoredOffRecord(
        offId: SiteId,
        offSlug: String,
        slugsA: [String],
        catA: SiteCatalog
    ) throws -> UserPreferencesRecord {
        if slugsA.contains(offSlug) {
            let outcome = PreferencesTransition.apply(
                command: .setSiteFiltering(siteId: offId, enabled: false, expectedRevision: 0),
                current: nil,
                catalog: catA
            )
            guard case .updated(let updated) = outcome else {
                Issue.record("Expected updated preferences when turning catalog site off")
                return try UserPreferencesRecord(
                    preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])
            }
            return updated
        }
        return try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: true,
            siteChoices: [SitePreferenceEntry(siteId: offId, enabled: false)]
        )
    }
}

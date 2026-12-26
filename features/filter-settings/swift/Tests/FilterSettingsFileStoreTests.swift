import FilterSettingsAdapters
import FilterSettingsComposition
import FilterSettingsDomain
import Foundation
import PropertyBased
import SharedContracts
import Testing

@Suite(
    "Filter-settings atomic file stores @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20261226-01"
)
struct FilterSettingsFileStoreTests {
    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-filter-settings-030-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    @Test(
        "All four filter-settings stores persist atomically with monotonic reset and redacted descriptions @task-030"
    )
    func fourEntityStoresAndMonotonicReset() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        try verifyPreferencesAndFiltersReset(in: dir)
        try verifyDecisionAndSiteStateReset(in: dir)
        #expect(UserPreferencesFileStore.openFileDescriptorCount(inside: dir) == 0)
    }

    private func verifyPreferencesAndFiltersReset(in dir: URL) throws {
        let prefsStore = UserPreferencesFileStore(containerURL: dir)
        let prefs1 = try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: true,
            siteChoices: [SitePreferenceEntry(siteId: try SiteId("x"), enabled: false)]
        )
        #expect(prefsStore.write(prefs1, expectedRevision: 0, role: .containingApp) == .success(prefs1))
        let prefsReset = try prefsStore.resetAtomically(role: .containingApp).get()
        #expect(prefsReset.preferencesRevision == 2)
        #expect(prefsReset.siteChoices.isEmpty)
        #expect(!(prefsReset is any CustomStringConvertible))
        #expect(!(prefsReset is any CustomDebugStringConvertible))

        let filterStore = FilterRevisionFileStore(containerURL: dir)
        let filterItem = try StoredDomainFilter(
            filterId: try FilterId("flt-x-1"),
            domain: try RegistrableDomain("x.com"),
            active: true,
            questionIds: [try QuestionId("q-1")]
        )
        let filters1 = try FilterRevisionRecord(filterRevision: 1, filters: [filterItem])
        #expect(filterStore.write(filters1, expectedRevision: 0, role: .containingApp) == .success(filters1))
        let filtersReset = try filterStore.resetAtomically(role: .containingApp).get()
        #expect(filtersReset.filterRevision == 2)
        #expect(filtersReset.filters.isEmpty)
        #expect(!(filters1 is any CustomStringConvertible))
        #expect(!(filters1 is any CustomDebugStringConvertible))
        #expect(!(filterItem is any CustomStringConvertible))
        #expect(!(filterItem is any CustomDebugStringConvertible))
    }

    private func verifyDecisionAndSiteStateReset(in dir: URL) throws {
        let decisionStore = DecisionSettingsFileStore(containerURL: dir)
        let waitSettings = try DecisionWaitSettingsDTO(
            timeoutMs: 7000,
            windowItems: 8,
            lookaheadItems: 4,
            cacheEntries: 1500
        )
        let decision1 = try DecisionSettingsRecord(decisionSettingsRevision: 1, waitSettings: waitSettings)
        #expect(
            decisionStore.write(decision1, expectedRevision: 0, role: .containingApp) == .success(decision1))
        let decisionReset = try decisionStore.resetAtomically(role: .containingApp).get()
        #expect(decisionReset.decisionSettingsRevision == 2)
        #expect(decisionReset.waitSettings.timeoutMs == 5000)

        let siteStateStore = DeviceSiteStateFileStore(containerURL: dir)
        let siteState1 = try DeviceSiteStateRecord(
            deviceSiteStateRevision: 1,
            seenSiteIds: [try SiteId("x"), try SiteId("instagram")]
        )
        #expect(
            siteStateStore.write(siteState1, expectedRevision: 0, role: .extensionHandler)
                == .success(siteState1))
        let siteStateReset = try siteStateStore.resetAtomically(role: .containingApp).get()
        #expect(siteStateReset.deviceSiteStateRevision == 2)
        #expect(siteStateReset.seenSiteIds.isEmpty)
    }

    @Test("Bounded reads return at most the caller's bound when more records exist (B5) @task-030")
    func boundedReadsCapReturnedRecords() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let filterStore = FilterRevisionFileStore(containerURL: dir)
        let items: [StoredDomainFilter] = try (1...12).map { index in
            try StoredDomainFilter(
                filterId: try FilterId("flt-\(index)"),
                domain: try RegistrableDomain("site\(index).example"),
                active: true,
                questionIds: [try QuestionId("q-\(index)")]
            )
        }
        let record = try FilterRevisionRecord(filterRevision: 1, filters: items)
        #expect(filterStore.write(record, expectedRevision: 0, role: .containingApp) == .success(record))

        let slice5 = try filterStore.readBounded(limit: 5).get()
        #expect(slice5?.items.count == 5)
        #expect(slice5?.totalCount == 12)
        #expect(slice5?.truncated == true)

        let sliceZero = try filterStore.readBounded(limit: 0).get()
        #expect(sliceZero?.items.isEmpty == true)
        #expect(sliceZero?.truncated == true)

        #expect(filterStore.readBounded(limit: -1) == .failure(.boundExceeded))
    }

    @Test(
        "Unavailable and locked storage fail closed with typed errors and zero fallback writes (B4) @task-030"
    )
    func unavailableAndLockedStorageFailClosed() throws {
        let decoyDir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: decoyDir) }

        let unavailableStore = UserPreferencesFileStore { .unavailable(reason: "container_missing") }
        let record = try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: false,
            siteChoices: []
        )
        #expect(
            unavailableStore.write(record, expectedRevision: 0, role: .containingApp)
                == .failure(.unavailable(reason: "container_missing"))
        )
        #expect(try FileManager.default.contentsOfDirectory(atPath: decoyDir.path).isEmpty)

        let lockedRoot = try makeTempDir()
        let sensitive = lockedRoot.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        try FileManager.default.createDirectory(at: sensitive, withIntermediateDirectories: true)
        defer {
            try? FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: sensitive.path)
            try? FileManager.default.removeItem(at: lockedRoot)
        }
        try FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: sensitive.path)
        let lockedStore = UserPreferencesFileStore(containerURL: lockedRoot)
        let lockedResult = lockedStore.write(record, expectedRevision: 0, role: .extensionHandler)
        #if os(iOS)
            #expect(lockedResult == .failure(.locked))
        #else
            let isIOFailure: Bool
            if case .failure(.ioFailure) = lockedResult { isIOFailure = true } else { isIOFailure = false }
            #expect(isIOFailure, "macOS must not claim iOS .locked semantics; got \(lockedResult)")
        #endif
    }

    @Test("Interrupted temp-file staging leaves acknowledged revision intact on reopen (B2) @task-030")
    func interruptedTempFileLeavesCommittedRecordIntact() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = UserPreferencesFileStore(containerURL: dir)
        let committed = try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: true,
            siteChoices: [SitePreferenceEntry(siteId: try SiteId("instagram"), enabled: false)]
        )
        #expect(store.write(committed, expectedRevision: 0, role: .containingApp) == .success(committed))

        let sensitive = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        let orphanTemp = sensitive.appendingPathComponent(
            ".\(FilterSettingsStoreSchema.userPreferencesFileName).tmp.killed")
        try Data("{\"preferencesRevision\":2,\"truncated\":".utf8).write(to: orphanTemp)

        let reopened = UserPreferencesFileStore(containerURL: dir)
        #expect(reopened.read() == .success(.present(committed)))
    }

    @Test("Monotonic reset after corrupt revisioned file advances strictly past previous slot @task-030")
    func monotonicResetAfterCorruptRevisionedFile() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = UserPreferencesFileStore(containerURL: dir)
        for rev in Int64(1)...Int64(5) {
            let record = try UserPreferencesRecord(
                preferencesRevision: rev,
                globalFilteringEnabled: (rev % 2) == 1,
                siteChoices: []
            )
            #expect(store.write(record, expectedRevision: rev - 1, role: .containingApp) == .success(record))
        }

        let sensitive = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        let slot5 = sensitive.appendingPathComponent("user-preferences.v1.r00000000000000000005.json")
        try Data("{corrupt".utf8).write(to: slot5)
        #expect(store.read() == .failure(.corrupt))

        let reset = try store.resetAtomically(role: .containingApp).get()
        #expect(reset.preferencesRevision == 6)
        #expect(store.read() == .success(.present(reset)))
    }

    @Test("Strict +1 revision invariant and monotonic floor watermark reject stale slots @task-030")
    func strictIncrementAndFloorWatermarkGuard() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = UserPreferencesFileStore(containerURL: dir)
        let rev1 = try UserPreferencesRecord(
            preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])
        #expect(store.write(rev1, expectedRevision: 0, role: .containingApp) == .success(rev1))

        // Revision jump (1 -> 10) is rejected so slot == revision holds strictly for monotonic reset.
        let rev10 = try UserPreferencesRecord(
            preferencesRevision: 10, globalFilteringEnabled: false, siteChoices: [])
        #expect(
            store.write(rev10, expectedRevision: 1, role: .extensionHandler)
                == .failure(.revisionConflict(expected: 2, actual: 1))
        )

        // Simulate a retired slot via monotonic floor watermark (floor=2): a stale write targeting slot 2 fails
        // and unlinks its stale file instead of succeeding under a higher floor.
        let sensitive = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        let floor2 = sensitive.appendingPathComponent(".user-preferences.v1.f00000000000000000002.floor")
        try Data().write(to: floor2)
        let rev2 = try UserPreferencesRecord(
            preferencesRevision: 2, globalFilteringEnabled: false, siteChoices: [])
        #expect(
            store.write(rev2, expectedRevision: 1, role: .containingApp)
                == .failure(.revisionConflict(expected: 1, actual: 2))
        )
        let staleSlot2 = sensitive.appendingPathComponent("user-preferences.v1.r00000000000000000002.json")
        #expect(!FileManager.default.fileExists(atPath: staleSlot2.path))
    }

    @Test("Property check: UserPreferences codec round-trips and preserves bounded slices @task-030")
    func preferencesCodecAndBoundProperty() async throws {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 200 : 40
        let gen = zip(Gen.int(in: 1...2000), Gen.bool, Gen.int(in: 0...5))
        await propertyCheck(count: count, input: gen) { revision, globalOn, bound in
            let entries: [SitePreferenceEntry] = try ["x", "instagram", "site-a", "site-b"].map { slug in
                SitePreferenceEntry(siteId: try SiteId(slug), enabled: globalOn)
            }
            let record = try UserPreferencesRecord(
                preferencesRevision: Int64(revision),
                globalFilteringEnabled: globalOn,
                siteChoices: entries
            )
            let decoded = try FilterSettingsRecordCodecs.decodeUserPreferences(
                FilterSettingsRecordCodecs.encode(record)
            )
            #expect(decoded == record)
            let slice = try decoded.boundedSiteChoices(limit: bound)
            #expect(slice.items.count <= bound)
            #expect(slice.totalCount == entries.count)
        }
    }
}

@Suite(
    "Filter-settings protected storage @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20261226-02"
)
struct FilterSettingsProtectedStorageTests {
    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-filter-settings-031-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    /// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-filter-settings-20261226-02
    @Test("Protected Sensitive/ backup exclusion, atomic reset, and clean errors @task-031")
    func protectedStorageBackupExclusionResetAndDiagnostics() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores { .available(dir) }
        let syntheticDomain = "synthetic-031-secret.example"
        let filters = try seedFourFilterSettingsStores(stores, domain: syntheticDomain)

        let resetPrefs = try stores.userPreferences.resetAtomically(role: .containingApp).get()
        let resetFilters = try stores.filterRevision.resetAtomically(role: .containingApp).get()
        let resetDecision = try stores.decisionSettings.resetAtomically(role: .containingApp).get()
        let resetSiteState = try stores.deviceSiteState.resetAtomically(role: .containingApp).get()
        #expect(resetPrefs.preferencesRevision == 2)
        #expect(resetFilters.filterRevision == 2)
        #expect(resetDecision.decisionSettingsRevision == 2)
        #expect(resetSiteState.deviceSiteStateRevision == 2)

        let sensitiveDir = dir.appendingPathComponent(
            FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)
        #expect(
            try sensitiveDir.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        let items = try FileManager.default.contentsOfDirectory(
            at: sensitiveDir,
            includingPropertiesForKeys: [.isExcludedFromBackupKey],
            options: []
        )
        #expect(items.count >= 4)
        for item in items {
            #expect(try item.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        }

        let unavail = FilterSettingsStoreComposition.makeStores { .unavailable(reason: "container_missing") }
        let unavailResult = unavail.filterRevision.write(filters, expectedRevision: 0, role: .containingApp)
        guard case .failure(let err) = unavailResult else {
            Issue.record("Expected unavailable failure")
            return
        }
        #expect(!err.description.contains(syntheticDomain))
        #expect(!err.description.contains("flt-031-1"))
    }

    private func seedFourFilterSettingsStores(
        _ stores: FilterSettingsStoreComposition.Stores,
        domain: String
    ) throws -> FilterRevisionRecord {
        let prefs = try UserPreferencesRecord(
            preferencesRevision: 1,
            globalFilteringEnabled: false,
            siteChoices: [SitePreferenceEntry(siteId: try SiteId("x"), enabled: true)]
        )
        let domainFilter = try StoredDomainFilter(
            filterId: try FilterId("flt-031-1"),
            domain: try RegistrableDomain(domain),
            active: true,
            questionIds: [try QuestionId("q-031-1")]
        )
        let filters = try FilterRevisionRecord(filterRevision: 1, filters: [domainFilter])
        let decision = try DecisionSettingsRecord.cleanDefaultAfterReset(previousRevision: 0)
        let siteState = try DeviceSiteStateRecord(
            deviceSiteStateRevision: 1,
            seenSiteIds: [try SiteId("x")]
        )
        #expect(
            stores.userPreferences.write(prefs, expectedRevision: 0, role: .containingApp) == .success(prefs))
        #expect(
            stores.filterRevision.write(filters, expectedRevision: 0, role: .containingApp)
                == .success(filters))
        #expect(
            stores.decisionSettings.write(decision, expectedRevision: 0, role: .containingApp)
                == .success(decision))
        #expect(
            stores.deviceSiteState.write(siteState, expectedRevision: 0, role: .containingApp)
                == .success(siteState))
        #expect(!(decision is any CustomStringConvertible))
        #expect(!(decision is any CustomDebugStringConvertible))
        #expect(!(siteState is any CustomStringConvertible))
        #expect(!(siteState is any CustomDebugStringConvertible))
        return filters
    }
}

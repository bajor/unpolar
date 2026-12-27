import FilterSettingsDomain
import SharedContracts
import Testing

@Suite(
    "Site choice defaults on catalog addition @task-037 @REQ-SITE-CHOICE @entry-filter-settings-20261227-01")
struct SiteChoiceDefaultsTests {
    @Test(
        "Catalog addition defaults on when no choice is stored and preserves stored off @task-037 @REQ-SITE-CHOICE"
    )
    func catalogAdditionDefaultsOnAndPreservesStoredOff() throws {
        let existingOff = try SiteId("alpha-site")
        let newlyAdded = try SiteId("beta-site")
        let prefs = try UserPreferencesRecord(
            preferencesRevision: 3,
            globalFilteringEnabled: true,
            siteChoices: [SitePreferenceEntry(siteId: existingOff, enabled: false)]
        )

        #expect(prefs.isSiteEnabled(newlyAdded) == true)
        #expect(prefs.isSiteEnabled(existingOff) == false)
        // Safari access still gates reading even when a newly added catalog site defaults on.
        #expect(prefs.canReadSite(newlyAdded, safariHostAccessGranted: false) == false)
        #expect(prefs.canReadSite(newlyAdded, safariHostAccessGranted: true) == true)
        #expect(prefs.canReadSite(existingOff, safariHostAccessGranted: true) == false)
    }
}

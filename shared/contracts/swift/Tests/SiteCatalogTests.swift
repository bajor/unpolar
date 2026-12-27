import SharedContracts
import Testing

@Suite("SiteCatalog scope-only contract @task-037 @REQ-SITE-CHOICE @entry-shared-contracts-20261227-02")
struct SiteCatalogTests {
    @Test("Live empty catalog has schema 1 and zero sites before 045a @task-037 @REQ-SITE-CHOICE")
    func emptyCatalogHasZeroSites() {
        #expect(SiteCatalog.empty.schema == 1)
        #expect(SiteCatalog.empty.sites.isEmpty)
    }

    @Test(
        "SiteCatalogEntry is scope-only and rejects duplicate IDs or broad patterns @task-037 @REQ-SITE-CHOICE"
    )
    func scopeOnlyCatalogRejectsDuplicatesAndBroadPatterns() throws {
        let match = try SiteCatalogMatch(
            pattern: "https://example.com/*",
            registrableDomain: try RegistrableDomain("example.com"),
            canonicalDomain: try RegistrableDomain("example.com")
        )
        let entry = try SiteCatalogEntry(
            siteId: try SiteId("example-feed"),
            name: "Example Feed",
            matches: [match],
            reads: ["post text"]
        )
        let catalog = try SiteCatalog(sites: [entry])
        #expect(catalog.sites.count == 1)
        #expect(catalog.sites[0].siteId.rawValue == "example-feed")

        #expect(throws: ContractDecodeError.self) {
            _ = try SiteCatalog(sites: [entry, entry])
        }
        let broadPattern = "<" + "all_urls>"
        for invalidPattern in [broadPattern, "https://*.example.com/*", "http://example.com/*"] {
            #expect(throws: ContractDecodeError.self) {
                _ = try SiteCatalogMatch(
                    pattern: invalidPattern,
                    registrableDomain: try RegistrableDomain("example.com"),
                    canonicalDomain: try RegistrableDomain("example.com")
                )
            }
        }
    }
}

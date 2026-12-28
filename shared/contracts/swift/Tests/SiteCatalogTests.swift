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

    /// @task-040 @REQ-SITE-CHOICE @entry-shared-contracts-20261228-01
    @Test("SiteCatalogCodec decodes empty and populated scope-only catalog JSON @task-040")
    func codecDecodesValidCatalog() throws {
        let emptyBytes = Array(#"{"schema":1,"sites":[]}"#.utf8)
        #expect(try SiteCatalogCodec.decode(utf8Bytes: emptyBytes) == SiteCatalog.empty)

        let validJSON = #"""
            {
              "schema": 1,
              "sites": [
                {
                  "siteId": "alpha",
                  "name": "Alpha",
                  "matches": [
                    {
                      "pattern": "https://alpha.example/*",
                      "registrableDomain": "alpha.example",
                      "canonicalDomain": "alpha.example"
                    }
                  ],
                  "reads": ["post text"]
                }
              ]
            }
            """#
        let decoded = try SiteCatalogCodec.decode(utf8Bytes: Array(validJSON.utf8))
        #expect(decoded.sites.count == 1)
        #expect(decoded.sites[0].siteId.rawValue == "alpha")
        #expect(decoded.sites[0].reads == ["post text"])
    }

    /// @task-040 @REQ-SITE-CHOICE @entry-shared-contracts-20261228-01
    @Test("SiteCatalogCodec rejects activation-state keys with unknownField @task-040")
    func codecRejectsActivationKeyWithUnknownField() {
        let badActivation = #"""
            {
              "schema": 1,
              "sites": [
                {
                  "siteId": "alpha",
                  "name": "Alpha",
                  "enabled": true,
                  "matches": [
                    {
                      "pattern": "https://alpha.example/*",
                      "registrableDomain": "alpha.example",
                      "canonicalDomain": "alpha.example"
                    }
                  ],
                  "reads": ["post text"]
                }
              ]
            }
            """#
        do {
            _ = try SiteCatalogCodec.decode(utf8Bytes: Array(badActivation.utf8))
            Issue.record("Expected ContractDecodeError.unknownField for 'enabled'")
        } catch {
            #expect(error.code == .unknownField)
            #expect(error.field == "enabled")
        }
    }
}
